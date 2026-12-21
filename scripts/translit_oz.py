"""O'zbek lotin → kirill: locale/oz/LC_MESSAGES/django.po dagi bo'sh tarjimalarni to'ldiradi.

Manba matnlar (msgid) o'zbek lotinida yozilgan, shuning uchun "oz" tarjimasi mexanik transliteratsiya.
O'rinbosarlar (%(name)s, %s, {x}) va HTML teglari o'zgarmaydi. Qo'lda tuzatilgan tarjimalarga tegmaydi
(faqat bo'sh yoki fuzzy qatorlar to'ldiriladi).

Ishlatish:
    python scripts/translit_oz.py            # to'ldirish
    python scripts/translit_oz.py --all      # hammasini qaytadan transliteratsiya qilish
Keyin: python manage.py compilemessages
"""

import re
import sys
from pathlib import Path

import polib

PO_PATH = Path(__file__).resolve().parents[1] / "locale" / "oz" / "LC_MESSAGES" / "django.po"

# Tutuq belgilarining hamma ko'rinishlari bitta belgiga keltiriladi.
APOSTROPHES = "'ʻʼ‘’`´"

# Uzun birikmalar oldin.
MULTI = [
    # Ruschadan o'zlashgan so'zlar: -tsiya → -ция (attestatsiya → аттестация)
    ("tsiya", "ция"),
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
VOWELS_CYR = set("аеёиоуўэюя")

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


def transliterate(text: str) -> str:
    parts = PROTECTED.split(text)
    return "".join(p if PROTECTED.fullmatch(p) else _translit_word(p) for p in parts)


def main() -> int:
    redo_all = "--all" in sys.argv
    po = polib.pofile(str(PO_PATH))
    changed = 0
    for entry in po:
        if entry.obsolete:
            continue
        fuzzy = "fuzzy" in entry.flags
        if entry.msgid_plural:
            if redo_all or fuzzy or not any(entry.msgstr_plural.values()):
                entry.msgstr_plural = {
                    0: transliterate(entry.msgid),
                    1: transliterate(entry.msgid_plural),
                }
                changed += 1
        elif redo_all or fuzzy or not entry.msgstr:
            entry.msgstr = transliterate(entry.msgid)
            changed += 1
        if fuzzy:
            entry.flags.remove("fuzzy")
    po.save()
    print(f"oz: {changed} ta qator transliteratsiya qilindi")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
