from modeltranslation.translator import TranslationOptions, register

from .models import (
    MeasuredFactor,
    Service,
    ServiceCategory,
    ServiceDocument,
    ServiceFAQ,
    ServiceLegalBasis,
    ServiceStep,
)

SEO = ("meta_title", "meta_description")


@register(ServiceCategory)
class ServiceCategoryTR(TranslationOptions):
    fields = ("name", "slug")


@register(Service)
class ServiceTR(TranslationOptions):
    fields = (
        "title",
        "slug",
        "short_title",
        "menu_hint",
        "short_description",
        "description",
        "objects_title",
        "objects_text",
        "deliverables_text",
        "risks_text",
        "audience",
        "frequency",
        "duration",
        "result",
        "price_unit",
        *SEO,
    )


@register(ServiceStep)
class ServiceStepTR(TranslationOptions):
    fields = ("title", "text")


@register(ServiceDocument)
class ServiceDocumentTR(TranslationOptions):
    fields = ("title",)


@register(ServiceFAQ)
class ServiceFAQTR(TranslationOptions):
    fields = ("question", "answer")


@register(MeasuredFactor)
class MeasuredFactorTR(TranslationOptions):
    fields = ("name", "description")


@register(ServiceLegalBasis)
class ServiceLegalBasisTR(TranslationOptions):
    fields = ("title", "note")
