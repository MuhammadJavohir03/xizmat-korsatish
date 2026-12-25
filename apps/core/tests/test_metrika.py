import pytest
from django.urls import reverse

from apps.core.models import SiteSettings

pytestmark = pytest.mark.django_db


def _set_counter(value):
    settings_obj = SiteSettings.load()
    settings_obj.yandex_metrika_id = value
    settings_obj.save()


def test_no_metrika_without_counter(client):
    _set_counter("")
    assert "metrika.js" not in client.get("/uz/").content.decode()


def test_metrika_script_with_counter(client):
    _set_counter("98765432")
    response = client.get("/uz/")
    html = response.content.decode()
    assert 'data-counter="98765432"' in html and "metrika.js" in html
    csp = response.headers["Content-Security-Policy"]
    assert "https://mc.yandex.ru" in csp and "unsafe-inline" not in csp


def test_metrika_id_must_be_digits():
    from django.core.exceptions import ValidationError

    obj = SiteSettings.load()
    obj.yandex_metrika_id = "98765<script>"
    with pytest.raises(ValidationError):
        obj.full_clean()


def test_privacy_mentions_metrika_only_when_enabled(client):
    url = reverse("core:privacy")
    _set_counter("")
    assert "Yandex Metrika" not in client.get(url).content.decode()
    _set_counter("98765432")
    assert "Yandex Metrika" in client.get(url).content.decode()


def test_status_check_relaxes_only_styles(client):
    _set_counter("115750376")
    normal = client.get("/uz/").headers["Content-Security-Policy"]
    assert "unsafe-inline" not in normal
    check = client.get("/uz/?_ym_status-check=115750376&_ym_lang=ru").headers[
        "Content-Security-Policy"
    ]
    style = next(d for d in check.split(";") if d.strip().startswith("style-src"))
    script = next(d for d in check.split(";") if d.strip().startswith("script-src"))
    assert "'unsafe-inline'" in style
    assert "unsafe-inline" not in script
