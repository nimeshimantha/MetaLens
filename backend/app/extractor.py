"""Image metadata extraction with ExifTool and Pillow fallbacks.

The API keeps the uploaded bytes in memory. ExifTool, when installed, is
invoked against a short-lived temporary file because the command-line tool
requires a filesystem path; that file is removed in a finally block.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import ExifTags, Image

try:  # Enables HEIC decoding when the optional codec is installed.
    from pillow_heif import register_heif_opener  # type: ignore

    register_heif_opener()
except ImportError:  # pragma: no cover - optional codec
    pass

try:  # PyExifTool is optional at runtime; the binary is the source of truth.
    import exiftool  # type: ignore
except ImportError:  # pragma: no cover - depends on the host environment
    exiftool = None


EXIFTOOL_PATH = shutil.which("exiftool")
EXIFTOOL_AVAILABLE = EXIFTOOL_PATH is not None

CATEGORY_NAMES = ("EXIF", "IPTC", "XMP", "ICC", "GPS", "MakerNotes", "Composite", "Raw")

IMAGE_TYPES: dict[str, dict[str, str]] = {
    "JPEG": {"mime_type": "image/jpeg", "extension": ".jpg"},
    "PNG": {"mime_type": "image/png", "extension": ".png"},
    "WEBP": {"mime_type": "image/webp", "extension": ".webp"},
    "TIFF": {"mime_type": "image/tiff", "extension": ".tiff"},
    "HEIC": {"mime_type": "image/heic", "extension": ".heic"},
}


def _json_safe(value: Any) -> Any:
    """Convert ExifTool/Pillow values into JSON-safe primitives."""

    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8", errors="replace")
        except Exception:
            return f"<binary: {len(value)} bytes>"
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    try:
        return float(value)
    except (TypeError, ValueError):
        return str(value)


def detect_image_type(data: bytes) -> dict[str, str]:
    """Identify an image from magic bytes, never from the filename alone."""

    if data.startswith(b"\xff\xd8\xff"):
        image_type = "JPEG"
    elif data.startswith(b"\x89PNG\r\n\x1a\n"):
        image_type = "PNG"
    elif len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        image_type = "WEBP"
    elif data.startswith((b"II*\x00", b"MM\x00*")):
        image_type = "TIFF"
    elif len(data) >= 12 and data[4:8] == b"ftyp":
        brand = data[8:12].lower()
        compatible_brands = data[8:64].lower()
        if brand in {b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1"} or any(
            token in compatible_brands for token in (b"heic", b"heix", b"hevc", b"hevx")
        ):
            image_type = "HEIC"
        else:
            raise ValueError("Unsupported ISO base media image type")
    else:
        raise ValueError("The uploaded file is not a supported image")

    return {"format": image_type, **IMAGE_TYPES[image_type]}


def _temporary_image_path(data: bytes, image_format: str) -> str:
    suffix = IMAGE_TYPES.get(image_format, {}).get("extension", ".img")
    handle = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        handle.write(data)
        return handle.name
    finally:
        handle.close()


def _run_exiftool(path: str) -> dict[str, Any]:
    if not EXIFTOOL_AVAILABLE or not EXIFTOOL_PATH:
        return {}

    # PyExifTool is preferred when installed. The subprocess fallback keeps
    # the app useful in minimal containers where only the binary is present.
    if exiftool is not None:
        try:
            if hasattr(exiftool, "ExifToolHelper"):
                with exiftool.ExifToolHelper(executable=EXIFTOOL_PATH) as helper:  # type: ignore[attr-defined]
                    records = helper.get_metadata(path)
                    if records:
                        return dict(records[0])
            elif hasattr(exiftool, "ExifTool"):
                with exiftool.ExifTool(EXIFTOOL_PATH) as helper:  # type: ignore[attr-defined]
                    output = helper.execute("-G1", "-j", "-n", path)
                    if isinstance(output, bytes):
                        output = output.decode("utf-8", errors="replace")
                    records = json.loads(output)
                    if records:
                        return dict(records[0])
        except Exception:
            # Fall through to the command-line invocation below.
            pass

    try:
        result = subprocess.run(
            [EXIFTOOL_PATH, "-G1", "-j", "-n", path],
            capture_output=True,
            check=True,
            timeout=30,
        )
        records = json.loads(result.stdout.decode("utf-8", errors="replace"))
        return dict(records[0]) if records else {}
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, IndexError, TypeError):
        return {}


def _extract_exiftool_metadata(data: bytes, image_format: str) -> dict[str, Any]:
    if not EXIFTOOL_AVAILABLE:
        return {}
    path = _temporary_image_path(data, image_format)
    try:
        return _run_exiftool(path)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def _pillow_metadata(data: bytes) -> tuple[dict[str, Any], dict[str, Any], tuple[int, int] | None, str | None]:
    metadata: dict[str, Any] = {}
    gps: dict[str, Any] = {}
    dimensions: tuple[int, int] | None = None
    detected_format: str | None = None

    try:
        with Image.open(__import__("io").BytesIO(data)) as image:
            dimensions = image.size
            detected_format = image.format
            exif = image.getexif()
            for tag_id, value in exif.items():
                tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                safe_value = _json_safe(value)
                if tag_name == "GPSInfo":
                    gps = _gps_from_pillow(value)
                    metadata["GPSInfo"] = safe_value
                else:
                    metadata[tag_name] = safe_value

            for key, value in image.info.items():
                if key == "icc_profile":
                    metadata["ICC Profile"] = {"present": True, "size_bytes": len(value) if isinstance(value, bytes) else 0}
                elif key == "exif":
                    metadata.setdefault("EXIF Bytes", {"present": True, "size_bytes": len(value) if isinstance(value, bytes) else 0})
                else:
                    metadata[key] = _json_safe(value)
    except Exception:
        # HEIC support depends on an optional Pillow plugin. ExifTool may still
        # provide useful metadata and dimensions in the caller.
        pass

    return metadata, gps, dimensions, detected_format


def _gps_from_pillow(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    values = {str(key): item for key, item in value.items()}
    return {
        "latitude_ref": values.get("1"),
        "latitude": _json_safe(values.get("2")),
        "longitude_ref": values.get("3"),
        "longitude": _json_safe(values.get("4")),
        "altitude": _json_safe(values.get("6")),
    }


def _category_for_tag(key: str) -> str:
    lowered = key.lower()
    if ":" in key:
        prefix = key.split(":", 1)[0].lower()
        prefix_map = {
            "exif": "EXIF",
            "iptc": "IPTC",
            "xmp": "XMP",
            "icc": "ICC",
            "gps": "GPS",
            "maker": "MakerNotes",
            "composite": "Composite",
        }
        if prefix in prefix_map:
            return prefix_map[prefix]
        if prefix in {"file", "jfif", "png", "quicktime", "matroska", "riff", "pdf", "photoshop", "unknown"}:
            return "Raw"
    if "gps" in lowered:
        return "GPS"
    if "maker" in lowered:
        return "MakerNotes"
    if "icc" in lowered or "colorprofile" in lowered:
        return "ICC"
    if lowered.startswith("iptc"):
        return "IPTC"
    if lowered.startswith("xmp"):
        return "XMP"
    if lowered.startswith("composite"):
        return "Composite"
    return "EXIF"


def _clean_tag_name(key: str) -> str:
    return key.split(":", 1)[1] if ":" in key else key


def _decimal_coordinate(value: Any, reference: Any = None) -> float | None:
    """Parse decimal or degrees/minutes/seconds coordinate values."""

    if value is None:
        return None
    if isinstance(value, (int, float)):
        coordinate = float(value)
    elif isinstance(value, (list, tuple)) and len(value) >= 1:
        numbers = []
        for item in value[:3]:
            if isinstance(item, (list, tuple)) and len(item) == 2:
                numbers.append(float(item[0]) / float(item[1] or 1))
            else:
                try:
                    numbers.append(float(item))
                except (TypeError, ValueError):
                    return None
        coordinate = numbers[0] + (numbers[1] / 60 if len(numbers) > 1 else 0) + (numbers[2] / 3600 if len(numbers) > 2 else 0)
    else:
        text = str(value).strip()
        try:
            coordinate = float(text)
        except ValueError:
            numbers = re.findall(r"[-+]?\d+(?:\.\d+)?", text)
            if not numbers:
                return None
            values = [float(number) for number in numbers[:3]]
            coordinate = values[0] + (values[1] / 60 if len(values) > 1 else 0) + (values[2] / 3600 if len(values) > 2 else 0)

    if str(reference or "").upper() in {"S", "W"}:
        coordinate = -abs(coordinate)
    return coordinate


def _gps_from_metadata(raw: dict[str, Any], pillow_gps: dict[str, Any]) -> dict[str, Any]:
    def find_tag(name: str, fallback: Any = None) -> Any:
        for key, value in raw.items():
            if key.lower().endswith(name.lower()):
                return value
        return fallback

    lat_value = find_tag("gpslatitude", pillow_gps.get("latitude"))
    lon_value = find_tag("gpslongitude", pillow_gps.get("longitude"))
    lat_ref = find_tag("gpslatituderef", pillow_gps.get("latitude_ref"))
    lon_ref = find_tag("gpslongituderef", pillow_gps.get("longitude_ref"))
    latitude = _decimal_coordinate(lat_value, lat_ref)
    longitude = _decimal_coordinate(lon_value, lon_ref)
    if latitude is None or longitude is None:
        return {}
    return {"latitude": latitude, "longitude": longitude}


def extract_image_metadata(data: bytes, image_format: str | None = None) -> tuple[dict[str, dict[str, Any]], dict[str, Any], tuple[int, int] | None]:
    """Return categorized metadata, normalized GPS coordinates, and dimensions."""

    if image_format is None:
        image_format = detect_image_type(data)["format"]

    pillow_values, pillow_gps, dimensions, pillow_format = _pillow_metadata(data)
    raw_values = _extract_exiftool_metadata(data, image_format)
    if not dimensions:
        width = raw_values.get("ImageWidth") or raw_values.get("EXIF:ImageWidth")
        height = raw_values.get("ImageHeight") or raw_values.get("EXIF:ImageHeight")
        if width and height:
            try:
                dimensions = (int(width), int(height))
            except (TypeError, ValueError):
                dimensions = None

    categories: dict[str, dict[str, Any]] = {name: {} for name in CATEGORY_NAMES}
    for key, value in raw_values.items():
        if key == "SourceFile":
            continue
        safe_value = _json_safe(value)
        category = _category_for_tag(str(key))
        clean_key = _clean_tag_name(str(key))
        categories[category][clean_key] = safe_value
        categories["Raw"][str(key)] = safe_value

    for key, value in pillow_values.items():
        if key not in categories["Raw"]:
            categories["Raw"][key] = value
        category = _category_for_tag(key)
        categories[category].setdefault(key, value)

    gps = _gps_from_metadata(raw_values, pillow_gps)
    if gps:
        categories["GPS"].update(gps)

    # ExifTool sometimes exposes metadata groups in a form that starts with a
    # prefix but has no dedicated category. Keep all values visible in Raw.
    return categories, gps, dimensions


def extract_metadata(data: bytes, image_format: str | None = None) -> dict[str, dict[str, Any]]:
    """Compatibility wrapper returning only the categorized metadata."""

    metadata, _, _ = extract_image_metadata(data, image_format)
    return metadata


def reverse_geocode(latitude: float, longitude: float) -> str | None:
    """Best-effort reverse geocoding through Nominatim with a short timeout."""

    try:
        from geopy.geocoders import Nominatim

        geocoder = Nominatim(user_agent="metalens-forensics/1.0", timeout=5)
        location = geocoder.reverse((latitude, longitude), exactly_one=True, language="en")
        return str(location.address) if location else None
    except Exception:
        return None

