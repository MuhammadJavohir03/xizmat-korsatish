"""Sayt sozlamalari va umumiy kontent.

`[T]` belgili maydonlar modeltranslation orqali uch tilda saqlanadi: apps/core/translation.py.
Bo'sh "oz" maydonlari saqlashda "uz" matnidan avtomatik kirillga o'giriladi (apps/core/i18n.py).
"""

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

ILLUSTRATION_CHOICES = [
    ("inspector-column", _("Inspektor va kolonna")),
    ("pressure-vessel", _("Bosim idishi va manometr")),
    ("boiler", _("Qozon")),
    ("crane", _("Yuk ko'tarish krani")),
    ("classroom", _("O'quv xonasi")),
    ("certificate-qr", _("QR kodli sertifikat")),
    ("factory", _("Zavod")),
    ("team", _("Jamoa")),
    ("gauge-dial", _("O'lchov shkalasi")),
    ("document-audit", _("Hujjatlar auditi")),
    ("qualification", _("Malaka oshirish")),
]


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(_("yaratilgan"), auto_now_add=True)
    updated_at = models.DateTimeField(_("o'zgartirilgan"), auto_now=True)

    class Meta:
        abstract = True


class SeoMixin(models.Model):
    meta_title = models.CharField(_("SEO sarlavha"), max_length=160, blank=True)  # [T]
    meta_description = models.CharField(_("SEO tavsif"), max_length=300, blank=True)  # [T]
    og_image = models.ImageField(_("OpenGraph rasmi"), upload_to="og/", blank=True)

    class Meta:
        abstract = True


class OrderedModel(models.Model):
    order = models.PositiveIntegerField(_("tartib"), default=0, db_index=True)
    is_active = models.BooleanField(_("faol"), default=True)

    class Meta:
        abstract = True
        ordering = ["order", "pk"]


# --- Sayt sozlamalari (singleton) ------------------------------------------------------


class SiteSettings(TimeStampedModel):
    CACHE_KEY = "core:site_settings"

    name = models.CharField(_("kompaniya nomi"), max_length=200)  # [T]
    legal_name = models.CharField(
        _("rasmiy nomi"), max_length=255, blank=True, help_text=_('Masalan: "…" MChJ')
    )
    tagline = models.CharField(_("qisqa shior"), max_length=200, blank=True)  # [T]
    inn = models.CharField(_("STIR"), max_length=9, blank=True)
    logo = models.FileField(
        _("logotip"),
        upload_to="brand/",
        blank=True,
        help_text=_("SVG yoki PNG. Bo'sh bo'lsa standart belgi."),
    )

    phone = models.CharField(_("telefon"), max_length=30, blank=True)
    phone_secondary = models.CharField(_("qo'shimcha telefon"), max_length=30, blank=True)
    email = models.EmailField(_("email"), blank=True)
    telegram = models.URLField(_("Telegram havolasi"), blank=True)
    whatsapp = models.URLField(_("WhatsApp havolasi"), blank=True)
    instagram = models.URLField(_("Instagram"), blank=True)
    facebook = models.URLField(_("Facebook"), blank=True)
    youtube = models.URLField(_("YouTube"), blank=True)
    address = models.CharField(_("manzil"), max_length=300, blank=True)  # [T]
    work_hours = models.CharField(_("ish vaqti"), max_length=120, blank=True)  # [T]
    map_embed_url = models.URLField(
        _("xarita (embed) havolasi"),
        blank=True,
        max_length=1000,
        help_text=_("Yandex yoki Google xaritaning iframe src manzili."),
    )
    map_link = models.URLField(_("xaritada ochish havolasi"), blank=True, max_length=1000)
    accreditation = models.CharField(
        _("ishonch belgisi"),
        max_length=200,
        blank=True,
        help_text=_("Saytning yuqori qismida ko'rinadi. Masalan: ruxsatnoma raqami."),
    )  # [T]

    stat_years = models.PositiveIntegerField(_("tajriba (yil)"), default=0)
    stat_equipment = models.PositiveIntegerField(_("tekshirilgan uskunalar"), default=0)
    stat_people = models.PositiveIntegerField(_("o'qitilgan xodimlar"), default=0)
    stat_certificates = models.PositiveIntegerField(_("berilgan sertifikatlar"), default=0)
    stat_regions = models.PositiveIntegerField(_("hududlar"), default=0)
    bhm_amount = models.PositiveIntegerField(
        _("bazaviy hisoblash miqdori (BHM), so'm"),
        default=0,
        help_text=_("0 bo'lsa jarimalar faqat BHM'da ko'rsatiladi."),
    )

    seo_title = models.CharField(_("SEO sarlavha (standart)"), max_length=160, blank=True)  # [T]
    seo_description = models.CharField(
        _("SEO tavsif (standart)"), max_length=300, blank=True
    )  # [T]
    og_image = models.ImageField(_("OpenGraph rasmi (standart)"), upload_to="og/", blank=True)
    yandex_metrika_id = models.CharField(
        _("Yandex Metrika hisoblagich raqami"),
        max_length=12,
        blank=True,
        validators=[RegexValidator(r"^\d{6,12}$", _("Faqat raqamlar, masalan 98765432."))],
        help_text=_(
            "metrika.yandex.uz dagi hisoblagich raqami. Bo'sh bo'lsa Metrika o'chiq. "
            "Saytdan ariza yuborilsa \"lead\" maqsadi (goal) yoziladi."
        ),
    )

    class Meta:
        verbose_name = _("sayt sozlamalari")
        verbose_name_plural = _("sayt sozlamalari")

    def __str__(self):
        return str(_("Sayt sozlamalari"))

    def save(self, *args, **kwargs):
        self.pk = 1
        if self._state.adding:
            # Yangi obyekt bilan saqlansa ham yagona yozuv yangilanadi, yaratilgan vaqti saqlanadi.
            created = SiteSettings.objects.filter(pk=1).values_list("created_at", flat=True).first()
            if created:
                self.created_at = created
                self._state.adding = False
        super().save(*args, **kwargs)
        cache.delete(self.CACHE_KEY)

    def delete(self, *args, **kwargs):
        raise ValidationError(_("Sayt sozlamalarini o'chirib bo'lmaydi."))

    @classmethod
    def load(cls) -> "SiteSettings":
        obj = cache.get(cls.CACHE_KEY)
        if obj is None:
            obj, _created = cls.objects.get_or_create(
                pk=1, defaults={"name": "Kompaniya nomi", "name_uz": "Kompaniya nomi"}
            )
            cache.set(cls.CACHE_KEY, obj, 60 * 60)
        return obj

    @property
    def phone_href(self) -> str:
        return "".join(ch for ch in self.phone if ch.isdigit() or ch == "+")

    @property
    def stats(self):
        """Bosh sahifa va "Biz haqimizda" uchun: (qiymat, qo'shimcha, izoh). Nol qiymatlar chiqmaydi."""
        items = [
            (self.stat_years, "+", _("yillik tajriba")),
            (self.stat_equipment, "+", _("tekshirilgan uskuna")),
            (self.stat_people, "+", _("o'qitilgan xodim")),
            (self.stat_certificates, "+", _("berilgan sertifikat")),
            (self.stat_regions, "", _("hududda ishlaymiz")),
        ]
        return [(f"{v:,}".replace(",", " "), s, label) for v, s, label in items if v]


# --- Bosh sahifa bloklari ----------------------------------------------------------------


class HomeSection(models.Model):
    """Bosh sahifadagi bloklar matni va rasmi. Bloklar tartibi dizaynda belgilangan."""

    class Key(models.TextChoices):
        HERO = "hero", _("Hero (birinchi ekran)")
        DIRECTIONS = "directions", _("Yo'nalishlar")
        PROCESS = "process", _("Ish qanday o'tadi")
        PERMITS = "permits", _("Ruxsatnomalar")
        VERIFY = "verify", _("Sertifikatni tekshirish")
        INDUSTRIES = "industries", _("Sohalar")
        ADVANTAGES = "advantages", _("Afzalliklar")
        GROUPS = "groups", _("Yaqin o'quv guruhlari")
        TESTIMONIALS = "testimonials", _("Mijozlar fikrlari")
        FAQ = "faq", _("Savol-javob")

    key = models.CharField(_("blok"), max_length=20, choices=Key.choices, unique=True)
    kicker = models.CharField(_("ustki yozuv"), max_length=80, blank=True)  # [T]
    title = models.CharField(_("sarlavha"), max_length=200)  # [T]
    subtitle = models.TextField(_("izoh"), blank=True)  # [T]
    image = models.ImageField(
        _("rasm"),
        upload_to="home/",
        blank=True,
        help_text=_("Bo'sh bo'lsa illyustratsiya ko'rsatiladi."),
    )
    illustration = models.CharField(
        _("illyustratsiya"), max_length=40, choices=ILLUSTRATION_CHOICES, blank=True
    )
    is_active = models.BooleanField(_("ko'rsatilsin"), default=True)

    class Meta:
        verbose_name = _("bosh sahifa bloki")
        verbose_name_plural = _("bosh sahifa bloklari")
        ordering = ["key"]

    def __str__(self):
        return self.get_key_display()


class Feature(OrderedModel):
    """Qisqa kartochkalar: afzalliklar, ish jarayoni qadamlari, kafolatlar, jamoa guruhlari."""

    class Group(models.TextChoices):
        PROCESS = "process", _("Ish jarayoni qadami")
        ADVANTAGE = "advantage", _("Afzallik")
        GUARANTEE = "guarantee", _("Kafolat")
        TEAM = "team", _("Jamoa guruhi")

    group = models.CharField(_("guruh"), max_length=20, choices=Group.choices, db_index=True)
    icon = models.CharField(
        _("ikonka"), max_length=40, blank=True, help_text=_("Lucide nomi: gauge, shield-check...")
    )
    metric = models.CharField(
        _("ko'rsatkich"), max_length=40, blank=True, help_text=_("Masalan: 99,8% yoki 12 kishi")
    )  # [T]
    title = models.CharField(_("sarlavha"), max_length=200)  # [T]
    text = models.TextField(_("matn"), blank=True)  # [T]
    duration = models.CharField(
        _("davomiyligi"), max_length=60, blank=True, help_text=_("Jarayon qadami uchun: 1–2 kun")
    )  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("kartochka")
        verbose_name_plural = _("kartochkalar (afzallik, jarayon, kafolat, jamoa)")

    def __str__(self):
        return f"{self.get_group_display()}: {self.title}"


# --- Statik sahifalar -------------------------------------------------------------------


class StaticPage(SeoMixin, TimeStampedModel):
    class Kind(models.TextChoices):
        ABOUT = "about", _("Biz haqimizda")
        PRIVACY = "privacy", _("Maxfiylik siyosati")
        TERMS = "terms", _("Foydalanish shartlari")
        OFFER = "offer", _("Ommaviy oferta")

    kind = models.CharField(_("sahifa"), max_length=20, choices=Kind.choices, unique=True)
    title = models.CharField(_("sarlavha"), max_length=200)  # [T]
    lead = models.TextField(_("kirish matni"), blank=True)  # [T]
    body = models.TextField(
        _("matn"), blank=True
    )  # [T] HTML (admin muharriri), chiqishda tozalanadi
    image = models.ImageField(_("rasm"), upload_to="pages/", blank=True)

    class Meta:
        verbose_name = _("sahifa")
        verbose_name_plural = _("sahifalar")
        ordering = ["kind"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse(f"core:{self.kind}")


# --- Ruxsat hujjatlari (litsenziya, ruxsatnoma, tasdiqnoma) --------------------------------


class Permit(OrderedModel, TimeStampedModel):
    class Kind(models.TextChoices):
        LICENSE = "license", _("Litsenziya")
        PERMISSION = "permission", _("Ruxsatnoma")
        NOTICE = "notice", _("Tasdiqnoma")
        ACCREDITATION = "accreditation", _("Akkreditatsiya")
        CERTIFICATE = "certificate", _("Sertifikat")

    kind = models.CharField(_("turi"), max_length=20, choices=Kind.choices)
    title = models.CharField(_("nomi"), max_length=300)  # [T]
    number = models.CharField(
        _("raqami"), max_length=60, blank=True, help_text=_("Masalan: №1924330")
    )
    registry_number = models.CharField(_("reyestr raqami"), max_length=60, blank=True)
    issuer = models.CharField(_("bergan organ"), max_length=300)  # [T]
    activity = models.TextField(_("faoliyat turi"), blank=True)  # [T]
    valid_from = models.DateField(_("amal qilish boshlanishi"), null=True, blank=True)
    valid_until = models.DateField(
        _("amal qilish muddati"), null=True, blank=True, help_text=_("Bo'sh bo'lsa: muddatsiz.")
    )
    file = models.FileField(
        _("PDF fayl"),
        upload_to="permits/",
        blank=True,
        help_text=_("Xizmat sahifasida ko'rsatiladi. Birinchi sahifasidan rasm avtomatik olinadi."),
    )
    preview = models.ImageField(
        _("birinchi sahifa rasmi"),
        upload_to="permits/previews/",
        blank=True,
        help_text=_("Bo'sh qoldiring: PDF yuklanganda avtomatik yaratiladi."),
    )
    official_url = models.URLField(
        _("rasmiy reyestrdagi havola"),
        blank=True,
        max_length=500,
        help_text=_("Hujjatdagi QR kod olib boradigan manzil."),
    )
    services = models.ManyToManyField(
        "services.Service",
        verbose_name=_("tegishli xizmatlar"),
        blank=True,
        related_name="permits",
        help_text=_("Hujjat shu xizmatlarning batafsil sahifasida chiqadi."),
    )

    class Meta(OrderedModel.Meta):
        verbose_name = _("ruxsat hujjati")
        verbose_name_plural = _("ruxsat hujjatlari (litsenziyalar)")

    def __str__(self):
        return f"{self.get_kind_display()} {self.number}".strip()

    def save(self, *args, **kwargs):
        # PDF yangilansa (yoki rasm hali yo'q bo'lsa) rasm qayta olinadi; PDF olib tashlansa rasm ham.
        if not self.file:
            self.preview = ""
        else:
            old_file = old_preview = None
            if self.pk:
                old_file, old_preview = type(self).objects.filter(pk=self.pk).values_list(
                    "file", "preview"
                ).first() or (None, None)
            file_changed = old_file != self.file.name
            preview_given = self.preview and self.preview.name != old_preview
            if not self.preview or (file_changed and not preview_given):
                self.make_preview()
        super().save(*args, **kwargs)

    def make_preview(self) -> bool:
        """PDF'ning birinchi sahifasini WebP rasmga aylantiradi (pypdfium2 bo'lmasa o'tkazib yuboradi)."""
        try:
            import pypdfium2 as pdfium
        except ImportError:
            return False
        import io

        from django.core.files.base import ContentFile

        # Yangi yuklangan fayl hali saqlanmagan: o'qib, boshiga qaytaramiz (yopilsa saqlab bo'lmaydi).
        committed = getattr(self.file, "_committed", True)
        self.file.open("rb")
        try:
            data = self.file.read()
        finally:
            if committed:
                self.file.close()
            else:
                self.file.seek(0)
        try:
            pdf = pdfium.PdfDocument(data)
        except pdfium.PdfiumError:
            return False
        image = pdf[0].render(scale=1.6).to_pil().convert("RGB")
        image.thumbnail((900, 1300))
        buf = io.BytesIO()
        image.save(buf, "WEBP", quality=82)
        name = (self.number or "hujjat").replace("№", "").strip() or "hujjat"
        self.preview.save(f"{name}.webp", ContentFile(buf.getvalue()), save=False)
        return True

    @property
    def is_valid(self) -> bool:
        return self.valid_until is None or self.valid_until >= timezone.localdate()

    @property
    def expires_soon(self) -> bool:
        if not self.valid_until:
            return False
        return 0 <= (self.valid_until - timezone.localdate()).days <= 30


class PermitItem(OrderedModel):
    """Hujjatga ilova ro'yxati: masalan tasdiqnomadagi o'quv yo'nalishlari."""

    permit = models.ForeignKey(Permit, on_delete=models.CASCADE, related_name="items")
    title = models.CharField(_("nomi"), max_length=400)  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("ro'yxat qatori")
        verbose_name_plural = _("ro'yxat (masalan, o'quv yo'nalishlari)")

    def __str__(self):
        return self.title
