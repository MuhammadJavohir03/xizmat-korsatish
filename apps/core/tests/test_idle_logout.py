"""Admin panelda faolsizlik bo'yicha avtomatik chiqish (apps/core/idle_logout.py)."""

import time

import pytest
from django.urls import reverse

from apps.core.idle_logout import SESSION_KEY

pytestmark = pytest.mark.django_db


def _set_last_activity(client, seconds_ago):
    session = client.session
    session[SESSION_KEY] = int(time.time()) - seconds_ago
    session.save()


def test_activity_is_recorded(admin_client):
    admin_client.get(reverse("admin:index"))
    assert abs(admin_client.session[SESSION_KEY] - time.time()) < 5


def test_recent_activity_keeps_session(admin_client, settings):
    _set_last_activity(admin_client, settings.ADMIN_IDLE_TIMEOUT - 10)
    assert admin_client.get(reverse("admin:index")).status_code == 200


def test_idle_session_logged_out(admin_client, settings):
    _set_last_activity(admin_client, settings.ADMIN_IDLE_TIMEOUT + settings.ADMIN_IDLE_GRACE + 5)
    url = reverse("admin:accounts_user_changelist")
    response = admin_client.get(url)
    assert response.status_code == 302
    assert response.url.startswith(reverse("admin:login")) and "next=" in response.url
    assert "_auth_user_id" not in admin_client.session
    # login sahifasida sabab ko'rsatiladi
    assert "faolsizlik" in admin_client.get(response.url).content.decode()


def test_idle_ping_returns_401(admin_client, settings):
    _set_last_activity(admin_client, settings.ADMIN_IDLE_TIMEOUT + settings.ADMIN_IDLE_GRACE + 5)
    assert admin_client.get(reverse("admin_idle_ping")).status_code == 401


def test_ping_refreshes_activity(admin_client):
    _set_last_activity(admin_client, 200)
    assert admin_client.get(reverse("admin_idle_ping")).status_code == 204
    assert abs(admin_client.session[SESSION_KEY] - time.time()) < 5


def test_public_site_not_affected(admin_client, settings):
    _set_last_activity(admin_client, settings.ADMIN_IDLE_TIMEOUT * 10)
    assert admin_client.get("/uz/").status_code == 200
    assert "_auth_user_id" in admin_client.session


def test_browser_logout_requires_post(admin_client):
    url = reverse("admin_idle_logout")
    assert admin_client.get(url).status_code == 405
    assert admin_client.post(url).status_code == 204
    assert "_auth_user_id" not in admin_client.session


def test_disabled_with_zero(admin_client, settings):
    settings.ADMIN_IDLE_TIMEOUT = 0
    _set_last_activity(admin_client, 10_000)
    assert admin_client.get(reverse("admin:index")).status_code == 200


def test_script_configured_only_when_logged_in(client, admin_client):
    page = admin_client.get(reverse("admin:index")).content.decode()
    assert "admin-idle" in page and "t=300" in page
    login_page = client.get(reverse("admin:login")).content.decode()
    assert "t=300" not in login_page
