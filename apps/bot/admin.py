from django import forms
from django.contrib import admin, messages
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin
from unfold.decorators import display

from apps.leads.phone import format_phone

from . import handlers
from .models import Chat, Reminder, ReminderLog


class ChatForm(forms.ModelForm):
    class Meta:
        model = Chat
        fields = ["organizations", "language", "is_staff", "is_active"]

    def clean_organizations(self):
        organizations = self.cleaned_data.get("organizations")
        if not organizations or self.instance.kind != Chat.Kind.PRIVATE:
            return organizations
        taken = self.instance.taken_organizations(organizations)
        if taken:
            names = ", ".join(org.name for org in taken)
            raise forms.ValidationError(
                _(
                    "Bitta korxonaga faqat bitta obunachi bog'lanadi. Bu korxonada boshqa obunachi "
                    "bor: %(names)s. Avval o'sha obunachidan korxonani olib tashlang."
                ),
                params={"names": names},
            )
        return organizations


@admin.register(Chat)
class ChatAdmin(ModelAdmin):
    form = ChatForm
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
                "Bitta korxonaga faqat bitta obunachi. Obunachi korxonaning barcha sertifikatlari va "
                "tekshiruvlarini ko'radi va eslatma oladi: faqat korxonaning mas'ul xodimini bog'lang. "
                "Korxona kartasida telefon bo'sh bo'lsa, obunachi raqami u yerga yoziladi va bog'lash "
                "bekor qilinsa o'chadi."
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
        before = set(form.instance.organizations.values_list("pk", flat=True)) if change else set()
        super().save_related(request, form, formsets, change)
        added = [org for org in form.instance.organizations.all() if org.pk not in before]
        if added and handlers.notify_linked(form.instance, added):
            self.message_user(
                request,
                _("Foydalanuvchiga korxonaga bog'langani haqida xabar yuborildi."),
                messages.INFO,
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
