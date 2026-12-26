from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class CurriculumConfig(AppConfig):
    name = "apps.curriculum"
    label = "curriculum"
    verbose_name = _("O'quv materiallari")

    def ready(self):
        from . import signals  # noqa: F401
