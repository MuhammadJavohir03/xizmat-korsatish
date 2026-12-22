from django.contrib import admin
from unfold.admin import ModelAdmin

from apps.core.admin_base import TranslatedAdmin

from .models import ClientLogo, Testimonial


@admin.register(ClientLogo)
class ClientLogoAdmin(ModelAdmin):
    list_display = ["name", "url", "order", "is_active"]
    list_editable = ["order", "is_active"]
    search_fields = ["name"]
    fields = ["name", "logo", "url", "order", "is_active"]


@admin.register(Testimonial)
class TestimonialAdmin(TranslatedAdmin):
    list_display = ["author_name", "company", "rating", "order", "is_active"]
    list_editable = ["order", "is_active"]
    search_fields = ["author_name", "company", "text"]
    fields = ["author_name", "author_position", "company", "text", "rating", "order", "is_active"]
