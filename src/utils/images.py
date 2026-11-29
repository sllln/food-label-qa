"""Image input checks shared by the API and the evaluation scripts."""

from __future__ import annotations

import io

from PIL import Image, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
MAX_BYTES = 10 * 1024 * 1024  # 10 MB


class InvalidImageError(ValueError):
    pass


def validate_image(data: bytes) -> str:
    """Check that `data` is a JPEG/PNG/WEBP image under MAX_BYTES. Returns its MIME type."""
    if not data:
        raise InvalidImageError("empty file")
    if len(data) > MAX_BYTES:
        raise InvalidImageError(f"image larger than {MAX_BYTES // (1024 * 1024)} MB")
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = img.format
            img.verify()
    except (UnidentifiedImageError, OSError) as e:
        raise InvalidImageError("file is not a readable image") from e
    if fmt not in ALLOWED_FORMATS:
        raise InvalidImageError(f"unsupported image format: {fmt}")
    return ALLOWED_FORMATS[fmt]
