from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.core.i18n import get_by_any_slug
from apps.services.models import Service

from .models import Industry


def industry_list(request):
    context = {
        "industries": Industry.objects.filter(is_active=True),
        "crumbs": [(_("Sohalar"), "")],
    }
    return render(request, "industries/list.html", context)


def industry_detail(request, slug):
    industry, redirect_response = get_by_any_slug(Industry.objects.filter(is_active=True), slug)
    if redirect_response:
        return redirect_response
    context = {
        "industry": industry,
        "seo_object": industry,
        "crumbs": [(_("Sohalar"), reverse("industries:list")), (industry.name, "")],
        "services": Service.objects.active().filter(industries=industry),
        "others": Industry.objects.filter(is_active=True).exclude(pk=industry.pk),
    }
    return render(request, "industries/detail.html", context)
