from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.utils.translation import gettext_lazy as _


def _sync_roles(sender, using="default", **kwargs):
    # Har ilovaning post_migrate'ida chaqiriladi: keyin migratsiya qilingan ilovalarning huquqlari
    # ham shu migrate davomida rollarga qo'shiladi. Funksiya idempotent.
    from .roles import sync_roles

    sync_roles(using=using)


class AccountsConfig(AppConfig):
    name = "apps.accounts"
    label = "accounts"
    verbose_name = _("Foydalanuvchilar va rollar")

    def ready(self):
        post_migrate.connect(_sync_roles, dispatch_uid="accounts_sync_roles")
