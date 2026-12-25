"""Telegram webhook'ni ulash, o'chirish va holatini ko'rish.

python manage.py bot_webhook          # holat (getMe, getWebhookInfo)
python manage.py bot_webhook --set    # https://SITE_DOMAIN/telegram/webhook/ ga ulash + buyruqlar menyusi
python manage.py bot_webhook --delete # uzish

Odatda buni qo'lda bajarish shart emas: sayt o'zi ulaydi (apps/bot/autopilot.py).
"""

from django.core.management.base import BaseCommand, CommandError

from apps.bot import api, setup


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
        url = setup.webhook_url()
        if not url:
            raise CommandError(
                "Webhook faqat HTTPS bilan ishlaydi: .env da SITE_SCHEME=https va SITE_DOMAIN=haqiqiy domen bo'lsin."
            )
        setup.set_webhook(url)
        self.stdout.write(self.style.SUCCESS(f"Webhook ulandi: {url}"))

    def _info(self):
        me = api.call("getMe")
        info = api.call("getWebhookInfo")
        self.stdout.write(f"Bot: {me.get('first_name')} (@{me.get('username')})")
        self.stdout.write(f"Webhook: {info.get('url') or '(ulanmagan)'}")
        self.stdout.write(f"Navbatdagi xabarlar: {info.get('pending_update_count', 0)}")
        if info.get("last_error_message"):
            self.stdout.write(self.style.WARNING(f"Oxirgi xato: {info['last_error_message']}"))
