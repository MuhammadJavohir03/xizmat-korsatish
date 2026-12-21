"""Kontent tarjimasi uchun yordamchilar (modeltranslation ustida).

1. `fill_translations` (pre_save): bo'sh "oz" maydonlarini "uz" matnidan avtomatik kirillga o'giradi,
   slug'larni har til uchun yaratadi va takrorlanmasligini ta'minlaydi.
2. `get_by_any_slug`: obyektni istalgan tildagi slug bo'yicha topadi. Til almashtirilganda
   (Django eski slug bilan yangi tilga o'tkazadi) joriy tildagi to'g'ri manzilga 301 qilinadi.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.http import Http404
from django.shortcuts import redirect
from django.utils.translation import get_language
from modeltranslation.translator import NotRegistered, translator

from .translit import slugify_any, to_cyrillic

LANGS = [code for code, _name in settings.LANGUAGES]
DEFAULT = settings.MODELTRANSLATION_DEFAULT_LANGUAGE
CYRILLIC = "oz"


def _translated_fields(model) -> list[str]:
    try:
        return list(translator.get_options_for_model(model).all_fields)
    except NotRegistered:
        return []


def _unique_slug(model, lang: str, base: str, pk) -> str:
    field = f"slug_{lang}"
    candidate, n = base, 2
    while model._default_manager.filter(**{field: candidate}).exclude(pk=pk).exists():
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def fill_translations(sender, instance, raw=False, **kwargs):
    if raw:  # loaddata: fixturedagi qiymatlar o'zgarmasin
        return
    fields = _translated_fields(sender)
    for name in fields:
        if name == "slug":
            continue
        model_field = sender._meta.get_field(f"{name}_{CYRILLIC}")
        if not isinstance(model_field, models.CharField | models.TextField):
            continue
        source = getattr(instance, f"{name}_{DEFAULT}", "")
        if source and not getattr(instance, f"{name}_{CYRILLIC}", ""):
            value = to_cyrillic(source)
            max_length = getattr(model_field, "max_length", None)
            setattr(instance, f"{name}_{CYRILLIC}", value[:max_length] if max_length else value)

    if "slug" in fields:
        # slug_source: bitta maydon yoki birinchi to'ldirilgani olinadigan maydonlar ro'yxati
        sources = getattr(sender, "slug_source", "title")
        sources = (sources,) if isinstance(sources, str) else sources
        # Avval asosiy til, keyin boshqalar. Kirill versiya URL'i lotin bo'lib qoladi (uz slug).
        for lang in [DEFAULT] + [lang for lang in LANGS if lang != DEFAULT]:
            current = getattr(instance, f"slug_{lang}", "")
            if current:
                continue
            if lang == CYRILLIC:
                base = getattr(instance, f"slug_{DEFAULT}", "")
            else:
                text = next(
                    (
                        value
                        for field in sources
                        for value in (
                            getattr(instance, f"{field}_{lang}", ""),
                            getattr(instance, f"{field}_{DEFAULT}", ""),
                        )
                        if value
                    ),
                    "",
                )
                base = slugify_any(text)
            base = base or sender._meta.model_name
            setattr(instance, f"slug_{lang}", _unique_slug(sender, lang, base, instance.pk))


def get_by_any_slug(queryset, slug: str):
    """(obyekt, redirect_yoki_None). Joriy tildagi slug boshqacha bo'lsa 301 redirect qaytaradi."""
    query = Q()
    for lang in LANGS:
        query |= Q(**{f"slug_{lang}": slug})
    obj = queryset.filter(query).first()
    if obj is None:
        raise Http404
    current = getattr(obj, f"slug_{get_language()}", "") or getattr(obj, f"slug_{DEFAULT}")
    if current != slug:
        return obj, redirect(obj.get_absolute_url(), permanent=True)
    return obj, None
