from modeltranslation.translator import TranslationOptions, register

from .models import Course, CourseCategory, TrainingGroup


@register(CourseCategory)
class CourseCategoryTR(TranslationOptions):
    fields = ("name", "slug")


@register(Course)
class CourseTR(TranslationOptions):
    fields = (
        "title",
        "slug",
        "short_description",
        "description",
        "program",
        "audience",
        "duration",
        "issued_document",
        "meta_title",
        "meta_description",
    )


@register(TrainingGroup)
class TrainingGroupTR(TranslationOptions):
    fields = ("location",)
