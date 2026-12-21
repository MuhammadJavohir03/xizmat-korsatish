from django.core.cache import cache

# Header/footer/menyu ma'lumotlari keshlanadi: shu ilovalardagi o'zgarish keshni tozalaydi.
CACHED_APPS = {"core", "services", "industries"}


def clear_site_cache(sender, **kwargs):
    if sender._meta.app_label in CACHED_APPS:
        cache.delete_many(
            ["core:site_settings", *[f"core:menu:{lang}" for lang in ("uz", "oz", "ru")]]
        )
