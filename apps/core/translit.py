"""O'zbek lotin ↔ kirill transliteratsiyasi.

- `to_cyrillic`: interfeys tarjimalari (scripts/translit_oz.py) va admin'da kiritilgan kontentning
  bo'sh "oz" maydonlarini avtomatik to'ldirish uchun.
- `to_latin` / `slugify_any`: kirill (o'zbek yoki rus) matndan lotin slug yasash uchun.
"""

import re

from django.utils.text import slugify

# Tutuq belgilarining hamma ko'rinishlari bitta belgiga keltiriladi.
APOSTROPHES = "'ʻʼ‘’`´"

# Uzun birikmalar oldin.
MULTI = [
    # Ruschadan o'zlashgan so'zlar: -tsiya → -ция (attestatsiya → аттестация)
    ("tsiya", "ция"),
    # obyekt, subyekt → объект, субъект
    ("byekt", "бъект"),
    ("tsion", "цион"),
    ("o'", "ў"),
    ("g'", "ғ"),
    ("sh", "ш"),
    ("ch", "ч"),
    ("yo", "ё"),
    ("yu", "ю"),
    ("ya", "я"),
    ("ye", "е"),
]
SINGLE = {
    "a": "а",
    "b": "б",
    "d": "д",
    "e": "е",
    "f": "ф",
    "g": "г",
    "h": "ҳ",
    "i": "и",
    "j": "ж",
    "k": "к",
    "l": "л",
    "m": "м",
    "n": "н",
    "o": "о",
    "p": "п",
    "q": "қ",
    "r": "р",
    "s": "с",
    "t": "т",
    "u": "у",
    "v": "в",
    "x": "х",
    "y": "й",
    "z": "з",
    "c": "с",
    "w": "в",
}

# O'zgarmaydigan bo'laklar: o'rinbosarlar, HTML teglar, HTML entity'lar, URL'lar.
PROTECTED = re.compile(
    r"(%\([^)]+\)[sdif]|%[sdif]|\{[^}]*\}|<[^>]+>|&[a-z#0-9]+;|https?://\S+"
    # Lotin qisqartmalari va o'lchov birliklari o'zgarmaydi: QR, PDF, ISO, SHA-256, mm
    r"|\b[A-Z][A-Z0-9-]*[A-Z0-9]\b|\bmm\b|\bkm\b)"
)


def _match_case(src: str, dst: str) -> str:
    if src.isupper() and len(src) > 1:
        return dst.upper()
    if src[0].isupper():
        return dst[0].upper() + dst[1:]
    return dst


def _translit_word(text: str) -> str:
    norm = "".join("'" if ch in APOSTROPHES else ch for ch in text)
    out: list[str] = []
    i = 0
    while i < len(norm):
        lower = norm[i:].lower()
        prev = out[-1].lower() if out else ""
        word_start = not prev or not prev.isalpha()
        for lat, cyr in MULTI:
            if lower.startswith(lat):
                chunk = norm[i : i + len(lat)]
                out.append(_match_case(chunk, cyr))
                i += len(lat)
                break
        else:
            ch = norm[i]
            low = ch.lower()
            if low == "e" and word_start:
                out.append(_match_case(ch, "э"))
            elif low == "'":
                # So'z ichidagi tutuq belgisi (ma'lumot → маълумот), aks holda qo'shtirnoq.
                nxt = norm[i + 1 : i + 2]
                out.append("ъ" if prev.isalpha() and nxt.isalpha() else "'")
            elif low in SINGLE:
                out.append(_match_case(ch, SINGLE[low]))
            else:
                out.append(ch)
            i += 1
    result = "".join(out)
    # "ts" kirillda ko'pincha "ц" bo'ladi, lekin o'zbek so'zlarida emas: ataylab o'zgartirmaymiz.
    return result


def to_cyrillic(text: str) -> str:
    """O'zbek lotin → o'zbek kirill (oz). O'rinbosarlar, HTML, URL va qisqartmalar o'zgarmaydi."""
    parts = PROTECTED.split(text)
    return "".join(p if PROTECTED.fullmatch(p) else _translit_word(p) for p in parts)


# --- Kirill → lotin (slug uchun) ---------------------------------------------------------
_CYR_TO_LAT = {
    "а": "a",
    "б": "b",
    "в": "v",
    "г": "g",
    "д": "d",
    "е": "e",
    "ё": "yo",
    "ж": "j",
    "з": "z",
    "и": "i",
    "й": "y",
    "к": "k",
    "л": "l",
    "м": "m",
    "н": "n",
    "о": "o",
    "п": "p",
    "р": "r",
    "с": "s",
    "т": "t",
    "у": "u",
    "ф": "f",
    "х": "x",
    "ц": "ts",
    "ч": "ch",
    "ш": "sh",
    "щ": "shch",
    "ъ": "",
    "ы": "y",
    "ь": "",
    "э": "e",
    "ю": "yu",
    "я": "ya",
    "ў": "o",
    "қ": "q",
    "ғ": "g",
    "ҳ": "h",
}


def to_latin(text: str) -> str:
    """Kirill → oddiy lotin (tutuq belgisisiz), slug va qidiruv uchun."""
    out = []
    for ch in text:
        low = ch.lower()
        if low in _CYR_TO_LAT:
            lat = _CYR_TO_LAT[low]
            out.append(lat.capitalize() if ch.isupper() and lat else lat)
        else:
            out.append(ch)
    return "".join(out)


def slugify_any(text: str, max_length: int = 80) -> str:
    """Har qanday tildagi matndan lotin slug: "O'quv kursi" → "oquv-kursi", "Котлы" → "kotly"."""
    plain = "".join(ch for ch in to_latin(text or "") if ch not in APOSTROPHES)
    return slugify(plain)[:max_length].strip("-")
