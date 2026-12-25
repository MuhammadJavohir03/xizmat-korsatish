from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403
from .base import env

DEBUG = False

_REQUIRED = ["SECRET_KEY", "FIELD_ENCRYPTION_KEY", "PII_HMAC_KEY", "IP_HASH_KEY", "DATABASE_URL"]
_missing = [name for name in _REQUIRED if not env(name, default="")]
if _missing:
    raise ImproperlyConfigured(f".env da quyidagilar to'ldirilmagan: {', '.join(_missing)}")
if not ALLOWED_HOSTS:  # noqa: F405
    raise ImproperlyConfigured("ALLOWED_HOSTS bo'sh")

# Umumiy kesh: ratelimit hamma workerlar uchun bitta hisoblagich bilan ishlaydi.
# Docker: Redis (compose faylida). Redis'siz hosting: bazadagi kesh (bir marta `createcachetable`).
CACHES = {"default": env.cache_url_config(env("CACHE_URL", default="") or "dbcache://django_cache")}
if CACHES["default"]["BACKEND"] == "django.core.cache.backends.db.DatabaseCache":
    # django-ratelimit bazadagi keshni "atomar emas" deb rad etadi. Kichik saytda bu faqat
    # hisoblagich ba'zan bittaga kam sanashini bildiradi, shuning uchun tekshiruv o'chiriladi.
    SILENCED_SYSTEM_CHECKS = ["django_ratelimit.E003", "django_ratelimit.W001"]
# nginx ortida (Docker) HTTP_X_REAL_IP: compose faylida beriladi. Oddiy hostingda REMOTE_ADDR.
RATELIMIT_IP_META_KEY = env("RATELIMIT_IP_META_KEY", default="") or "REMOTE_ADDR"

# --- HTTPS va cookie'lar ----------------------------------------------------
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
SECURE_REDIRECT_EXEMPT = [r"^healthz/$", r"^\.well-known/"]
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=31536000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", default=False)
SECURE_HSTS_PRELOAD = env.bool("SECURE_HSTS_PRELOAD", default=False)
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_SECURE = True
LANGUAGE_COOKIE_SECURE = True
X_FRAME_OPTIONS = "DENY"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

ADMINS = [("Admin", email) for email in env.list("ADMINS", default=[])]
