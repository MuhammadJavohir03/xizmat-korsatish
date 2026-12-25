"""Admin panelning (Django va Unfold) o'zbekchaga tarjima qilinmagan matnlari.

Django'ning uz katalogi to'liq emas, Unfold'da esa uz tarjima umuman yo'q. Shu yerdagi matnlar
makemessages orqali bizning locale/ ga tushadi va o'sha yerda tarjima qilinadi (LOCALE_PATHS
birinchi o'qiladi). Kod bu ro'yxatni ishlatmaydi.
"""

from django.utils.translation import gettext_noop

STRINGS = [
    gettext_noop("History"),
    gettext_noop("General"),
    gettext_noop("Save and add another"),
    gettext_noop("Save and continue editing"),
    gettext_noop("Save and view"),
    gettext_noop("All applications"),
    gettext_noop("Search apps and models..."),
    gettext_noop("Type to search"),
    gettext_noop("Filters"),
    gettext_noop("Apply Filters"),
    gettext_noop("Clear all filters"),
    gettext_noop("Hide counts"),
    gettext_noop("Show counts"),
    gettext_noop("Run the selected action"),
    gettext_noop("Run"),
    gettext_noop("Clear selection"),
    gettext_noop("Change password"),
    gettext_noop("Log out"),
    gettext_noop("Light"),
    gettext_noop("Dark"),
    gettext_noop("System"),
    gettext_noop("Previous"),
    gettext_noop("Next"),
]
