from modeltranslation.translator import TranslationOptions, register

from .models import PriceModifier


@register(PriceModifier)
class PriceModifierTR(TranslationOptions):
    fields = ("name",)
