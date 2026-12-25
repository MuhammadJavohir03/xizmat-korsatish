from unittest import mock

import httpx
import pytest
from django.core.cache import cache
from django.urls import reverse

from apps.bot import api

ADMIN_GROUP = -5279789590

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def bot_settings(settings):
    settings.TELEGRAM_BOT_TOKEN = "123456:secret-tail-WXYZ"
    settings.TELEGRAM_CHAT_ID = str(ADMIN_GROUP)
    settings.TELEGRAM_WEBHOOK_SECRET = ""
    settings.SITE_SCHEME = "https"
    settings.SITE_DOMAIN = "example.uz"
    cache.clear()


def fake_telegram(status=200, webhook_url="https://example.uz/telegram/webhook/", error=None):
    calls = []

    def post(url, json=None, timeout=None):
        method = url.rsplit("/", 1)[1]
        calls.append((method, json or {}))
        if error:
            raise error
        if status != 200:
            body = {"ok": False, "description": "Unauthorized"}
        elif method == "getMe":
            body = {"ok": True, "result": {"username": "testbot", "first_name": "Bot"}}
        elif method == "getWebhookInfo":
            body = {"ok": True, "result": {"url": webhook_url, "pending_update_count": 0}}
        else:
            body = {"ok": True, "result": True}
        return mock.Mock(status_code=status, json=lambda: body, text="")

    post.calls = calls
    return post


def page(admin_client, **kwargs):
    with mock.patch("apps.bot.api.httpx.post", fake_telegram(**kwargs)):
        return admin_client.get(reverse("admin_bot_status")).content.decode()


def test_all_good(admin_client):
    html = page(admin_client)
    assert "@testbot" in html and "Bot ishlayapti" in html
    assert "123456:…WXYZ" in html and "secret-tail" not in html


def test_revoked_token(admin_client):
    html = page(admin_client, status=401)
    assert "Revoke" in html
    assert cache.get(api.LAST_ERROR_KEY)["status"] == 401


def test_no_network(admin_client):
    html = page(admin_client, error=httpx.ConnectTimeout("x"))
    assert "ConnectTimeout" in html and "api.telegram.org" in html


def test_webhook_elsewhere(admin_client):
    assert "boshqa manzilga" in page(admin_client, webhook_url="https://old.uz/hook/")


def test_failed_send_shown_after_success(admin_client):
    with mock.patch("apps.bot.api.httpx.post", fake_telegram()):
        api.send(ADMIN_GROUP, "ok")
    with mock.patch("apps.bot.api.httpx.post", fake_telegram(status=401)):
        api.send(ADMIN_GROUP, "fail")
    html = page(admin_client)  # getMe endi ishlaydi, lekin oxirgi yuborish xato bo'lgan
    assert "Oxirgi yuborish muvaffaqiyatsiz" in html


def test_blocked_user_is_not_bot_error(admin_client):
    with mock.patch("apps.bot.api.httpx.post", fake_telegram(status=403)):
        api.send(42, "x")
    assert cache.get(api.LAST_ERROR_KEY) is None


def test_test_message_and_webhook(admin_client):
    fake = fake_telegram()
    with mock.patch("apps.bot.api.httpx.post", fake):
        url = reverse("admin_bot_status_action")
        assert admin_client.post(url, {"action": "test"}).status_code == 302
        admin_client.post(url, {"action": "webhook"})
    methods = [m for m, _p in fake.calls]
    assert methods[0] == "sendMessage" and fake.calls[0][1]["chat_id"] == ADMIN_GROUP
    assert "setWebhook" in methods


def test_staff_without_permission_denied(client, staff_user):
    client.force_login(staff_user)
    assert client.get(reverse("admin_bot_status")).status_code == 403
    assert client.post(reverse("admin_bot_status_action"), {"action": "test"}).status_code == 403


def test_shows_token_source_and_version(admin_client, settings):
    settings.TELEGRAM_TOKEN_FROM_PROCESS_ENV = True
    html = page(admin_client)
    assert "Setup Python App" in html and "Ishlayotgan kod versiyasi" in html
