"""Forensic signals, cryptographic hashes, ELA, and embedded thumbnails."""

from __future__ import annotations

import base64
import hashlib
import io
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageOps

try:  # Enables HEIC decoding when the optional codec is installed.
    from pillow_heif import register_heif_opener  # type: ignore

    register_heif_opener()
except ImportError:  # pragma: no cover - optional codec
    pass


def calculate_hashes(data: bytes) -> dict[str, str]:
    return {
        "md5": hashlib.md5(data).hexdigest(),
        "sha1": hashlib.sha1(data).hexdigest(),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def _flatten_values(value: Any) -> list[str]:
    if isinstance(value, dict):
        result: list[str] = []
        for key, item in value.items():
            result.extend([str(key), *_flatten_values(item)])
        return result
    if isinstance(value, (list, tuple)):
        result: list[str] = []
        for item in value:
            result.extend(_flatten_values(item))
        return result
    if value is None:
        return []
    return [str(value)]


SIGNATURES = (
    ("Adobe Photoshop", "editing", ("photoshop", "8bim", "adobe photoshop")),
    ("GIMP", "editing", ("gimp",)),
    ("Canva", "editing", ("canva",)),
    ("Adobe Lightroom", "editing", ("lightroom",)),
    ("Capture One", "editing", ("capture one", "captureone")),
    ("Midjourney", "ai", ("midjourney", "midjourney.com")),
    ("Stable Diffusion", "ai", ("stable diffusion", "stability.ai", "automatic1111")),
    ("DALL-E", "ai", ("dall-e", "dalle", "openai")),
    ("C2PA / Content Credentials", "provenance", ("c2pa", "content credentials", "contentcredentials")),
)


def detect_editing_signatures(metadata: dict[str, Any], data: bytes | None = None) -> dict[str, Any]:
    haystack_parts = _flatten_values(metadata)
    if data:
        # Searching the full binary can be expensive and noisy. Most software
        # markers are in the first/last metadata regions, so this is bounded.
        haystack_parts.append(data[:256_000].decode("latin-1", errors="ignore"))
    haystack = "\n".join(haystack_parts).lower()

    matched: list[dict[str, str]] = []
    for name, category, signatures in SIGNATURES:
        for signature in signatures:
            if signature in haystack:
                matched.append({"name": name, "category": category, "matched": signature})
                break

    ai_matches = [item for item in matched if item["category"] == "ai"]
    return {
        "editing_software_detected": bool(matched),
        "matched_signatures": matched,
        "ai_signature_detected": bool(ai_matches),
    }


def generate_ela(data: bytes) -> str | None:
    """Create a JPEG Error Level Analysis visualization as base64."""

    try:
        with Image.open(io.BytesIO(data)) as original_image:
            original = ImageOps.exif_transpose(original_image).convert("RGB")
            if original.width * original.height > 16_000_000:
                original.thumbnail((4000, 4000), Image.Resampling.LANCZOS)

            compressed_buffer = io.BytesIO()
            original.save(compressed_buffer, format="JPEG", quality=90, optimize=True)
            compressed_buffer.seek(0)
            with Image.open(compressed_buffer) as compressed_image:
                difference = ImageChops.difference(original, compressed_image.convert("RGB"))

            extrema = difference.getextrema()
            maximum = max(channel[1] for channel in extrema)
            scale = 255 / maximum if maximum else 1
            ela_image = difference.point(lambda pixel: min(255, int(pixel * scale)))

            output = io.BytesIO()
            ela_image.save(output, format="JPEG", quality=90, optimize=True)
            return base64.b64encode(output.getvalue()).decode("ascii")
    except Exception:
        return None


def _thumbnail_with_pillow(data: bytes) -> bytes | None:
    try:
        with Image.open(io.BytesIO(data)) as image:
            exif = image.getexif()
            get_thumbnail = getattr(exif, "get_thumbnail", None)
            if callable(get_thumbnail):
                thumbnail = get_thumbnail()
                if thumbnail:
                    return bytes(thumbnail)
    except Exception:
        return None
    return None


def extract_embedded_thumbnail(data: bytes, image_format: str) -> str | None:
    """Extract an EXIF thumbnail with ExifTool, falling back to Pillow."""

    try:
        from .extractor import EXIFTOOL_PATH, IMAGE_TYPES

        if EXIFTOOL_PATH:
            suffix = IMAGE_TYPES.get(image_format, {}).get("extension", ".img")
            handle = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
            path = handle.name
            try:
                handle.write(data)
                handle.close()
                result = subprocess.run(
                    [EXIFTOOL_PATH, "-b", "-ThumbnailImage", path],
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
                if result.returncode == 0 and result.stdout:
                    return base64.b64encode(result.stdout).decode("ascii")
            finally:
                try:
                    os.unlink(path)
                except OSError:
                    pass
    except Exception:
        pass

    thumbnail = _thumbnail_with_pillow(data)
    return base64.b64encode(thumbnail).decode("ascii") if thumbnail else None


def build_forensics(data: bytes, metadata: dict[str, Any], image_format: str) -> dict[str, Any]:
    signature_result = detect_editing_signatures(metadata, data)
    return {
        **signature_result,
        "ela_base64": generate_ela(data),
        "thumbnail_base64": extract_embedded_thumbnail(data, image_format),
    }

