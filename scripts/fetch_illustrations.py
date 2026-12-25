"""static/illustrations/*.svg ni Storyset'dan yuklab oladi (izometrik "amico" uslubi).

Manba: https://storyset.com — bepul foydalanish sharti: saytda "Illustrations by Storyset" havolasi
(templates/partials/footer.html da turadi). Asosiy binafsha rang logo ko'kiga almashtiriladi.

    python scripts/fetch_illustrations.py
"""

import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "static" / "illustrations"
BASE = "https://stories.freepiklabs.com/storage/"

# nomi (shablonlarda ishlatiladi): (Storyset nomi, fayl[, asosiy rang, yangi rang])
ILLUSTRATIONS = {
    "crane": ("construction-crane", "59108/Construction-Crane_Mesa-de-trabajo-1.svg"),
    "pressure-vessel": ("pipeline-maintenance", "42433/Pipeline-Maintenance_Mesa-de-trabajo-1.svg"),
    # qozon: katta idishlar, ventillar va tekshiruvchilar
    "boiler": ("craft-beer-manufacturing", "14393/Craft-Beer-Manufacturing_Mesa-de-trabajo-1.svg"),
    "inspector-column": ("building-safety", "50244/Building-Safety_Mesa-de-trabajo-1.svg"),
    "classroom": ("seminar", "51572/Seminar_Mesa-de-trabajo-1.svg"),
    "qualification": ("certification", "36612/Certification_Mesa-de-trabajo-1.svg"),
    "certificate-qr": ("qr-code", "41450/QR-Code_Mesa-de-trabajo-1.svg"),
    "factory": ("factory", "38434/Factory_Mesa-de-trabajo-1.svg"),
    "team": ("team-work", "29574/Team-Work_Mesa-de-trabajo-1.svg"),
    "document-audit": ("audit", "45777/Audit_Mesa-de-trabajo-1.svg"),
    "gauge-dial": ("warning", "2635/Warning_Mesa-de-trabajo-1.svg"),
}

# Mavzuga to'g'ri kelmaydigan qismlar (SVG guruh id'lari) olib tashlanadi
REMOVE = {
    "boiler": {"Beers", "Mug", "beer-boxes"},  # pivo butilkalari, krujka, yashiklar
}

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")


def _drop(svg, ids):
    if "<!DOCTYPE" in svg or "<!ENTITY" in svg:
        raise SystemExit("SVG ichida DOCTYPE/ENTITY bor")
    root = ET.fromstring(svg)  # noqa: S314 - DOCTYPE/ENTITY yo'q, doimiy manba
    for parent in root.iter():
        for child in list(parent):
            if child.get("id") in ids:
                parent.remove(child)
                ids = ids - {child.get("id")}
    if ids:
        raise SystemExit(f"topilmadi: {sorted(ids)}")
    return ET.tostring(root, encoding="unicode")


PURPLE, NAVY = "#ba68c8", "#244579"  # Storyset "amico" asosiy rangi -> logo ko'ki
UNSAFE = re.compile(r"<script|\son\w+\s*=|javascript:", re.I)
STYLE = re.compile(r'\sstyle="([^"]*)"')
ALLOWED = {
    "fill",
    "opacity",
    "fill-opacity",
    "stroke",
    "stroke-width",
    "stroke-miterlimit",
    "stroke-linecap",
    "stroke-linejoin",
}


def _attrs(match):
    """style="fill:#x;opacity:.3" -> fill="#x" opacity=".3" (sayt CSP'si inline style'ni ruxsat bermaydi)."""
    out = []
    for decl in match.group(1).split(";"):
        prop, _, value = decl.partition(":")
        prop, value = prop.strip(), value.strip()
        if prop in ALLOWED and value:
            out.append(f' {prop}="{value}"')
        elif prop:
            raise SystemExit(f"noma'lum style xossasi: {prop}")
    return "".join(out)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (_title, path, *colors) in ILLUSTRATIONS.items():
        src, dst = colors or (PURPLE, NAVY)
        req = urllib.request.Request(BASE + path, headers={"User-Agent": "Mozilla/5.0"})  # noqa: S310
        with urllib.request.urlopen(req, timeout=60) as resp:  # noqa: S310 - doimiy https manzil
            svg = resp.read().decode("utf-8")
        if UNSAFE.search(svg):
            raise SystemExit(f"{name}: SVG ichida skript bor, o'tkazib yuborilmaydi")
        svg = re.sub(r"<\?xml[^>]*\?>|<!--.*?-->", "", svg, flags=re.S).strip()
        svg = STYLE.sub(_attrs, svg)
        if name in REMOVE:
            svg = _drop(svg, REMOVE[name])
        if "style" in svg:
            raise SystemExit(f"{name}: <style> qoldi")
        (OUT / f"{name}.svg").write_text(
            re.sub(re.escape(src), dst, svg, flags=re.I) + "\n", encoding="utf-8", newline="\n"
        )
        print("ok", name)


if __name__ == "__main__":
    main()
