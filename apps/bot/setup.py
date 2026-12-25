"""Webhook va buyruqlar menyusini ulash (bot_webhook --set va autopilot uchun umumiy)."""

from django.conf import settings
from django.urls import reverse

from apps.bot import api

ALLOWED_UPDATES = ["message", "callback_query", "my_chat_member"]

PRIVATE_COMMANDS = {
    "uz": [
        ("tekshir", "Sertifikatni tekshirish"),
        ("muddatlar", "Korxonam muddatlari"),
        ("til", "Tilni o'zgartirish"),
        ("start", "Bosh menyu"),
    ],
    "ru": [
        ("tekshir", "Проверить сертификат"),
        ("muddatlar", "Сроки моей организации"),
        ("til", "Сменить язык"),
        ("start", "Главное меню"),
    ],
}
GROUP_COMMANDS = [("holat", "Qisqa hisobot (xodimlar)"), ("id", "Chat ID")]


def _commands(pairs):
    return [{"command": c, "description": d} for c, d in pairs]


def webhook_url() -> str | None:
    """Saytning webhook manzili. HTTPS va haqiqiy domen bo'lmasa None (Telegram faqat HTTPS)."""
    domain = settings.SITE_DOMAIN
    if settings.SITE_SCHEME != "https" or not domain or domain.startswith(("localhost", "127.")):
        return None
    return f"https://{domain}{reverse('telegram_webhook')}"


def set_webhook(url: str) -> None:
    api.call(
        "setWebhook",
        url=url,
        secret_token=api.webhook_secret(),
        allowed_updates=ALLOWED_UPDATES,
        drop_pending_updates=True,
    )
    api.call(
        "setMyCommands",
        commands=_commands(PRIVATE_COMMANDS["uz"]),
        scope={"type": "all_private_chats"},
    )
    api.call(
        "setMyCommands",
        commands=_commands(PRIVATE_COMMANDS["ru"]),
        scope={"type": "all_private_chats"},
        language_code="ru",
    )
    api.call(
        "setMyCommands",
        commands=_commands(GROUP_COMMANDS),
        scope={"type": "all_group_chats"},
    )
