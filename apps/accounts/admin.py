from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from .models import User

admin.site.unregister(Group)


@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm

    list_display = [
        "username",
        "get_full_name",
        "position",
        "is_inspector",
        "is_staff",
        "is_active",
    ]
    list_filter = ["is_staff", "is_active", "is_inspector", "groups"]
    search_fields = ["username", "first_name", "last_name", "middle_name", "email", "phone"]

    fieldsets = (
        (None, {"fields": ("username", "password")}),
        (
            _("Shaxsiy ma'lumotlar"),
            {"fields": ("last_name", "first_name", "middle_name", "email", "phone", "position")},
        ),
        (
            _("Rollar va huquqlar"),
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "is_inspector",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        (_("Muhim sanalar"), {"fields": ("last_login", "date_joined")}),
    )

    @admin.display(description=_("F.I.Sh."))
    def get_full_name(self, obj):
        return obj.get_full_name()


@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    pass
