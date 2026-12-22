from django.conf import settings

from . import navigation
from .models import SiteSettings


def _verify_url() -> str:
    # certificates ilovasi o'chirilgan bo'lsa bosh sahifadagi tekshirish blokiga olib boradi.
    url = navigation.NavItem("", "certificates:verify").url
    return url if url != "#" else navigation.NavItem("", "core:home").url + "#verify"


def _footer_regions():
    from apps.regions.views import footer_regions

    return footer_regions()


def site(request):
    """Hamma shablonlarga umumiy qiymatlar. Kompaniya ma'lumotlari admin'dagi "Sayt sozlamalari"dan."""
    return {
        "verify_url": _verify_url(),
        "SITE_DOMAIN": settings.SITE_DOMAIN,
        "company": SiteSettings.load(),
        "main_menu": navigation.main_menu(),
        "footer_columns": navigation.footer_columns(),
        "legal_links": navigation.legal_links(),
        "footer_regions": _footer_regions(),
    }
