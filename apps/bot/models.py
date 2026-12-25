"""Telegram bot: obunachilar (chatlar), xodimlar uchun eslatmalar va yuborilgan eslatmalar jurnali."""

from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import TimeStampedModel


class Language(models.TextChoices):
    UZ = "uz", "O'zbekcha"
    OZ = "oz", "Ўзбекча"
    RU = "ru", "Русский"


class Chat(TimeStampedModel):
    """Botga yozgan odam yoki bot qo'shilgan guruh."""

    class Kind(models.TextChoices):
        PRIVATE = "private", _("Shaxsiy")
        GROUP = "group", _("Guruh")

    chat_id = models.BigIntegerField(_("chat ID"), unique=True)
    kind = models.CharField(_("turi"), max_length=10, choices=Kind.choices, default=Kind.PRIVATE)
    title = models.CharField(_("ismi / nomi"), max_length=200, blank=True)
    username = models.CharField(_("username"), max_length=64, blank=True)
    phone = models.CharField(
        _("telefon"),
        max_length=16,
        blank=True,
        db_index=True,
        help_text=_('Foydalanuvchi o\'zi "Telefon raqamni yuborish" tugmasi bilan yuborgan raqam.'),
    )
    organizations = models.ManyToManyField(
        "registry.Organization",
        verbose_name=_("korxonalar"),
        blank=True,
        related_name="telegram_chats",
        help_text=_("Shu korxonalarning sertifikat va tekshiruv muddatlari haqida eslatma keladi."),
    )
    phone_filled = models.ManyToManyField(
        "registry.Organization",
        blank=True,
        related_name="+",
        editable=False,
        help_text="Telefoni bo'sh bo'lgani uchun bot shu chat raqamini yozib qo'ygan korxonalar.",
    )
    language = models.CharField(
        _("tili"), max_length=2, choices=Language.choices, default=Language.UZ
    )
    is_staff = models.BooleanField(
        _("xodim"),
        default=False,
        help_text=_(
            "Xodimlar buyruqlari ishlaydi va xodimlar uchun eslatmalar shu chatga ham keladi."
        ),
    )
    is_active = models.BooleanField(
        _("faol"), default=True, help_text=_("Foydalanuvchi botni bloklasa o'chadi.")
    )
    last_seen = models.DateTimeField(_("oxirgi faollik"), null=True, blank=True)

    class Meta:
        verbose_name = _("Telegram obunachi")
        verbose_name_plural = _("Telegram obunachilar")
        ordering = ["-last_seen", "-pk"]

    def taken_organizations(self, organizations):
        """Boshqa shaxsiy chatga bog'langan korxonalar: bitta korxonaga faqat bitta obunachi."""
        from apps.registry.models import Organization

        others = Chat.objects.filter(kind=Chat.Kind.PRIVATE).exclude(pk=self.pk)
        taken = Organization.objects.filter(
            pk__in=[org.pk for org in organizations], telegram_chats__in=others
        )
        return taken.distinct()

    def __str__(self):
        name = self.title or (f"@{self.username}" if self.username else str(self.chat_id))
        return f"{name} ({self.phone})" if self.phone else name


class Reminder(TimeStampedModel):
    """Xodimlar uchun eslatma: SMS balansi, domen, hosting, ruxsatnoma muddati va hokazo."""

    title = models.CharField(_("nima haqida"), max_length=200)
    due_date = models.DateField(_("muddat"))
    repeat_months = models.PositiveSmallIntegerField(
        _("har necha oyda takrorlanadi"),
        default=0,
        help_text=_("0: bir marta. 12: har yili (domen, hosting, ruxsatnoma). 1: har oy."),
    )
    note = models.TextField(
        _("izoh"), blank=True, help_text=_("Masalan: qayerda to'lanadi, kim mas'ul.")
    )
    is_active = models.BooleanField(_("faol"), default=True)

    class Meta:
        verbose_name = _("eslatma")
        verbose_name_plural = _("eslatmalar (xodimlar uchun)")
        ordering = ["due_date", "pk"]

    def __str__(self):
        return f"{self.title} — {self.due_date:%d.%m.%Y}"


class ReminderLog(models.Model):
    """Bir xil eslatma ikki marta yuborilmasligi uchun: har (obyekt, muddat, bosqich) bir yozuv."""

    key = models.CharField(max_length=120, unique=True)
    text = models.TextField(_("matn"), blank=True)
    recipients = models.PositiveSmallIntegerField(_("qabul qiluvchilar"), default=0)
    sent_at = models.DateTimeField(_("yuborilgan"), auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = _("yuborilgan eslatma")
        verbose_name_plural = _("yuborilgan eslatmalar")
        ordering = ["-sent_at", "-pk"]

    def __str__(self):
        return self.key
