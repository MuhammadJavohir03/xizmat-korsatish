"""O'zbek lotin → kirill: locale/oz/LC_MESSAGES/django.po dagi bo'sh tarjimalarni to'ldiradi.

Manba matnlar (msgid) o'zbek lotinida yozilgan, shuning uchun "oz" tarjimasi mexanik transliteratsiya.
O'rinbosarlar (%(name)s, %s, {x}) va HTML teglari o'zgarmaydi. Qo'lda tuzatilgan tarjimalarga tegmaydi
(faqat bo'sh yoki fuzzy qatorlar to'ldiriladi).

Ishlatish:
    python scripts/translit_oz.py            # to'ldirish
    python scripts/translit_oz.py --all      # hammasini qaytadan transliteratsiya qilish
Keyin: python manage.py compilemessages
"""

import sys
from pathlib import Path

import polib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from apps.core.translit import to_cyrillic  # noqa: E402

PO_PATH = ROOT / "locale" / "oz" / "LC_MESSAGES" / "django.po"


def transliterate(text: str) -> str:
    return to_cyrillic(text)


def main() -> int:
    redo_all = "--all" in sys.argv
    po = polib.pofile(str(PO_PATH))
    changed = 0
    for entry in po:
        if entry.obsolete:
            continue
        fuzzy = "fuzzy" in entry.flags
        if entry.msgctxt == "url":
            # URL qismlari kirill versiyada ham lotinda qoladi: /oz/xizmatlar/
            if redo_all or fuzzy or not entry.msgstr:
                entry.msgstr = entry.msgid
                changed += 1
            if fuzzy:
                entry.flags.remove("fuzzy")
            continue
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
