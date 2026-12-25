import datetime as dt
from unittest import mock

import pytest
from django.core.cache import cache
from django.urls import reverse

from apps.core import metrika_api
from apps.core.models import SiteSettings

pytestmark = pytest.mark.django_db

TODAY = dt.date(2026, 12, 26)
TOKEN = "y0_test_token_1234"


@pytest.fixture(autouse=True)
def metrika(settings):
    settings.YANDEX_METRIKA_TOKEN = TOKEN
    obj = SiteSettings.load()
    obj.yandex_metrika_id = "115750376"
    obj.save()
    cache.clear()


def ok(body):
    return mock.Mock(status_code=200, json=lambda: body)


def fake_get(url, params=None, headers=None, timeout=None):
    assert headers["Authorization"] == f"OAuth {TOKEN}"
    params = params or {}
    if url.endswith("/goals"):
        return ok(
            {
                "goals": [
                    {"id": 7, "name": "Telefon", "conditions": []},
                    {"id": 42, "name": "Ariza yuborildi", "conditions": [{"url": "lead"}]},
                ]
            }
        )
    if url.endswith("/bytime"):
        return ok(
            {
                "data": [{"metrics": [[1, 3, 6], [1, 2, 5], [0, 1, 2]]}],
                "time_intervals": [
                    ["2026-12-24", "2026-12-24"],
                    ["2026-12-25", "2026-12-25"],
                    ["2026-12-26", "2026-12-26"],
                ],
            }
        )
    dimension = params.get("dimensions")
    if dimension is None:
        if "goal42conversionRate" in params["metrics"]:
            return ok({"totals": [2, 1.5, 3, 30.0]})
        current = params["date1"] == "2026-11-27"
        visits = 10 if current else 5
        return ok({"totals": [visits, 8, 25, 40.0, 2.5, 95, 60.0]})
    if dimension == "ym:s:hour":
        return ok({"data": [{"dimensions": [{"id": "9", "name": "09:00"}], "metrics": [4]}]})
    if dimension == "ym:s:dayOfWeek":
        return ok({"data": [{"dimensions": [{"id": "1", "name": "понедельник"}], "metrics": [3]}]})
    if dimension == "ym:s:browser":
        return mock.Mock(status_code=400, json=lambda: {"message": "bad dimension"})
    if dimension == "ym:s:regionCity":
        return ok({"data": [{"dimensions": [{"name": "Ташкент"}], "metrics": [5, 1]}]})
    return ok({"data": [{"dimensions": [{"name": f"row {dimension}"}], "metrics": [2, 0]}]})


def build():
    with mock.patch("apps.core.metrika_api.httpx.get", fake_get):
        return metrika_api.build("30", today=TODAY)


def test_build_report():
    data = build()
    totals = {c["key"]: c for c in data["totals"]}
    assert totals["visits"]["value"] == 10 and totals["visits"]["change"] == 100
    assert totals["duration"]["value"] == "1:35"
    assert data["lead"]["id"] == 42 and data["lead_total"] == 3
    assert data["conversion"] == 30.0
    assert [d["visits"] for d in data["chart"]] == [1, 3, 6]
    assert data["chart"][-1]["label"] == "26.12"
    assert data["hours"][9]["value"] == 4 and len(data["hours"]) == 24
    assert data["weekdays"][0]["label"] == "понедельник"
    assert data["goals"][0]["name"] == "Ariza yuborildi" and data["goals"][0]["reaches"] == 2
    boxes = {b["key"]: b for s in data["sections"] for b in s["boxes"]}
    assert boxes["cities"]["rows"][0] == {"name": "Ташкент", "value": 5, "leads": 1, "share": 50}
    assert boxes["browsers"]["failed"] and data["failed"] == ["browsers"]


def test_period_dates():
    assert metrika_api.period_dates("today", TODAY)[:2] == (TODAY, TODAY)
    d1, d2, p1, p2 = metrika_api.period_dates("7", TODAY)
    assert (d1, d2) == (dt.date(2026, 12, 20), TODAY)
    assert (p1, p2) == (dt.date(2026, 12, 13), dt.date(2026, 12, 19))


def test_report_cached_and_errors_soft():
    calls = []

    def counting(*args, **kwargs):
        calls.append(1)
        return fake_get(*args, **kwargs)

    with mock.patch("apps.core.metrika_api.httpx.get", counting):
        metrika_api.report("30")
        first = len(calls)
        metrika_api.report("30")
    assert first > 10 and len(calls) == first

    cache.clear()
    bad = mock.Mock(status_code=403, json=lambda: {"message": "Access denied"})
    with mock.patch("apps.core.metrika_api.httpx.get", return_value=bad):
        data = metrika_api.report("30")
    assert data["error"].startswith("403") and TOKEN not in data["error"]


def test_not_configured_without_token(settings):
    settings.YANDEX_METRIKA_TOKEN = ""
    assert metrika_api.report() is None


def test_page_and_data_views(admin_client):
    page = admin_client.get(reverse("admin_metrika"))
    assert page.status_code == 200 and 'id="ym-report"' in page.content.decode()
    with mock.patch("apps.core.metrika_api.httpx.get", fake_get):
        response = admin_client.get(reverse("admin_metrika_data") + "?period=30")
    html = response.content.decode()
    assert response.status_code == 200
    assert "Ташкент" in html and "Ariza yuborildi" in html and "Vebvizor" in html


def test_data_view_hint_without_token(admin_client, settings):
    settings.YANDEX_METRIKA_TOKEN = ""
    html = admin_client.get(reverse("admin_metrika_data")).content.decode()
    assert "YANDEX_METRIKA_TOKEN" in html


def test_error_shows_masked_token(admin_client):
    bad = mock.Mock(status_code=403, json=lambda: {"message": "Invalid oauth_token"})
    with mock.patch("apps.core.metrika_api.httpx.get", return_value=bad):
        html = admin_client.get(reverse("admin_metrika_data")).content.decode()
    assert "y0_t…1234 (18)" in html and TOKEN not in html


def test_requires_staff(client):
    assert client.get(reverse("admin_metrika")).status_code == 302
    assert client.get(reverse("admin_metrika_data")).status_code == 302


def test_dashboard_links_to_page_without_report(admin_client):
    html = admin_client.get(reverse("admin:index")).content.decode()
    assert reverse("admin_metrika") in html and 'id="ym-report"' not in html
