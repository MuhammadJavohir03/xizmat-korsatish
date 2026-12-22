from modeltranslation.translator import TranslationOptions, register

from .models import DocumentType, FineRule, LegalCategory, LegalDocument, OfficialSource


@register(DocumentType)
class DocumentTypeTR(TranslationOptions):
    fields = ("name",)


@register(LegalCategory)
class LegalCategoryTR(TranslationOptions):
    fields = ("name", "slug")


@register(LegalDocument)
class LegalDocumentTR(TranslationOptions):
    fields = ("title", "summary", "body", "change_note", "meta_title", "meta_description")


@register(FineRule)
class FineRuleTR(TranslationOptions):
    fields = ("violation", "subject")


@register(OfficialSource)
class OfficialSourceTR(TranslationOptions):
    fields = ("name", "description")
