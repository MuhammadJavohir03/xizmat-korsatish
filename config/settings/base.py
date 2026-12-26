"""Umumiy sozlamalar. Muhitga bog'liq qiymatlar .env dan o'qiladi (qarang: .env.example)."""

import os
import re
from pathlib import Path

import django.conf.locale
import environ
from csp.constants import NONE, SELF
from django.templatetags.static import static
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

BASE_DIR = Path(__file__).resolve().parents[2]

env = environ.Env()
ENV_FILE = BASE_DIR / ".env"
# read_env jarayon muhitidagi qiymatni almashtirmaydi: cPanel "Setup Python App"da o'zgaruvchi
# bo'lsa, .env'dagi qiymat e'tiborsiz qoladi. "Bot holati" token qayerdan olinganini ko'rsatadi.
TELEGRAM_TOKEN_FROM_PROCESS_ENV = "TELEGRAM_BOT_TOKEN" in os.environ
if ENV_FILE.exists():
    environ.Env.read_env(ENV_FILE)

# --- Asosiy ---------------------------------------------------------------
SECRET_KEY = env("SECRET_KEY", default="")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])

# Sayt domeni: QR kodlar, emaillar va "faqat shu saytda tekshiring" ogohlantirishi uchun.
SITE_DOMAIN = env("SITE_DOMAIN", default="localhost:8000")
SITE_SCHEME = env("SITE_SCHEME", default="https")
# False: robots.txt hammasini yopadi (test/staging serverlar qidiruvga tushmasin).
SEO_ALLOW_INDEXING = env.bool("SEO_ALLOW_INDEXING", default=True)

# Admin manzili (taxmin qilinishi qiyin bo'lsin). Doim "xxx/" ko'rinishiga keltiriladi.
ADMIN_URL = env("ADMIN_URL", default="boshqaruv/").strip("/") + "/"
ADMIN_LOGIN_RATELIMIT = env("ADMIN_LOGIN_RATELIMIT", default="5/m")
ADMIN_LOGIN_USER_RATELIMIT = env("ADMIN_LOGIN_USER_RATELIMIT", default="20/h")

# --- Shaxsiy ma'lumotlar uchun kalitlar ------------------------------------
# Yo'qolsa shifrlangan ma'lumotlarni tiklab bo'lmaydi: README'dagi "Kalitlar" bo'limiga qarang.
FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY", default="")  # Fernet: pasport, JShShIR
PII_HMAC_KEY = env("PII_HMAC_KEY", default="")  # pinfl_hash / passport_hash
IP_HASH_KEY = env("IP_HASH_KEY", default="")  # ip_hash (arizalar, tekshirish jurnali)

# --- Ilovalar -------------------------------------------------------------
DJANGO_APPS = [
    "modeltranslation",  # django.contrib.admin dan oldin bo'lishi shart
    "unfold.apps.BasicAppConfig",  # o'zimizning admin sayti bilan ishlatiladi
    "unfold.contrib.filters",
    "unfold.contrib.forms",
    "unfold.contrib.inlines",
    "apps.core.admin_config.SiteAdminConfig",  # django.contrib.admin o'rniga
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
]
THIRD_PARTY_APPS = [
    "django_htmx",
    "csp",
]
LOCAL_APPS = [
    "apps.accounts",
    "apps.core",
    "apps.services",
    "apps.industries",
    "apps.training",
    "apps.legislation",
    "apps.blog",
    "apps.faq",
    "apps.regions",
    "apps.clients",
    "apps.registry",
    "apps.certificates",
    "apps.curriculum",
    "apps.leads",
    "apps.bot",
    "apps.panel",
    # Kelajakdagi ichki tizim: apps.staff, apps.payroll, apps.projects, apps.attendance
]
INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.security.SecurityHeadersMiddleware",  # cookie'li javob umumiy keshga tushmaydi
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "apps.core.idle_logout.AdminIdleLogoutMiddleware",  # admin: 5 daqiqa faolsizlikda chiqarish
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
    "csp.middleware.CSPMiddleware",
    "apps.core.metrika.MetrikaCheckMiddleware",  # Metrika "Проверить счётчик" oynasi uchun
    "django_ratelimit.middleware.RatelimitMiddleware",  # blokda RATELIMIT_VIEW (429)
    "apps.leads.middleware.UTMMiddleware",
    "apps.bot.autopilot.AutopilotMiddleware",  # webhook + kunlik eslatmalar, cron'siz
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.template.context_processors.i18n",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.core.context_processors.site",
            ],
        },
    },
]

# --- Ma'lumotlar bazasi va kesh ------------------------------------------
if env("DATABASE_URL", default=""):
    DATABASES = {"default": env.db("DATABASE_URL")}
else:
    DATABASES = {
        "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}
    }
DATABASES["default"]["CONN_MAX_AGE"] = env.int("CONN_MAX_AGE", default=0)
if DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3":
    # WAL: kimdir yozayotganda boshqalar o'qishda davom etadi. IMMEDIATE + timeout: bir vaqtda ikki
    # yozuv kelsa, ikkinchisi "database is locked" xatosi o'rniga 20 soniyagacha navbat kutadi.
    DATABASES["default"].setdefault("OPTIONS", {}).update(
        {
            "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL",
            "transaction_mode": "IMMEDIATE",
            "timeout": 20,
        }
    )
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Ratelimit hisoblagichlari shu keshda turadi: prod'da hamma workerlar uchun umumiy (Redis) bo'lishi shart.
CACHES = {"default": env.cache_url_config(env("CACHE_URL", default="") or "locmemcache://")}

# --- Autentifikatsiya -----------------------------------------------------
AUTH_USER_MODEL = "accounts.User"
# Admin sessiyasi 12 soat (standart 2 hafta). Sertifikat beradigan panel uzoq ochiq qolmasin.
SESSION_COOKIE_AGE = env.int("SESSION_COOKIE_AGE", default=12 * 60 * 60)
LOGIN_URL = reverse_lazy("admin:login")
# Admin panelda shuncha soniya hech qanday harakat bo'lmasa avtomatik chiqariladi (0 = o'chirilgan).
# Server brauzerdan GRACE soniya kechroq chiqaradi (apps/core/idle_logout.py).
ADMIN_IDLE_TIMEOUT = env.int("ADMIN_IDLE_TIMEOUT", default=5 * 60)
ADMIN_IDLE_GRACE = 60
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Tillar ---------------------------------------------------------------
# "oz" (o'zbek kirill) Django'da standart kod emas, shuning uchun LANG_INFO ga qo'shamiz.
django.conf.locale.LANG_INFO["oz"] = {
    "bidi": False,
    "code": "oz",
    "name": "Uzbek (Cyrillic)",
    "name_local": "Ўзбекча",
}
LANGUAGE_CODE = "uz"
LANGUAGES = [
    ("uz", "O‘zbekcha"),
    ("oz", "Ўзбекча"),
    ("ru", "Русский"),
]
# hreflang qiymatlari (SEO, f bosqichi)
HREFLANG = {"uz": "uz-Latn", "oz": "uz-Cyrl", "ru": "ru"}
LOCALE_PATHS = [BASE_DIR / "locale"]
USE_I18N = True

MODELTRANSLATION_DEFAULT_LANGUAGE = "uz"
MODELTRANSLATION_FALLBACK_LANGUAGES = {"default": ("uz",)}

TIME_ZONE = "Asia/Tashkent"
USE_TZ = True

# --- Statik va media ------------------------------------------------------
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = env.path("MEDIA_ROOT", default=BASE_DIR / "media")
# DEBUG=False'da /media/ ni Django o'zi beradi. Docker'da nginx beradi (False); oddiy hostingda True.
SERVE_MEDIA = env.bool("SERVE_MEDIA", default=False)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# --- Email va Telegram (e bosqichi) ----------------------------------------
EMAIL_CONFIG = env.email_url_config(env("EMAIL_URL", default="") or "consolemail://")
globals().update(EMAIL_CONFIG)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@localhost")
SERVER_EMAIL = DEFAULT_FROM_EMAIL
LEAD_NOTIFY_EMAILS = env.list("LEAD_NOTIFY_EMAILS", default=[])


def _telegram_token(raw: str) -> str:
    """Token "<bot ID>:<35 belgi>". Nusxa olishda qo'shilib qolgan narsalar tashlanadi: bo'sh joy,
    qo'shtirnoq, ko'rinmas belgilar va BotFather xabarining vaqti (masalan, "... 02:11")."""
    raw = re.sub(r"[^\x21-\x7e\s]", "", raw)  # ko'rinmas belgilar (zero-width va h.k.)
    match = re.search(r"(\d{5,}):([A-Za-z0-9_-]{30,})", raw)
    if not match:
        return re.sub(r"[^A-Za-z0-9:_-]", "", raw)
    secret = match[2]
    # "...xyz02:11": vaqt bo'sh joysiz yopishgan bo'lsa, ortiqcha raqamlar tokenga kirib qoladi.
    if raw[match.end() : match.end() + 1] == ":" and len(secret) > 35:
        secret = secret[:35]
    return f"{match[1]}:{secret}"


TELEGRAM_BOT_TOKEN = _telegram_token(env("TELEGRAM_BOT_TOKEN", default=""))
# Admin guruhi: arizalar, ogohlantirishlar va /holat buyrug'i.
TELEGRAM_CHAT_ID = env("TELEGRAM_CHAT_ID", default="").strip()
# Webhook maxfiy kaliti. Bo'sh bo'lsa SECRET_KEY'dan hosil qilinadi (apps/bot/api.py).
TELEGRAM_WEBHOOK_SECRET = env("TELEGRAM_WEBHOOK_SECRET", default="").strip()
# Admin bosh sahifasidagi Metrika statistikasi (oauth.yandex.ru, huquq metrika:read). Bo'sh: ko'rinmaydi.
_ym_raw = env("YANDEX_METRIKA_TOKEN", default="")
# Manzil qatoridan butun "access_token=y0_...&token_type=..." nusxalansa ham faqat token olinadi.
_ym_match = re.search(r"(?:access_token=)?(y[0-9]_[A-Za-z0-9_-]+)", _ym_raw)
YANDEX_METRIKA_TOKEN = _ym_match.group(1) if _ym_match else re.sub(r"[^A-Za-z0-9_.-]", "", _ym_raw)
# Bitta IP'dan ariza yuborish chegarasi (django-ratelimit formati: 5/10m = 10 daqiqada 5 ta)
LEAD_RATELIMIT = env("LEAD_RATELIMIT", default="5/10m")

# --- Ratelimit ------------------------------------------------------------
# nginx ortida REMOTE_ADDR proksi manzili bo'ladi: prod'da HTTP_X_REAL_IP qo'yiladi.
RATELIMIT_IP_META_KEY = env("RATELIMIT_IP_META_KEY", default="REMOTE_ADDR")
RATELIMIT_VIEW = "apps.core.views.ratelimited"

# --- Content Security Policy ---------------------------------------------
# Inline skript yo'q: JS faqat /static/ dan. Admin (unfold) inline skript ishlatadi, u login ortida
# va CSP'dan chiqarilgan.
MAP_FRAME_SOURCES = env.list(
    "CSP_FRAME_SRC",
    default=["https://yandex.uz", "https://yandex.ru", "https://www.google.com"],
)
# Yandex Metrika (hisoblagich admin'da yoqiladi; manbalar doim ruxsat etilgan, kodi bo'lmasa yuklanmaydi).
METRIKA_SOURCES = [
    "https://mc.yandex.ru",
    "https://mc.yandex.uz",
    "https://mc.yandex.com",
    "https://mc.yandex.md",  # cookie sinxronlash
]
CONTENT_SECURITY_POLICY = {
    "EXCLUDE_URL_PREFIXES": [f"/{ADMIN_URL}"],
    "DIRECTIVES": {
        "default-src": [SELF],
        "script-src": [SELF, "https://mc.yandex.ru", "https://yastatic.net"],
        "style-src": [SELF],
        "img-src": [SELF, "data:", *METRIKA_SOURCES],
        "font-src": [SELF],
        "connect-src": [SELF, *METRIKA_SOURCES, "wss://mc.yandex.ru"],
        "frame-src": [*MAP_FRAME_SOURCES, "blob:", "https://mc.yandex.ru", "https://mc.yandex.md"],
        "child-src": ["blob:", "https://mc.yandex.ru"],
        "frame-ancestors": [NONE],
        "form-action": [SELF],
        "base-uri": [SELF],
        "object-src": [NONE],
    },
}

# --- Admin (unfold) -------------------------------------------------------
UNFOLD = {
    "SITE_TITLE": _("Boshqaruv paneli"),
    "SITE_HEADER": "MAGRUR TEX NAZORAT",
    "SITE_SUBHEADER": _("Boshqaruv paneli"),
    "SITE_URL": "/",
    "SITE_ICON": lambda request: static("img/brand/logo-mark-512.png"),
    "SITE_FAVICONS": [
        {
            "rel": "icon",
            "type": "image/png",
            "href": lambda request: static("img/brand/logo-mark-512.png"),
        }
    ],
    "BORDER_RADIUS": "10px",
    # Bezak: soyalar, gradient tugmalar, firuza fokus, meros qiymatlar (placeholder) ko'rinishi.
    "STYLES": [lambda request: static("css/admin.css")],
    "SCRIPTS": [
        "apps.core.idle_logout.script_url",  # faolsizlikda avtomatik chiqish
        lambda request: static("js/admin-sidebar.js"),  # menyu sahifa almashganda joyida qoladi
    ],
    "LOGIN": {"image": lambda request: static("illustrations/inspector-column.svg")},
    "SHOW_LANGUAGES": True,
    "DASHBOARD_CALLBACK": "apps.core.dashboard.dashboard_callback",
    # Bot ishlamasa admin'ning har sahifasi tepasida qizil belgi (apps/bot/health.py).
    "ENVIRONMENT": "apps.bot.health.environment_badge",
    # Chap menyu ish bo'yicha guruhlangan (apps/core/admin_menu.py); bosh sahifa: kartochkalar.
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": True,
        "navigation": "apps.core.admin_menu.sidebar",
    },
    # Palitra: asosiy aksent #244579 (logo rangi, to'q ko'k), fon sovuq kulrang. primary-600 = logo.
    "COLORS": {
        "base": {
            "50": "oklch(97.6% 0.004 255)",
            "100": "oklch(95.2% 0.006 255)",
            "200": "oklch(89.5% 0.01 255)",
            "300": "oklch(81% 0.014 255)",
            "400": "oklch(67% 0.018 255)",
            "500": "oklch(55% 0.02 255)",
            "600": "oklch(44.5% 0.022 255)",
            "700": "oklch(36.5% 0.024 255)",
            "800": "oklch(29% 0.026 255)",
            "900": "oklch(22.5% 0.026 255)",
            "950": "oklch(15.5% 0.022 255)",
        },
        "primary": {
            "50": "oklch(97% 0.012 259)",
            "100": "oklch(93.5% 0.025 259)",
            "200": "oklch(87% 0.045 259)",
            "300": "oklch(77% 0.07 259)",
            "400": "oklch(64% 0.095 259)",
            "500": "oklch(52% 0.105 259)",
            "600": "oklch(39.4% 0.097 259)",
            "700": "oklch(34% 0.085 259)",
            "800": "oklch(29.5% 0.072 259)",
            "900": "oklch(25% 0.06 259)",
            "950": "oklch(19% 0.045 259)",
        },
    },
}

# --- Loglar ---------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
    "loggers": {"django.db.backends": {"level": "WARNING"}},
}

# modeltranslation tablari: jQuery UI CDN o'rniga o'zimizdagi nusxa (CSP va oflayn ishlash uchun).
JQUERY_UI_URL = "js/vendor/jquery-ui.min.js"

# Django 6.0 xatti-harakati oldindan: sxemasiz URL "https://" deb qabul qilinadi.
FORMS_URLFIELD_ASSUME_HTTPS = True

# --- Sertifikat PDF ------------------------------------------------------------------------
# weasyprint: Docker va server (Pango kerak). chrome: Windows'da lokal ishlash uchun (o'rnatilgan Chrome).
PDF_ENGINE = env("PDF_ENGINE", default="weasyprint")
CHROME_PATH = env("CHROME_PATH", default=r"C:\Program Files\Google\Chrome\Application\chrome.exe")

# Ommaga ochiq bo'lmagan fayllar: sertifikat PDF'lari, imzo/muhr rasmlari (apps/core/storage.py).
# Veb-server bu papkani bermasligi kerak. Zaxira nusxaga media bilan birga kiritiladi.
PRIVATE_MEDIA_ROOT = env.path("PRIVATE_MEDIA_ROOT", default=BASE_DIR / "private")
# O'quv materiallari (rasm, video, fayl) uchun bitta fayl hajmi chegarasi, MB. Kattaroq video:
# YouTube havolasi yoki "trener kompyuterida" turi.
CURRICULUM_MAX_UPLOAD_MB = env.int("CURRICULUM_MAX_UPLOAD_MB", default=200)
