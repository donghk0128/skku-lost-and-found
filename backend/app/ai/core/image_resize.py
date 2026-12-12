"""Prepare bounded in-memory copies for vision providers."""

from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

from .providers import ProviderError
from .vision_schemas import ImageInput


def resize_for_vision(image: ImageInput, max_side: int) -> ImageInput:
    """Return a lossless resized copy, leaving small inputs untouched."""

    try:
        with Image.open(BytesIO(image.content)) as source:
            transposed = ImageOps.exif_transpose(source)
            if max(transposed.size) <= max_side:
                return image
            transposed.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            if transposed.mode not in {"1", "L", "LA", "P", "RGB", "RGBA"}:
                transposed = transposed.convert("RGB")
            output = BytesIO()
            transposed.save(output, format="PNG", compress_level=1)
    except (Image.DecompressionBombError, UnidentifiedImageError, OSError) as error:
        raise ProviderError("invalid_image") from error
    return ImageInput(content=output.getvalue(), mime_type="image/png")
