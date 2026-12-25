from django.contrib import admin, messages
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin
from unfold.decorators import display

from apps.leads.phone import format_phone

from . import handlers
from .models import Chat, Reminder, ReminderLog


@admin.register(Chat)
class ChatAdmin(ModelAdmin):
    list_display = [
        "__str__",
        "phone_display",
        "organizations_display",
        "kind",
        "language",
        "is_staff",
        "is_active",
        "last_seen",
    ]
    list_filter = [
        "kind",
        "is_staff",
        "is_active",
        "language",
        ("organizations", admin.EmptyFieldListFilter),
    ]
    search_fields = ["title", "username", "phone", "organizations__name"]
    autocomplete_fields = ["organizations"]
    fields = [
        "title",
        "username",
        "phone",
        "organizations",
        "language",
        "is_staff",
        "is_active",
        "kind",
        "chat_id",
        "last_seen",
        "created_at",
    ]
    readonly_fields = ["title", "username", "phone", "kind", "chat_id", "last_seen", "created_at"]

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        field = form.base_fields.get("organizations")
        if field is not None:
            field.help_text = _(
                "Obunachi korxonaning barcha sertifikatlari va tekshiruvlarini ko'radi va eslatma "
                "oladi. Mijoz o'zi raqam yuborganda korxonaga faqat bitta obunachi avtomatik bog'lanadi; "
                "admin bu yerda xohlagancha bog'lay oladi. Korxona kartasida telefon bo'sh bo'lsa, "
                "obunachi raqami u yerga yoziladi va bog'lash bekor qilinsa o'chadi. Har o'zgarish "
                "xodimlar guruhiga yuboriladi."
            )
        return form

    def has_add_permission(self, request):
        return False  # chat faqat foydalanuvchi botga yozganda paydo bo'ladi

    @display(description=_("telefon"), ordering="phone")
    def phone_display(self, obj):
        return format_phone(obj.phone)

    @display(description=_("korxonalar"))
    def organizations_display(self, obj):
        return ", ".join(org.name for org in obj.organizations.all()) or "—"

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("organizations")

    def save_related(self, request, form, formsets, change):
        chat = form.instance
        before = set(chat.organizations.values_list("pk", flat=True)) if change else set()
        filled_before = set(chat.phone_filled.values_list("pk", flat=True)) if change else set()
        removed = list(chat.organizations.model.objects.filter(pk__in=before))
        super().save_related(request, form, formsets, change)
        after = list(chat.organizations.all())
        added = [org for org in after if org.pk not in before]
        removed = [org for org in removed if org.pk not in {o.pk for o in after}]
        filled_after = set(chat.phone_filled.values_list("pk", flat=True))
        staff_changed = "is_staff" in form.changed_data

        others = chat.taken_organizations(added) if chat.kind == Chat.Kind.PRIVATE else []
        if others:
            self.message_user(
                request,
                _("Diqqat: bu korxonalarda boshqa obunachi ham bor: {names}.").format(
                    names=", ".join(org.name for org in others)
                ),
                messages.WARNING,
            )
        if added and handlers.notify_linked(chat, added):
            self.message_user(
                request,
                _("Foydalanuvchiga korxonaga bog'langani haqida xabar yuborildi."),
                messages.INFO,
            )
        if added or removed or staff_changed:
            handlers.notify_staff_change(
                chat,
                request.user,
                added=added,
                removed=removed,
                filled=[o for o in added if o.pk in filled_after - filled_before],
                cleared=[o for o in removed if o.pk in filled_before - filled_after],
                staff_changed=staff_changed,
            )

    def delete_model(self, request, obj):
        self._notify_deleted(request, [obj])
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        self._notify_deleted(request, list(queryset))
        super().delete_queryset(request, queryset)

    def _notify_deleted(self, request, chats):
        for chat in chats:
            organizations = list(chat.organizations.all())
            filled = set(chat.phone_filled.values_list("pk", flat=True))
            handlers.notify_staff_change(
                chat,
                request.user,
                removed=organizations,
                cleared=[o for o in organizations if o.pk in filled],
                deleted=True,
            )


@admin.register(Reminder)
class ReminderAdmin(ModelAdmin):
    list_display = ["title", "due_date", "days_left", "repeat_months", "is_active"]
    list_filter = ["is_active"]
    list_editable = ["is_active"]
    search_fields = ["title", "note"]
    fields = ["title", "due_date", "repeat_months", "note", "is_active"]

    @display(description=_("qoldi"), ordering="due_date")
    def days_left(self, obj):
        days = (obj.due_date - timezone.localdate()).days
        return _("{n} kun").format(n=days) if days >= 0 else _("o'tib ketgan")


@admin.register(ReminderLog)
class ReminderLogAdmin(ModelAdmin):
    list_display = ["sent_at", "key", "recipients"]
    search_fields = ["key", "text"]
    fields = ["sent_at", "key", "recipients", "text"]
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
