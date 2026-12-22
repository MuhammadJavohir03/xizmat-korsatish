"""Arizalar (lead) va narx kalkulyatori sozlamalari.

Ariza saytdagi formadan, kalkulyatordan yoki admin'dan (telefon orqali kelgan mijoz) yaratiladi.
Holat o'zgarishlari `LeadStatusChange` jurnaliga avtomatik yoziladi.
Kelajakda ariza `registry.Organization` ga bog'lanadi (`converted`, `organization`).
"""

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.models import OrderedModel, TimeStampedModel

from .phone import format_phone


class Lead(TimeStampedModel):
    class Status(models.TextChoices):
        NEW = "new", _("Yangi")
        SEEN = "seen", _("Ko'rildi")
        CONTACTED = "contacted", _("Bog'lanildi")
        OFFER_SENT = "offer_sent", _("Taklif yuborildi")
        CONTRACT = "contract", _("Shartnoma")
        REJECTED = "rejected", _("Rad etildi")

    name = models.CharField(_("ism"), max_length=120)
    phone = models.CharField(_("telefon"), max_length=13, help_text=_("+998XXXXXXXXX"))
    organization_name = models.CharField(_("tashkilot"), max_length=200, blank=True)
    service = models.ForeignKey(
        "services.Service",
        verbose_name=_("qiziqish (xizmat)"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="leads",
    )
    course = models.ForeignKey(
        "training.Course",
        verbose_name=_("kurs"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="leads",
    )
    training_group = models.ForeignKey(
        "training.TrainingGroup",
        verbose_name=_("o'quv guruhi"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="leads",
    )
    equipment_count = models.PositiveIntegerField(_("uskunalar soni"), null=True, blank=True)
    people_count = models.PositiveIntegerField(_("xodimlar soni"), null=True, blank=True)
    workplaces_count = models.PositiveIntegerField(_("ish joylari soni"), null=True, blank=True)
    message = models.TextField(_("xabar"), blank=True)

    # Qayerdan keldi
    source_url = models.CharField(_("sahifa"), max_length=500, blank=True)
    language = models.CharField(_("til"), max_length=5, blank=True)
    utm_source = models.CharField("utm_source", max_length=120, blank=True)
    utm_medium = models.CharField("utm_medium", max_length=120, blank=True)
    utm_campaign = models.CharField("utm_campaign", max_length=120, blank=True)
    utm_term = models.CharField("utm_term", max_length=120, blank=True)
    utm_content = models.CharField("utm_content", max_length=120, blank=True)
    calculator_data = models.JSONField(_("kalkulyator hisobi"), default=dict, blank=True)

    consent = models.BooleanField(_("shaxsiy ma'lumotlarga rozilik"), default=False)
    ip_hash = models.CharField(_("IP xeshi"), max_length=64, blank=True, editable=False)
    user_agent = models.CharField(_("brauzer"), max_length=300, blank=True, editable=False)

    # Ish jarayoni
    status = models.CharField(
        _("holat"), max_length=12, choices=Status.choices, default=Status.NEW, db_index=True
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("mas'ul xodim"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_leads",
    )
    notified_telegram = models.BooleanField(_("Telegram'ga yuborildi"), default=False)
    notified_email = models.BooleanField(_("email yuborildi"), default=False)
    notify_error = models.TextField(_("xabarnoma xatosi"), blank=True)

    # Kelajak: ichki tizim (mijoz korxona, loyihalar)
    converted = models.BooleanField(_("mijozga aylandi"), default=False)
    converted_at = models.DateTimeField(_("mijozga aylangan sana"), null=True, blank=True)
    organization = models.ForeignKey(
        "registry.Organization",
        verbose_name=_("korxona (reyestrda)"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="leads",
    )

    class Meta:
        verbose_name = _("ariza")
        verbose_name_plural = _("arizalar")
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["created_at"])]

    def __str__(self):
        return f"#{self.pk} {self.name}"

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        instance._loaded_status = instance.__dict__.get("status")
        return instance

    def save(self, *args, **kwargs):
        """Holat o'zgarsa jurnalga yozadi. Kim o'zgartirgani `_changed_by` orqali beriladi (admin)."""
        old = getattr(self, "_loaded_status", None)
        if self.converted and not self.converted_at:
            self.converted_at = timezone.now()
        super().save(*args, **kwargs)
        if old is not None and old != self.status:
            LeadStatusChange.objects.create(
                lead=self,
                from_status=old,
                to_status=self.status,
                changed_by=getattr(self, "_changed_by", None),
            )
        self._loaded_status = self.status

    @property
    def phone_display(self) -> str:
        return format_phone(self.phone)

    @property
    def interest_label(self) -> str:
        parts = [str(x) for x in (self.service, self.course, self.training_group) if x]
        return " / ".join(parts)


class LeadNote(models.Model):
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="notes")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("muallif"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    text = models.TextField(_("izoh"))
    created_at = models.DateTimeField(_("sana"), auto_now_add=True)

    class Meta:
        verbose_name = _("izoh")
        verbose_name_plural = _("izohlar")
        ordering = ["created_at"]

    def __str__(self):
        return self.text[:60]


class LeadStatusChange(models.Model):
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="status_changes")
    from_status = models.CharField(_("avvalgi holat"), max_length=12, choices=Lead.Status.choices)
    to_status = models.CharField(_("yangi holat"), max_length=12, choices=Lead.Status.choices)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("kim"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    changed_at = models.DateTimeField(_("qachon"), auto_now_add=True)

    class Meta:
        verbose_name = _("holat o'zgarishi")
        verbose_name_plural = _("holat o'zgarishlari")
        ordering = ["changed_at"]

    def __str__(self):
        return f"{self.get_from_status_display()} → {self.get_to_status_display()}"


# --- Narx kalkulyatori ------------------------------------------------------------------------


class PriceRule(TimeStampedModel):
    """Xizmat narxini hisoblash qoidasi: birlik narxi × soni, pog'onali chegirma, ko'paytuvchilar."""

    class Unit(models.TextChoices):
        EQUIPMENT = "equipment", _("uskuna")
        PERSON = "person", _("xodim")
        WORKPLACE = "workplace", _("ish joyi")

    service = models.OneToOneField(
        "services.Service",
        verbose_name=_("xizmat"),
        on_delete=models.CASCADE,
        related_name="price_rule",
    )
    unit = models.CharField(_("hisob birligi"), max_length=10, choices=Unit.choices)
    base_price_per_unit = models.DecimalField(
        _("bir birlik narxi (so'm)"), max_digits=14, decimal_places=0
    )
    min_total = models.DecimalField(
        _("eng kam summa (so'm)"),
        max_digits=14,
        decimal_places=0,
        default=0,
        help_text=_("Hisob shundan kam chiqsa, shu summa olinadi."),
    )
    spread_percent = models.PositiveSmallIntegerField(
        _("oraliq (±%)"),
        default=10,
        help_text=_('Natija "dan–gacha" oraliq bo\'lib chiqadi: hisoblangan narx ± shu foiz.'),
    )
    max_quantity = models.PositiveIntegerField(
        _("eng ko'p soni"),
        default=500,
        help_text=_("Undan ko'p bo'lsa kalkulyator \"alohida kelishiladi\" deb ko'rsatadi."),
    )
    is_active = models.BooleanField(_("faol"), default=True)

    class Meta:
        verbose_name = _("narx qoidasi")
        verbose_name_plural = _("kalkulyator: narx qoidalari")
        ordering = ["service__order", "pk"]

    def __str__(self):
        return str(self.service)


class PriceTier(models.Model):
    """Pog'onali chegirma: soni `min_quantity` dan boshlab `discount_percent` chegirma."""

    rule = models.ForeignKey(PriceRule, on_delete=models.CASCADE, related_name="tiers")
    min_quantity = models.PositiveIntegerField(_("sonidan boshlab"))
    discount_percent = models.DecimalField(_("chegirma (%)"), max_digits=5, decimal_places=2)

    class Meta:
        verbose_name = _("chegirma pog'onasi")
        verbose_name_plural = _("chegirma pog'onalari")
        ordering = ["min_quantity"]
        constraints = [
            models.UniqueConstraint(fields=["rule", "min_quantity"], name="leads_tier_unique"),
            models.CheckConstraint(
                condition=models.Q(discount_percent__gte=0, discount_percent__lt=100),
                name="leads_tier_discount_range",
            ),
        ]

    def __str__(self):
        return f"≥ {self.min_quantity}: −{self.discount_percent}%"


class PriceModifier(OrderedModel):
    """Narxga ko'paytuvchi: murakkablik omili, uskuna turi yoki o'qish formati."""

    class Kind(models.TextChoices):
        FACTOR = "factor", _("omil (bir nechtasini tanlash mumkin)")
        EQUIPMENT_TYPE = "equipment_type", _("uskuna turi (bittasi)")
        FORMAT = "format", _("format (bittasi)")

    rule = models.ForeignKey(PriceRule, on_delete=models.CASCADE, related_name="modifiers")
    kind = models.CharField(_("turi"), max_length=16, choices=Kind.choices)
    name = models.CharField(_("nomi"), max_length=120)  # [T]
    multiplier = models.DecimalField(
        _("ko'paytuvchi"),
        max_digits=6,
        decimal_places=3,
        default=1,
        help_text=_("1.200 = narx 20% oshadi, 0.900 = 10% kamayadi."),
    )

    class Meta(OrderedModel.Meta):
        verbose_name = _("ko'paytuvchi")
        verbose_name_plural = _("ko'paytuvchilar")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(multiplier__gt=0), name="leads_modifier_positive"
            )
        ]

    def __str__(self):
        return f"{self.name} × {self.multiplier}"
