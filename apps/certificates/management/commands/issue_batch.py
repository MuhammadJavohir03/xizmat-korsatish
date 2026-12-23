"""Qog'ozda tayyor ro'yxat bo'yicha sertifikatlarni admin bajaradigan tartibda beradi.

    python manage.py issue_batch private/import/<papka>/spec.json --dry-run   # avval sinov
    python manage.py issue_batch private/import/<papka>/spec.json --user admin

Admin'dagi qadamlar bilan bir xil va o'sha funksiyalar orqali:
1. Sertifikat sozlamalari (blanka matnlari, raqam formati, gerb, fon) — spec "settings".
2. Kurs (topiladi yoki yaratiladi) — spec "course".
3. O'quv guruhi va imzolovchilar — spec "group".
4. Excel import (shablondagi ustunlar) — spec "participants".
5. "Sertifikat berish": raqam, QR, PDF; jurnalga --user nomidan yoziladi.

Qayta ishga tushirilsa takrorlamaydi: guruhda tinglovchilar bo'lsa import o'tkazib yuboriladi,
faol sertifikati borlarga yangisi berilmaydi. Fayllar (spec, Excel, rasmlar) private/ da turadi:
shaxsiy ma'lumot git'ga tushmaydi.
"""

import datetime as dt
import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.certificates import services
from apps.certificates.models import Certificate, CertificateNumberSequence, CertificateSettings
from apps.registry import importer
from apps.training.models import Course, TrainingGroup

IMAGE_FIELDS = ("emblem", "background", "signature_image", "stamp_image")
DATE_FIELDS = ("start_date", "end_date", "certificate_date")


class DryRun(Exception):
    pass


class Command(BaseCommand):
    help = "Ro'yxat (spec.json + Excel) bo'yicha kurs, guruh, import va sertifikat berish."

    def add_arguments(self, parser):
        parser.add_argument("spec", help="spec.json yo'li (Excel va rasmlar shu papkada).")
        parser.add_argument("--user", help="Sertifikat beruvchi (standart: birinchi superuser).")
        parser.add_argument(
            "--dry-run", action="store_true", help="Hech narsa saqlamaydi, natijani ko'rsatadi."
        )

    def handle(self, *args, spec, user=None, dry_run=False, **options):
        path = Path(spec)
        if not path.is_file():
            raise CommandError(f"Fayl topilmadi: {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        folder = path.parent
        issuer = self._issuer(user)
        try:
            with transaction.atomic():
                certs = self._run(data, folder, issuer, render=not dry_run)
                if dry_run:
                    raise DryRun
        except DryRun:
            self.stdout.write(self.style.WARNING("Sinov (--dry-run): hech narsa saqlanmadi."))
        else:
            self.stdout.write(self.style.SUCCESS(f"Berildi: {len(certs)} ta sertifikat."))

    # --------------------------------------------------------------------------------------
    def _issuer(self, username):
        User = get_user_model()
        users = User.objects.filter(is_active=True)
        user = users.filter(username=username).first() if username else None
        user = user or (
            None if username else users.filter(is_superuser=True).order_by("pk").first()
        )
        if user is None:
            raise CommandError("Foydalanuvchi topilmadi (--user).")
        if not user.has_perm("certificates.issue_certificate"):
            raise CommandError(f"{user}: sertifikat berish huquqi yo'q.")
        return user

    def _run(self, data, folder: Path, issuer, render: bool) -> list[Certificate]:
        settings = self._settings(data.get("settings", {}), folder)
        course = self._course(data["course"])
        group = self._group(data["group"], course)
        self._import(group, folder / data["participants"], issuer)
        self._start_number(data.get("start_number"), group, settings)
        certs = services.issue_group(group, issuer, render=render)
        for cert in certs:
            self.stdout.write(
                f"{cert.number}  {services.holder_name(cert.data)}  {cert.get_verify_url()}"
            )
        skipped = group.participations.filter(passed=True).count() - len(certs)
        if skipped:
            self.stdout.write(f"Avval berilgan (o'tkazib yuborildi): {skipped}")
        return certs

    def _settings(self, values: dict, folder: Path) -> CertificateSettings:
        settings = CertificateSettings.load()
        for field, value in values.items():
            if field in IMAGE_FIELDS:
                image = folder / value
                if not image.is_file():
                    raise CommandError(f"Rasm topilmadi: {image}")
                with image.open("rb") as fh:
                    getattr(settings, field).save(image.name, File(fh), save=False)
            elif hasattr(settings, field):
                setattr(settings, field, value)
            else:
                raise CommandError(f"Sertifikat sozlamalarida bunday maydon yo'q: {field}")
        settings.save()
        self.stdout.write("1. Sertifikat sozlamalari yangilandi.")
        return settings

    def _course(self, values: dict) -> Course:
        values = dict(values)
        title = values.pop("title")
        course = Course.objects.filter(title_uz=title).first()
        created = course is None
        course = course or Course(title_uz=title)
        for field, value in values.items():
            setattr(course, field, value)
        if created and "is_active" not in values:
            course.is_active = False  # saytda chiqishi uchun tavsif va narx admin'da to'ldiriladi
        course.save()
        self.stdout.write(f"2. Kurs {'yaratildi' if created else 'topildi'}: {title}")
        return course

    def _group(self, values: dict, course: Course) -> TrainingGroup:
        values = dict(values)
        code = values.pop("code")
        for field in DATE_FIELDS:
            if values.get(field):
                values[field] = dt.date.fromisoformat(values[field])
        values.setdefault("is_public", False)
        values.setdefault("status", TrainingGroup.Status.FINISHED)
        group, created = TrainingGroup.objects.update_or_create(
            code=code, defaults={"course": course, **values}
        )
        self.stdout.write(f"3. Guruh {'yaratildi' if created else 'yangilandi'}: {code}")
        return group

    def _import(self, group: TrainingGroup, excel: Path, issuer) -> None:
        if group.participations.exists():
            self.stdout.write("4. Guruhda tinglovchilar bor: import o'tkazib yuborildi.")
            return
        if not excel.is_file():
            raise CommandError(f"Excel topilmadi: {excel}")
        with excel.open("rb") as fh:
            try:
                batch = importer.create_batch(fh, group, issuer)
            except ValueError as exc:
                raise CommandError(str(exc)) from exc
        if batch.has_errors:
            lines = [
                f"  {row['line']}-qator: {', '.join(map(str, row['errors']))}"
                for row in batch.rows
                if row["errors"]
            ]
            raise CommandError("Excel'da xatolar bor:\n" + "\n".join(lines))
        count = importer.apply(batch)
        self.stdout.write(f"4. Import: {count} ta tinglovchi qo'shildi.")

    def _start_number(self, start, group, settings: CertificateSettings) -> None:
        """Qog'ozdagi reyestr raqamidan boshlash (masalan 1 → 001). Band raqam bo'lsa to'xtaydi."""
        if not start:
            return
        pending = group.participations.filter(passed=True).exclude(
            certificates__status=Certificate.Status.ACTIVE
        )
        count = pending.count()
        if not count:
            return
        template, prefix = settings.number_format_training, settings.prefix_training
        issued = group.certificate_date or group.end_date or dt.date.today()
        numbers = [
            services.format_number(template, prefix, issued.year, start + i) for i in range(count)
        ]
        taken = list(
            Certificate.objects.filter(number__in=numbers).values_list("number", flat=True)
        )
        if taken:
            raise CommandError(
                f"Bu raqamlar band: {', '.join(taken)}. spec.json dagi start_number ni o'zgartiring."
            )
        year_key = issued.year if "{year" in template else 0
        seq, _created = CertificateNumberSequence.objects.select_for_update().get_or_create(
            kind=Certificate.Kind.TRAINING, year=year_key
        )
        seq.last_value = start - 1
        seq.save(update_fields=["last_value"])
        self.stdout.write(f"5. Raqamlar {numbers[0]} dan {numbers[-1]} gacha beriladi.")
