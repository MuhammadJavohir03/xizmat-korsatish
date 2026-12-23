from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from apps.core.admin_base import TranslatedAdmin, TranslatedTabularInline

from .models import (
    MeasuredFactor,
    Service,
    ServiceCategory,
    ServiceDocument,
    ServiceFAQ,
    ServiceLegalBasis,
    ServiceStep,
)


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(TranslatedAdmin):
    list_display = ["name", "order", "is_active"]
    list_editable = ["order", "is_active"]
    fields = ["name", "slug", "order", "is_active"]


class StepInline(TranslatedTabularInline):
    model = ServiceStep
    fields = ["title", "text", "order"]


class DocumentInline(TranslatedTabularInline):
    model = ServiceDocument
    fields = ["title", "order"]


class LegalInline(TranslatedTabularInline):
    model = ServiceLegalBasis
    fields = ["title", "note", "url", "order"]


class FAQInline(TranslatedTabularInline):
    model = ServiceFAQ
    fields = ["question", "answer", "order"]


@admin.register(Service)
class ServiceAdmin(TranslatedAdmin):
    rich_fields = ("description",)
    inlines = [StepInline, DocumentInline, LegalInline, FAQInline]
    list_display = ["title", "category", "is_primary", "price_from", "order", "is_active"]
    list_editable = ["order", "is_active"]
    list_filter = ["is_primary", "category", "is_active"]
    search_fields = ["title", "short_description"]
    filter_horizontal = ["industries"]
    fieldsets = [
        (
            None,
            {
                "fields": [
                    "title",
                    "short_title",
                    "menu_hint",
                    "slug",
                    "category",
                    "is_primary",
                    "short_description",
                ]
            },
        ),
        (
            _("Sahifa"),
            {
                "fields": [
                    "description",
                    "objects_title",
                    "objects_text",
                    "deliverables_text",
                    "risks_text",
                    "audience",
                    "frequency",
                    "duration",
                    "result",
                ]
            },
        ),
        (_("Narx"), {"fields": ["price_from", "price_unit"]}),
        (
            _("Ko'rinish"),
            {
                "fields": [
                    "icon",
                    "image",
                    "illustration",
                    "industries",
                    "show_factors",
                    "order",
                    "is_active",
                ]
            },
        ),
        (
            _("SEO"),
            {"fields": ["meta_title", "meta_description", "og_image"], "classes": ["collapse"]},
        ),
    ]


@admin.register(MeasuredFactor)
class MeasuredFactorAdmin(TranslatedAdmin):
    list_display = ["name", "icon", "order", "is_active"]
    list_editable = ["order", "is_active"]
    fields = ["name", "icon", "description", "order", "is_active"]
