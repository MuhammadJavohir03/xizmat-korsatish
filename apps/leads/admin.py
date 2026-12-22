from django.contrib import admin, messages
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from django.utils.translation import ngettext
from unfold.admin import ModelAdmin, TabularInline
from unfold.decorators import display

from apps.core.admin_base import TranslatedTabularInline

from . import notify
from .models import Lead, LeadNote, LeadStatusChange, PriceModifier, PriceRule, PriceTier

STATUS_COLORS = {
    Lead.Status.NEW: "danger",
    Lead.Status.SEEN: "warning",
    Lead.Status.CONTACTED: "info",
    Lead.Status.OFFER_SENT: "info",
    Lead.Status.CONTRACT: "success",
    Lead.Status.REJECTED: "",
}


class LeadNoteInline(TabularInline):
    model = LeadNote
    extra = 1
    fields = ["text", "author", "created_at"]
    readonly_fields = ["author", "created_at"]
    tab = True

    def has_change_permission(self, request, obj=None):
        return False  # izohlar faqat qo'shiladi (tarix o'zgarmasin)


class LeadStatusChangeInline(TabularInline):
    model = LeadStatusChange
    extra = 0
    fields = ["changed_at", "from_status", "to_status", "changed_by"]
    readonly_fields = fields
    can_delete = False
    tab = True

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Lead)
class LeadAdmin(ModelAdmin):
    list_display = [
        "number",
        "created_at",
        "name",
        "phone_link",
        "service",
        "status_badge",
        "assigned_to",
        "notified",
    ]
    list_display_links = ["number", "name"]
    list_filter = ["status", "service", "assigned_to", "notified_telegram", "created_at"]
    search_fields = ["name", "phone", "organization_name", "message"]
    date_hierarchy = "created_at"
    list_per_page = 50
    autocomplete_fields = ["organization"]
    list_select_related = ["service", "assigned_to"]
    inlines = [LeadNoteInline, LeadStatusChangeInline]
    actions = ["resend_notifications"]
    readonly_fields = [
        "created_at",
        "source_url",
        "language",
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_term",
        "utm_content",
        "calculator_summary",
        "consent",
        "ip_hash",
        "user_agent",
        "notified_telegram",
        "notified_email",
        "notify_error",
        "converted_at",
    ]
    fieldsets = [
        (
            None,
            {
                "fields": [
                    ("status", "assigned_to"),
                    ("name", "phone"),
                    "organization_name",
                    ("service", "course", "training_group"),
                    ("equipment_count", "people_count", "workplaces_count"),
                    "message",
                    "calculator_summary",
                ]
            },
        ),
        (
            _("Manba"),
            {
                "classes": ["tab"],
                "fields": [
                    "created_at",
                    "source_url",
                    "language",
                    ("utm_source", "utm_medium", "utm_campaign"),
                    ("utm_term", "utm_content"),
                    "consent",
                    "user_agent",
                    "ip_hash",
                ],
            },
        ),
        (
            _("Xabarnoma"),
            {"classes": ["tab"], "fields": ["notified_telegram", "notified_email", "notify_error"]},
        ),
        (
            _("Mijozga aylanishi"),
            {"classes": ["tab"], "fields": ["converted", "converted_at", "organization"]},
        ),
    ]

    @display(description="№", ordering="pk")
    def number(self, obj):
        return f"#{obj.pk}"

    @display(description=_("Telefon"), ordering="phone")
    def phone_link(self, obj):
        return format_html('<a href="tel:{}">{}</a>', obj.phone, obj.phone_display)

    @display(description=_("Holat"), ordering="status", label=STATUS_COLORS)
    def status_badge(self, obj):
        return obj.status, obj.get_status_display()

    @display(description=_("Xabarnoma"), boolean=True)
    def notified(self, obj):
        return obj.notified_telegram or obj.notified_email

    @display(description=_("Kalkulyator hisobi"))
    def calculator_summary(self, obj):
        calc = obj.calculator_data or {}
        if not calc.get("total"):
            return "—"

        def money(v):
            return f"{int(v):,}".replace(",", " ")

        modifiers = ", ".join(f"{name} ×{mult}" for name, mult in calc.get("modifiers", []))
        return format_html(
            "{} × {}: <b>{}–{}</b> so'm<br><small>{}: {} · {}: {}% · {}</small>",
            calc.get("quantity"),
            calc.get("service", ""),
            money(calc.get("low", 0)),
            money(calc.get("high", 0)),
            _("birlik narxi"),
            money(calc.get("unit_price", 0)),
            _("chegirma"),
            calc.get("discount_percent", "0"),
            modifiers or "—",
        )

    def change_view(self, request, object_id, form_url="", extra_context=None):
        # Yangi arizani birinchi ochgan xodim uni "Ko'rildi" qiladi.
        if request.method == "GET" and self.has_change_permission(request):
            lead = Lead.objects.filter(pk=object_id, status=Lead.Status.NEW).first()
            if lead is not None:
                lead.status = Lead.Status.SEEN
                lead._changed_by = request.user
                lead.save(update_fields=["status", "updated_at"])
        return super().change_view(request, object_id, form_url, extra_context)

    def save_model(self, request, obj, form, change):
        obj._changed_by = request.user
        super().save_model(request, obj, form, change)

    def save_formset(self, request, form, formset, change):
        for instance in formset.save(commit=False):
            if isinstance(instance, LeadNote) and instance.author_id is None:
                instance.author = request.user
            instance.save()
        for obj in formset.deleted_objects:
            obj.delete()
        formset.save_m2m()

    @admin.action(description=_("Xabarnomani qayta yuborish (Telegram, email)"))
    def resend_notifications(self, request, queryset):
        sent = 0
        for lead in queryset:
            notify.notify(lead)
            sent += int(lead.notified_telegram or lead.notified_email)
        self.message_user(
            request,
            ngettext(
                "%(n)d ta ariza bo'yicha xabarnoma yuborildi.",
                "%(n)d ta ariza bo'yicha xabarnoma yuborildi.",
                sent,
            )
            % {"n": sent},
            messages.SUCCESS if sent else messages.WARNING,
        )


class PriceTierInline(TabularInline):
    model = PriceTier
    extra = 0
    tab = True


class PriceModifierInline(TranslatedTabularInline):
    model = PriceModifier
    fields = ["kind", "name", "multiplier", "order", "is_active"]


@admin.register(PriceRule)
class PriceRuleAdmin(ModelAdmin):
    list_display = ["service", "unit", "base_price_per_unit", "min_total", "is_active"]
    list_editable = ["is_active"]
    fields = [
        "service",
        ("unit", "base_price_per_unit"),
        ("min_total", "spread_percent", "max_quantity"),
        "is_active",
    ]
    inlines = [PriceTierInline, PriceModifierInline]
