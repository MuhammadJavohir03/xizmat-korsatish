"""Admin'dagi "Bot holati" sahifasi: tekshiruv, sinov xabari va webhook'ni qayta ulash."""

from django.contrib import admin, messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from . import api, autopilot, setup, status


def can_see_status(user) -> bool:
    return user.is_active and user.is_staff and user.has_perm("bot.view_chat")


def can_manage(user) -> bool:
    return user.is_active and user.is_staff and user.has_perm("bot.change_chat")


@never_cache
@staff_member_required
def status_page(request):
    if not can_see_status(request.user):
        raise PermissionDenied
    return render(
        request,
        "admin/bot/status.html",
        {
            **admin.site.each_context(request),
            "title": _("Bot holati"),
            "s": status.collect(),
            "can_manage": can_manage(request.user),
        },
    )


@require_POST
@staff_member_required
def status_action(request):
    if not can_manage(request.user):
        raise PermissionDenied
    action = request.POST.get("action")
    if action == "test":
        group = api.admin_group_id()
        if group is None:
            messages.error(request, _("TELEGRAM_CHAT_ID (xodimlar guruhi) bo'sh yoki noto'g'ri."))
        elif api.send(
            group,
            _("✅ Sinov xabari: bot ishlayapti (%(time)s, %(user)s).")
            % {
                "time": timezone.localtime().strftime("%d.%m.%Y %H:%M"),
                "user": request.user.get_username(),
            },
        ):
            messages.success(request, _("Sinov xabari xodimlar guruhiga yuborildi."))
        else:
            messages.error(request, _("Sinov xabari yuborilmadi. Sababi quyida ko'rsatilgan."))
    elif action == "webhook":
        url = setup.webhook_url()
        if not url:
            messages.error(request, _("Webhook faqat HTTPS va haqiqiy domen bilan ulanadi."))
        else:
            try:
                setup.set_webhook(url)
            except api.TelegramError as exc:
                messages.error(request, _("Webhook ulanmadi: %(error)s") % {"error": exc})
            else:
                cache.set(autopilot.webhook_key(), 1, autopilot.WEBHOOK_CHECK_SECONDS)
                messages.success(request, _("Webhook ulandi: %(url)s") % {"url": url})
    return redirect("admin_bot_status")
