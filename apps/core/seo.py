"""SEO yordamchilari: kanonik manzil, hreflang muqobillari va schema.org (JSON-LD).

Hamma mutlaq manzillar `SITE_SCHEME://SITE_DOMAIN` dan quriladi (so'rovdagi Host sarlavhasidan emas),
shuning uchun proksi ortida yoki boshqa domendan ochilganda ham kanonik manzil o'zgarmaydi.

Detail sahifalar view kontekstida `seo_object` beradi. U bo'lsa har til uchun manzil obyektning
o'sha tildagi `get_absolute_url()` dan olinadi (slug'lar tilga qarab har xil). Bo'lmasa joriy
manzil `translate_url` bilan boshqa tilga o'giriladi.
"""

import json

from django.conf import settings
from django.urls import translate_url
from django.utils import translation
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe

LANGS = [code for code, _name in settings.LANGUAGES]
OG_LOCALE = {"uz": "uz_UZ", "oz": "uz_UZ", "ru": "ru_RU"}
# Kanonik manzilda qoladigan GET parametrlari (qolganlari: filtr, qidiruv, utm — tashlab yuboriladi)
CANONICAL_PARAMS = ("page",)


def base_url() -> str:
    return f"{settings.SITE_SCHEME}://{settings.SITE_DOMAIN}"


def absolute(url: str) -> str:
    if not url or url.startswith(("http://", "https://")):
        return url
    return base_url() + (url if url.startswith("/") else f"/{url}")


def _query(request) -> str:
    parts = []
    for key in CANONICAL_PARAMS:
        value = request.GET.get(key, "")
        # Birinchi sahifa parametrsiz manzil bilan bir xil: dublikat bo'lmasin
        if value and not (key == "page" and value == "1"):
            parts.append(f"{key}={value}")
    return f"?{'&'.join(parts)}" if parts else ""


def alternates(request, obj=None) -> list[tuple[str, str]]:
    """[(hreflang, mutlaq manzil), ...] uchala til uchun."""
    result = []
    query = _query(request)
    for lang in LANGS:
        with translation.override(lang):
            path = obj.get_absolute_url() if obj else translate_url(request.path, lang)
        result.append((settings.HREFLANG.get(lang, lang), absolute(path) + query))
    return result


def canonical(request, obj=None) -> str:
    if obj is not None:
        return absolute(obj.get_absolute_url()) + _query(request)
    return absolute(request.path) + _query(request)


def first_image(*objects):
    """OpenGraph uchun birinchi mavjud rasm: og_image, keyin muqova yoki oddiy rasm."""
    for obj in objects:
        if obj is None:
            continue
        for field in ("og_image", "cover", "image"):
            file = getattr(obj, field, None)
            if file:
                try:
                    return absolute(file.url)
                except ValueError:  # fayl biriktirilmagan
                    continue
    return ""


def plain(text: str, limit: int = 300) -> str:
    text = " ".join(strip_tags(text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


# --- schema.org -----------------------------------------------------------------------------


def organization_id() -> str:
    return f"{base_url()}/#organization"


def organization(company) -> dict:
    data = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "@id": organization_id(),
        "name": company.name,
        "url": absolute(_home_url()),
    }
    if company.legal_name:
        data["legalName"] = company.legal_name
    if company.logo:
        data["logo"] = absolute(company.logo.url)
    if company.phone:
        data["telephone"] = company.phone
    if company.email:
        data["email"] = company.email
    if company.inn:
        data["taxID"] = company.inn
    if company.address:
        data["address"] = {
            "@type": "PostalAddress",
            "streetAddress": company.address,
            "addressCountry": "UZ",
        }
    same_as = [
        url
        for url in (company.telegram, company.instagram, company.facebook, company.youtube)
        if url
    ]
    if same_as:
        data["sameAs"] = same_as
    return data


def website(company) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": company.name,
        "url": absolute(_home_url()),
        "inLanguage": settings.HREFLANG.get(translation.get_language(), "uz"),
        "publisher": {"@id": organization_id()},
    }


def breadcrumbs(crumbs, current_url: str) -> dict | None:
    if not crumbs:
        return None
    from django.utils.translation import gettext as _

    items = [(_("Bosh sahifa"), _home_url()), *crumbs]
    elements = []
    for n, (label, url) in enumerate(items, start=1):
        element = {"@type": "ListItem", "position": n, "name": str(label)}
        if n == len(items):
            element["item"] = current_url  # oxirgisi: joriy sahifa
        elif url:
            element["item"] = absolute(url)
        elements.append(element)
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": elements,
    }


def faq_page(pairs) -> dict | None:
    pairs = [(q, a) for q, a in pairs if q and a]
    if not pairs:
        return None
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": plain(question, 500),
                "acceptedAnswer": {"@type": "Answer", "text": plain(answer, 2000)},
            }
            for question, answer in pairs
        ],
    }


def _offer(price) -> dict:
    return {
        "@type": "Offer",
        "price": str(price),
        "priceCurrency": "UZS",
        "availability": "https://schema.org/InStock",
    }


def for_object(obj, url: str) -> dict | None:
    """Obyekt turiga mos schema.org yozuvi (Service, Course, BlogPosting) yoki None."""
    name = obj._meta.label_lower
    provider = {"@id": organization_id()}
    image = first_image(obj)
    if name == "services.service":
        data = {
            "@type": "Service",
            "name": obj.title,
            "description": plain(obj.meta_description or obj.short_description),
            "provider": provider,
            "areaServed": {"@type": "Country", "name": "Uzbekistan"},
            "url": url,
        }
        if obj.price_from:
            data["offers"] = _offer(obj.price_from)
    elif name == "training.course":
        data = {
            "@type": "Course",
            "name": obj.title,
            "description": plain(obj.meta_description or obj.short_description or obj.title),
            "provider": provider,
            "url": url,
        }
        if obj.price:
            data["offers"] = {**_offer(obj.price), "category": "Paid"}
        if obj.hours:
            data["timeRequired"] = f"PT{obj.hours}H"
    elif name == "blog.post":
        data = {
            "@type": "BlogPosting",
            "headline": plain(obj.title, 110),
            "description": plain(obj.meta_description or obj.excerpt),
            "datePublished": obj.published_at.isoformat(),
            "dateModified": obj.updated_at.isoformat(),
            "mainEntityOfPage": url,
            "publisher": provider,
            "inLanguage": settings.HREFLANG.get(translation.get_language(), "uz"),
        }
        if obj.author_name:
            data["author"] = {"@type": "Person", "name": obj.author_name}
        else:
            data["author"] = provider
    else:
        return None
    if image:
        data["image"] = image
    return {"@context": "https://schema.org", **data}


def to_json(data: dict) -> str:
    """<script type="application/ld+json"> ichiga xavfsiz qo'yiladigan JSON."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return mark_safe(  # noqa: S308 — <, >, & qochirilgan, </script> bilan yopilmaydi
        text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    )


def _home_url() -> str:
    from django.urls import reverse

    return reverse("core:home")
