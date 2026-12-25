"""Bot qorovuli: har 15 daqiqada bot ishlayotganini tekshiradi va imkoni bo'lsa o'zi tuzatadi.

- getMe: token to'g'rimi, server Telegram'ga chiqa oladimi;
- getWebhookInfo: webhook joyidami; o'chgan yoki boshqa manzilda bo'lsa darhol qayta ulanadi
  (masalan, BotFather'da token yangilanganda Telegram webhook'ni o'chiradi);
- bot tiklangach, shu orada guruhga yetib bormagan arizalar qayta yuboriladi va guruhga
  "bot qayta ishlayapti" xabari ketadi.

Natija keshda (`HEALTH_KEY`): admin'ning har sahifasida yuqorida qizil belgi, bosh sahifada
ogohlantirish chiqadi. Tekshiruvni autopilot (apps/bot/autopilot.py) ishga tushiradi.
"""

import datetime as dt
import logging

from django.core.cache import cache
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from . import api, setup

logger = logging.getLogger(__name__)

HEALTH_KEY = "bot:health"
HEALTH_TTL = 7 * 24 * 3600
LEAD_RETRY_DAYS = 3
LEAD_RETRY_LIMIT = 20


def state() -> dict | None:
    """Oxirgi tekshiruv natijasi: {"ok", "problem", "since", "checked"} yoki None."""
    return cache.get(HEALTH_KEY)


def unsent_leads():
    from apps.leads.models import Lead

    since = timezone.now() - dt.timedelta(days=LEAD_RETRY_DAYS)
    return Lead.objects.filter(notified_telegram=False, created_at__gte=since)


def _diagnose() -> str:
    """Bo'sh satr: hammasi joyida. Aks holda muammo matni (o'zbekcha)."""
    from .status import _problem

    if not api.configured():
        return _("Serverdagi .env faylida TELEGRAM_BOT_TOKEN bo'sh.")
    try:
        api.call("getMe")
        url = setup.webhook_url()
        if url and (api.call("getWebhookInfo") or {}).get("url") != url:
            setup.set_webhook(url)
            logger.warning(
                "Telegram webhook o'chgan yoki boshqa manzilda edi, qayta ulandi: %s", url
            )
        group = api.admin_group_id()
        if group is None:
            return _("TELEGRAM_CHAT_ID (xodimlar guruhi) bo'sh yoki noto'g'ri.")
        try:
            api.call("getChat", chat_id=group)
        except api.TelegramError as exc:
            if exc.status != 400:
                raise
            return _(
                "Bot xodimlar guruhini topa olmayapti (%(error)s). Guruh supergroup'ga aylangan "
                "bo'lsa ID o'zgaradi: guruhda /id yozib, yangi ID'ni .env'dagi TELEGRAM_CHAT_ID'ga "
                "yozing yoki botni guruhga qayta qo'shing."
            ) % {"error": exc.description}
    except api.TelegramError as exc:
        return _problem(exc)
    return ""


def retry_leads() -> int:
    """Bot ishlamagan paytda guruhga yetmagan arizalarni qayta yuboradi. Nechtasi ketdi."""
    if api.admin_group_id() is None:
        return 0
    from apps.leads import notify

    sent = 0
    for lead in unsent_leads().order_by("created_at")[:LEAD_RETRY_LIMIT]:
        notify.notify(lead)
        sent += int(lead.notified_telegram)
    return sent


def check() -> dict:
    with translation.override("uz"):
        problem = _diagnose()
    now = timezone.now()
    previous = state() or {}
    ok = not problem
    changed = previous.get("ok", True) != ok
    current = {
        "ok": ok,
        "problem": problem,
        "since": now if changed or "since" not in previous else previous["since"],
        "checked": now,
    }
    cache.set(HEALTH_KEY, current, HEALTH_TTL)
    if not ok:
        logger.error("Telegram bot ishlamayapti: %s", problem)
        return current

    resent = retry_leads()
    if changed and previous:
        group = api.admin_group_id()
        if group is not None:
            with translation.override("uz"):
                text = _("✅ Bot qayta ishlayapti (%(time)s dan beri uzilgan edi).") % {
                    "time": timezone.localtime(previous["since"]).strftime("%d.%m.%Y %H:%M")
                }
                if resent:
                    text += "\n" + _(
                        "Shu orada kelgan %(count)s ta ariza yuqorida qayta yuborildi."
                    ) % {"count": resent}
            api.send(group, text)
    return current


def environment_badge(request):
    """Unfold ENVIRONMENT: bot ishlamasa admin'ning har sahifasi tepasida qizil belgi."""
    current = state()
    user = getattr(request, "user", None)
    if not current or current["ok"] or not (user and user.is_staff):
        return None
    return [_("Telegram bot ishlamayapti"), "danger"]
