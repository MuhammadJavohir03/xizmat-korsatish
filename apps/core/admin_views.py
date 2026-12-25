"""Admin ichidagi qo'shimcha sahifalar."""

from django.contrib import admin
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache

from . import metrika_api


def can_see_metrika(user) -> bool:
    return (
        user.is_active and user.is_staff and (user.is_superuser or user.has_perm("leads.view_lead"))
    )


def _period(request) -> str:
    period = request.GET.get("period", metrika_api.DEFAULT_PERIOD)
    return period if period in metrika_api.PERIODS else metrika_api.DEFAULT_PERIOD


@never_cache
@staff_member_required
def metrika_page(request):
    """Sayt statistikasi sahifasi. Ma'lumot fetch bilan alohida yuklanadi (sahifa darhol ochiladi)."""
    if not can_see_metrika(request.user):
        raise PermissionDenied
    period = _period(request)
    return render(
        request,
        "admin/metrika/page.html",
        {
            **admin.site.each_context(request),
            "title": _("Sayt statistikasi"),
            "period": period,
            "periods": [(key, label) for key, (label, *_rest) in metrika_api.PERIODS.items()],
            "counter": metrika_api.counter_id(),
        },
    )


@never_cache
@staff_member_required
def metrika_data(request):
    if not can_see_metrika(request.user):
        raise PermissionDenied
    data = metrika_api.report(_period(request), refresh=request.GET.get("refresh") == "1")
    return render(
        request,
        "admin/metrika/_report.html",
        {
            "metrika": data,
            "has_token": bool(metrika_api.token()),
            "has_counter": bool(metrika_api.counter_id()),
            "token_hint": metrika_api.token_hint(),
        },
    )
