"""Kunlik muddat eslatmalari (apps/bot/reminders.py). Cron'da kuniga bir marta, masalan 09:00.

python manage.py bot_reminders             # yuborish
python manage.py bot_reminders --dry-run   # faqat ko'rsatish, yubormaslik
"""

import datetime as dt

from django.core.management.base import BaseCommand, CommandError

from apps.bot import api, reminders


class Command(BaseCommand):
    help = "Sertifikat, tekshiruv va xodimlar eslatmalarini Telegram'ga yuboradi."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Yubormasdan matnni ko'rsatish")
        parser.add_argument("--date", help="Bugungi sana o'rniga (YYYY-MM-DD), sinash uchun")

    def handle(self, *args, dry_run, date, **options):
        if not dry_run and not api.configured():
            raise CommandError(".env da TELEGRAM_BOT_TOKEN bo'sh.")
        today = None
        if date:
            try:
                today = dt.date.fromisoformat(date)
            except ValueError:
                raise CommandError("--date YYYY-MM-DD ko'rinishida bo'lsin.") from None
        result = reminders.run(today=today, dry_run=dry_run)
        if dry_run:
            for chat_id, text in result["messages"]:
                self.stdout.write(f"--- {chat_id} ---\n{text}\n")
        if options["verbosity"]:
            self.stdout.write(
                f"Eslatmalar: {result['items']}, mijozlarga: {result['clients']}, "
                f"xodimlarga: {result['staff']}"
            )
