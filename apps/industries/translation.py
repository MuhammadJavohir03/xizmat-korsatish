from modeltranslation.translator import TranslationOptions, register

from .models import Industry


@register(Industry)
class IndustryTR(TranslationOptions):
    fields = (
        "name",
        "slug",
        "short_description",
        "description",
        "equipment_text",
        "meta_title",
        "meta_description",
    )
