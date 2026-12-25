from django.contrib import admin
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from unfold.decorators import display

from .admin_base import TranslatedAdmin, TranslatedTabularInline
from .models import Feature, HomeSection, Permit, PermitItem, SiteSettings, StaticPage

# Sahifa sarlavhasi ("Site administration" o'rniga). Bosh sahifa: templates/admin/index.html.
admin.site.index_title = _("Bosh sahifa")


@admin.register(SiteSettings)
class SiteSettingsAdmin(TranslatedAdmin):
    fieldsets = [
        (
            _("Kompaniya"),
            {"fields": ["name", "legal_name", "tagline", "inn", "logo", "accreditation"]},
        ),
        (
            _("Aloqa"),
            {
                "fields": [
                    "phone",
                    "phone_secondary",
                    "email",
                    "address",
                    "work_hours",
                    "map_embed_url",
                    "map_link",
                ]
            },
        ),
        (
            _("Ijtimoiy tarmoqlar"),
            {"fields": ["telegram", "whatsapp", "instagram", "facebook", "youtube"]},
        ),
        (
            _("Raqamlar (bosh sahifa)"),
            {
                "fields": [
                    "stat_years",
                    "stat_equipment",
                    "stat_people",
                    "stat_certificates",
                    "stat_regions",
                ],
                "description": _("0 bo'lgan ko'rsatkich saytda chiqmaydi."),
            },
        ),
        (
            _("Qonunchilik"),
            {
                "fields": ["bhm_amount"],
                "description": _("Jarimalar jadvalida so'mdagi miqdor shu qiymatdan hisoblanadi."),
            },
        ),
        (_("SEO"), {"fields": ["seo_title", "seo_description", "og_image"]}),
        (_("Statistika"), {"fields": ["yandex_metrika_id"]}),
    ]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        obj = SiteSettings.load()
        return redirect(reverse("admin:core_sitesettings_change", args=[obj.pk]))


@admin.register(HomeSection)
class HomeSectionAdmin(TranslatedAdmin):
    list_display = ["key", "title", "is_active"]
    list_editable = ["is_active"]
    fields = ["key", "kicker", "title", "subtitle", "image", "illustration", "is_active"]


@admin.register(Feature)
class FeatureAdmin(TranslatedAdmin):
    list_display = ["title", "group", "metric", "order", "is_active"]
    list_editable = ["order", "is_active"]
    list_filter = ["group", "is_active"]
    search_fields = ["title"]
    fields = ["group", "icon", "metric", "title", "text", "duration", "order", "is_active"]


@admin.register(StaticPage)
class StaticPageAdmin(TranslatedAdmin):
    rich_fields = ("body",)
    list_display = ["title", "kind", "updated_at", "view_link"]
    fieldsets = [
        (None, {"fields": ["kind", "title", "lead", "body", "image"]}),
        (
            _("SEO"),
            {"fields": ["meta_title", "meta_description", "og_image"], "classes": ["collapse"]},
        ),
    ]

    @display(description=_("Saytda"))
    def view_link(self, obj):
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">↗</a>', obj.get_absolute_url()
        )


class PermitItemInline(TranslatedTabularInline):
    model = PermitItem
    fields = ["title", "order"]
    verbose_name_plural = _("Ro'yxat (masalan, o'quv yo'nalishlari)")


@admin.register(Permit)
class PermitAdmin(TranslatedAdmin):
    inlines = [PermitItemInline]
    list_display = ["title", "kind", "number", "valid_until", "status", "order", "is_active"]
    list_editable = ["order", "is_active"]
    list_filter = ["kind", "is_active"]
    search_fields = ["title", "number", "registry_number"]
    filter_horizontal = ["services"]
    fieldsets = [
        (
            None,
            {
                "fields": [
                    "kind",
                    "title",
                    "number",
                    "registry_number",
                    "issuer",
                    "activity",
                    "services",
                ]
            },
        ),
        (
            _("Muddat va fayl"),
            {"fields": ["valid_from", "valid_until", "file", "preview", "official_url"]},
        ),
        (_("Ko'rinish"), {"fields": ["order", "is_active"]}),
    ]

    @display(
        description=_("Holat"),
        label={"ok": "success", "soon": "warning", "expired": "danger"},
    )
    def status(self, obj):
        if not obj.is_valid:
            return "expired", _("Muddati tugagan")
        if obj.expires_soon:
            return "soon", _("30 kun ichida tugaydi")
        return "ok", _("Amal qiladi")
