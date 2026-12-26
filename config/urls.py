import re

from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps import views as sitemap_views
from django.urls import include, path, re_path
from django.utils.translation import pgettext_lazy
from django.views.decorators.cache import cache_page
from django.views.static import serve

from apps.bot import admin_views as bot_admin_views
from apps.bot import views as bot_views
from apps.certificates import views as certificate_views
from apps.core import admin_views as core_admin_views
from apps.core import idle_logout
from apps.core import views as core_views
from apps.core.sitemaps import SITEMAPS

# Tilsiz manzillar: admin, til almashtirish, ichki panel, texnik endpointlar.
urlpatterns = [
    path(f"{settings.ADMIN_URL}statistika/", core_admin_views.metrika_page, name="admin_metrika"),
    path(
        f"{settings.ADMIN_URL}statistika/data/",
        core_admin_views.metrika_data,
        name="admin_metrika_data",
    ),
    path(f"{settings.ADMIN_URL}bot-holati/", bot_admin_views.status_page, name="admin_bot_status"),
    path(
        f"{settings.ADMIN_URL}bot-holati/amal/",
        bot_admin_views.status_action,
        name="admin_bot_status_action",
    ),
    path(f"{settings.ADMIN_URL}faollik/", idle_logout.ping, name="admin_idle_ping"),
    path(
        f"{settings.ADMIN_URL}faollik/chiqish/", idle_logout.idle_logout, name="admin_idle_logout"
    ),
    path(settings.ADMIN_URL, admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
    path("panel/", include("apps.panel.urls")),
    path("healthz/", core_views.healthz, name="healthz"),
    path("telegram/webhook/", bot_views.webhook, name="telegram_webhook"),
    path("robots.txt", core_views.robots_txt, name="robots_txt"),
    path(
        "sitemap.xml",
        cache_page(60 * 60)(sitemap_views.sitemap),
        {"sitemaps": SITEMAPS, "template_name": "seo/sitemap.xml"},
        name="sitemap",
    ),
    # QR ichidagi manzil (tilsiz): tegishli tildagi sahifaga yo'naltiradi
    path("verify/<str:token>/", certificate_views.verify_redirect, name="verify_redirect"),
    # Telefondagi test (trener ekranidagi QR): login'siz, tilsiz qisqa manzil
    path("t/", include("apps.curriculum.quiz_urls")),
]

# Ommaviy sahifalar: /uz/, /oz/, /ru/
urlpatterns += i18n_patterns(
    path("", include("apps.core.urls")),
    path(pgettext_lazy("url", "xizmatlar/"), include("apps.services.urls")),
    path(pgettext_lazy("url", "sohalar/"), include("apps.industries.urls")),
    path(pgettext_lazy("url", "kurslar/"), include("apps.training.urls")),
    path(pgettext_lazy("url", "qonunchilik/"), include("apps.legislation.urls")),
    path("blog/", include("apps.blog.urls")),
    path(pgettext_lazy("url", "savol-javob/"), include("apps.faq.urls")),
    path(pgettext_lazy("url", "hududlar/"), include("apps.regions.urls")),
    path(pgettext_lazy("url", "mijozlar/"), include("apps.clients.urls")),
    path("verify/", include("apps.certificates.urls")),
    path("", include("apps.leads.urls")),
    prefix_default_language=True,
)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif settings.SERVE_MEDIA:
    # nginx'siz hosting: ochiq media (logotip, rasmlar) Django orqali. private/ bu yerga kirmaydi.
    urlpatterns += [
        re_path(
            rf"^{re.escape(settings.MEDIA_URL.lstrip('/'))}(?P<path>.*)$",
            serve,
            {"document_root": settings.MEDIA_ROOT},
        )
    ]
