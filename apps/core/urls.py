from django.urls import path
from django.utils.translation import pgettext_lazy

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path(pgettext_lazy("url", "biz-haqimizda/"), views.about, name="about"),
    path(pgettext_lazy("url", "kontaktlar/"), views.contacts, name="contacts"),
    path(pgettext_lazy("url", "litsenziyalar/"), views.licenses, name="licenses"),
    path(
        pgettext_lazy("url", "maxfiylik-siyosati/"),
        views.legal_page,
        {"kind": "privacy"},
        name="privacy",
    ),
    path(
        pgettext_lazy("url", "foydalanish-shartlari/"),
        views.legal_page,
        {"kind": "terms"},
        name="terms",
    ),
    path(
        pgettext_lazy("url", "ommaviy-oferta/"), views.legal_page, {"kind": "offer"}, name="offer"
    ),
    path("ui/", views.styleguide, name="styleguide"),
]
