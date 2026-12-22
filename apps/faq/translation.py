from modeltranslation.translator import TranslationOptions, register

from .models import FAQCategory, FAQItem


@register(FAQCategory)
class FAQCategoryTR(TranslationOptions):
    fields = ("name", "slug")


@register(FAQItem)
class FAQItemTR(TranslationOptions):
    fields = ("question", "answer")
