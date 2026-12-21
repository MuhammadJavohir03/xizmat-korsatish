"""Yuklangan rasmlar uchun WebP thumbnail'lar (tashqi paketsiz, Pillow bilan).

Thumbnail birinchi so'rovda yaratiladi va media/thumbs/ da saqlanadi. Asl fayl o'zgarsa
(nomi yoki o'lchami boshqa bo'ladi) yangi thumbnail yaratiladi.
"""

import contextlib
import hashlib
import logging
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

THUMB_DIR = "thumbs"
WEBP_QUALITY = 80


def _thumb_name(image, width: int) -> str:
    try:
        size = image.size
    except (OSError, ValueError):
        size = 0
    key = hashlib.sha1(f"{image.name}:{size}:{width}".encode(), usedforsecurity=False).hexdigest()
    return f"{THUMB_DIR}/{key[:2]}/{key}_{width}.webp"


def _source_size(image) -> tuple[int, int] | None:
    try:
        return image.width, image.height
    except (OSError, ValueError, FileNotFoundError):
        return None


def thumbnail_url(image, width: int) -> str | None:
    """Berilgan kenglikdagi WebP thumbnail URL'i (balandlik proporsional)."""
    name = _thumb_name(image, width)
    if not default_storage.exists(name):
        try:
            image.open("rb")
            with Image.open(image) as src:
                src = ImageOps.exif_transpose(src)
                if src.mode not in ("RGB", "RGBA"):
                    src = src.convert("RGBA" if "A" in src.getbands() else "RGB")
                if src.width > width:
                    ratio = width / src.width
                    src = src.resize((width, max(1, round(src.height * ratio))), Image.LANCZOS)
                buffer = BytesIO()
                src.save(buffer, "WEBP", quality=WEBP_QUALITY, method=5)
            default_storage.save(name, ContentFile(buffer.getvalue()))
        except (OSError, ValueError, FileNotFoundError):
            logger.warning("Thumbnail yaratilmadi: %s", getattr(image, "name", image))
            return None
        finally:
            with contextlib.suppress(OSError, ValueError):
                image.close()
    return default_storage.url(name)


def responsive_sources(image, widths: list[int]):
    """[(url, kenglik), ...] va asl o'lchamlar. Asl rasmdan katta kenglik yaratilmaydi."""
    size = _source_size(image)
    if not size:
        return [], (0, 0)
    src_w, src_h = size
    usable = sorted({min(w, src_w) for w in widths})
    sources = []
    for w in usable:
        url = thumbnail_url(image, w)
        if url:
            sources.append((url, w))
    largest = sources[-1][1] if sources else src_w
    return sources, (largest, round(src_h * largest / src_w) if src_w else src_h)
