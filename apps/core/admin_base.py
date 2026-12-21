"""Kontent admin'lari uchun umumiy asos: unfold + tillar bo'yicha tablar + HTML muharriri."""

from modeltranslation.admin import (
    TabbedTranslationAdmin,
    TranslationStackedInline,
    TranslationTabularInline,
)
from unfold.admin import ModelAdmin, StackedInline, TabularInline
from unfold.contrib.forms.widgets import WysiwygWidget


class RichTextMixin:
    """`rich_fields` dagi maydonlar (va ularning _uz/_oz/_ru nusxalari) HTML muharriri bilan."""

    rich_fields: tuple[str, ...] = ()

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        base = db_field.name.rsplit("_", 1)[0] if db_field.name.count("_") else db_field.name
        if db_field.name in self.rich_fields or base in self.rich_fields:
            kwargs["widget"] = WysiwygWidget
        return super().formfield_for_dbfield(db_field, request, **kwargs)


class TranslatedAdmin(RichTextMixin, ModelAdmin, TabbedTranslationAdmin):
    compressed_fields = True
    warn_unsaved_form = True


class TranslatedTabularInline(TabularInline, TranslationTabularInline):
    extra = 0
    tab = True


class TranslatedStackedInline(StackedInline, TranslationStackedInline):
    extra = 0
    tab = True


__all__ = ["TranslatedAdmin", "TranslatedStackedInline", "TranslatedTabularInline"]
