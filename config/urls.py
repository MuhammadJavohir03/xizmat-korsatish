from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.utils.translation import pgettext_lazy

from apps.core import views as core_views

# Tilsiz manzillar: admin, til almashtirish, ichki panel, texnik endpointlar.
urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
    path("panel/", include("apps.panel.urls")),
    path("healthz/", core_views.healthz, name="healthz"),
]

# Ommaviy sahifalar: /uz/, /oz/, /ru/
urlpatterns += i18n_patterns(
    path("", include("apps.core.urls")),
    path(pgettext_lazy("url", "xizmatlar/"), include("apps.services.urls")),
    path(pgettext_lazy("url", "sohalar/"), include("apps.industries.urls")),
    prefix_default_language=True,
)

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
