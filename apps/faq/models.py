from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import OrderedModel


class FAQCategory(OrderedModel):
    slug_source = "name"

    name = models.CharField(_("nomi"), max_length=120)  # [T]
    slug = models.SlugField(_("manzil (slug)"), max_length=100, blank=True, db_index=True)  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("savollar guruhi")
        verbose_name_plural = _("savollar guruhlari")

    def __str__(self):
        return self.name


class FAQItem(OrderedModel):
    category = models.ForeignKey(
        FAQCategory, verbose_name=_("guruh"), on_delete=models.CASCADE, related_name="items"
    )
    question = models.CharField(_("savol"), max_length=300)  # [T]
    answer = models.TextField(_("javob"))  # [T]
    show_on_home = models.BooleanField(
        _("bosh sahifa va kontaktlarda"), default=False, help_text=_("Qisqa FAQ blokida chiqadi.")
    )

    class Meta(OrderedModel.Meta):
        verbose_name = _("savol")
        verbose_name_plural = _("savollar")

    def __str__(self):
        return self.question
