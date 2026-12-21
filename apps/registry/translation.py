from modeltranslation.translator import TranslationOptions, register

from .models import EquipmentType


@register(EquipmentType)
class EquipmentTypeTR(TranslationOptions):
    fields = ("name",)
