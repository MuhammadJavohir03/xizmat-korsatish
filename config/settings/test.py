from .base import *  # noqa: F401,F403

DEBUG = False
SECRET_KEY = "test-secret-key"
ALLOWED_HOSTS = ["testserver", "localhost"]
SITE_DOMAIN = "sertifikat.test"
SITE_SCHEME = "https"

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

FIELD_ENCRYPTION_KEY = "8Rzv4m0xb0d1bM5TQnXg8gVQ1C1wq7xS2b9Hk7GZ1nU="
PII_HMAC_KEY = "test-pii-hmac-key"
IP_HASH_KEY = "test-ip-hash-key"

TELEGRAM_BOT_TOKEN = ""
TELEGRAM_CHAT_ID = ""
BOT_AUTOPILOT = False

import tempfile  # noqa: E402

PRIVATE_MEDIA_ROOT = Path(tempfile.mkdtemp(prefix="barkamol-private-"))
MEDIA_ROOT = Path(tempfile.mkdtemp(prefix="barkamol-media-"))
PDF_ENGINE = "dummy"
