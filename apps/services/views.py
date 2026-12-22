from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.core.i18n import get_by_any_slug
from apps.leads.models import PriceRule

from .models import MeasuredFactor, Service


def service_list(request):
    services = list(Service.objects.active().select_related("category"))
    context = {
        "primary_services": [s for s in services if s.is_primary],
        "other_services": [s for s in services if not s.is_primary],
        "crumbs": [(_("Xizmatlar"), "")],
    }
    return render(request, "services/list.html", context)


def service_detail(request, slug):
    queryset = Service.objects.active().prefetch_related(
        "steps", "documents", "legal_refs", "faqs", "permits", "industries"
    )
    service, redirect_response = get_by_any_slug(queryset, slug)
    if redirect_response:
        return redirect_response
    context = {
        "service": service,
        "seo_object": service,
        "lead_service": service,  # pastdagi "Ariza qoldirish" tugmasi xizmatni /ariza/ ga uzatadi
        "has_calculator": PriceRule.objects.filter(service=service, is_active=True).exists(),
        "crumbs": [(_("Xizmatlar"), reverse("services:list")), (service.menu_title, "")],
        "steps": [s for s in service.steps.all() if s.is_active],
        "documents": [d for d in service.documents.all() if d.is_active],
        "legal_refs": [r for r in service.legal_refs.all() if r.is_active],
        "faq_items": [(f.question, f.answer) for f in service.faqs.all() if f.is_active],
        "permits": [p for p in service.permits.all() if p.is_active],
        "industries": [i for i in service.industries.all() if i.is_active],
        "factors": MeasuredFactor.objects.filter(is_active=True) if service.show_factors else [],
        "related": Service.objects.active().filter(is_primary=True).exclude(pk=service.pk)[:3],
    }
    return render(request, "services/detail.html", context)
