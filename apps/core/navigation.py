"""Sayt menyusi: header, mobil menyu va footer bitta manbadan quriladi.

URL nomlari hali yaratilmagan bo'lsa (keyingi bosqichlar) havola "#" bo'ladi va `pending=True`
belgilanadi. Xizmatlar dropdown'i c) bosqichidan boshlab bazadan (Service) to'ldiriladi.
"""

from dataclasses import dataclass, field

from django.urls import NoReverseMatch, reverse
from django.utils.translation import gettext_lazy as _


@dataclass
class NavItem:
    label: str
    url_name: str = ""
    hint: str = ""
    icon: str = ""
    children: list["NavItem"] = field(default_factory=list)

    @property
    def url(self) -> str:
        if not self.url_name:
            return "#"
        try:
            return reverse(self.url_name)
        except NoReverseMatch:
            return "#"

    @property
    def pending(self) -> bool:
        return self.url == "#"


def main_menu() -> list[NavItem]:
    return [
        NavItem(
            _("Xizmatlar"),
            "services:list",
            children=[
                NavItem(
                    _("Uskunalarni texnik tekshirish"),
                    "services:list",
                    _("Kolonnalar, bosim idishlari, qozonlar"),
                    "gauge",
                ),
                NavItem(
                    _("Xodimlarni o'qitish"),
                    "training:list",
                    _("Mehnat muhofazasi va sanoat xavfsizligi"),
                    "graduation-cap",
                ),
                NavItem(
                    _("Sertifikatlash"),
                    "certificates:verify",
                    _("QR kodli sertifikatlar reyestri"),
                    "badge-check",
                ),
                NavItem(
                    _("Ish joylarini attestatsiya"),
                    "services:list",
                    _("Mehnat sharoitlarini baholash"),
                    "clipboard-check",
                ),
            ],
        ),
        NavItem(_("O'quv kurslari"), "training:list"),
        NavItem(_("Qonunchilik"), "legislation:list"),
        NavItem(_("Blog"), "blog:list"),
        NavItem(
            _("Kompaniya"),
            "core:about",
            children=[
                NavItem(_("Biz haqimizda"), "core:about", icon="building-2"),
                NavItem(_("Litsenziyalar"), "core:licenses", icon="award"),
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
                NavItem(_("Uskunalarni texnik tekshirish"), "services:list"),
                NavItem(_("Xodimlarni o'qitish"), "training:list"),
                NavItem(_("Sertifikatlash"), "certificates:verify"),
                NavItem(_("Ish joylarini attestatsiya"), "services:list"),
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
