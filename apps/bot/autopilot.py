"""Serverga tegmasdan ishlash: webhook'ni ulash va kunlik eslatmalarni sayt o'zi bajaradi.

Hostingda faqat deploy.sh cron'i bor (git pull + migrate + restart), shuning uchun:
- qorovul (apps/bot/health.py): 15 daqiqada bir marta bot va webhook tekshiriladi, webhook
  o'chgan bo'lsa qayta ulanadi, yetmagan arizalar qayta yuboriladi (buzilganda 5 daqiqada);
- eslatmalar: har kuni REMINDER_HOUR dan keyingi birinchi so'rovda reminders.run().
  Telegram'ning o'z so'rovlari ham, admin panel ham "so'rov" hisoblanadi. Takror yuborilmaydi:
  kesh kaliti kuniga bitta, ReminderLog esa har eslatmaga bitta.

Ish alohida oqimda bajariladi, saytga kirgan odam kutmaydi. BOT_AUTOPILOT=False o'chiradi
(testlar va DEBUG'da o'chiq).
"""

import hashlib
import logging
import threading
import time

from django.conf import settings
from django.core.cache import cache
from django.db import close_old_connections
from django.utils import timezone

from apps.bot import api, health, reminders, setup

logger = logging.getLogger(__name__)

REMINDER_HOUR = 9
WEBHOOK_CHECK_SECONDS = 15 * 60
RETRY_SECONDS = 5 * 60
LOCAL_CHECK_SECONDS = 60  # jarayon ichida: keshni (DB) har so'rovda emas, daqiqada bir so'raymiz

_next_check = 0.0


def webhook_key() -> str:
    """Kesh kaliti tokenga bog'liq: token almashsa webhook darhol (navbatni kutmasdan) qayta ulanadi.

    BotFather'da token bekor qilinsa (Revoke) Telegram webhook'ni o'chiradi; eski kalit qolsa
    bot navbatdagi tekshiruvgacha hech narsa olmasdi.
    """
    digest = hashlib.sha256(settings.TELEGRAM_BOT_TOKEN.encode()).hexdigest()[:12]
    return f"bot:autopilot:webhook:{digest}"


def enabled() -> bool:
    return getattr(settings, "BOT_AUTOPILOT", not settings.DEBUG) and api.configured()


def ensure_webhook() -> None:
    """Qorovul (health.check): bot ishlayaptimi, webhook joyidami; o'zi tuzatadi."""
    if not setup.webhook_url() or not cache.add(webhook_key(), 1, WEBHOOK_CHECK_SECONDS):
        return
    if not health.check()["ok"]:
        cache.set(webhook_key(), 1, RETRY_SECONDS)


def daily_reminders() -> None:
    now = timezone.localtime()
    key = f"bot:autopilot:reminders:{now.date().isoformat()}"
    if now.hour < REMINDER_HOUR or not cache.add(key, 1, 2 * 86400):
        return
    try:
        result = reminders.run(today=now.date())
        logger.info(
            "Eslatmalar yuborildi: %s", {k: v for k, v in result.items() if k != "messages"}
        )
    except Exception:
        logger.exception("Kunlik eslatmalar yuborilmadi")
        cache.set(key, 1, RETRY_SECONDS)


def work() -> None:
    try:
        ensure_webhook()
        daily_reminders()
    finally:
        close_old_connections()


def tick(sync: bool = False) -> None:
    """Har so'rovda chaqiriladi; arzon: faqat kesh tekshiriladi, ish bo'lsa oqimga beriladi."""
    global _next_check
    if not enabled():
        return
    if not sync:
        if time.monotonic() < _next_check:
            return
        _next_check = time.monotonic() + LOCAL_CHECK_SECONDS
    now = timezone.localtime()
    due = cache.get(webhook_key()) is None or (
        now.hour >= REMINDER_HOUR
        and cache.get(f"bot:autopilot:reminders:{now.date().isoformat()}") is None
    )
    if not due:
        return
    if sync:
        work()
    else:
        threading.Thread(target=work, name="bot-autopilot", daemon=True).start()


class AutopilotMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        try:
            tick()
        except Exception:
            logger.exception("Bot autopilot xatosi")
        return response
