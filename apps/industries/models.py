from django.db import models
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.core.icons import icon_choices
from apps.core.models import ILLUSTRATION_CHOICES, OrderedModel, SeoMixin


class Industry(SeoMixin, OrderedModel):
    slug_source = "name"

    name = models.CharField(_("nomi"), max_length=120)  # [T]
    slug = models.SlugField(_("manzil (slug)"), max_length=100, blank=True, db_index=True)  # [T]
    icon = models.CharField(_("ikonka"), max_length=40, choices=icon_choices, blank=True)
    short_description = models.CharField(_("qisqa tavsif"), max_length=300, blank=True)  # [T]
    description = models.TextField(_("batafsil"), blank=True)  # [T] HTML
    equipment_text = models.TextField(
        _("odatdagi uskunalar"), blank=True, help_text=_("Har bir qator alohida band.")
    )  # [T]
    image = models.ImageField(_("rasm"), upload_to="industries/", blank=True)
    illustration = models.CharField(
        _("illyustratsiya"), max_length=40, choices=ILLUSTRATION_CHOICES, blank=True
    )

    class Meta(OrderedModel.Meta):
        verbose_name = _("soha")
        verbose_name_plural = _("sohalar")

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("industries:detail", kwargs={"slug": self.slug})

    @property
    def equipment_lines(self) -> list[str]:
        return [
            line.strip(" -•\t") for line in self.equipment_text.splitlines() if line.strip(" -•\t")
        ]
