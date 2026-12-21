from django import forms
from django.utils.translation import gettext_lazy as _


class StyleguideForm(forms.Form):
    """Faqat dizayn ko'rgazmasi uchun: forma komponentlarini ko'rsatadi."""

    name = forms.CharField(label=_("Ismingiz"), max_length=100)
    phone = forms.CharField(
        label=_("Telefon"), help_text=_("Masalan: +998 90 123-45-67"), max_length=20
    )
    topic = forms.ChoiceField(
        label=_("Sizni nima qiziqtiradi?"),
        choices=[
            ("", _("Tanlang")),
            ("inspection", _("Uskunalarni tekshirish")),
            ("training", _("O'qitish")),
            ("certificate", _("Sertifikat")),
        ],
    )
    message = forms.CharField(
        label=_("Xabar"), widget=forms.Textarea(attrs={"rows": 3}), required=False
    )
    consent = forms.BooleanField(label=_("Shaxsiy ma'lumotlarimni qayta ishlashga roziman"))
