from django.db.models import Prefetch, Q
from django.shortcuts import render
from django.utils.translation import gettext as _

from .models import FAQCategory, FAQItem


def home_items(limit: int = 6):
    """Bosh sahifa va kontaktlardagi qisqa FAQ: (savol, javob)."""
    items = FAQItem.objects.filter(is_active=True, show_on_home=True, category__is_active=True)
    return [(i.question, i.answer) for i in items[:limit]]


def faq_list(request):
    q = request.GET.get("q", "").strip()[:100]
    items = FAQItem.objects.filter(is_active=True)
    if q:
        items = items.filter(Q(question__icontains=q) | Q(answer__icontains=q))
    categories = [
        group
        for group in FAQCategory.objects.filter(is_active=True).prefetch_related(
            Prefetch("items", queryset=items, to_attr="visible_items")
        )
        if group.visible_items
    ]
    groups = [(g, [(i.question, i.answer) for i in g.visible_items]) for g in categories]
    context = {
        "groups": groups,
        "q": q,
        "seo_faq": [pair for _group, pairs in groups for pair in pairs] if not q else None,
        "crumbs": [(_("Savol-javob"), "")],
    }
    if request.htmx and request.htmx.target == "faq-results":
        return render(request, "faq/_results.html", context)
    return render(request, "faq/list.html", context)
