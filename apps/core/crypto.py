"""Shaxsiy ma'lumotlarni himoyalash.

- `EncryptedCharField`: pasport va JShShIR bazada Fernet bilan shifrlangan holda saqlanadi (FIELD_ENCRYPTION_KEY).
- `pii_hash`: qidirish va takrorlanishni aniqlash uchun HMAC-SHA256 (PII_HMAC_KEY). Asl qiymatni tiklab bo'lmaydi.
- `ip_hash`: tekshirish jurnali va arizalar uchun IP'ning HMAC'i (IP_HASH_KEY).

Kalitlar yo'qolsa shifrlangan ma'lumotni tiklab bo'lmaydi: README'dagi "Kalitlar" bo'limiga qarang.
"""

import hashlib
import hmac
import re
from functools import cache

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models


@cache
def _fernet(key: str) -> Fernet:
    if not key:
        raise ImproperlyConfigured("FIELD_ENCRYPTION_KEY .env faylida berilmagan.")
    return Fernet(key.encode())


def encrypt(value: str) -> str:
    return _fernet(settings.FIELD_ENCRYPTION_KEY).encrypt(value.encode()).decode()


def decrypt(token: str) -> str:
    try:
        return _fernet(settings.FIELD_ENCRYPTION_KEY).decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise ImproperlyConfigured(
            "Shifrni ochib bo'lmadi: FIELD_ENCRYPTION_KEY o'zgarganmi?"
        ) from exc


def normalize_document(value: str) -> str:
    """Pasport/JShShIR solishtirish uchun: bo'shliq va tirelarsiz, katta harf."""
    return re.sub(r"[\s\-]", "", value or "").upper()


def _hmac(key: str, value: str) -> str:
    if not key:
        raise ImproperlyConfigured("HMAC kaliti .env faylida berilmagan.")
    return hmac.new(key.encode(), value.encode(), hashlib.sha256).hexdigest()


def pii_hash(value: str) -> str:
    value = normalize_document(value)
    return _hmac(settings.PII_HMAC_KEY, value) if value else ""


def ip_hash(ip: str) -> str:
    return _hmac(settings.IP_HASH_KEY, ip) if ip else ""


class EncryptedCharField(models.TextField):
    """Matnni shifrlab saqlaydi. Filtrlash va qidirish ishlamaydi: buning uchun *_hash maydonlari bor."""

    def from_db_value(self, value, expression, connection):
        if value in (None, ""):
            return value
        return decrypt(value)

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value in (None, ""):
            return value
        return encrypt(str(value))
