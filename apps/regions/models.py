from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.core.models import OrderedModel, SeoMixin


class Region(SeoMixin, OrderedModel):
    """Hudud sahifasi: Qoraqalpog'iston Respublikasi, 12 viloyat va Toshkent shahri."""

    slug_source = "name"

    name = models.CharField(_("nomi"), max_length=120)  # [T]
    slug = models.SlugField(_("manzil (slug)"), max_length=100, blank=True, db_index=True)  # [T]
    intro = models.CharField(_("qisqa tavsif"), max_length=300, blank=True)  # [T]
    body = models.TextField(_("batafsil"), blank=True)  # [T] HTML
    representative_name = models.CharField(_("vakil (F.I.Sh.)"), max_length=120, blank=True)
    phone = models.CharField(_("telefon"), max_length=30, blank=True)
    address = models.CharField(_("manzil"), max_length=300, blank=True)  # [T]
    is_office = models.BooleanField(
        _("ofis shu hududda"),
        default=False,
        help_text=_("Hudud sahifasida ofis manzili ajratib ko'rsatiladi."),
    )

    class Meta(OrderedModel.Meta):
        verbose_name = _("hudud")
        verbose_name_plural = _("hududlar")

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("regions:detail", kwargs={"slug": self.slug})

    @property
    def phone_href(self) -> str:
        return "".join(ch for ch in self.phone if ch.isdigit() or ch == "+")
