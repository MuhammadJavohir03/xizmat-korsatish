from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    """Xodim hisobi.

    Kelajakda ichki tizim qo'shilganda `staff.Employee` shu modelga OneToOne bilan bog'lanadi
    (bo'lim, lavozim, oylik va h.k. o'sha yerda). Rollar Group/Permission orqali: apps/accounts/roles.py.
    """

    middle_name = models.CharField(_("otasining ismi"), max_length=150, blank=True)
    phone = models.CharField(_("telefon"), max_length=20, blank=True)
    position = models.CharField(_("lavozim"), max_length=150, blank=True)
    is_inspector = models.BooleanField(
        _("inspektor"),
        default=False,
        help_text=_("Belgilangan xodimlar uskuna tekshiruvlarida inspektor sifatida tanlanadi."),
    )

    class Meta:
        verbose_name = _("foydalanuvchi")
        verbose_name_plural = _("foydalanuvchilar")
        ordering = ["last_name", "first_name"]

    def __str__(self):
        return self.get_full_name() or self.username

    def get_full_name(self):
        parts = [self.last_name, self.first_name, self.middle_name]
        return " ".join(p for p in parts if p).strip()
