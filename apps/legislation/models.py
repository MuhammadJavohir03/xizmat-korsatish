"""Qonunchilik: me'yoriy hujjatlar reyestri, jarimalar jadvali va rasmiy manbalar.

Hujjat raqami, sanasi va jarima miqdorlari faqat rasmiy manbadan (lex.uz) tekshirilib kiritiladi.
"""

from decimal import Decimal

from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.core.models import OrderedModel, SeoMixin, TimeStampedModel


class DocumentType(OrderedModel):
    name = models.CharField(_("nomi"), max_length=120)  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("hujjat turi")
        verbose_name_plural = _("hujjat turlari")

    def __str__(self):
        return self.name


class LegalCategory(OrderedModel):
    slug_source = "name"

    name = models.CharField(_("nomi"), max_length=120)  # [T]
    slug = models.SlugField(_("manzil (slug)"), max_length=100, blank=True, db_index=True)  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("qonunchilik bo'limi")
        verbose_name_plural = _("qonunchilik bo'limlari")

    def __str__(self):
        return self.name


class LegalDocumentQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)


class LegalDocument(SeoMixin, TimeStampedModel):
    doc_type = models.ForeignKey(
        DocumentType, verbose_name=_("turi"), on_delete=models.PROTECT, related_name="documents"
    )
    category = models.ForeignKey(
        LegalCategory,
        verbose_name=_("bo'lim"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="documents",
    )
    number = models.CharField(
        _("raqami"), max_length=60, blank=True, help_text=_("Masalan: O'RQ-57")
    )
    date = models.DateField(_("qabul qilingan sana"), null=True, blank=True)
    title = models.CharField(_("nomi"), max_length=500)  # [T]
    summary = models.TextField(_("qisqa izoh"), blank=True)  # [T]
    body = models.TextField(
        _("batafsil"), blank=True, help_text=_("Ichki sahifadagi matn: asosiy talablar, sharh.")
    )  # [T] HTML
    articles_count = models.PositiveIntegerField(_("moddalar soni"), null=True, blank=True)
    file = models.FileField(_("PDF fayl"), upload_to="legislation/", blank=True)
    official_url = models.URLField(_("rasmiy manba (lex.uz)"), blank=True, max_length=500)
    changed_at = models.DateField(
        _("oxirgi o'zgartirish sanasi"),
        null=True,
        blank=True,
        help_text=_("To'ldirilsa hujjat \"So'nggi o'zgarishlar\" ro'yxatida chiqadi."),
    )
    change_note = models.CharField(_("o'zgarish izohi"), max_length=300, blank=True)  # [T]
    is_active = models.BooleanField(_("faol"), default=True)

    objects = LegalDocumentQuerySet.as_manager()

    class Meta:
        verbose_name = _("me'yoriy hujjat")
        verbose_name_plural = _("me'yoriy hujjatlar")
        ordering = ["-date", "-pk"]

    def __str__(self):
        return f"{self.number} {self.title}".strip()

    def get_absolute_url(self):
        return reverse("legislation:detail", kwargs={"pk": self.pk})


class FineRule(OrderedModel):
    """Jarimalar jadvali qatori. So'm miqdori BHM'dan hisoblanadi (Sayt sozlamalari → BHM)."""

    violation = models.CharField(_("buzilish"), max_length=400)  # [T]
    subject = models.CharField(
        _("kimga"), max_length=120, blank=True, help_text=_("Masalan: mansabdor shaxslarga")
    )  # [T]
    bhm_min = models.DecimalField(_("BHM (dan)"), max_digits=6, decimal_places=1)
    bhm_max = models.DecimalField(
        _("BHM (gacha)"), max_digits=6, decimal_places=1, null=True, blank=True
    )
    basis = models.CharField(
        _("asos"), max_length=200, blank=True, help_text=_("Masalan: MJtK 91-modda")
    )
    document = models.ForeignKey(
        LegalDocument,
        verbose_name=_("hujjat"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="fines",
    )

    class Meta(OrderedModel.Meta):
        verbose_name = _("jarima")
        verbose_name_plural = _("jarimalar jadvali")

    def __str__(self):
        return self.violation

    def amounts(self, bhm: int) -> tuple[int, int | None]:
        low = int(self.bhm_min * Decimal(bhm))
        high = int(self.bhm_max * Decimal(bhm)) if self.bhm_max else None
        return low, high


class OfficialSource(OrderedModel):
    name = models.CharField(_("nomi"), max_length=200)  # [T]
    description = models.CharField(_("izoh"), max_length=300, blank=True)  # [T]
    url = models.URLField(_("havola"))

    class Meta(OrderedModel.Meta):
        verbose_name = _("rasmiy manba")
        verbose_name_plural = _("rasmiy manbalar")

    def __str__(self):
        return self.name
