"""Yangi ariza haqida xabarnoma: Telegram bot va email.

Ariza avval bazaga saqlanadi, xabarnoma keyin (transaction.on_commit) yuboriladi. Telegram yoki pochta
xato bersa ham ariza yo'qolmaydi: `notified_*` False bo'lib qoladi, xato matni `notify_error`da
saqlanadi va admin'dagi "Xabarnomani qayta yuborish" amali bilan qaytadan yuboriladi.
"""

import html
import logging

import httpx
from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import translation

from apps.bot.api import record_error, record_ok

from .models import Lead

logger = logging.getLogger(__name__)

TELEGRAM_TIMEOUT = 5.0


def admin_url(lead: Lead) -> str:
    path = reverse("admin:leads_lead_change", args=[lead.pk])
    return f"{settings.SITE_SCHEME}://{settings.SITE_DOMAIN}{path}"


def _money(value) -> str:
    return f"{int(value):,}".replace(",", " ")


def _lines(lead: Lead) -> list[tuple[str, str]]:
    """(sarlavha, qiymat) juftlari. Bo'sh qiymatlar tushirib qoldiriladi."""
    rows = [
        ("Ism", lead.name),
        ("Telefon", lead.phone_display),
        ("Tashkilot", lead.organization_name),
        ("Qiziqish", lead.interest_label),
        ("Xabar", lead.message),
    ]
    calc = lead.calculator_data or {}
    if calc.get("total"):
        rows.append(
            (
                "Kalkulyator",
                f"{calc.get('quantity')} × {calc.get('service', '')}: "
                f"{_money(calc['low'])}–{_money(calc['high'])} so'm",
            )
        )
    rows += [
        ("Til", lead.language),
        ("Sahifa", lead.source_url),
        ("UTM", " / ".join(v for v in (lead.utm_source, lead.utm_medium, lead.utm_campaign) if v)),
    ]
    return [(k, v) for k, v in rows if v]


def telegram_text(lead: Lead) -> str:
    esc = html.escape
    body = "\n".join(f"<b>{esc(k)}:</b> {esc(str(v))}" for k, v in _lines(lead))
    return (
        f"<b>Yangi ariza #{lead.pk}</b>\n{body}\n\n"
        f'<a href="{esc(admin_url(lead))}">Admin panelda ochish</a>'
    )


def email_text(lead: Lead) -> str:
    body = "\n".join(f"{k}: {v}" for k, v in _lines(lead))
    return f"Yangi ariza #{lead.pk}\n\n{body}\n\nAdmin panel: {admin_url(lead)}\n"


def send_telegram(lead: Lead) -> str:
    """Bo'sh satr: muvaffaqiyatli. Aks holda xato matni."""
    token, chat_id = settings.TELEGRAM_BOT_TOKEN, settings.TELEGRAM_CHAT_ID
    if not token or not chat_id:
        return "Telegram sozlanmagan (TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID)"
    try:
        response = httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": telegram_text(lead),
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=TELEGRAM_TIMEOUT,
        )
        if response.status_code != 200:
            record_error("sendMessage (ariza)", response.status_code, response.text[:200])
            return f"Telegram javobi {response.status_code}: {response.text[:200]}"
    except httpx.HTTPError as exc:
        # Xato matnida token bo'lishi mumkin (URL): faqat turini yozamiz.
        record_error("sendMessage (ariza)", 0, type(exc).__name__)
        return f"Telegram'ga ulanib bo'lmadi: {type(exc).__name__}"
    record_ok("sendMessage (ariza)")
    return ""


def send_email(lead: Lead) -> str:
    recipients = settings.LEAD_NOTIFY_EMAILS
    if not recipients:
        return "Email manzillari sozlanmagan (LEAD_NOTIFY_EMAILS)"
    try:
        send_mail(
            subject=f"Yangi ariza #{lead.pk}: {lead.name}",
            message=email_text(lead),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipients,
            fail_silently=False,
        )
    except Exception as exc:  # SMTP xatolari turlicha (socket, smtplib, ssl)
        return f"Email yuborilmadi: {type(exc).__name__}: {exc}"[:300]
    return ""


def notify(lead: Lead) -> None:
    """Hali yuborilmagan kanallarga yuboradi va natijani saqlaydi. Hech qachon xato tashlamaydi."""
    errors = []
    with translation.override("uz"):
        if not lead.notified_telegram:
            error = send_telegram(lead)
            lead.notified_telegram = not error
            if error:
                errors.append(error)
        if not lead.notified_email:
            error = send_email(lead)
            lead.notified_email = not error
            if error:
                errors.append(error)
    lead.notify_error = "\n".join(errors)
    Lead.objects.filter(pk=lead.pk).update(
        notified_telegram=lead.notified_telegram,
        notified_email=lead.notified_email,
        notify_error=lead.notify_error,
    )
    for error in errors:
        logger.warning("Ariza #%s xabarnomasi: %s", lead.pk, error)
