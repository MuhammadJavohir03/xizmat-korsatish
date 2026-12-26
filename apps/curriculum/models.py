"""O'quv materiallari: korxonaga chiqib dars o'tish uchun oldindan tayyorlanadigan o'quv rejalar.

Tuzilma (mozaika):
    Lesson (mavzu, kutubxonada)  →  LessonMedia (kartochka: matn, esda tuting, rasm, video, fayl)
                                 →  Question (test savoli), Tag (soha, kimga)
    O'quv reja: CurriculumModule (bo'lim)  →  ModuleLesson  →  Lesson
        bo'lim kursga (umumiy reja) yoki guruhga (shu guruhning o'z rejasi) tegishli.

Mavzular kutubxonada turadi: bitta mavzu bir nechta rejaga kiradi (masalan, "Birinchi yordam").
Har bir kartochka dars rejimida bitta slayd bo'ladi.
Hamma fayllar yopiq papkada (PRIVATE_MEDIA_ROOT): ommaga berilmaydi, faqat admin orqali huquq bilan.
Materiallar ichki, shuning uchun tarjima (uz/oz/ru) qilinmaydi.
"""

import re
import secrets
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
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


class Tag(models.Model):
    """Mavzu tegi: kutubxonada qidirish va avtomatik reja tuzish uchun."""

    class Kind(models.TextChoices):
        FIELD = "field", _("Soha")
        AUDIENCE = "audience", _("Kimga")

    name = models.CharField(_("nomi"), max_length=80)
    kind = models.CharField(_("turi"), max_length=10, choices=Kind.choices, default=Kind.FIELD)

    class Meta:
        verbose_name = _("teg")
        verbose_name_plural = _("teglar")
        ordering = ["kind", "name"]
        constraints = [models.UniqueConstraint(fields=["kind", "name"], name="uniq_tag")]

    def __str__(self):
        return self.name


class Lesson(TimeStampedModel):
    """Mavzu (dars): kutubxonadagi bitta material. Bir nechta o'quv rejaga kirishi mumkin."""

    # Tayyorlik: mavzuda kamida shuncha test savoli bo'lsin.
    MIN_QUESTIONS = 3

    title = models.CharField(_("mavzu nomi"), max_length=250)
    summary = models.TextField(
        _("qisqacha"), blank=True, help_text=_("Reja ko'rinishida mavzu nomi tagida chiqadi.")
    )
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
    tags = models.ManyToManyField(Tag, verbose_name=_("teglar"), blank=True, related_name="lessons")
    is_active = models.BooleanField(_("faol"), default=True)

    class Meta:
        verbose_name = _("mavzu")
        verbose_name_plural = _("mavzular (kutubxona)")
        ordering = ["title", "pk"]

    def __str__(self):
        return self.title


def readiness(lesson, kinds=None, questions=None) -> dict:
    """Mavzu tayyorligi: matn, rasm, video va test savollari bormi.

    kinds/questions oldindan hisoblangan bo'lsa (ro'yxatlarda) qayta so'rov qilinmaydi.
    """
    if kinds is None:
        kinds = set(lesson.media.values_list("kind", flat=True))
    if questions is None:
        questions = lesson.questions.filter(is_active=True).count()
    K = LessonMedia.Kind
    items = {
        "text": bool(kinds & {K.TEXT, K.NOTE}),
        "image": K.IMAGE in kinds,
        "video": bool(kinds & {K.VIDEO, K.YOUTUBE, K.LOCAL}),
        "questions": questions >= Lesson.MIN_QUESTIONS,
    }
    return {
        **items,
        "question_count": questions,
        "min_questions": Lesson.MIN_QUESTIONS,
        "score": sum(items.values()),
        "ready": items["text"] and items["questions"],
    }


class LessonMedia(models.Model):
    """Mavzu kartochkasi. Dars rejimida har kartochka — bitta slayd, PDF'da — bitta blok."""

    class Kind(models.TextChoices):
        TEXT = "text", _("Matn")
        NOTE = "note", _("Esda tuting")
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

    TEXT_KINDS = (Kind.TEXT, Kind.NOTE)

    lesson = models.ForeignKey(
        Lesson, verbose_name=_("mavzu"), on_delete=models.CASCADE, related_name="media"
    )
    kind = models.CharField(_("turi"), max_length=10, choices=Kind.choices, default=Kind.TEXT)
    title = models.CharField(_("sarlavha"), max_length=250, blank=True)
    body = models.TextField(_("matn"), blank=True)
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
        verbose_name = _("kartochka")
        verbose_name_plural = _("kartochkalar")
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
        if self.kind in self.TEXT_KINDS:
            if not (self.body or "").strip():
                raise ValidationError({"body": _("Matnni yozing.")})
            return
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
    """O'quv rejaning bo'limi: kursning umumiy rejasida yoki guruhning o'z rejasida."""

    course = models.ForeignKey(
        "training.Course",
        verbose_name=_("o'quv reja (kurs)"),
        on_delete=models.CASCADE,
        related_name="curriculum_modules",
        null=True,
        blank=True,
    )
    group = models.ForeignKey(
        "training.TrainingGroup",
        verbose_name=_("guruh"),
        on_delete=models.CASCADE,
        related_name="plan_modules",
        null=True,
        blank=True,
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
        ordering = ["order", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(course__isnull=False, group__isnull=True)
                | models.Q(course__isnull=True, group__isnull=False),
                name="module_course_or_group",
            )
        ]

    def __str__(self):
        return f"{self.group or self.course} · {self.title}"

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


# --- Test (telefon orqali QR bilan) ----------------------------------------------------------
def new_token() -> str:
    return secrets.token_urlsafe(6)


def new_key() -> str:
    return secrets.token_urlsafe(16)


class Question(TimeStampedModel):
    """Mavzuga biriktirilgan test savoli. Guruh testida o'quv rejadagi mavzularning savollaridan olinadi
    (guruhda o'tilmaydigan mavzular savollari tushmaydi)."""

    lesson = models.ForeignKey(
        Lesson,
        verbose_name=_("mavzu"),
        on_delete=models.CASCADE,
        related_name="questions",
    )
    text = models.TextField(_("savol"))
    image = models.ImageField(
        _("rasm"), storage=private_storage, upload_to="curriculum/test/%Y/%m/", blank=True
    )
    is_active = models.BooleanField(_("faol"), default=True)
    order = models.PositiveIntegerField(_("tartib"), default=0)

    class Meta:
        verbose_name = _("test savoli")
        verbose_name_plural = _("test savollari")
        ordering = ["lesson", "order", "pk"]

    def __str__(self):
        return self.text if len(self.text) <= 90 else self.text[:87] + "..."


class Choice(models.Model):
    question = models.ForeignKey(
        Question, verbose_name=_("savol"), on_delete=models.CASCADE, related_name="choices"
    )
    text = models.CharField(_("javob varianti"), max_length=500)
    is_correct = models.BooleanField(_("to'g'ri"), default=False)
    order = models.PositiveIntegerField(_("tartib"), default=0)

    class Meta:
        verbose_name = _("javob varianti")
        verbose_name_plural = _("javob variantlari")
        ordering = ["order", "pk"]

    def __str__(self):
        return self.text


class Exam(TimeStampedModel):
    """Guruh uchun test: trener ekranga QR chiqaradi, tinglovchilar telefonda yechadi."""

    class Status(models.TextChoices):
        DRAFT = "draft", _("Boshlanmagan")
        OPEN = "open", _("Ochiq (yechilmoqda)")
        CLOSED = "closed", _("Yakunlangan")

    group = models.ForeignKey(
        "training.TrainingGroup",
        verbose_name=_("guruh"),
        on_delete=models.CASCADE,
        related_name="exams",
    )
    title = models.CharField(_("nomi"), max_length=200, default=_("Yakuniy test"))
    question_count = models.PositiveSmallIntegerField(
        _("savollar soni"),
        default=20,
        help_text=_("Bazadan shuncha savol tasodifiy olinadi. 0 — hammasi."),
    )
    pass_percent = models.PositiveSmallIntegerField(
        _("o'tish bali (%)"), default=70, validators=[MaxValueValidator(100)]
    )
    duration_minutes = models.PositiveSmallIntegerField(
        _("vaqt (daqiqa)"), default=30, help_text=_("0 — vaqt cheklanmaydi.")
    )
    shuffle = models.BooleanField(
        _("aralashtirish"),
        default=True,
        help_text=_(
            "Har kimga savollar va javoblar boshqa tartibda chiqadi (ko'chirishga qarshi)."
        ),
    )
    show_answers = models.BooleanField(_("oxirida to'g'ri javoblarni ko'rsatish"), default=False)
    status = models.CharField(
        _("holati"), max_length=10, choices=Status.choices, default=Status.DRAFT
    )
    token = models.CharField(max_length=16, unique=True, default=new_token, editable=False)
    opened_at = models.DateTimeField(_("ochilgan"), null=True, blank=True, editable=False)
    closed_at = models.DateTimeField(_("yopilgan"), null=True, blank=True, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("tuzgan"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="+",
    )

    class Meta:
        verbose_name = _("test")
        verbose_name_plural = _("testlar")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.group.code} — {self.title}"


class ExamAttempt(models.Model):
    exam = models.ForeignKey(
        Exam, verbose_name=_("test"), on_delete=models.CASCADE, related_name="attempts"
    )
    participation = models.ForeignKey(
        "registry.TrainingParticipation",
        verbose_name=_("tinglovchi"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="exam_attempts",
    )
    name = models.CharField(_("F.I.Sh."), max_length=250)
    key = models.CharField(max_length=32, unique=True, default=new_key, editable=False)
    question_ids = models.JSONField(default=list)
    choice_order = models.JSONField(default=dict)
    answers = models.JSONField(default=dict)
    started_at = models.DateTimeField(_("boshlagan"), auto_now_add=True)
    finished_at = models.DateTimeField(_("tugatgan"), null=True, blank=True)
    correct = models.PositiveSmallIntegerField(_("to'g'ri javoblar"), default=0)
    total = models.PositiveSmallIntegerField(_("savollar"), default=0)
    score = models.PositiveSmallIntegerField(_("ball (%)"), null=True, blank=True)
    passed = models.BooleanField(_("o'tdi"), default=False)

    class Meta:
        verbose_name = _("test natijasi")
        verbose_name_plural = _("test natijalari")
        ordering = ["name", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["exam", "participation"],
                condition=models.Q(participation__isnull=False),
                name="uniq_exam_attempt",
            )
        ]

    def __str__(self):
        return f"{self.name} — {self.exam}"

    @property
    def deadline(self):
        if not self.exam.duration_minutes:
            return None
        return self.started_at + timedelta(minutes=self.exam.duration_minutes)


# --- Davomat ---------------------------------------------------------------------------------
class Attendance(models.Model):
    """Tinglovchi shu kuni darsda bo'lgan. Yozuv yo'q bo'lsa — kelmagan (yoki hali belgilanmagan)."""

    group = models.ForeignKey(
        "training.TrainingGroup",
        verbose_name=_("guruh"),
        on_delete=models.CASCADE,
        related_name="attendance",
    )
    participation = models.ForeignKey(
        "registry.TrainingParticipation",
        verbose_name=_("tinglovchi"),
        on_delete=models.CASCADE,
        related_name="attendance",
    )
    date = models.DateField(_("sana"))

    class Meta:
        verbose_name = _("davomat")
        verbose_name_plural = _("davomat")
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(fields=["participation", "date"], name="uniq_attendance_day")
        ]

    def __str__(self):
        return f"{self.participation} — {self.date:%d.%m.%Y}"
