"""Xizmatlar: to'rtta asosiy yo'nalish (is_primary) va qo'shimcha xizmatlar."""

from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.core.icons import icon_choices
from apps.core.models import ILLUSTRATION_CHOICES, OrderedModel, SeoMixin, TimeStampedModel


class ServiceCategory(OrderedModel):
    slug_source = "name"

    name = models.CharField(_("nomi"), max_length=120)  # [T]
    slug = models.SlugField(_("manzil (slug)"), max_length=100, blank=True, db_index=True)  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("xizmat toifasi")
        verbose_name_plural = _("xizmat toifalari")

    def __str__(self):
        return self.name


class ServiceQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)


class Service(SeoMixin, OrderedModel, TimeStampedModel):
    slug_source = ("short_title", "title")

    category = models.ForeignKey(
        ServiceCategory,
        verbose_name=_("toifa"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="services",
    )
    title = models.CharField(_("nomi"), max_length=200)  # [T]
    slug = models.SlugField(
        _("manzil (slug)"),
        max_length=100,
        blank=True,
        db_index=True,
        help_text=_("Bo'sh qoldirilsa nomidan avtomatik yaratiladi."),
    )  # [T]
    short_title = models.CharField(
        _("qisqa nomi"), max_length=80, blank=True, help_text=_("Menyu va kartochkalar uchun.")
    )  # [T]
    menu_hint = models.CharField(
        _("menyu izohi"),
        max_length=60,
        blank=True,
        help_text=_("Menyuda nom ostidagi qisqa izoh. Masalan: Idishlar, resiverlar, kolonnalar"),
    )  # [T]
    short_description = models.TextField(_("qisqa tavsif"), blank=True)  # [T]
    description = models.TextField(_("batafsil tavsif"), blank=True)  # [T] HTML
    objects_title = models.CharField(
        _("ro'yxat sarlavhasi"),
        max_length=100,
        blank=True,
        help_text=_(
            "Bo'sh bo'lsa: \"Nimalar tekshiriladi\". O'qitishda masalan: \"Kimlar o'qitiladi\"."
        ),
    )  # [T]
    objects_text = models.TextField(
        _("nimalar tekshiriladi"), blank=True, help_text=_("Har bir qator alohida band bo'ladi.")
    )  # [T]
    deliverables_text = models.TextField(
        _("siz nima olasiz"),
        blank=True,
        help_text=_("Beriladigan hujjatlar. Har bir qator alohida band."),
    )  # [T]
    risks_text = models.TextField(
        _("talab bajarilmasa"),
        blank=True,
        help_text=_(
            "Oqibatlar: jarima, foydalanishni to'xtatish va h.k. Faqat rasmiy manbadan tekshirilgan ma'lumot."
        ),
    )  # [T]
    audience = models.CharField(_("kimlar uchun"), max_length=200, blank=True)  # [T]
    frequency = models.CharField(
        _("davriyligi"), max_length=120, blank=True, help_text=_("Masalan: yiliga 1 marta")
    )  # [T]
    duration = models.CharField(
        _("muddati"), max_length=120, blank=True, help_text=_("Masalan: 1–3 ish kuni")
    )  # [T]
    result = models.CharField(
        _("natija"), max_length=200, blank=True, help_text=_("Masalan: dalolatnoma va sertifikat")
    )  # [T]

    icon = models.CharField(_("ikonka"), max_length=40, choices=icon_choices, blank=True)
    image = models.ImageField(_("rasm"), upload_to="services/", blank=True)
    illustration = models.CharField(
        _("illyustratsiya"), max_length=40, choices=ILLUSTRATION_CHOICES, blank=True
    )
    price_from = models.DecimalField(
        _("narxi (dan)"),
        max_digits=14,
        decimal_places=0,
        null=True,
        blank=True,
        help_text=_("so'mda. Bo'sh bo'lsa \"Kelishiladi\"."),
    )
    price_unit = models.CharField(
        _("narx birligi"), max_length=60, blank=True, help_text=_("uskuna uchun, kishi uchun...")
    )  # [T]
    is_primary = models.BooleanField(
        _("asosiy yo'nalish"),
        default=False,
        help_text=_("Bosh sahifada va menyuda katta kartochka bo'lib chiqadi."),
    )
    show_factors = models.BooleanField(
        _("o'lchanadigan omillarni ko'rsatish"),
        default=False,
        help_text=_("Attestatsiya xizmati sahifasi uchun."),
    )
    industries = models.ManyToManyField(
        "industries.Industry", verbose_name=_("sohalar"), blank=True, related_name="services"
    )

    objects = ServiceQuerySet.as_manager()

    class Meta(OrderedModel.Meta):
        verbose_name = _("xizmat")
        verbose_name_plural = _("xizmatlar")

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("services:detail", kwargs={"slug": self.slug})

    @property
    def menu_title(self):
        return self.short_title or self.title

    @staticmethod
    def _lines(text: str) -> list[str]:
        return [line.strip(" -•\t") for line in text.splitlines() if line.strip(" -•\t")]

    @property
    def object_lines(self) -> list[str]:
        return self._lines(self.objects_text)

    @property
    def deliverable_lines(self) -> list[str]:
        return self._lines(self.deliverables_text)

    @property
    def risk_lines(self) -> list[str]:
        return self._lines(self.risks_text)


class ServiceStep(OrderedModel):
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="steps")
    title = models.CharField(_("sarlavha"), max_length=200)  # [T]
    text = models.TextField(_("matn"), blank=True)  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("ish bosqichi")
        verbose_name_plural = _("ish bosqichlari")

    def __str__(self):
        return self.title


class ServiceDocument(OrderedModel):
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(_("hujjat"), max_length=300)  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("kerakli hujjat")
        verbose_name_plural = _("kerakli hujjatlar")

    def __str__(self):
        return self.title


class ServiceLegalBasis(OrderedModel):
    """Qonunchilik asosi: normativ hujjat nomi va rasmiy matnga havola (lex.uz)."""

    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="legal_refs")
    title = models.CharField(_("hujjat nomi"), max_length=400)  # [T]
    note = models.CharField(_("izoh"), max_length=300, blank=True)  # [T]
    url = models.URLField(_("havola"), blank=True, max_length=500)

    class Meta(OrderedModel.Meta):
        verbose_name = _("qonunchilik asosi")
        verbose_name_plural = _("qonunchilik asosi")

    def __str__(self):
        return self.title


class ServiceFAQ(OrderedModel):
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="faqs")
    question = models.CharField(_("savol"), max_length=300)  # [T]
    answer = models.TextField(_("javob"))  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("savol-javob")
        verbose_name_plural = _("savol-javoblar")

    def __str__(self):
        return self.question


class MeasuredFactor(OrderedModel):
    """Attestatsiyada o'lchanadigan omillar (shovqin, yoritilganlik...). Kalkulyatorda ham ishlatiladi."""

    name = models.CharField(_("nomi"), max_length=120)  # [T]
    icon = models.CharField(_("ikonka"), max_length=40, choices=icon_choices, blank=True)
    description = models.TextField(_("izoh"), blank=True)  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("o'lchanadigan omil")
        verbose_name_plural = _("o'lchanadigan omillar")

    def __str__(self):
        return self.name
