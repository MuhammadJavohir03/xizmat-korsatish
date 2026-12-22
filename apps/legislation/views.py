from django.core.paginator import Paginator
from django.db.models import Q
from django.db.models.functions import ExtractYear
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.core.models import SiteSettings

from .models import DocumentType, FineRule, LegalCategory, LegalDocument, OfficialSource

PER_PAGE = 12


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def document_list(request):
    documents = LegalDocument.objects.active().select_related("doc_type", "category")
    q = request.GET.get("q", "").strip()[:100]
    doc_type = _int(request.GET.get("tur"))
    category = request.GET.get("bolim", "")
    year = _int(request.GET.get("yil"))
    if q:
        documents = documents.filter(
            Q(title__icontains=q) | Q(number__icontains=q) | Q(summary__icontains=q)
        )
    if doc_type:
        documents = documents.filter(doc_type_id=doc_type)
    if category:
        documents = documents.filter(category__slug=category)
    if year:
        documents = documents.filter(date__year=year)
    page = Paginator(documents, PER_PAGE).get_page(request.GET.get("page"))
    context = {
        "page_obj": page,
        "documents": page.object_list,
        "filters": {"q": q, "tur": doc_type, "bolim": category, "yil": year},
        "is_filtered": bool(q or doc_type or category or year),
    }
    if request.htmx and request.htmx.target == "legal-results":
        return render(request, "legislation/_results.html", context)

    bhm = SiteSettings.load().bhm_amount
    fines = [
        (fine, *fine.amounts(bhm)) if bhm else (fine, None, None)
        for fine in FineRule.objects.filter(is_active=True).select_related("document")
    ]
    years = (
        LegalDocument.objects.active()
        .exclude(date=None)
        .annotate(y=ExtractYear("date"))
        .values_list("y", flat=True)
        .distinct()
        .order_by("-y")
    )
    context.update(
        {
            "crumbs": [(_("Qonunchilik"), "")],
            "doc_types": DocumentType.objects.filter(is_active=True),
            "categories": LegalCategory.objects.filter(is_active=True),
            "years": list(years),
            "fines": fines,
            "bhm": bhm,
            "changes": LegalDocument.objects.active()
            .exclude(changed_at=None)
            .order_by("-changed_at")[:6],
            "sources": OfficialSource.objects.filter(is_active=True),
        }
    )
    return render(request, "legislation/list.html", context)


def document_detail(request, pk):
    document = get_object_or_404(
        LegalDocument.objects.active().select_related("doc_type", "category"), pk=pk
    )
    related = LegalDocument.objects.active().exclude(pk=pk)
    if document.category_id:
        related = related.filter(category_id=document.category_id)
    context = {
        "document": document,
        "seo_object": document,
        "crumbs": [(_("Qonunchilik"), reverse("legislation:list")), (document.doc_type.name, "")],
        "related": related[:5],
    }
    return render(request, "legislation/detail.html", context)
