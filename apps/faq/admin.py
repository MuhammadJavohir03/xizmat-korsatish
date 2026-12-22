from django.contrib import admin

from apps.core.admin_base import TranslatedAdmin, TranslatedStackedInline

from .models import FAQCategory, FAQItem


class FAQItemInline(TranslatedStackedInline):
    model = FAQItem
    fields = ["question", "answer", "show_on_home", "order", "is_active"]


@admin.register(FAQCategory)
class FAQCategoryAdmin(TranslatedAdmin):
    inlines = [FAQItemInline]
    list_display = ["name", "order", "is_active"]
    list_editable = ["order", "is_active"]
    fields = ["name", "slug", "order", "is_active"]


@admin.register(FAQItem)
class FAQItemAdmin(TranslatedAdmin):
    list_display = ["question", "category", "show_on_home", "order", "is_active"]
    list_editable = ["show_on_home", "order", "is_active"]
    list_filter = ["category", "show_on_home", "is_active"]
    search_fields = ["question", "answer"]
    fields = ["category", "question", "answer", "show_on_home", "order", "is_active"]
