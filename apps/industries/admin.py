from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from apps.core.admin_base import TranslatedAdmin

from .models import Industry


@admin.register(Industry)
class IndustryAdmin(TranslatedAdmin):
    rich_fields = ("description",)
    list_display = ["name", "icon", "order", "is_active"]
    list_editable = ["order", "is_active"]
    search_fields = ["name"]
    fieldsets = [
        (
            None,
            {
                "fields": [
                    "name",
                    "slug",
                    "icon",
                    "short_description",
                    "description",
                    "equipment_text",
                ]
            },
        ),
        (_("Ko'rinish"), {"fields": ["image", "illustration", "order", "is_active"]}),
        (
            _("SEO"),
            {"fields": ["meta_title", "meta_description", "og_image"], "classes": ["collapse"]},
        ),
    ]
