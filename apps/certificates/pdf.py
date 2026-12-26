"""Sertifikat HTML'i, QR kodi va PDF.

PDF ikki dvigateldan biri bilan chiziladi (PDF_ENGINE):
- "weasyprint" (standart, Docker va server): Pango kutubxonasi kerak;
- "chrome" (Windows'da lokal ishlash uchun): o'rnatilgan Google Chrome/Edge `--print-to-pdf` bilan.
Ikkalasi ham bitta HTML shablondan chizadi. Shrift va rasmlar fayl manzili (file://) orqali ulanadi,
shuning uchun PDF ichiga shrift joylanadi va internet kerak emas.
"""

import datetime as dt
import math
import subprocess  # noqa: S404 - faqat sozlamadagi Chrome yo'li bilan
import tempfile
from functools import cache
from pathlib import Path

import segno
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.urls import reverse
from django.utils.safestring import mark_safe

from .models import DESIGN_LEGACY, Certificate, CertificateSettings

FONT_DIR = Path(settings.BASE_DIR) / "static" / "fonts" / "pdf"
# Yangi dizayn blankasi (ramka, naqsh, "SERTIFIKAT" so'zi) va gerb: ommaga berilmaydigan papka.
BLANKS_DIR = Path(__file__).resolve().parent / "blanks"


UNICODE_RANGES = {
    "latin": "U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+2000-206F, U+20AC, "
    "U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD",
    "latin-ext": "U+0100-02AF, U+0304, U+0308, U+0329, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, "
    "U+20AD-20C0, U+2113, U+2C60-2C7F, U+A720-A7FF",
    "cyrillic": "U+0301, U+0400-045F, U+0490-0491, U+04B0-04B1, U+2116",
    "cyrillic-ext": "U+0460-052F, U+1C80-1C8A, U+20B4, U+2DE0-2DFF, U+A640-A69F, U+FE2E-FE2F",
}
# CSS nomi: fayl prefiksi. CertSerif ≈ Times New Roman, CertSans ≈ Calibri (namunadagi shriftlar).
FONT_FAMILIES = {"CertSerif": "tinos", "CertSans": "carlito"}


@cache
def font_face_css(for_preview: bool = False) -> str:
    """PDF uchun file:// manzil; admin ko'rinishi (brauzer) uchun static URL."""
    rules = []
    for css_name, file_prefix in FONT_FAMILIES.items():
        for weight in ("400", "700"):
            for subset, unicode_range in UNICODE_RANGES.items():
                name = f"{file_prefix}-{subset}-{weight}.woff"
                url = (
                    static(f"fonts/pdf/{name}")
                    if for_preview
                    else (FONT_DIR / name).resolve().as_uri()
                )
                rules.append(
                    f'@font-face {{ font-family: "{css_name}"; font-weight: {weight}; '
                    f'src: url("{url}") format("woff"); unicode-range: {unicode_range}; }}'
                )
    return "\n".join(rules)


# Yangi (v2) dizayn shriftlari: CSS nomi → (fayl prefiksi, [(weight, style, fayl qo'shimchasi)]).
# CertBody ≈ namunadagi matn (Noto Serif), CertTitle — sarlavha (Merriweather), CertCaption — chiziq
# tagidagi kulrang izohlar (Montserrat), CertData — kiritilgan ma'lumotlar (DejaVu Serif Condensed).
FONT_FAMILIES_V2 = {
    "CertBody": ("notoserif", [("400", "normal", "400"), ("400", "italic", "400i")]),
    "CertTitle": ("merriweather", [("700", "normal", "700")]),
    "CertCaption": ("montserrat", [("400", "normal", "400")]),
    "CertData": ("dejavu", [("400", "normal", "400"), ("700", "normal", "700")]),
}
MONTHS_UZ = [
    "Yanvar",
    "Fevral",
    "Mart",
    "Aprel",
    "May",
    "Iyun",
    "Iyul",
    "Avgust",
    "Sentabr",
    "Oktabr",
    "Noyabr",
    "Dekabr",
]


@cache
def font_face_css_v2(for_preview: bool = False) -> str:
    rules = []
    for css_name, (file_prefix, variants) in FONT_FAMILIES_V2.items():
        for weight, style, suffix in variants:
            for subset, unicode_range in UNICODE_RANGES.items():
                name = f"{file_prefix}-{subset}-{suffix}.woff"
                url = (
                    static(f"fonts/pdf/{name}")
                    if for_preview
                    else (FONT_DIR / name).resolve().as_uri()
                )
                rules.append(
                    f'@font-face {{ font-family: "{css_name}"; font-weight: {weight}; '
                    f'font-style: {style}; src: url("{url}") format("woff"); '
                    f"unicode-range: {unicode_range}; }}"
                )
    return "\n".join(rules)


class PdfEngineError(RuntimeError):
    """PDF dvigateli ishlamadi (kutubxona yoki brauzer topilmadi)."""


def qr_svg(url: str, size_mm: float = 25) -> str:
    """QR kod (xatoni tuzatish darajasi Q). Bosmada size_mm o'lchamda chiqadi (≥ 25 mm)."""
    qr = segno.make(url, error="q", micro=False)
    svg = qr.svg_inline(scale=1, border=2, dark="#16223A", omitsize=True)
    return svg.replace("<svg ", f'<svg width="{size_mm}mm" height="{size_mm}mm" ', 1)


@cache
def frame_svg(
    width: float = 210, height: float = 297, color: str = "#244579", accent: str = "#B8952E"
) -> str:
    """Naqshli ramka (gilyosh uslubida): ikki chiziqli ramka va ular orasida to'lqinsimon naqsh. O'lchamlar mm."""
    m, band = 7.0, 7.0  # chetdan masofa va naqsh kengligi
    x0, y0, x1, y1 = m, m, width - m, height - m

    def wave(ax, ay, bx, by, phase):
        length = math.hypot(bx - ax, by - ay)
        steps = int(length / 0.8)
        nx, ny = -(by - ay) / length, (bx - ax) / length  # normal
        points = []
        for i in range(steps + 1):
            t = i / steps
            off = (band / 2 - 0.8) * math.sin(t * length / 2.2 + phase)
            points.append(
                f"{ax + (bx - ax) * t + nx * off:.2f},{ay + (by - ay) * t + ny * off:.2f}"
            )
        return "M" + " L".join(points)

    inner = band / 2
    sides = [
        (x0 + inner, y0 + inner, x1 - inner, y0 + inner),
        (x1 - inner, y0 + inner, x1 - inner, y1 - inner),
        (x1 - inner, y1 - inner, x0 + inner, y1 - inner),
        (x0 + inner, y1 - inner, x0 + inner, y0 + inner),
    ]
    paths = []
    for phase, col in ((0, color), (math.pi, color), (math.pi / 2, accent)):
        d = " ".join(wave(*side, phase) for side in sides)
        paths.append(
            f'<path d="{d}" fill="none" stroke="{col}" stroke-width="0.25" stroke-opacity=".75"/>'
        )
    corners = "".join(
        f'<circle cx="{cx}" cy="{cy}" r="{band * 0.9:.1f}" fill="#fff" stroke="{color}" stroke-width=".4"/>'
        f'<circle cx="{cx}" cy="{cy}" r="{band * 0.55:.1f}" fill="none" stroke="{accent}" stroke-width=".4"/>'
        for cx, cy in (
            (x0 + inner, y0 + inner),
            (x1 - inner, y0 + inner),
            (x1 - inner, y1 - inner),
            (x0 + inner, y1 - inner),
        )
    )
    rects = (
        f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="none" stroke="{color}" stroke-width=".8"/>'
        f'<rect x="{x0 + band}" y="{y0 + band}" width="{x1 - x0 - 2 * band}" height="{y1 - y0 - 2 * band}" '
        f'fill="none" stroke="{color}" stroke-width=".4"/>'
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" class="frame" viewBox="0 0 {width} {height}" '
        f'width="{width}mm" height="{height}mm">{rects}{"".join(paths)}{corners}</svg>'
    )


def _file_uri(field, for_preview: bool = False, name: str = "") -> str:
    if for_preview:  # brauzer file:// ni ochmaydi: rasm admin orqali (faqat xodimlarga) beriladi
        return reverse("admin:certificates_certificatesettings_asset", args=[name]) if field else ""
    try:
        return Path(field.path).resolve().as_uri() if field else ""
    except (ValueError, NotImplementedError):
        return ""


def _date(value) -> dt.date | None:
    if isinstance(value, dt.date):
        return value
    try:
        return dt.date.fromisoformat(value) if value else None
    except ValueError:
        return None


def certificate_context(cert: Certificate, for_preview: bool = False) -> dict:
    cfg = CertificateSettings.load()
    data = dict(cert.data)
    url = (
        cert.get_verify_url()
        if cert.verify_token
        else f"{settings.SITE_SCHEME}://{settings.SITE_DOMAIN}/verify/"
    )
    landscape = cfg.orientation == CertificateSettings.Orientation.LANDSCAPE
    width, height = (297, 210) if landscape else (210, 297)
    return {
        "cert": cert,
        "d": data,
        "issued_at": _date(data.get("issued_at")),
        "valid_until": _date(data.get("valid_until")),
        "inspection_date": _date(data.get("inspection_date")),
        "number": cert.number or "—",
        "is_draft": cert.is_draft,
        "qr": mark_safe(qr_svg(url)),  # noqa: S308 - segno chiqargan SVG
        "verify_domain": settings.SITE_DOMAIN,
        "frame": mark_safe(frame_svg(width, height)) if not cfg.background else "",  # noqa: S308
        "background": _file_uri(cfg.background, for_preview, "background"),
        "emblem": _file_uri(cfg.emblem, for_preview, "emblem"),
        "signature": _file_uri(cfg.signature_image, for_preview, "signature_image"),
        "stamp": _file_uri(cfg.stamp_image, for_preview, "stamp_image"),
        "font_css": mark_safe(font_face_css(for_preview)),  # noqa: S308 - o'zimiz yasagan CSS
        "page_width": width,
        "page_height": height,
        "for_preview": for_preview,
    }


def _blank_uri(name: str, for_preview: bool) -> str:
    if for_preview:
        asset = "v2-" + Path(name).stem
        return reverse("admin:certificates_certificatesettings_asset", args=[asset])
    return (BLANKS_DIR / name).resolve().as_uri()


# Imzolovchi qatorlari (yangi dizayn): lavozim, F.I.Sh. chizig'i va izohning tayanch chiziqlari, mm.
SIGNER_ROWS = (
    ("chairman", 195.7, 194.8, 196.3, 199.2),
    ("head", 211.8, 210.7, 212.4, 215.2),
    ("inspector", 228.0, 226.6, 227.8, 230.7),
)


def v2_context(cert: Certificate, for_preview: bool = False) -> dict:
    """Yangi dizayn uchun qo'shimcha qiymatlar: kurs sanalari, imzolovchilar qatori, rasmlar."""
    data = cert.data
    start, end = _date(data.get("course_start")), _date(data.get("course_end"))
    signers = []
    for key, label_top, name_top, line_top, cap_top in SIGNER_ROWS:
        # mm qiymatlari matn bo'lib beriladi: rus tilida Django kasrni vergul bilan yozib CSS'ni buzmasin.
        signers.append(
            {
                "position": data.get(f"{key}_position", ""),
                "pos_top": f"{label_top - 4.34:.2f}",  # line-height 5.4mm, Noto Serif 12pt
                "name": data.get(f"{key}_name", ""),
                "name_top": f"{name_top:.2f}",
                "line_top": f"{line_top:.2f}",
                "cap_top": f"{cap_top:.2f}",
            }
        )
    return {
        "start": start,
        "end": end,
        "start_month": MONTHS_UZ[start.month - 1] if start else "",
        "end_month": MONTHS_UZ[end.month - 1] if end else "",
        "signers": signers,
        "registration_number": data.get("registration_number", ""),
        "background": _blank_uri("v2/fon.png", for_preview),
        "emblem": _blank_uri("v2/gerb.png", for_preview),
        "frame": "",
        "font_css": mark_safe(font_face_css_v2(for_preview)),  # noqa: S308 - o'zimiz yasagan CSS
        "page_width": 210,
        "page_height": 297,
    }


def template_name(cert: Certificate) -> str:
    if cert.kind == Certificate.Kind.TRAINING and cert.design != DESIGN_LEGACY:
        return f"certificates/pdf/{cert.kind}_{cert.design}.html"
    return f"certificates/pdf/{cert.kind}.html"


def render_certificate_html(cert: Certificate, for_preview: bool = False) -> str:
    context = certificate_context(cert, for_preview)
    if cert.kind == Certificate.Kind.TRAINING and cert.design != DESIGN_LEGACY:
        context.update(v2_context(cert, for_preview))
    return render_to_string(template_name(cert), context)


def render_certificate_pdf(cert: Certificate) -> bytes:
    return html_to_pdf(render_certificate_html(cert))


def html_to_pdf(html: str) -> bytes:
    engine = getattr(settings, "PDF_ENGINE", "weasyprint")
    if engine == "chrome":
        return _chrome_pdf(html)
    if engine == "weasyprint":
        return _weasyprint_pdf(html)
    if engine == "dummy":  # testlar uchun: haqiqiy dvigatelsiz kichik PDF
        return b"%PDF-1.4\n% dummy\n" + html.encode("utf-8")[:64] + b"\n%%EOF\n"
    raise ImproperlyConfigured(f"Noma'lum PDF_ENGINE: {engine}")


def _weasyprint_pdf(html: str) -> bytes:
    try:
        import weasyprint
    except (ImportError, OSError) as exc:  # Windows'da Pango topilmasa OSError
        raise PdfEngineError(
            "WeasyPrint ishga tushmadi (Pango kutubxonasi kerak). Docker'dan foydalaning yoki .env'da "
            "PDF_ENGINE=chrome qo'ying. README: \"PDF\" bo'limi."
        ) from exc
    return weasyprint.HTML(string=html, base_url=str(settings.BASE_DIR)).write_pdf()


def _chrome_pdf(html: str) -> bytes:
    chrome = getattr(settings, "CHROME_PATH", "")
    if not chrome or not Path(chrome).exists():
        raise PdfEngineError(f"Chrome topilmadi: {chrome!r}. .env'da CHROME_PATH ni to'g'rilang.")
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / "certificate.html", Path(tmp) / "certificate.pdf"
        src.write_text(html, encoding="utf-8")
        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--allow-file-access-from-files",
            "--no-pdf-header-footer",
            f"--user-data-dir={Path(tmp) / 'profile'}",
            f"--print-to-pdf={out}",
            src.as_uri(),
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True, timeout=60)  # noqa: S603
        except (subprocess.SubprocessError, OSError) as exc:
            raise PdfEngineError(f"Chrome PDF yarata olmadi: {exc}") from exc
        if not out.exists():
            raise PdfEngineError("Chrome PDF faylini yaratmadi.")
        return out.read_bytes()
