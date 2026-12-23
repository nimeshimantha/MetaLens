"""FastAPI application for MetaLens image analysis."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.exceptions import RequestValidationError
from starlette.concurrency import run_in_threadpool

from .extractor import EXIFTOOL_AVAILABLE, detect_image_type, extract_image_metadata, reverse_geocode
from .forensics import build_forensics, calculate_hashes
from .reports import generate_report
from .sanitizer import sanitize_image


MAX_UPLOAD_SIZE = 20 * 1024 * 1024
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if origin.strip()
]

app = FastAPI(
    title="MetaLens API",
    description="Image metadata, privacy, and digital forensics analysis API.",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": "Invalid request", "errors": exc.errors()})


def _safe_download_name(filename: str | None, suffix: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", (filename or "image").rsplit(".", 1)[0]).strip("._") or "image"
    return f"{stem}{suffix}"


async def _read_upload(upload: UploadFile) -> tuple[bytes, dict[str, str]]:
    data = await upload.read(MAX_UPLOAD_SIZE + 1)
    if len(data) > MAX_UPLOAD_SIZE:
        raise HTTPException(status_code=413, detail="Images must be 20 MB or smaller")
    try:
        image_type = detect_image_type(data)
    except ValueError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    return data, image_type


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "metalens-api",
        "exiftool_available": EXIFTOOL_AVAILABLE,
        "max_upload_size_bytes": MAX_UPLOAD_SIZE,
    }


@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...)) -> dict[str, Any]:
    data, image_type = await _read_upload(file)
    metadata, gps_coordinates, dimensions = await run_in_threadpool(extract_image_metadata, data, image_type["format"])
    address = None
    if gps_coordinates:
        address = await run_in_threadpool(reverse_geocode, gps_coordinates["latitude"], gps_coordinates["longitude"])

    gps = {
        **gps_coordinates,
        "maps_link": (
            f"https://www.google.com/maps?q={gps_coordinates['latitude']},{gps_coordinates['longitude']}"
            if gps_coordinates
            else None
        ),
        "osm_link": (
            f"https://www.openstreetmap.org/?mlat={gps_coordinates['latitude']}&mlon={gps_coordinates['longitude']}#map=16/{gps_coordinates['latitude']}/{gps_coordinates['longitude']}"
            if gps_coordinates
            else None
        ),
        "address": address,
    }
    file_info = {
        "filename": file.filename or "uploaded-image",
        "format": image_type["format"],
        "mime_type": image_type["mime_type"],
        "size_bytes": len(data),
        "dimensions": {"width": dimensions[0], "height": dimensions[1]} if dimensions else None,
    }
    return {
        "file_info": file_info,
        "hashes": calculate_hashes(data),
        "metadata": metadata,
        "gps": gps,
        "forensics": await run_in_threadpool(build_forensics, data, metadata, image_type["format"]),
    }


@app.post("/api/strip")
async def strip_metadata(file: UploadFile = File(...)) -> StreamingResponse:
    data, image_type = await _read_upload(file)
    try:
        clean_bytes, clean_format, extension = await run_in_threadpool(sanitize_image, data, image_type["format"])
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Unable to decode and sanitize this image: {exc}") from exc
    filename = _safe_download_name(file.filename, f"_sanitized{extension}")
    media_type = {
        "JPEG": "image/jpeg",
        "PNG": "image/png",
        "WEBP": "image/webp",
        "TIFF": "image/tiff",
    }.get(clean_format, "application/octet-stream")
    return StreamingResponse(
        io.BytesIO(clean_bytes),
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/report")
async def report(request: Request) -> StreamingResponse:
    content_type = request.headers.get("content-type", "").lower()
    analysis: dict[str, Any] | None = None
    report_format = "pdf"

    if "application/json" in content_type:
        payload = await request.json()
        if isinstance(payload, dict) and "analysis" in payload:
            analysis = payload.get("analysis")
            report_format = str(payload.get("format", "pdf"))
        else:
            analysis = payload
    else:
        form = await request.form()
        report_format = str(form.get("format", "pdf"))
        analysis_value = form.get("analysis")
        if analysis_value:
            try:
                analysis = json.loads(str(analysis_value))
            except json.JSONDecodeError as exc:
                raise HTTPException(status_code=400, detail="The analysis field must contain valid JSON") from exc
        upload = form.get("file")
        if analysis is None and upload is not None and hasattr(upload, "read") and getattr(upload, "filename", None):
            data, image_type = await _read_upload(upload)
            metadata, gps_coordinates, dimensions = await run_in_threadpool(extract_image_metadata, data, image_type["format"])
            analysis = {
                "file_info": {
                    "filename": upload.filename or "uploaded-image",
                    "format": image_type["format"],
                    "mime_type": image_type["mime_type"],
                    "size_bytes": len(data),
                    "dimensions": {"width": dimensions[0], "height": dimensions[1]} if dimensions else None,
                },
                "hashes": calculate_hashes(data),
                "metadata": metadata,
                "gps": gps_coordinates,
                "forensics": await run_in_threadpool(build_forensics, data, metadata, image_type["format"]),
            }

    if not isinstance(analysis, dict):
        raise HTTPException(status_code=400, detail="Provide an analysis JSON object or an image file")
    try:
        report_bytes, media_type, filename = await run_in_threadpool(generate_report, analysis, report_format)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return StreamingResponse(
        io.BytesIO(report_bytes),
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/")
async def root() -> dict[str, str]:
    return {"service": "MetaLens API", "docs": "/docs", "health": "/api/health"}

