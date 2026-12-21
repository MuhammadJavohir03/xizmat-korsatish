from django.conf import settings
from django.utils.translation import gettext_lazy as _

from . import navigation

# Vaqtinchalik qiymatlar: c) bosqichida admin'dan tahrirlanadigan SiteSettings (singleton) bilan almashadi.
COMPANY_PLACEHOLDER = {
    "name": _("Kompaniya nomi"),
    "tagline": _("Texnik tekshiruv, o'qitish va sertifikatlash"),
    "phone": "+998 00 000-00-00",
    "phone_href": "+998000000000",
    "email": "info@example.uz",
    "telegram": "",
    "address": _("Toshkent shahri"),
    "work_hours": _("Du–Ju 9:00–18:00"),
    "accreditation": _("Akkreditatsiya guvohnomasi № ——"),
}


def _verify_url() -> str:
    # S bosqichigacha /verify/ yo'q: bosh sahifadagi tekshirish blokiga olib boradi.
    url = navigation.NavItem("", "certificates:verify").url
    return url if url != "#" else navigation.NavItem("", "core:home").url + "#verify"


def site(request):
    """Hamma shablonlarga umumiy qiymatlar."""
    return {
        "verify_url": _verify_url(),
        "SITE_DOMAIN": settings.SITE_DOMAIN,
        "company": COMPANY_PLACEHOLDER,
        "main_menu": navigation.main_menu(),
        "footer_columns": navigation.footer_columns(),
        "legal_links": navigation.legal_links(),
    }
