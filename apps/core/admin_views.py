"""Admin ichidagi qo'shimcha sahifalar."""

from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from . import metrika_api


def can_see_metrika(user) -> bool:
    return (
        user.is_active and user.is_staff and (user.is_superuser or user.has_perm("leads.view_lead"))
    )


@never_cache
@staff_member_required
def metrika_panel(request):
    """Bosh sahifadagi statistika bloki (fetch bilan yuklanadi, sahifani sekinlashtirmaydi)."""
    if not can_see_metrika(request.user):
        raise PermissionDenied
    data = metrika_api.summary(refresh=request.GET.get("refresh") == "1")
    return render(
        request,
        "admin/_metrika_panel.html",
        {
            "metrika": data,
            "has_token": bool(metrika_api.token()),
            "has_counter": bool(metrika_api.counter_id()),
            "token_hint": metrika_api.token_hint(),
        },
    )
