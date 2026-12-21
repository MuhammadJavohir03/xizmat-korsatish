"""Ommaga ochiq bo'lmagan fayllar (sertifikat PDF'lari, imzo va muhr rasmlari).

MEDIA_ROOT veb-server orqali to'g'ridan-to'g'ri beriladi, shuning uchun bu fayllar alohida papkada
(PRIVATE_MEDIA_ROOT) saqlanadi va faqat Django view'lari orqali, huquq tekshirilib beriladi.
"""

from django.conf import settings
from django.core.files.storage import FileSystemStorage


def private_storage():
    return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT, base_url=None)
