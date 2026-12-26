"""Kurslar va o'quv guruhlari. Ommaviy kurs sahifalari d) bosqichida; S bosqichida sertifikat uchun asos."""

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.dates import add_months
from apps.core.models import ILLUSTRATION_CHOICES, OrderedModel, SeoMixin, TimeStampedModel


class Format(models.TextChoices):
    OFFLINE = "offline", _("O'quv markazida")
    ONLINE = "online", _("Onlayn")
    ONSITE = "onsite", _("Korxonaga chiqib")
    MIXED = "mixed", _("Aralash")


class CourseCategory(OrderedModel):
    slug_source = "name"

    name = models.CharField(_("nomi"), max_length=120)  # [T]
    slug = models.SlugField(_("manzil (slug)"), max_length=100, blank=True, db_index=True)  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("kurs toifasi")
        verbose_name_plural = _("kurs toifalari")

    def __str__(self):
        return self.name


class Course(SeoMixin, OrderedModel, TimeStampedModel):
    category = models.ForeignKey(
        CourseCategory,
        verbose_name=_("toifa"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="courses",
    )
    title = models.CharField(_("nomi"), max_length=250)  # [T]
    slug = models.SlugField(_("manzil (slug)"), max_length=100, blank=True, db_index=True)  # [T]
    certificate_title = models.CharField(
        _("sertifikatdagi dastur nomi"),
        max_length=400,
        blank=True,
        help_text=_("Sertifikatda \"o'quv dasturi\" qatorida chiqadi. Bo'sh bo'lsa kurs nomi."),
    )
    short_description = models.TextField(_("qisqa tavsif"), blank=True)  # [T]
    description = models.TextField(_("batafsil"), blank=True)  # [T] HTML
    program = models.TextField(
        _("dastur (modullar)"), blank=True, help_text=_("Har bir qator alohida modul.")
    )  # [T]
    audience = models.CharField(_("kimlar uchun"), max_length=200, blank=True)  # [T]
    hours = models.PositiveIntegerField(_("hajmi (soat)"), default=0)
    hours_managers = models.PositiveIntegerField(
        _("rahbarlar uchun (soat)"),
        null=True,
        blank=True,
        help_text=_("Rahbarlar uchun hajm boshqacha bo'lsa. Bo'sh bo'lsa bitta hajm ko'rsatiladi."),
    )
    issued_document = models.CharField(
        _("beriladigan hujjat"),
        max_length=200,
        blank=True,
        help_text=_("Masalan: sertifikat va bayonnomadan ko'chirma"),
    )  # [T]
    duration = models.CharField(
        _("davomiyligi"), max_length=60, blank=True, help_text=_("Masalan: 4–5 kun")
    )  # [T]
    certificate_validity_months = models.PositiveIntegerField(
        _("sertifikat amal qilish muddati (oy)"), default=36
    )
    price = models.DecimalField(_("narxi"), max_digits=14, decimal_places=0, null=True, blank=True)
    format = models.CharField(
        _("format"), max_length=10, choices=Format.choices, default=Format.OFFLINE
    )
    image = models.ImageField(_("rasm"), upload_to="courses/", blank=True)
    illustration = models.CharField(
        _("illyustratsiya"),
        max_length=40,
        choices=ILLUSTRATION_CHOICES,
        blank=True,
        default="classroom",
    )

    class Meta(OrderedModel.Meta):
        verbose_name = _("kurs")
        verbose_name_plural = _("kurslar")

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("training:detail", kwargs={"slug": self.slug})

    def public_groups(self):
        return TrainingGroup.objects.upcoming().filter(course=self)

    def valid_until_from(self, issued):
        return (
            add_months(issued, self.certificate_validity_months)
            if self.certificate_validity_months
            else None
        )


class TrainingGroupQuerySet(models.QuerySet):
    def upcoming(self):
        """Saytdagi "yaqin guruhlar": ochiq, tugamagan, faol kurs bo'yicha."""
        return (
            self.filter(
                is_public=True,
                course__is_active=True,
                status__in=["planned", "running"],
                end_date__gte=timezone.localdate(),
            )
            .select_related("course")
            .order_by("start_date", "code")
        )


class TrainingGroup(TimeStampedModel):
    class Status(models.TextChoices):
        PLANNED = "planned", _("Rejalashtirilgan")
        RUNNING = "running", _("O'qish ketmoqda")
        FINISHED = "finished", _("Tugagan")

    course = models.ForeignKey(
        Course, verbose_name=_("kurs"), on_delete=models.PROTECT, related_name="groups"
    )
    code = models.CharField(
        _("guruh kodi"), max_length=40, unique=True, help_text=_("Masalan: MM-2026-07")
    )
    start_date = models.DateField(_("boshlanishi"))
    end_date = models.DateField(_("tugashi"))
    location = models.CharField(_("o'tkaziladigan joy"), max_length=200, blank=True)  # [T]
    organization = models.ForeignKey(
        "registry.Organization",
        verbose_name=_("korxona (buyurtmachi)"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="training_groups",
        help_text=_("Korxonaga chiqib o'qitilsa: qaysi korxona uchun."),
    )
    trainer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("trener"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="training_groups",
        limit_choices_to={"is_staff": True, "is_active": True},
    )
    format = models.CharField(
        _("format"), max_length=10, choices=Format.choices, default=Format.OFFLINE
    )
    seats_total = models.PositiveIntegerField(_("o'rinlar soni"), default=20)
    seats_taken = models.PositiveIntegerField(_("band o'rinlar"), default=0)
    is_public = models.BooleanField(_("saytda ko'rsatilsin"), default=True)
    status = models.CharField(
        _("holati"), max_length=10, choices=Status.choices, default=Status.PLANNED
    )

    # Sertifikatdagi imzolar (guruh bo'yicha). Bo'sh bo'lsa sertifikat sozlamalaridagi qiymatlar olinadi.
    chairman_position = models.CharField(_("komissiya raisi: lavozimi"), max_length=200, blank=True)
    chairman_name = models.CharField(_("komissiya raisi: F.I.Sh."), max_length=120, blank=True)
    head_position = models.CharField(_("muassasa rahbari: lavozimi"), max_length=200, blank=True)
    head_name = models.CharField(_("muassasa rahbari: F.I.Sh."), max_length=120, blank=True)
    inspector_position = models.CharField(
        _("davlat inspektori: lavozimi"), max_length=200, blank=True
    )
    inspector_name = models.CharField(_("davlat inspektori: F.I.Sh."), max_length=120, blank=True)
    certificate_date = models.DateField(
        _("sertifikat berilgan sana"),
        null=True,
        blank=True,
        help_text=_("Bo'sh bo'lsa guruh tugagan sana."),
    )

    objects = TrainingGroupQuerySet.as_manager()

    class Meta:
        verbose_name = _("o'quv guruhi")
        verbose_name_plural = _("o'quv guruhlari")
        ordering = ["-start_date", "code"]

    def __str__(self):
        return f"{self.code} — {self.course}"

    @property
    def seats_free(self) -> int:
        return max(self.seats_total - self.seats_taken, 0)

    @property
    def is_full(self) -> bool:
        return self.seats_total > 0 and self.seats_free == 0
