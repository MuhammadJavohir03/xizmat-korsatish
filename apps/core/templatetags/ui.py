"""Dizayn tizimi teglari: ikonka, illyustratsiya, rasm (WebP), forma maydoni atributlari."""

import re
from functools import lru_cache

from django import template
from django.conf import settings
from django.templatetags.static import static
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from apps.core.images import responsive_sources

register = template.Library()

_ICON_NAME = re.compile(r"^[a-z0-9-]+$")
_SVG_OPEN = re.compile(r"<svg\b[^>]*>", re.S)
_COMMENT = re.compile(r"<!--.*?-->", re.S)

ILLUSTRATIONS = {
    # nomi: (kenglik, balandlik) — CLS bo'lmasligi uchun o'lchamlar oldindan ma'lum.
    # Rasmlar: Storyset (scripts/fetch_illustrations.py)
    "inspector-column": (500, 500),
    "pressure-vessel": (500, 500),
    "classroom": (500, 500),
    "certificate-qr": (500, 500),
    "factory": (500, 500),
    "team": (500, 500),
    "gauge-dial": (500, 500),
    "document-audit": (500, 500),
    "qualification": (500, 500),
    "boiler": (500, 500),
    "crane": (500, 500),
}


@lru_cache(maxsize=256)
def _icon_body(name: str) -> str:
    path = settings.BASE_DIR / "templates" / "icons" / f"{name}.svg"
    svg = _COMMENT.sub("", path.read_text(encoding="utf-8")).strip()
    # Ochuvchi <svg ...> tegini o'zimiznikiga almashtiramiz, ichki qismini qoldiramiz.
    return _SVG_OPEN.sub("", svg, count=1).rsplit("</svg>", 1)[0].strip()


@register.simple_tag
def icon(name, cls="size-5", label="", stroke="1.75"):
    """Lucide ikonkasi, inline SVG. label bo'lsa role="img", aks holda dekor (aria-hidden)."""
    if not _ICON_NAME.match(name):
        raise template.TemplateSyntaxError(f"Noto'g'ri ikonka nomi: {name!r}")
    try:
        body = _icon_body(name)
    except FileNotFoundError:
        return ""  # admin'da noto'g'ri nom kiritilsa sahifa yiqilmasin
    a11y = (
        format_html('role="img" aria-label="{}"', label)
        if label
        else mark_safe('aria-hidden="true" focusable="false"')  # noqa: S308
    )
    return format_html(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="{}" stroke-linecap="round" stroke-linejoin="round" '
        'class="shrink-0 {}" {}>{}</svg>',
        stroke,
        cls,
        a11y,
        mark_safe(body),  # noqa: S308 - fayl loyihaning o'zida, foydalanuvchi kiritmaydi
    )


@lru_cache(maxsize=128)
def _duo_body(name: str) -> str:
    path = settings.BASE_DIR / "templates" / "icons" / "duo" / f"{name}.svg"
    svg = _COMMENT.sub("", path.read_text(encoding="utf-8")).strip()
    return _SVG_OPEN.sub("", svg, count=1).rsplit("</svg>", 1)[0].strip()


@register.simple_tag
def duo(name, size=20, label="", cls=""):
    """Ikki rangli ikonka (Phosphor Duotone): asosiy chiziq va och fon, rangi joriy matn rangi.

    Storyset rasmlari uslubiga mos (o'quv materiallari, test sahifalari). Inline SVG: oflayn ham ishlaydi.
    """
    if not _ICON_NAME.match(name):
        raise template.TemplateSyntaxError(f"Noto'g'ri ikonka nomi: {name!r}")
    try:
        body = _duo_body(name)
    except FileNotFoundError:
        return ""
    a11y = (
        format_html('role="img" aria-label="{}"', label)
        if label
        else mark_safe('aria-hidden="true" focusable="false"')  # noqa: S308
    )
    return format_html(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="{0}" height="{0}" '
        'fill="currentColor" class="duo {1}" {2}>{3}</svg>',
        size,
        cls,
        a11y,
        mark_safe(body),  # noqa: S308 - fayl loyihaning o'zida
    )


@register.simple_tag
def picture(image, alt="", cls="", sizes="100vw", widths="480,960,1440", eager=False):
    """Yuklangan rasm: WebP thumbnail'lar srcset bilan, lazy. Rasm bo'lmasa bo'sh satr."""
    if not image:
        return ""
    width_list = [int(w) for w in str(widths).split(",")]
    sources, (w, h) = responsive_sources(image, width_list)
    if not sources:
        return ""
    srcset = ", ".join(f"{url} {width}w" for url, width in sources)
    return format_html(
        '<img src="{}" srcset="{}" sizes="{}" width="{}" height="{}" alt="{}" class="{}" '
        'loading="{}" decoding="async">',
        sources[-1][0],
        srcset,
        sizes,
        w,
        h,
        alt,
        cls,
        "eager" if eager else "lazy",
    )


@register.simple_tag
def illustration(
    name, image=None, alt="", cls="", sizes="(min-width: 1024px) 50vw, 100vw", eager=False
):
    """Bo'lim rasmi: admin'dan yuklangan bo'lsa o'sha (WebP), bo'lmasa o'zimizning SVG.

    alt bo'sh bo'lsa rasm dekorativ hisoblanadi (alt="" va aria-hidden).
    """
    if image:
        html = picture(image, alt=alt, cls=cls, sizes=sizes, eager=eager)
        if html:
            return html
    if name not in ILLUSTRATIONS:
        raise template.TemplateSyntaxError(f"Noma'lum illyustratsiya: {name!r}")
    w, h = ILLUSTRATIONS[name]
    hidden = mark_safe(' aria-hidden="true"') if not alt else ""  # noqa: S308
    return format_html(
        '<img src="{}" width="{}" height="{}" alt="{}" class="{}" loading="{}" decoding="async"{}>',
        static(f"illustrations/{name}.svg"),
        w,
        h,
        alt,
        cls,
        "eager" if eager else "lazy",
        hidden,
    )


@register.filter
def field_widget(bound_field, extra_class=""):
    """Forma maydonini dizayn klasslari va a11y atributlari bilan chiqaradi."""
    widget = bound_field.field.widget
    attrs = {}
    input_type = getattr(widget, "input_type", None)
    if input_type in ("checkbox", "radio"):
        attrs["class"] = (
            f"size-4 rounded-sm border-line text-accent focus:ring-accent {extra_class}"
        )
    else:
        attrs["class"] = f"field-input {extra_class}".strip()
    described = []
    if bound_field.help_text:
        described.append(f"{bound_field.auto_id}_help")
    if bound_field.errors:
        attrs["aria-invalid"] = "true"
        described.append(f"{bound_field.auto_id}_error")
    if described:
        attrs["aria-describedby"] = " ".join(described)
    return bound_field.as_widget(attrs=attrs)


@register.filter
def is_checkbox(bound_field):
    return getattr(bound_field.field.widget, "input_type", None) == "checkbox"


@register.filter
def html_lang(code):
    """Til kodi → HTML/hreflang qiymati (oz → uz-Cyrl)."""
    return settings.HREFLANG.get(code, code)


@register.simple_tag
def asset(path):
    """Statik fayl manzili. DEBUG'da ?v=<o'zgargan vaqti>: CSS/JS qayta yig'ilsa brauzer eski nusxani olmaydi.

    Prod'da manifest storage fayl nomiga hash qo'shadi, shuning uchun qo'shimcha parametr kerak emas.
    """
    url = static(path)
    if settings.DEBUG:
        for directory in settings.STATICFILES_DIRS:
            file = directory / path
            if file.exists():
                return f"{url}?v={int(file.stat().st_mtime)}"
    return url
