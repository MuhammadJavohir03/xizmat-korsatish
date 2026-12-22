from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from apps.core.admin_base import TranslatedAdmin

from .models import Region


@admin.register(Region)
class RegionAdmin(TranslatedAdmin):
    rich_fields = ("body",)
    list_display = ["name", "representative_name", "phone", "is_office", "order", "is_active"]
    list_editable = ["order", "is_active"]
    search_fields = ["name"]
    fieldsets = [
        (None, {"fields": ["name", "slug", "intro", "body"]}),
        (
            _("Vakil va manzil"),
            {"fields": ["representative_name", "phone", "address", "is_office"]},
        ),
        (_("Ko'rinish"), {"fields": ["order", "is_active"]}),
        (
            _("SEO"),
            {"fields": ["meta_title", "meta_description", "og_image"], "classes": ["collapse"]},
        ),
    ]
