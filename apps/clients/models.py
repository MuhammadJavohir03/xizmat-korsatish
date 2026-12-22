from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import OrderedModel


class ClientLogo(OrderedModel):
    """Mijoz korxona logotipi. Faqat mijozning roziligi bilan qo'shiladi."""

    name = models.CharField(_("korxona nomi"), max_length=200)
    logo = models.FileField(
        _("logotip"), upload_to="clients/", blank=True, help_text=_("SVG yoki PNG.")
    )
    url = models.URLField(_("sayti"), blank=True)

    class Meta(OrderedModel.Meta):
        verbose_name = _("mijoz logotipi")
        verbose_name_plural = _("mijozlar logotiplari")

    def __str__(self):
        return self.name


class Testimonial(OrderedModel):
    author_name = models.CharField(_("muallif"), max_length=120)
    author_position = models.CharField(_("lavozimi"), max_length=150, blank=True)  # [T]
    company = models.CharField(_("korxona"), max_length=200, blank=True)  # [T]
    text = models.TextField(_("fikr"))  # [T]
    rating = models.PositiveSmallIntegerField(
        _("baho"), default=5, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )

    class Meta(OrderedModel.Meta):
        verbose_name = _("mijoz fikri")
        verbose_name_plural = _("mijozlar fikrlari")

    def __str__(self):
        return f"{self.author_name} ({self.company})" if self.company else self.author_name

    @property
    def stars(self) -> range:
        return range(self.rating)
