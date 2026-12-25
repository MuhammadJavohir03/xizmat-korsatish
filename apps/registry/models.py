"""Ichki reyestr: mijoz korxonalar, o'qitilgan xodimlar, uskunalar va tekshiruvlar.

Kelajakdagi ichki tizim (xodimlar, KPI, ish haqi) shu modellarga tayanadi: Inspection.inspector va
TrainingGroup bajarilgan ish sifatida hisoblanadi (docs/ROADMAP.md).
"""

from django.conf import settings
from django.core.validators import FileExtensionValidator, RegexValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from apps.core.crypto import EncryptedCharField, pii_hash
from apps.core.models import OrderedModel, TimeStampedModel
from apps.core.storage import private_storage

inn_validator = RegexValidator(r"^\d{9}$", _("STIR 9 ta raqamdan iborat bo'lishi kerak."))
pinfl_validator = RegexValidator(r"^\d{14}$", _("JShShIR 14 ta raqamdan iborat bo'lishi kerak."))


class Organization(TimeStampedModel):
    name = models.CharField(_("nomi"), max_length=255)
    inn = models.CharField(
        _("STIR"), max_length=9, unique=True, null=True, blank=True, validators=[inn_validator]
    )
    address = models.CharField(_("manzil"), max_length=300, blank=True)
    contact_person = models.CharField(_("mas'ul shaxs"), max_length=150, blank=True)
    phone = models.CharField(_("telefon"), max_length=30, blank=True)
    email = models.EmailField(_("email"), blank=True)
    notes = models.TextField(_("izoh"), blank=True)
    is_active = models.BooleanField(_("faol"), default=True)

    class Meta:
        verbose_name = _("korxona")
        verbose_name_plural = _("korxonalar (mijozlar)")
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.inn = self.inn or None  # bo'sh STIR unique cheklovga tushmasin
        super().save(*args, **kwargs)


class Person(TimeStampedModel):
    last_name = models.CharField(_("familiya"), max_length=80)
    first_name = models.CharField(_("ism"), max_length=80)
    middle_name = models.CharField(_("otasining ismi"), max_length=80, blank=True)
    birth_date = models.DateField(_("tug'ilgan sana"), null=True, blank=True)
    position = models.CharField(_("lavozimi"), max_length=200, blank=True)
    organization = models.ForeignKey(
        Organization,
        verbose_name=_("korxona"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="people",
    )
    passport = EncryptedCharField(_("pasport"), blank=True)
    pinfl = EncryptedCharField(_("JShShIR"), blank=True, validators=[pinfl_validator])
    passport_hash = models.CharField(max_length=64, blank=True, db_index=True, editable=False)
    pinfl_hash = models.CharField(max_length=64, blank=True, db_index=True, editable=False)

    class Meta:
        verbose_name = _("xodim (tinglovchi)")
        verbose_name_plural = _("xodimlar (tinglovchilar)")
        ordering = ["last_name", "first_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["pinfl_hash"], condition=~Q(pinfl_hash=""), name="uniq_person_pinfl"
            ),
        ]
        permissions = [("view_sensitive_person", _("Pasport va JShShIR'ni ko'rish"))]

    def __str__(self):
        return self.full_name

    def save(self, *args, **kwargs):
        self.pinfl_hash = pii_hash(self.pinfl)
        self.passport_hash = pii_hash(self.passport)
        super().save(*args, **kwargs)

    @property
    def full_name(self) -> str:
        return " ".join(p for p in (self.last_name, self.first_name, self.middle_name) if p)


class EquipmentType(OrderedModel):
    name = models.CharField(_("nomi"), max_length=120)  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("uskuna turi")
        verbose_name_plural = _("uskuna turlari")

    def __str__(self):
        return self.name


class Equipment(TimeStampedModel):
    organization = models.ForeignKey(
        Organization, verbose_name=_("korxona"), on_delete=models.PROTECT, related_name="equipment"
    )
    name = models.CharField(_("nomi"), max_length=200)
    equipment_type = models.ForeignKey(
        EquipmentType, verbose_name=_("turi"), on_delete=models.PROTECT, related_name="equipment"
    )
    serial_number = models.CharField(_("zavod raqami"), max_length=80)
    registration_number = models.CharField(_("ro'yxat raqami"), max_length=80, blank=True)
    inventory_number = models.CharField(_("inventar raqami"), max_length=80, blank=True)
    manufacturer = models.CharField(_("ishlab chiqaruvchi"), max_length=200, blank=True)
    manufacture_year = models.PositiveIntegerField(
        _("ishlab chiqarilgan yili"), null=True, blank=True
    )
    location = models.CharField(_("o'rnatilgan joyi"), max_length=300, blank=True)
    parameters = models.JSONField(
        _("parametrlar"),
        default=dict,
        blank=True,
        help_text=_('Masalan: {"bosim, MPa": "1,6", "hajm, m³": "10"}'),
    )
    is_active = models.BooleanField(_("foydalanishda"), default=True)

    class Meta:
        verbose_name = _("uskuna")
        verbose_name_plural = _("uskunalar")
        ordering = ["organization__name", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "serial_number"], name="uniq_equipment_serial"
            ),
        ]

    def __str__(self):
        return f"{self.name} (№{self.serial_number})"


class Inspection(TimeStampedModel):
    class Type(models.TextChoices):
        INITIAL = "initial", _("Birlamchi")
        PERIODIC = "periodic", _("Navbatdagi")
        EXTRA = "extra", _("Navbatdan tashqari")
        HYDRAULIC = "hydraulic", _("Gidravlik sinov")
        LOAD_TEST = "load_test", _("Statik va dinamik sinov")

    class Result(models.TextChoices):
        FIT = "fit", _("Yaroqli")
        CONDITIONAL = "conditional", _("Shartli yaroqli")
        UNFIT = "unfit", _("Yaroqsiz")

    equipment = models.ForeignKey(
        Equipment, verbose_name=_("uskuna"), on_delete=models.PROTECT, related_name="inspections"
    )
    date = models.DateField(_("tekshiruv sanasi"))
    inspector = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("inspektor"),
        on_delete=models.PROTECT,
        related_name="inspections",
        limit_choices_to={"is_inspector": True},
    )
    inspection_type = models.CharField(
        _("turi"), max_length=20, choices=Type.choices, default=Type.PERIODIC
    )
    result = models.CharField(_("natija"), max_length=20, choices=Result.choices)
    conditions = models.TextField(
        _("shartlar"), blank=True, help_text=_("Shartli yaroqli bo'lsa majburiy.")
    )
    notes = models.TextField(_("izoh"), blank=True)
    act_number = models.CharField(_("dalolatnoma raqami"), max_length=60, blank=True)
    next_inspection_date = models.DateField(_("keyingi tekshiruv"), null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        editable=False,
    )

    class Meta:
        verbose_name = _("tekshiruv")
        verbose_name_plural = _("tekshiruvlar")
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"{self.equipment} — {self.date:%d.%m.%Y}"

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.result == self.Result.CONDITIONAL and not self.conditions.strip():
            raise ValidationError({"conditions": _("Shartli yaroqli natijada shartlarni yozing.")})
        if self.next_inspection_date and self.date and self.next_inspection_date <= self.date:
            raise ValidationError(
                {
                    "next_inspection_date": _(
                        "Keyingi tekshiruv sanasi tekshiruvdan keyin bo'lishi kerak."
                    )
                }
            )

    @property
    def can_issue_certificate(self) -> bool:
        return self.result in (self.Result.FIT, self.Result.CONDITIONAL)


ATTACHMENT_EXTENSIONS = ["pdf", "jpg", "jpeg", "png", "webp", "doc", "docx", "xls", "xlsx"]


class InspectionAttachment(models.Model):
    inspection = models.ForeignKey(Inspection, on_delete=models.CASCADE, related_name="attachments")
    title = models.CharField(_("nomi"), max_length=200)
    # Tekshiruv hujjatlari ichki: ommaviy media'da emas, faqat admin orqali (huquq tekshirilib).
    file = models.FileField(
        _("fayl"),
        upload_to="inspections/%Y/",
        storage=private_storage,
        validators=[FileExtensionValidator(ATTACHMENT_EXTENSIONS)],
        help_text=_("PDF, rasm, Word yoki Excel."),
    )

    class Meta:
        verbose_name = _("ilova fayl")
        verbose_name_plural = _("ilova fayllar")

    def __str__(self):
        return self.title


class TrainingParticipation(TimeStampedModel):
    group = models.ForeignKey(
        "training.TrainingGroup",
        verbose_name=_("guruh"),
        on_delete=models.PROTECT,
        related_name="participations",
    )
    person = models.ForeignKey(
        Person,
        verbose_name=_("tinglovchi"),
        on_delete=models.PROTECT,
        related_name="participations",
    )
    position = models.CharField(
        _("lavozimi (o'qish paytida)"),
        max_length=200,
        blank=True,
        help_text=_("Bo'sh bo'lsa xodim kartasidagi lavozim."),
    )
    organization = models.ForeignKey(
        Organization,
        verbose_name=_("korxona (o'qish paytida)"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="participations",
    )
    exam_score = models.PositiveSmallIntegerField(_("imtihon bali"), null=True, blank=True)
    exam_date = models.DateField(_("imtihon sanasi"), null=True, blank=True)
    passed = models.BooleanField(_("imtihondan o'tdi"), default=False)

    class Meta:
        verbose_name = _("o'qish natijasi")
        verbose_name_plural = _("o'qish natijalari")
        ordering = ["group", "person__last_name"]
        constraints = [
            models.UniqueConstraint(fields=["group", "person"], name="uniq_participation")
        ]

    def __str__(self):
        return f"{self.person} — {self.group.code}"

    @property
    def effective_position(self) -> str:
        return self.position or self.person.position

    @property
    def effective_organization(self):
        return self.organization or self.person.organization


class ImportBatch(TimeStampedModel):
    class Status(models.TextChoices):
        PREVIEW = "preview", _("Ko'rib chiqilmoqda")
        IMPORTED = "imported", _("Import qilindi")
        FAILED = "failed", _("Xato")

    group = models.ForeignKey(
        "training.TrainingGroup", on_delete=models.CASCADE, related_name="imports"
    )
    # Fayl diskda saqlanmaydi (ichida pasport/JShShIR bo'lishi mumkin): faqat nomi va tahlil natijasi.
    # rows ichida hujjat raqamlari shifrlangan holda turadi.
    filename = models.CharField(_("fayl nomi"), max_length=255, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    status = models.CharField(
        _("holati"), max_length=10, choices=Status.choices, default=Status.PREVIEW
    )
    rows = models.JSONField(_("qatorlar"), default=list, blank=True)

    class Meta:
        verbose_name = _("Excel import")
        verbose_name_plural = _("Excel importlar")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.group.code} · {self.created_at:%d.%m.%Y %H:%M}"

    @property
    def has_errors(self) -> bool:
        return any(row.get("errors") for row in self.rows)
