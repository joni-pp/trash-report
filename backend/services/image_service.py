from io import BytesIO
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_SIZE = (1600, 1600)


class ImageProcessingError(ValueError):
    """Raised when an uploaded file is not a supported image."""


def save_processed_image(
    content: bytes,
    upload_dir: Path,
    *,
    max_bytes: int = MAX_IMAGE_BYTES,
) -> str:
    if not content:
        raise ImageProcessingError("Файл изображения пуст")
    if len(content) > max_bytes:
        raise ImageProcessingError("Размер одного файла не должен превышать 10 МБ")

    try:
        with Image.open(BytesIO(content)) as image:
            image.verify()

        with Image.open(BytesIO(content)) as image:
            if image.format not in ALLOWED_FORMATS:
                raise ImageProcessingError("Поддерживаются только JPG, JPEG, PNG и WEBP")

            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail(MAX_IMAGE_SIZE, Image.Resampling.LANCZOS)

            upload_dir.mkdir(parents=True, exist_ok=True)
            filename = f"{uuid4().hex}.jpg"
            destination = upload_dir / filename
            image.save(destination, format="JPEG", quality=85, optimize=True)
            return filename
    except UnidentifiedImageError as exc:
        raise ImageProcessingError("Поддерживаются только JPG, JPEG, PNG и WEBP") from exc
    except OSError as exc:
        raise ImageProcessingError("Не удалось обработать изображение") from exc
