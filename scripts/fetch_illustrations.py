"""static/illustrations/*.svg ni Storyset'dan yuklab oladi (izometrik "amico" uslubi).

Manba: https://storyset.com — bepul foydalanish sharti: saytda "Illustrations by Storyset" havolasi
(templates/partials/footer.html da turadi). Asosiy binafsha rang logo ko'kiga almashtiriladi.

    python scripts/fetch_illustrations.py
"""

import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "static" / "illustrations"
BASE = "https://stories.freepiklabs.com/storage/"

# nomi (shablonlarda ishlatiladi): (Storyset nomi, fayl[, asosiy rang, yangi rang])
ILLUSTRATIONS = {
    "crane": ("construction-crane", "59108/Construction-Crane_Mesa-de-trabajo-1.svg"),
    "pressure-vessel": ("pipeline-maintenance", "42433/Pipeline-Maintenance_Mesa-de-trabajo-1.svg"),
    # qozon: sanoat quvurlari, manometr va ventil, kaskali inspektorlar (boshqa uslub, och yashil -> och ko'k)
    "boiler": ("pipeline-maintenance", "41737/Pipeline-maintenance-01.svg", "#92e3a9", "#9db8e6"),
    "inspector-column": ("building-safety", "50244/Building-Safety_Mesa-de-trabajo-1.svg"),
    "classroom": ("seminar", "51572/Seminar_Mesa-de-trabajo-1.svg"),
    "qualification": ("certification", "36612/Certification_Mesa-de-trabajo-1.svg"),
    "certificate-qr": ("qr-code", "41450/QR-Code_Mesa-de-trabajo-1.svg"),
    "factory": ("factory", "38434/Factory_Mesa-de-trabajo-1.svg"),
    "team": ("team-work", "29574/Team-Work_Mesa-de-trabajo-1.svg"),
    "document-audit": ("audit", "45777/Audit_Mesa-de-trabajo-1.svg"),
    "gauge-dial": ("warning", "2635/Warning_Mesa-de-trabajo-1.svg"),
}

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
        if "style" in svg:
            raise SystemExit(f"{name}: <style> qoldi")
        (OUT / f"{name}.svg").write_text(
            re.sub(re.escape(src), dst, svg, flags=re.I) + "\n", encoding="utf-8", newline="\n"
        )
        print("ok", name)


if __name__ == "__main__":
    main()
