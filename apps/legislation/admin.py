from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from apps.core.admin_base import TranslatedAdmin

from .models import DocumentType, FineRule, LegalCategory, LegalDocument, OfficialSource


@admin.register(DocumentType)
class DocumentTypeAdmin(TranslatedAdmin):
    list_display = ["name", "order", "is_active"]
    list_editable = ["order", "is_active"]
    fields = ["name", "order", "is_active"]


@admin.register(LegalCategory)
class LegalCategoryAdmin(TranslatedAdmin):
    list_display = ["name", "order", "is_active"]
    list_editable = ["order", "is_active"]
    fields = ["name", "slug", "order", "is_active"]


@admin.register(LegalDocument)
class LegalDocumentAdmin(TranslatedAdmin):
    rich_fields = ("body",)
    list_display = ["title", "doc_type", "number", "date", "category", "is_active"]
    list_editable = ["is_active"]
    list_filter = ["doc_type", "category", "is_active"]
    search_fields = ["title", "number", "summary"]
    date_hierarchy = "date"
    fieldsets = [
        (None, {"fields": ["doc_type", "category", "number", "date", "title", "summary", "body"]}),
        (_("Manba va fayl"), {"fields": ["official_url", "file", "articles_count", "is_active"]}),
        (
            _("So'nggi o'zgarishlar"),
            {"fields": ["changed_at", "change_note"], "classes": ["collapse"]},
        ),
        (
            _("SEO"),
            {"fields": ["meta_title", "meta_description", "og_image"], "classes": ["collapse"]},
        ),
    ]


@admin.register(FineRule)
class FineRuleAdmin(TranslatedAdmin):
    list_display = ["violation", "subject", "bhm_min", "bhm_max", "basis", "order", "is_active"]
    list_editable = ["order", "is_active"]
    autocomplete_fields = ["document"]
    fields = [
        "violation",
        "subject",
        ("bhm_min", "bhm_max"),
        "basis",
        "document",
        "order",
        "is_active",
    ]


@admin.register(OfficialSource)
class OfficialSourceAdmin(TranslatedAdmin):
    list_display = ["name", "url", "order", "is_active"]
    list_editable = ["order", "is_active"]
    fields = ["name", "description", "url", "order", "is_active"]
