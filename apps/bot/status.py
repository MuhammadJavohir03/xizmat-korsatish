"""Bot holatini tekshirish: token, server -> Telegram ulanishi, webhook va oxirgi xatolar.

Admin'dagi "Bot holati" sahifasi uchun. Server logini ochmasdan, bot nega javob bermayotganini
ko'rsatadi: token bekor qilingan (401), hosting api.telegram.org'ga chiqolmayapti (ulanish xatosi),
webhook boshqa manzilda yoki Telegram saytga yetolmayapti.
"""

import datetime as dt
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from django.utils.translation import gettext as _

from . import api, health, setup

# Taxminan ilova ishga tushgan vaqt (modul birinchi so'rovda yuklanadi): restart bo'lganini ko'rish uchun.
STARTED_AT = timezone.now()


def running_commit() -> str:
    """Serverda ishlayotgan kod versiyasi (.git'dan, git buyrug'isiz)."""
    git = Path(settings.BASE_DIR) / ".git"
    try:
        head = (git / "HEAD").read_text().strip()
        if head.startswith("ref: "):
            ref = head[5:]
            path = git / ref
            if path.exists():
                return path.read_text().strip()[:7]
            for line in (git / "packed-refs").read_text().splitlines():
                if line.endswith(" " + ref):
                    return line[:7]
            return ""
        return head[:7]
    except OSError:
        return ""


def token_source() -> str:
    if getattr(settings, "TELEGRAM_TOKEN_FROM_PROCESS_ENV", False):
        return _(
            "cPanel → Setup Python App → Environment variables (.env'dagi qiymat ishlatilmaydi)"
        )
    env_file = getattr(settings, "ENV_FILE", None)
    return _(".env fayli: %(path)s") % {"path": env_file} if env_file else ".env"


def _from_ts(value):
    if not value:
        return None
    return dt.datetime.fromtimestamp(int(value), tz=dt.UTC)


def _problem(exc: api.TelegramError) -> str:
    if exc.status in (401, 404):
        return _(
            "Token noto'g'ri yoki BotFather'da bekor qilingan (Revoke). BotFather → bot → "
            "API Token'dagi hozirgi tokenni serverdagi .env faylidagi TELEGRAM_BOT_TOKEN'ga "
            "yozing va ilovani qayta ishga tushiring."
        )
    if exc.status == 0:
        return _(
            "Server api.telegram.org'ga ulana olmayapti (%(error)s). Hosting tashqi "
            "internetni cheklayotgan bo'lishi mumkin: hosting yordam xizmatiga murojaat qiling."
        ) % {"error": exc.description}
    return _("Telegram xato qaytardi: %(status)s %(error)s") % {
        "status": exc.status,
        "error": exc.description,
    }


def collect() -> dict:
    """Telegram'ga jonli so'rov bilan holatni yig'adi. `problems` bo'sh bo'lsa hammasi joyida."""
    result = {
        "configured": api.configured(),
        "token_hint": api.token_hint(),
        "token_source": token_source(),
        "commit": running_commit(),
        "started_at": STARTED_AT,
        "health": health.state(),
        "unsent_leads": health.unsent_leads().count(),
        "admin_group": api.admin_group_id(),
        "expected_url": setup.webhook_url(),
        "me": None,
        "webhook": None,
        "problems": [],
        "last_error": cache.get(api.LAST_ERROR_KEY),
        "last_ok": cache.get(api.LAST_OK_KEY),
    }
    problems = result["problems"]
    if not result["configured"]:
        problems.append(_("Serverdagi .env faylida TELEGRAM_BOT_TOKEN bo'sh."))
        return result
    if result["admin_group"] is None:
        problems.append(_("TELEGRAM_CHAT_ID (xodimlar guruhi) bo'sh yoki noto'g'ri."))

    try:
        result["me"] = api.call("getMe")
    except api.TelegramError as exc:
        problems.append(_problem(exc))
        return result

    try:
        info = api.call("getWebhookInfo") or {}
    except api.TelegramError as exc:
        problems.append(_problem(exc))
        return result
    info["last_error_at"] = _from_ts(info.get("last_error_date"))
    result["webhook"] = info

    expected = result["expected_url"]
    if not info.get("url"):
        problems.append(
            _(
                'Webhook ulanmagan: Telegram xabarlarni saytga yubormaydi. "Webhook\'ni qayta ulash" tugmasini bosing.'
            )
        )
    elif expected and info["url"] != expected:
        problems.append(
            _('Webhook boshqa manzilga ulangan. "Webhook\'ni qayta ulash" tugmasini bosing.')
        )
    error_at = info["last_error_at"]
    if error_at and timezone.now() - error_at < dt.timedelta(hours=1):
        problems.append(
            _("Telegram saytga xabar yetkaza olmayapti: %(error)s")
            % {"error": info.get("last_error_message", "")}
        )
    if (info.get("pending_update_count") or 0) > 20:
        problems.append(
            _("Telegram'da %(count)s ta yetkazilmagan xabar navbatda turibdi.")
            % {"count": info["pending_update_count"]}
        )

    if result["unsent_leads"]:
        problems.append(
            _(
                "Oxirgi 3 kunda %(count)s ta ariza guruhga yetib bormagan; bot tiklangach o'zi qayta yuboriladi."
            )
            % {"count": result["unsent_leads"]}
        )
    last_error, last_ok = result["last_error"], result["last_ok"]
    if (
        last_error
        and (not last_ok or last_ok["at"] < last_error["at"])
        and timezone.now() - last_error["at"] < dt.timedelta(days=1)
    ):
        problems.append(
            _("Oxirgi yuborish muvaffaqiyatsiz: %(status)s %(error)s")
            % {"status": last_error["status"] or "", "error": last_error["description"]}
        )
    return result
