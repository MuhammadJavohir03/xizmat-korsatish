from modeltranslation.translator import TranslationOptions, register

from .models import Feature, HomeSection, Permit, PermitItem, SiteSettings, StaticPage


@register(SiteSettings)
class SiteSettingsTR(TranslationOptions):
    fields = (
        "name",
        "tagline",
        "address",
        "work_hours",
        "accreditation",
        "seo_title",
        "seo_description",
    )


@register(HomeSection)
class HomeSectionTR(TranslationOptions):
    fields = ("kicker", "title", "subtitle")


@register(Feature)
class FeatureTR(TranslationOptions):
    fields = ("metric", "title", "text", "duration")


@register(StaticPage)
class StaticPageTR(TranslationOptions):
    fields = ("title", "lead", "body", "meta_title", "meta_description")


@register(Permit)
class PermitTR(TranslationOptions):
    fields = ("title", "issuer", "activity")


@register(PermitItem)
class PermitItemTR(TranslationOptions):
    fields = ("title",)
