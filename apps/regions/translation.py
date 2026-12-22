from modeltranslation.translator import TranslationOptions, register

from .models import Region


@register(Region)
class RegionTR(TranslationOptions):
    fields = ("name", "slug", "intro", "body", "address", "meta_title", "meta_description")
