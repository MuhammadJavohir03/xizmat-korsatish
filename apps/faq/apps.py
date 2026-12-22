from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class FaqConfig(AppConfig):
    name = "apps.faq"
    label = "faq"
    verbose_name = _("Savol-javob")
