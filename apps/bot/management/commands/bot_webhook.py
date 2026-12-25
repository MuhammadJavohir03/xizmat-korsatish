"""Telegram webhook'ni ulash, o'chirish va holatini ko'rish.

python manage.py bot_webhook          # holat (getMe, getWebhookInfo)
python manage.py bot_webhook --set    # https://SITE_DOMAIN/telegram/webhook/ ga ulash + buyruqlar menyusi
python manage.py bot_webhook --delete # uzish
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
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


class Command(BaseCommand):
    help = "Telegram webhook: holat, ulash (--set) yoki uzish (--delete)."

    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group()
        group.add_argument("--set", action="store_true", help="Webhook'ni saytga ulash")
        group.add_argument("--delete", action="store_true", help="Webhook'ni uzish")

    def handle(self, *args, **options):
        if not api.configured():
            raise CommandError(".env da TELEGRAM_BOT_TOKEN bo'sh.")
        try:
            if options["set"]:
                self._set()
            elif options["delete"]:
                api.call("deleteWebhook")
                self.stdout.write(self.style.SUCCESS("Webhook uzildi."))
            self._info()
        except api.TelegramError as exc:
            raise CommandError(f"Telegram xatosi: {exc}") from None

    def _set(self):
        if settings.SITE_SCHEME != "https" or settings.SITE_DOMAIN.startswith("localhost"):
            raise CommandError(
                "Webhook faqat HTTPS bilan ishlaydi: .env da SITE_SCHEME=https va SITE_DOMAIN=haqiqiy domen bo'lsin."
            )
        url = f"https://{settings.SITE_DOMAIN}{reverse('telegram_webhook')}"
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
        self.stdout.write(self.style.SUCCESS(f"Webhook ulandi: {url}"))

    def _info(self):
        me = api.call("getMe")
        info = api.call("getWebhookInfo")
        self.stdout.write(f"Bot: {me.get('first_name')} (@{me.get('username')})")
        self.stdout.write(f"Webhook: {info.get('url') or '(ulanmagan)'}")
        self.stdout.write(f"Navbatdagi xabarlar: {info.get('pending_update_count', 0)}")
        if info.get("last_error_message"):
            self.stdout.write(self.style.WARNING(f"Oxirgi xato: {info['last_error_message']}"))
