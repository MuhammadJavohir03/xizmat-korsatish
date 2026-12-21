import pytest
from django.core.cache import cache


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
