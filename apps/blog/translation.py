from modeltranslation.translator import TranslationOptions, register

from .models import BlogCategory, Post, Tag


@register(BlogCategory)
class BlogCategoryTR(TranslationOptions):
    fields = ("name", "slug")


@register(Tag)
class TagTR(TranslationOptions):
    fields = ("name",)


@register(Post)
class PostTR(TranslationOptions):
    fields = ("title", "slug", "excerpt", "body", "meta_title", "meta_description")
