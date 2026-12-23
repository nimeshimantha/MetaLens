"""Metadata stripping utilities."""

from __future__ import annotations

import io

from PIL import Image, ImageOps, PngImagePlugin

try:  # Enables HEIC decode/encode when the optional codec is installed.
    from pillow_heif import register_heif_opener  # type: ignore

    register_heif_opener()
except ImportError:  # pragma: no cover - optional codec
    pass


def sanitize_image(data: bytes, image_format: str) -> tuple[bytes, str, str]:
    """Re-encode an image without metadata and return bytes, format, extension."""

    with Image.open(io.BytesIO(data)) as source:
        image = ImageOps.exif_transpose(source)
        image.load()
        image.info = {}
        fmt = image_format.upper()
        output = io.BytesIO()

        if fmt == "JPEG":
            clean = image.convert("RGB")
            clean.save(output, format="JPEG", quality=95, optimize=True, exif=b"", icc_profile=None, comment=None)
            return output.getvalue(), "JPEG", ".jpg"

        if fmt == "PNG":
            save_kwargs = {"format": "PNG", "optimize": True, "pnginfo": PngImagePlugin.PngInfo(), "icc_profile": None}
            image.save(output, **save_kwargs)
            return output.getvalue(), "PNG", ".png"

        if fmt == "WEBP":
            clean = image.convert("RGBA") if image.mode in {"RGBA", "LA"} else image.convert("RGB")
            clean.save(output, format="WEBP", quality=95, method=6, exif=b"", icc_profile=None, xmp=b"")
            return output.getvalue(), "WEBP", ".webp"

        if fmt == "TIFF":
            image.save(output, format="TIFF", compression="tiff_deflate")
            return output.getvalue(), "TIFF", ".tiff"

        # Pillow plugins for HEIC are optional. If the input can be decoded,
        # provide a universally readable clean PNG instead of returning the
        # original metadata-bearing bytes.
        image.save(output, format="PNG", optimize=True, pnginfo=PngImagePlugin.PngInfo())
        return output.getvalue(), "PNG", ".png"

