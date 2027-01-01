"""Image validation and normalisation for plant-disease prediction.

Pipeline (Pillow only, no heavyweight CV dependency):
    1. byte-level sniff (JPEG / PNG / WEBP magic numbers) - rejects renamed text files
    2. size limit (5 MB) checked against the actual content, not just headers
    3. `Image.open(...).verify()` - real decode check, catches truncated/corrupt files
    4. convert to RGB (handles palette / greyscale / RGBA JPEGs)
    5. resize to the model input (224x224) with a Lanczos resample
    6. return an `uint8` numpy array shaped (224, 224, 3) plus a metadata dict

Anything that fails steps 1-3 raises `ImageValidationError` (a ValueError) so the API
layer can answer 400 honestly. This module never repairs or guesses.
"""
from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, UnidentifiedImageError

MAX_BYTES = 5 * 1024 * 1024  # 5 MB, matched to the API limit
MODEL_INPUT_SIZE = (224, 224)  # (width, height) the classifier expects
SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MIN_PIXELS = 32 * 32  # below this the image cannot carry diagnostic detail

_MAGIC_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\xff\xd8\xff", "JPEG"),
    (b"\x89PNG\r\n\x1a\n", "PNG"),
)


class ImageValidationError(ValueError):
    """Raised for uploads that are not usable images. Maps to HTTP 400."""


def sniff_format(content: bytes) -> str | None:
    """Return 'JPEG'/'PNG'/'WEBP' from the magic bytes, else None."""
    if not content:
        return None
    for signature, name in _MAGIC_SIGNATURES:
        if content.startswith(signature):
            return name
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "WEBP"
    return None


def check_size(content: bytes, max_bytes: int = MAX_BYTES) -> int:
    size = len(content or b"")
    if size == 0:
        raise ImageValidationError("The uploaded file is empty.")
    if size > max_bytes:
        raise ImageValidationError(
            f"Image is too large: {size / 1048576:.2f} MB. The limit is {max_bytes / 1048576:.0f} MB."
        )
    return size


def check_extension(filename: str | None, required: bool = False) -> str | None:
    """Extension guard. Returns the lowercased suffix; raises only when `required`
    and the suffix is clearly outside the whitelist."""
    suffix = Path(filename or "").suffix.lower()
    if suffix and suffix not in SUPPORTED_EXTENSIONS:
        if required:
            raise ImageValidationError(
                "Unsupported image format. Upload a JPG, PNG or WEBP photo."
            )
    return suffix or None


def verify_image(content: bytes, filename: str | None = None,
                 max_bytes: int = MAX_BYTES) -> dict[str, Any]:
    """Full validation without producing the array. Returns decoded metadata."""
    check_extension(filename, required=False)
    size = check_size(content, max_bytes)
    detected = sniff_format(content)
    if detected is None:
        raise ImageValidationError("This is not a JPG, PNG or WEBP image.")

    try:
        with Image.open(io.BytesIO(content)) as probe:
            probe.verify()  # cheap structural decode check; the object is unusable after
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ImageValidationError(
            f"The image is corrupted or truncated and could not be decoded ({exc.__class__.__name__})."
        ) from exc

    with Image.open(io.BytesIO(content)) as image:
        image_format = (image.format or detected).upper()
        if image_format not in SUPPORTED_FORMATS:
            raise ImageValidationError(
                f"Unsupported image format: {image_format}. Upload a JPG, PNG or WEBP photo."
            )
        width, height = image.size
        if width * height < MIN_PIXELS:
            raise ImageValidationError(
                f"Image resolution {width}x{height} is too low to diagnose a disease."
            )
        return {
            "format": image_format,
            "mode": image.mode,
            "width": width,
            "height": height,
            "bytes": size,
            "filename": filename or "",
        }


def to_rgb(image: Image.Image) -> Image.Image:
    """Convert any Pillow mode to RGB without fabricating detail."""
    if image.mode == "RGB":
        return image
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        flattened = Image.new("RGB", image.size, (255, 255, 255))
        flattened.paste(image.convert("RGBA"), mask=image.convert("RGBA").split()[-1])
        return flattened
    return image.convert("RGB")


def preprocess_image(content: bytes, filename: str | None = None,
                     size: tuple[int, int] = MODEL_INPUT_SIZE,
                     max_bytes: int = MAX_BYTES) -> tuple[np.ndarray, dict[str, Any]]:
    """Validate then return `(array, metadata)`; array is uint8 (H, W, 3) RGB."""
    metadata = verify_image(content, filename=filename, max_bytes=max_bytes)
    with Image.open(io.BytesIO(content)) as image:
        image.load()
        rgb = to_rgb(image)
        if rgb.size != tuple(size):
            rgb = rgb.resize(tuple(size), Image.LANCZOS)
        array = np.asarray(rgb, dtype=np.uint8)
    if array.shape != (size[1], size[0], 3):
        raise ImageValidationError(f"Unexpected normalised image shape: {array.shape}.")
    metadata["model_input"] = {"width": size[0], "height": size[1], "channels": 3}
    return array, metadata


def array_for_framework(array: np.ndarray, layout: str = "channels_last",
                        dtype: str = "float32", rescale: bool = True) -> np.ndarray:
    """Reshape/rescale a normalised array into the shape the loaded model expects.

    layout: "channels_last" (Keras/TF default, also for models trained with
            `ImageDataGenerator.rescale=1/255`) or "channels_first" (some sklearn /
            torch pipelines).
    """
    data = array.astype(dtype)
    if rescale and np.issubdtype(np.dtype(dtype), np.floating):
        data = data / 255.0
    if layout == "channels_first":
        data = np.transpose(data, (2, 0, 1))
    return np.expand_dims(data, axis=0)
