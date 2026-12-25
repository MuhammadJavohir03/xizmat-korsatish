import datetime as dt
from unittest import mock

import pytest
from django.core.cache import cache
from django.urls import reverse

from apps.core import metrika_api
from apps.core.models import SiteSettings

pytestmark = pytest.mark.django_db

TODAY = dt.date(2026, 12, 26)


@pytest.fixture(autouse=True)
def metrika(settings):
    settings.YANDEX_METRIKA_TOKEN = "y0_test_token_1234"
    obj = SiteSettings.load()
    obj.yandex_metrika_id = "115750376"
    obj.save()
    cache.clear()


def fake_get(url, params=None, headers=None, timeout=None):
    assert headers["Authorization"] == "OAuth y0_test_token_1234"
    if url.endswith("/goals"):
        body = {"goals": [{"id": 42, "conditions": [{"type": "exact", "url": "lead"}]}]}
    elif url.endswith("/bytime"):
        visits = [1] * 30 + [2] * 29 + [10]
        leads = [0] * 59 + [3]
        body = {"data": [{"metrics": [visits, leads]}]}
    elif params["dimensions"] == "ym:s:lastTrafficSource":
        body = {
            "data": [{"dimensions": [{"name": "Переходы из поисковых систем"}], "metrics": [40, 2]}]
        }
    elif params["dimensions"] == "ym:s:regionCity":
        body = {"data": [{"dimensions": [{"name": "Ташкент"}], "metrics": [25, 1]}]}
    elif params["dimensions"] == "ym:pv:URLPath":
        body = {"data": [{"dimensions": [{"name": "/uz/"}], "metrics": [55]}]}
    else:
        body = {
            "data": [
                {"dimensions": [{"name": "Смартфоны"}], "metrics": [30]},
                {"dimensions": [{"name": "ПК"}], "metrics": [10]},
            ]
        }
    return mock.Mock(status_code=200, json=lambda: body)


def test_fetch_builds_summary():
    with mock.patch("apps.core.metrika_api.httpx.get", fake_get):
        data = metrika_api.fetch(today=TODAY)
    today, week, month = data["cards"]
    assert today["visits"] == 10 and today["leads"] == 3
    assert week["visits"] == 2 * 6 + 10
    assert month["visits"] == 2 * 29 + 10 and month["change"] == round((68 - 30) * 100 / 30)
    assert data["conversion"] == round(3 * 100 / 68, 1)
    assert len(data["chart"]) == 30 and data["chart"][-1]["height"] == 100
    assert data["sources"][0]["values"] == [40, 2]
    assert [d["share"] for d in data["devices"]] == [75, 25]
    assert data["regions"][0] == {"name": "Ташкент", "values": [25, 1]}


def test_summary_cached_and_errors_soft():
    calls = []

    def counting(*args, **kwargs):
        calls.append(1)
        return fake_get(*args, **kwargs)

    with mock.patch("apps.core.metrika_api.httpx.get", counting):
        metrika_api.summary()
        metrika_api.summary()
    assert len(calls) == 6  # ikkinchisi keshdan

    cache.clear()
    bad = mock.Mock(status_code=403, json=lambda: {"message": "Access denied"})
    with mock.patch("apps.core.metrika_api.httpx.get", return_value=bad):
        data = metrika_api.summary()
    assert data["error"].startswith("403") and "y0_test_token_1234" not in data["error"]


def test_not_configured_without_token(settings):
    settings.YANDEX_METRIKA_TOKEN = ""
    assert metrika_api.summary() is None


def test_panel_view(admin_client):
    with mock.patch("apps.core.metrika_api.httpx.get", fake_get):
        response = admin_client.get(reverse("admin_metrika_panel"))
    html = response.content.decode()
    assert response.status_code == 200
    assert "Tashriflar bugun" in html and "Смартфоны" in html and "Ташкент" in html


def test_panel_hint_without_token(admin_client, settings):
    settings.YANDEX_METRIKA_TOKEN = ""
    html = admin_client.get(reverse("admin_metrika_panel")).content.decode()
    assert "YANDEX_METRIKA_TOKEN" in html


def test_panel_requires_staff(client):
    response = client.get(reverse("admin_metrika_panel"))
    assert response.status_code == 302


def test_dashboard_has_placeholder(admin_client):
    html = admin_client.get(reverse("admin:index")).content.decode()
    assert 'id="dash-metrika"' in html


def test_error_shows_masked_token_length(admin_client):
    bad = mock.Mock(status_code=403, json=lambda: {"message": "Invalid oauth_token"})
    with mock.patch("apps.core.metrika_api.httpx.get", return_value=bad):
        html = admin_client.get(reverse("admin_metrika_panel")).content.decode()
    assert "y0_t…1234 (18)" in html and "y0_test_token_1234" not in html
