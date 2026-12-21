"""Eski jurnallardagi IP xeshlarini o'chiradi (standart: 12 oydan eski).

Kunda bir marta cron/Task Scheduler orqali ishga tushiriladi (README: "Muntazam vazifalar").
Yozuvning o'zi qoladi (statistika uchun), faqat ip_hash tozalanadi.
"""

import datetime as dt

from django.apps import apps
from django.core.management.base import BaseCommand
from django.utils import timezone

# (app_label.Model, sana maydoni). Leads ilovasi e) bosqichida shu ro'yxatga qo'shiladi.
TARGETS = [
    ("certificates.VerificationLog", "created_at"),
    ("leads.Lead", "created_at"),
]


class Command(BaseCommand):
    help = "12 oydan eski IP xeshlarini o'chiradi."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=365)

    def handle(self, *args, days, **options):
        border = timezone.now() - dt.timedelta(days=days)
        for label, date_field in TARGETS:
            try:
                model = apps.get_model(label)
            except LookupError:
                continue
            if "ip_hash" not in {f.name for f in model._meta.get_fields()}:
                continue
            count = (
                model.objects.filter(**{f"{date_field}__lt": border})
                .exclude(ip_hash="")
                .update(ip_hash="")
            )
            if options["verbosity"]:
                self.stdout.write(f"{label}: {count}")
