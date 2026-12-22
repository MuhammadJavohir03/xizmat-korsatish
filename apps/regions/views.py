from django.core.cache import cache
from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import get_language
from django.utils.translation import gettext as _

from apps.core.i18n import get_by_any_slug
from apps.services.models import Service

from .models import Region

FOOTER_CACHE = "regions:footer:{lang}"


def footer_regions() -> list[tuple[str, str]]:
    """Footer'dagi hududlar: (nomi, url). Til bo'yicha keshlanadi, hudud saqlanganda tozalanadi."""
    key = FOOTER_CACHE.format(lang=get_language())
    items = cache.get(key)
    if items is None:
        items = [(r.name, r.get_absolute_url()) for r in Region.objects.filter(is_active=True)]
        cache.set(key, items, 60 * 60)
    return items


def region_list(request):
    context = {
        "regions": Region.objects.filter(is_active=True),
        "crumbs": [(_("Hududlar"), "")],
    }
    return render(request, "regions/list.html", context)


def region_detail(request, slug):
    region, redirect_response = get_by_any_slug(Region.objects.filter(is_active=True), slug)
    if redirect_response:
        return redirect_response
    context = {
        "region": region,
        "seo_object": region,
        "crumbs": [(_("Hududlar"), reverse("regions:list")), (region.name, "")],
        "services": Service.objects.active().filter(is_primary=True),
        "others": Region.objects.filter(is_active=True).exclude(pk=region.pk),
    }
    return render(request, "regions/detail.html", context)
