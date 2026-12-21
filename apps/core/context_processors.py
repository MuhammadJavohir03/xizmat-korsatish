from django.conf import settings


def site(request):
    """Hamma shablonlarga umumiy qiymatlar. SiteSettings (c bosqichi) shu yerga qo'shiladi."""
    return {
        "SITE_DOMAIN": settings.SITE_DOMAIN,
        "ADMIN_URL": settings.ADMIN_URL,
    }
