"""Sayt menyusi: header, mobil menyu va footer bitta manbadan quriladi.

URL nomlari hali yaratilmagan bo'lsa (keyingi bosqichlar) havola "#" bo'ladi va `pending=True`
belgilanadi. Xizmatlar dropdown'i c) bosqichidan boshlab bazadan (Service) to'ldiriladi.
"""

from dataclasses import dataclass, field

from django.core.cache import cache
from django.urls import NoReverseMatch, reverse
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _


@dataclass
class NavItem:
    label: str
    url_name: str = ""
    hint: str = ""
    icon: str = ""
    children: list["NavItem"] = field(default_factory=list)
    href: str = ""

    @property
    def url(self) -> str:
        if self.href:
            return self.href
        if not self.url_name:
            return "#"
        try:
            return reverse(self.url_name)
        except NoReverseMatch:
            return "#"

    @property
    def pending(self) -> bool:
        return self.url == "#"


def primary_services() -> list[tuple[str, str, str, str]]:
    """Menyudagi xizmatlar: avval asosiy yo'nalishlar, keyin qolganlari. (nomi, url, izoh, ikonka).

    Til bo'yicha keshlanadi; xizmat saqlanganda kesh tozalanadi (core.signals).
    """
    key = f"core:menu:{get_language()}"
    items = cache.get(key)
    if items is None:
        from apps.services.models import Service

        items = [
            (s.menu_title, s.get_absolute_url(), s.menu_hint, s.icon or "gauge")
            for s in Service.objects.active().order_by("-is_primary", "order", "pk")
        ]
        cache.set(key, items, 60 * 60)
    return items


def main_menu() -> list[NavItem]:
    services = [
        NavItem(title, hint=hint, icon=icon, href=url)
        for title, url, hint, icon in primary_services()
    ]
    return [
        NavItem(_("Xizmatlar"), "services:list", hint=_("Xizmatlarimiz"), children=services),
        NavItem(_("O'quv kurslari"), "training:list"),
        NavItem(_("Qonunchilik"), "legislation:list"),
        NavItem(_("Blog"), "blog:list"),
        NavItem(
            _("Kompaniya"),
            "core:about",
            children=[
                NavItem(_("Biz haqimizda"), "core:about", icon="building-2"),
                NavItem(_("Litsenziyalar"), "core:licenses", icon="award"),
                NavItem(_("Sohalar"), "industries:list", icon="factory"),
                NavItem(_("Mijozlar"), "clients:list", icon="briefcase"),
                NavItem(_("Hududlar"), "regions:list", icon="map-pin"),
                NavItem(_("Savol-javob"), "faq:list", icon="info"),
            ],
        ),
        NavItem(_("Kontaktlar"), "core:contacts"),
    ]


def footer_columns() -> list[tuple[str, list[NavItem]]]:
    return [
        (
            _("Xizmatlar"),
            [
                *[NavItem(title, href=url) for title, url, _hint, _icon in primary_services()],
                NavItem(_("Barcha xizmatlar"), "services:list"),
                NavItem(_("O'quv kurslari"), "training:list"),
                NavItem(_("Guruhlar jadvali"), "training:schedule"),
                NavItem(_("Narx kalkulyatori"), "leads:calculator"),
            ],
        ),
        (
            _("Ma'lumot"),
            [
                NavItem(_("Biz haqimizda"), "core:about"),
                NavItem(_("Litsenziyalar"), "core:licenses"),
                NavItem(_("Mijozlar"), "clients:list"),
                NavItem(_("Sertifikatni tekshirish"), "certificates:verify"),
                NavItem(_("Qonunchilik"), "legislation:list"),
                NavItem(_("Blog"), "blog:list"),
                NavItem(_("Savol-javob"), "faq:list"),
            ],
        ),
    ]


def legal_links() -> list[NavItem]:
    return [
        NavItem(_("Maxfiylik siyosati"), "core:privacy"),
        NavItem(_("Foydalanish shartlari"), "core:terms"),
        NavItem(_("Ommaviy oferta"), "core:offer"),
    ]
