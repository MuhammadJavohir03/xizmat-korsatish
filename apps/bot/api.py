"""Telegram Bot API bilan ishlash uchun yupqa qatlam (httpx).

Xato matnlariga token hech qachon tushmaydi: so'rov manzilida token bor, shuning uchun httpx
xatolarining faqat turi yoziladi.
"""

import hashlib
import hmac
import logging

import httpx
from django.conf import settings

logger = logging.getLogger(__name__)

TIMEOUT = 5.0


class TelegramError(Exception):
    def __init__(self, status: int, description: str):
        super().__init__(f"{status}: {description}")
        self.status = status
        self.description = description


def configured() -> bool:
    return bool(settings.TELEGRAM_BOT_TOKEN)


def call(method: str, **params):
    """Bot API metodini chaqiradi va `result`ni qaytaradi. Xato bo'lsa TelegramError."""
    if not configured():
        raise TelegramError(0, "TELEGRAM_BOT_TOKEN bo'sh")
    try:
        response = httpx.post(
            f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/{method}",
            json=params,
            timeout=TIMEOUT,
        )
    except httpx.HTTPError as exc:
        raise TelegramError(0, type(exc).__name__) from None
    try:
        data = response.json()
    except ValueError:
        data = {}
    if response.status_code != 200 or not data.get("ok"):
        raise TelegramError(
            response.status_code, str(data.get("description") or response.text[:200])
        )
    return data.get("result")


def send(chat_id, text: str, **extra) -> bool:
    """Xabar yuboradi. Foydalanuvchi botni bloklagan bo'lsa chat nofaol deb belgilanadi."""
    params = {"parse_mode": "HTML", "disable_web_page_preview": True, **extra}
    try:
        call("sendMessage", chat_id=chat_id, text=text, **params)
    except TelegramError as exc:
        logger.warning("Telegram %s ga yuborilmadi: %s", chat_id, exc)
        if exc.status == 403:
            from .models import Chat

            Chat.objects.filter(chat_id=chat_id).update(is_active=False)
        return False
    return True


def webhook_secret() -> str:
    """Telegram har so'rovda X-Telegram-Bot-Api-Secret-Token sarlavhasida qaytaradigan kalit."""
    if settings.TELEGRAM_WEBHOOK_SECRET:
        return settings.TELEGRAM_WEBHOOK_SECRET
    return hmac.new(settings.SECRET_KEY.encode(), b"telegram-webhook", hashlib.sha256).hexdigest()


def admin_group_id() -> int | None:
    try:
        return int(settings.TELEGRAM_CHAT_ID)
    except (TypeError, ValueError):
        return None


def staff_chat_ids() -> list[int]:
    """Admin guruhi va admin'da "xodim" deb belgilangan chatlar."""
    from .models import Chat

    ids = [] if admin_group_id() is None else [admin_group_id()]
    for chat_id in Chat.objects.filter(is_staff=True, is_active=True).values_list(
        "chat_id", flat=True
    ):
        if chat_id not in ids:
            ids.append(chat_id)
    return ids
