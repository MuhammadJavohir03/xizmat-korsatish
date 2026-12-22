from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from apps.core.admin_base import TranslatedAdmin

from .models import BlogCategory, Post, Tag


@admin.register(BlogCategory)
class BlogCategoryAdmin(TranslatedAdmin):
    list_display = ["name", "order", "is_active"]
    list_editable = ["order", "is_active"]
    fields = ["name", "slug", "order", "is_active"]


@admin.register(Tag)
class TagAdmin(TranslatedAdmin):
    list_display = ["name", "slug"]
    search_fields = ["name"]
    prepopulated_fields = {"slug": ["name_uz"]}
    fields = ["name", "slug"]


@admin.register(Post)
class PostAdmin(TranslatedAdmin):
    rich_fields = ("body",)
    list_display = ["title", "category", "status", "published_at", "author"]
    list_filter = ["status", "category", "tags"]
    search_fields = ["title", "excerpt"]
    date_hierarchy = "published_at"
    autocomplete_fields = ["tags"]
    readonly_fields = ["created_at", "updated_at"]
    fieldsets = [
        (None, {"fields": ["title", "slug", "category", "tags", "excerpt", "body", "cover"]}),
        (
            _("Chop etish"),
            {"fields": ["status", "published_at", "author", "created_at", "updated_at"]},
        ),
        (
            _("SEO"),
            {"fields": ["meta_title", "meta_description", "og_image"], "classes": ["collapse"]},
        ),
    ]

    def save_model(self, request, obj, form, change):
        if not obj.author_id:
            obj.author = request.user
        super().save_model(request, obj, form, change)
