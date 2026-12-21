from django.apps import AppConfig
from django.db.models.signals import post_delete, post_save, pre_save
from django.utils.translation import gettext_lazy as _


class CoreConfig(AppConfig):
    name = "apps.core"
    label = "core"
    verbose_name = _("Sayt")

    def ready(self):
        from modeltranslation.translator import translator

        from . import signals
        from .i18n import fill_translations

        # Tarjima qilinadigan hamma modellar: bo'sh kirill maydonlari va slug'lar avtomatik.
        for model in translator.get_registered_models():
            pre_save.connect(
                fill_translations, sender=model, dispatch_uid=f"i18n_{model._meta.label}"
            )
        post_save.connect(signals.clear_site_cache, dispatch_uid="core_clear_cache_save")
        post_delete.connect(signals.clear_site_cache, dispatch_uid="core_clear_cache_delete")
