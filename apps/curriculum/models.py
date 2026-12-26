"""O'quv materiallari: korxonaga chiqib dars o'tish uchun oldindan tayyorlanadigan o'quv rejalar.

Tuzilma:
    Course (o'quv reja, apps.training)  →  CurriculumModule (bo'lim)  →  ModuleLesson  →  Lesson (mavzu)
    Lesson  →  LessonMedia (rasm, video, YouTube, fayl)

Mavzular kutubxonada turadi: bitta mavzu bir nechta rejaga kiradi (masalan, "Birinchi yordam").
Hamma fayllar yopiq papkada (PRIVATE_MEDIA_ROOT): ommaga berilmaydi, faqat admin orqali huquq bilan.
Materiallar ichki, shuning uchun tarjima (uz/oz/ru) qilinmaydi.
"""

import re
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel
from apps.core.storage import private_storage

YOUTUBE_ID = re.compile(
    r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})"
)


def youtube_id(url: str) -> str:
    match = YOUTUBE_ID.search(url or "")
    return match.group(1) if match else ""


class Lesson(TimeStampedModel):
    """Mavzu (dars): kutubxonadagi bitta material. Bir nechta o'quv rejaga kirishi mumkin."""

    title = models.CharField(_("mavzu nomi"), max_length=250)
    summary = models.TextField(
        _("qisqacha"), blank=True, help_text=_("Reja ko'rinishida mavzu nomi tagida chiqadi.")
    )
    body = models.TextField(_("dars matni"), blank=True)
    hours = models.DecimalField(
        _("hajmi (akademik soat)"),
        max_digits=5,
        decimal_places=1,
        default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0"))],
    )
    notes = models.TextField(
        _("trener uchun eslatma"),
        blank=True,
        help_text=_("Faqat trener ko'radi: nimaga e'tibor berish, savollar, misollar."),
    )
    is_active = models.BooleanField(_("faol"), default=True)

    class Meta:
        verbose_name = _("mavzu")
        verbose_name_plural = _("mavzular (kutubxona)")
        ordering = ["title", "pk"]

    def __str__(self):
        return self.title


class LessonMedia(models.Model):
    class Kind(models.TextChoices):
        IMAGE = "image", _("Rasm")
        VIDEO = "video", _("Video (admin'ga yuklangan)")
        YOUTUBE = "youtube", _("Video (YouTube)")
        LOCAL = "local", _("Video (trener kompyuterida)")
        FILE = "file", _("Fayl (PDF, taqdimot, hujjat)")

    EXTENSIONS = {
        Kind.IMAGE: ("jpg", "jpeg", "png", "webp", "gif"),
        Kind.VIDEO: ("mp4", "webm", "m4v"),
        Kind.FILE: ("pdf", "ppt", "pptx", "doc", "docx", "xls", "xlsx", "odp", "odt"),
    }

    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="media")
    kind = models.CharField(_("turi"), max_length=10, choices=Kind.choices, default=Kind.IMAGE)
    title = models.CharField(_("izoh"), max_length=250, blank=True)
    file = models.FileField(
        _("fayl"),
        upload_to="curriculum/%Y/%m/",
        storage=private_storage,
        blank=True,
        max_length=255,
    )
    url = models.URLField(
        _("YouTube havolasi"),
        blank=True,
        help_text=_("\"Ro'yxatsiz\" (unlisted) videoni ham qo'ysa bo'ladi."),
    )
    local_name = models.CharField(
        _("kompyuterdagi fayl nomi"),
        max_length=200,
        blank=True,
        help_text=_(
            "Katta video saytga yuklanmaydi: trenerning kompyuterida turadi. Fayl nomini yozing, "
            "masalan elektr-xavfsizligi.mp4. Darsda fayl kompyuterdan ochiladi, oflayn paketda "
            'paketning "video" papkasidan.'
        ),
    )
    order = models.PositiveIntegerField(_("tartib"), default=0, db_index=True)

    class Meta:
        verbose_name = _("material")
        verbose_name_plural = _("materiallar")
        ordering = ["order", "pk"]

    def __str__(self):
        return (
            self.title
            or self.filename
            or self.local_name
            or self.url
            or str(self.get_kind_display())
        )

    @property
    def filename(self) -> str:
        return Path(self.file.name).name if self.file else ""

    @property
    def youtube_id(self) -> str:
        return youtube_id(self.url) if self.kind == self.Kind.YOUTUBE else ""

    @property
    def is_video(self) -> bool:
        return self.kind in (self.Kind.VIDEO, self.Kind.YOUTUBE, self.Kind.LOCAL)

    def clean(self):
        if self.kind == self.Kind.LOCAL:
            name = (self.local_name or "").strip()
            if not name or Path(name).name != name or name.startswith("."):
                raise ValidationError(
                    {"local_name": _("Faqat fayl nomini yozing (papkasiz), masalan dars-1.mp4.")}
                )
            if Path(name).suffix.lower().lstrip(".") not in self.EXTENSIONS[self.Kind.VIDEO]:
                raise ValidationError({"local_name": _("Video fayl: mp4, webm yoki m4v.")})
            self.local_name = name
            return
        if self.kind == self.Kind.YOUTUBE:
            if not youtube_id(self.url):
                raise ValidationError({"url": _("YouTube video havolasini qo'ying.")})
            return
        if not self.file:
            raise ValidationError({"file": _("Faylni tanlang.")})
        allowed = self.EXTENSIONS[self.kind]
        if Path(self.file.name).suffix.lower().lstrip(".") not in allowed:
            raise ValidationError(
                {
                    "file": _("Bu turga faqat shu fayllar mos: %(ext)s.")
                    % {"ext": ", ".join(allowed)}
                }
            )
        limit = settings.CURRICULUM_MAX_UPLOAD_MB * 1024 * 1024
        if getattr(self.file, "size", 0) > limit:
            raise ValidationError(
                {
                    "file": _(
                        "Fayl juda katta (%(mb)s MB dan oshmasin). Katta videoni YouTube'ga "
                        "\"ro'yxatsiz\" qilib yuklab, havolasini qo'ying."
                    )
                    % {"mb": settings.CURRICULUM_MAX_UPLOAD_MB}
                }
            )


class CurriculumModule(models.Model):
    """O'quv rejaning bo'limi (modul). O'quv reja — training.Course."""

    course = models.ForeignKey(
        "training.Course",
        verbose_name=_("o'quv reja (kurs)"),
        on_delete=models.CASCADE,
        related_name="curriculum_modules",
    )
    title = models.CharField(_("bo'lim nomi"), max_length=250)
    description = models.TextField(_("tavsif"), blank=True)
    order = models.PositiveIntegerField(_("tartib"), default=0, db_index=True)
    lessons = models.ManyToManyField(
        Lesson, through="ModuleLesson", related_name="modules", verbose_name=_("mavzular")
    )

    class Meta:
        verbose_name = _("o'quv reja bo'limi")
        verbose_name_plural = _("o'quv reja bo'limlari")
        ordering = ["course", "order", "pk"]

    def __str__(self):
        return f"{self.course} · {self.title}"

    @property
    def hours(self) -> Decimal:
        return self.items.aggregate(total=Sum("lesson__hours"))["total"] or Decimal("0")


class ModuleLesson(models.Model):
    module = models.ForeignKey(CurriculumModule, on_delete=models.CASCADE, related_name="items")
    lesson = models.ForeignKey(
        Lesson, verbose_name=_("mavzu"), on_delete=models.PROTECT, related_name="placements"
    )
    order = models.PositiveIntegerField(_("tartib"), default=0, db_index=True)

    class Meta:
        verbose_name = _("bo'limdagi mavzu")
        verbose_name_plural = _("bo'limdagi mavzular")
        ordering = ["order", "pk"]
        constraints = [
            models.UniqueConstraint(fields=["module", "lesson"], name="uniq_lesson_in_module")
        ]

    def __str__(self):
        return str(self.lesson)


class GroupLessonSkip(models.Model):
    """Guruhda o'tilmaydigan mavzu: reja umumiy, lekin aniq korxona uchun bir-ikki mavzu olib tashlanadi."""

    group = models.ForeignKey(
        "training.TrainingGroup", on_delete=models.CASCADE, related_name="lesson_skips"
    )
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="+")

    class Meta:
        verbose_name = _("guruhda o'tilmaydigan mavzu")
        verbose_name_plural = _("guruhda o'tilmaydigan mavzular")
        constraints = [
            models.UniqueConstraint(fields=["group", "lesson"], name="uniq_group_lesson_skip")
        ]

    def __str__(self):
        return f"{self.group} − {self.lesson}"
