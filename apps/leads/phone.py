"""O'zbekiston telefon raqamlari: +998XXXXXXXXX ko'rinishiga keltirish va chiroyli chiqarish."""

import re

_DIGITS = re.compile(r"\D")


def normalize_phone(value: str) -> str:
    """ "90 123 45 67", "+998 (90) 123-45-67", "998901234567" → "+998901234567". Yaroqsiz bo'lsa ""."""
    digits = _DIGITS.sub("", value or "")
    if len(digits) == 9:
        digits = "998" + digits
    if len(digits) != 12 or not digits.startswith("998"):
        return ""
    # Operator kodi 0 bilan boshlanmaydi (+998 0x... yo'q)
    if digits[3] == "0":
        return ""
    return "+" + digits


def format_phone(value: str) -> str:
    """+998901234567 → +998 90 123-45-67"""
    if not re.fullmatch(r"\+998\d{9}", value or ""):
        return value or ""
    d = value[4:]
    return f"+998 {d[:2]} {d[2:5]}-{d[5:7]}-{d[7:]}"
