"""Sertifikatlar reyestri.

Sertifikat ikki xil: o'quv (TrainingParticipation asosida) va uskuna (Inspection asosida).
Sertifikatdagi hamma matnlar `data` (JSON) maydonida saqlanadi: qoralama paytida muharrirda tahrirlanadi,
berilgandan keyin o'zgarmaydi. /verify/ sahifasi va PDF faqat shu ma'lumotdan chiziladi, shuning uchun
keyin xodim yoki uskuna kartasi o'zgarsa ham berilgan sertifikat o'zgarmaydi.
"""

import datetime as dt
import secrets

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel
from apps.core.storage import private_storage


def new_token() -> str:
    return secrets.token_urlsafe(16)  # 22 belgi, 128 bit


class CertificateSettings(TimeStampedModel):
    """Sertifikat blankasi uchun standart qiymatlar (singleton). Har sertifikatda muharrirda o'zgartirsa bo'ladi."""

    CACHE_KEY = "certificates:settings"

    class Orientation(models.TextChoices):
        PORTRAIT = "portrait", _("Kitob (A4 tik)")
        LANDSCAPE = "landscape", _("Albom (A4 yotiq)")

    number_format_training = models.CharField(
        _("o'quv sertifikati raqami formati"),
        max_length=60,
        default="{seq:06d}",
        help_text=_(
            "{prefix}, {year}, {seq} o'rniga qiymat qo'yiladi. Masalan: {seq:06d} → 000412; "
            "{prefix}-{year}-{seq:06d} → OQ-2026-000412"
        ),
    )
    prefix_training = models.CharField(_("o'quv prefiksi"), max_length=10, default="OQ")
    number_format_equipment = models.CharField(
        _("uskuna sertifikati raqami formati"), max_length=60, default="{prefix}-{year}-{seq:05d}"
    )
    prefix_equipment = models.CharField(_("uskuna prefiksi"), max_length=10, default="TX")

    institution_name = models.TextField(
        _("ta'lim muassasasi nomi"), blank=True, help_text=_("Sertifikat yuqorisida chiqadi.")
    )
    license_text = models.TextField(_("litsenziya / tasdiqnoma matni"), blank=True)
    country_text = models.CharField(
        _("yuqori qator"), max_length=120, blank=True, default="O‘ZBEKISTON RESPUBLIKASI"
    )
    title_text = models.TextField(
        _("sarlavha matni"),
        blank=True,
        default="MEHNATNI MUHOFAZA QILISH SOHASIDA O´QITILGANI VA BILIMLARI TEKSHIRILGANI TO´G´RISIDAGI",
    )
    curriculum_template = models.CharField(
        _("o'quv rejasi jumlasi"),
        max_length=200,
        blank=True,
        default="{hours} soat hajmida o´quv dasturini o’zlashtirdi va bilimi sinaldi",
        help_text=_("{hours} o'rniga kurs soati qo'yiladi."),
    )
    legal_text = models.TextField(
        _("huquqiy asos matni"), blank=True, help_text=_("QR kod yonida chiqadi.")
    )
    footer_text = models.TextField(_("pastki qator (manzil, telefon)"), blank=True)
    validity_text = models.CharField(
        _("amal qilish muddati matni"),
        max_length=120,
        blank=True,
        default="Uch yil davomida",
        help_text=_("Bo'sh bo'lsa sana bilan yoziladi."),
    )
    city_text = models.CharField(
        _("shahar (tuman)"),
        max_length=120,
        blank=True,
        default="Toshkent sh.",
        help_text=_("O'quv sertifikatining pastida, sana yonida chiqadi."),
    )
    equipment_title_text = models.TextField(
        _("uskuna sertifikati sarlavhasi"),
        blank=True,
        default="TEXNIK KO´RIK VA SINOVDAN O´TKAZILGANI TO´G´RISIDAGI",
    )

    chairman_position = models.CharField(
        _("komissiya raisi: lavozimi"),
        max_length=200,
        blank=True,
        default="Imtihon komissiyasi raisi",
    )
    chairman_name = models.CharField(_("komissiya raisi: F.I.Sh."), max_length=120, blank=True)
    head_position = models.CharField(
        _("muassasa rahbari: lavozimi"),
        max_length=200,
        blank=True,
        default="Ta'lim muassasasi rahbari",
    )
    head_name = models.CharField(_("muassasa rahbari: F.I.Sh."), max_length=120, blank=True)
    inspector_position = models.CharField(
        _("davlat inspektori: lavozimi"),
        max_length=200,
        blank=True,
        default="Davlat texnik inspektori",
    )
    inspector_name = models.CharField(_("davlat inspektori: F.I.Sh."), max_length=120, blank=True)

    emblem = models.ImageField(
        _("gerb rasmi"), upload_to="certificates/brand/", storage=private_storage, blank=True
    )
    background = models.ImageField(
        _("blanka foni"),
        upload_to="certificates/brand/",
        blank=True,
        storage=private_storage,
        help_text=_("Bo'sh bo'lsa standart naqshli ramka chiziladi."),
    )
    signature_image = models.ImageField(
        _("imzo rasmi"), upload_to="certificates/brand/", storage=private_storage, blank=True
    )
    stamp_image = models.ImageField(
        _("muhr rasmi"), upload_to="certificates/brand/", storage=private_storage, blank=True
    )
    orientation = models.CharField(
        _("sahifa"), max_length=10, choices=Orientation.choices, default=Orientation.PORTRAIT
    )

    abbreviate_person_name = models.BooleanField(
        _("tekshirish sahifasida ismni ham qisqartirish"),
        default=False,
        help_text=_('O\'chiq: "Karimov Aziz B.". Yoqilgan: "Karimov A. B."'),
    )
    show_pdf_download = models.BooleanField(
        _("tekshirish sahifasida sertifikatning o'zi va PDF yuklab olish"),
        default=True,
        help_text=_(
            'Yoqilgan: QR yoki raqam bilan tekshirganda sertifikat rasmi, "Yuklab olish" va '
            "\"PDF'ni ochish\" tugmalari chiqadi (bekor qilingan va to'xtatilganlarda chiqmaydi)."
        ),
    )

    class Meta:
        verbose_name = _("sertifikat sozlamalari")
        verbose_name_plural = _("sertifikat sozlamalari")

    def __str__(self):
        return str(_("Sertifikat sozlamalari"))

    def save(self, *args, **kwargs):
        self.pk = 1
        if self._state.adding:
            created = (
                CertificateSettings.objects.filter(pk=1)
                .values_list("created_at", flat=True)
                .first()
            )
            if created:
                self.created_at = created
                self._state.adding = False
        super().save(*args, **kwargs)
        cache.delete(self.CACHE_KEY)

    def delete(self, *args, **kwargs):
        raise ValidationError(_("Sozlamalarni o'chirib bo'lmaydi."))

    @classmethod
    def load(cls) -> "CertificateSettings":
        obj = cache.get(cls.CACHE_KEY)
        if obj is None:
            obj, _created = cls.objects.get_or_create(pk=1)
            cache.set(cls.CACHE_KEY, obj, 60 * 10)
        return obj


class CertificateNumberSequence(models.Model):
    kind = models.CharField(max_length=20)
    year = models.PositiveIntegerField(help_text="0: yil bo'yicha qayta boshlanmaydi")
    last_value = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["kind", "year"], name="uniq_cert_sequence")]

    def __str__(self):
        return f"{self.kind}/{self.year}: {self.last_value}"


class CertificateQuerySet(models.QuerySet):
    def issued(self):
        return self.exclude(status=Certificate.Status.DRAFT)

    def expiring(self, days: int = 30):
        today = timezone.localdate()
        return self.filter(
            status=Certificate.Status.ACTIVE,
            valid_until__gte=today,
            valid_until__lte=today + dt.timedelta(days=days),
        )


# Sertifikat dizayni (blanka). Berilgan sertifikat qaysi dizaynda chiqqan bo'lsa, shunda qoladi:
# data["design"] da saqlanadi. Eski (v1) sertifikatlar keyin ham eski ko'rinishda ochiladi va PDF'i
# qayta yaratilsa ham o'zgarmaydi. Yangi o'quv sertifikatlari CURRENT_DESIGN bilan chiqadi.
DESIGN_LEGACY = "v1"
CURRENT_DESIGN = "v2"


class Certificate(TimeStampedModel):
    class Kind(models.TextChoices):
        TRAINING = "training", _("O'quv sertifikati")
        EQUIPMENT = "equipment", _("Uskuna sertifikati")

    class Status(models.TextChoices):
        DRAFT = "draft", _("Qoralama")
        ACTIVE = "active", _("Amal qiladi")
        SUSPENDED = "suspended", _("To'xtatilgan")
        REVOKED = "revoked", _("Bekor qilingan")

    kind = models.CharField(_("turi"), max_length=20, choices=Kind.choices)
    participation = models.ForeignKey(
        "registry.TrainingParticipation",
        verbose_name=_("o'qish natijasi"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="certificates",
    )
    inspection = models.ForeignKey(
        "registry.Inspection",
        verbose_name=_("tekshiruv"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="certificates",
    )
    status = models.CharField(
        _("holati"), max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    status_reason = models.CharField(_("holat sababi"), max_length=300, blank=True)

    number = models.CharField(
        _("raqami"), max_length=40, unique=True, null=True, blank=True, editable=False
    )
    verify_token = models.CharField(
        max_length=43, unique=True, null=True, blank=True, editable=False
    )
    issued_at = models.DateField(_("berilgan sana"), null=True, blank=True)
    valid_until = models.DateField(_("amal qilish muddati"), null=True, blank=True)
    data = models.JSONField(_("sertifikat matnlari"), default=dict, blank=True)

    replaces = models.ForeignKey(
        "self",
        verbose_name=_("o'rniga berilgan"),
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="replaced_by",
        editable=False,
    )
    pdf_file = models.FileField(
        _("PDF"), upload_to="certificates/%Y/", blank=True, editable=False, storage=private_storage
    )
    pdf_sha256 = models.CharField(_("PDF SHA-256"), max_length=64, blank=True, editable=False)
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        editable=False,
    )
    verification_count = models.PositiveIntegerField(
        _("tekshirishlar soni"), default=0, editable=False
    )

    objects = CertificateQuerySet.as_manager()

    class Meta:
        verbose_name = _("sertifikat")
        verbose_name_plural = _("sertifikatlar")
        ordering = ["-issued_at", "-pk"]
        permissions = [
            ("issue_certificate", _("Sertifikat berish")),
            ("revoke_certificate", _("Sertifikatni bekor qilish yoki to'xtatish")),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(kind="training", inspection__isnull=True)
                    | Q(kind="equipment", participation__isnull=True)
                ),
                name="cert_source_matches_kind",
            ),
            models.UniqueConstraint(
                fields=["participation"],
                condition=Q(status="active"),
                name="one_active_cert_per_participation",
            ),
            models.UniqueConstraint(
                fields=["inspection"],
                condition=Q(status="active"),
                name="one_active_cert_per_inspection",
            ),
        ]
        indexes = [models.Index(fields=["valid_until", "status"])]

    def __str__(self):
        return self.number or str(_("Qoralama №{pk}")).format(pk=self.pk)

    # --- ko'rinadigan holat ---------------------------------------------------------------
    @property
    def is_expired(self) -> bool:
        return bool(self.valid_until and self.valid_until < timezone.localdate())

    @property
    def public_state(self) -> str:
        """Tekshirish sahifasidagi holat: valid / expired / suspended / revoked."""
        if self.status == self.Status.REVOKED:
            return "revoked"
        if self.status == self.Status.SUSPENDED:
            return "suspended"
        if self.is_expired:
            return "expired"
        return "valid"

    @property
    def is_draft(self) -> bool:
        return self.status == self.Status.DRAFT

    @property
    def design(self) -> str:
        """Blanka dizayni. Uskuna sertifikatining dizayni bitta (v1)."""
        if self.kind != self.Kind.TRAINING:
            return DESIGN_LEGACY
        return self.data.get("design") or CURRENT_DESIGN

    @property
    def holder_display(self) -> str:
        return self.data.get("holder_name") or self.data.get("organization", "")

    def get_verify_url(self) -> str:
        """QR ichidagi manzil: tilsiz, to'liq domen bilan."""
        return f"{settings.SITE_SCHEME}://{settings.SITE_DOMAIN}{reverse('verify_redirect', args=[self.verify_token])}"

    def get_absolute_url(self):
        return reverse("certificates:detail", args=[self.verify_token])

    @property
    def successor(self):
        return self.replaced_by.exclude(status=self.Status.DRAFT).order_by("-pk").first()


class CertificateStatusLog(models.Model):
    certificate = models.ForeignKey(
        Certificate, on_delete=models.CASCADE, related_name="status_logs"
    )
    from_status = models.CharField(max_length=20, choices=Certificate.Status.choices)
    to_status = models.CharField(max_length=20, choices=Certificate.Status.choices)
    reason = models.CharField(_("sabab"), max_length=300, blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("holat o'zgarishi")
        verbose_name_plural = _("holat tarixi")
        ordering = ["-changed_at", "-pk"]

    def __str__(self):
        return f"{self.certificate}: {self.from_status} → {self.to_status}"


class VerificationLog(models.Model):
    class Method(models.TextChoices):
        QR = "qr", _("QR / havola")
        MANUAL = "manual", _("Qo'lda")
        PDF = "pdf", _("PDF yuklab olish")
        TELEGRAM = "telegram", _("Telegram bot")

    class Device(models.TextChoices):
        MOBILE = "mobile", _("Telefon")
        TABLET = "tablet", _("Planshet")
        DESKTOP = "desktop", _("Kompyuter")
        BOT = "bot", _("Bot")

    certificate = models.ForeignKey(
        Certificate, on_delete=models.SET_NULL, null=True, blank=True, related_name="verifications"
    )
    method = models.CharField(_("usul"), max_length=10, choices=Method.choices)
    success = models.BooleanField(_("topildi"), default=False)
    ip_hash = models.CharField(max_length=64, blank=True, db_index=True)
    device_type = models.CharField(
        _("qurilma"), max_length=10, choices=Device.choices, default=Device.DESKTOP
    )
    created_at = models.DateTimeField(_("vaqti"), auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = _("tekshirish")
        verbose_name_plural = _("tekshirishlar jurnali")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_method_display()} · {self.created_at:%d.%m.%Y %H:%M}"
