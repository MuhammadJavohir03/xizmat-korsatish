"""Admin'da tanlanadigan ikonkalar ro'yxati (templates/icons/_list.txt bilan bir xil)."""

from functools import cache

from django.conf import settings


@cache
def icon_names() -> list[str]:
    path = settings.BASE_DIR / "templates" / "icons" / "_list.txt"
    return sorted(set(path.read_text(encoding="utf-8").split()))


def icon_choices():
    return [(name, name) for name in icon_names()]
