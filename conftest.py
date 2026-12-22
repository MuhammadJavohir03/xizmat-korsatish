import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def _fixed_ratelimit_window(monkeypatch):
    """django-ratelimit oynasi soat bo'yicha (masalan, daqiqa boshidan) hisoblanadi.

    Test so'rovlari daqiqa chegarasiga to'g'ri kelsa hisoblagich nolga tushib, test tasodifan
    yiqilardi. Test davomida oyna bitta qiymatda turadi (bir soat keyin tugaydi).
    """
    import time

    from django_ratelimit import core

    window_end = int(time.time()) + 3600
    monkeypatch.setattr(core, "_get_window", lambda value, period: window_end)


@pytest.fixture(autouse=True)
def _clear_cache():
    # Ratelimit hisoblagichlari testlar orasida aralashmasin.
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def staff_user(django_user_model):
    return django_user_model.objects.create_user(
        username="xodim", password="Parol-12345", is_staff=True
    )
