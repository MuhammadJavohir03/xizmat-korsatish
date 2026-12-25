from unittest import mock

import httpx
import pytest
from django.core.cache import cache
from django.urls import reverse

from apps.bot import autopilot, health
from apps.leads.models import Lead

ADMIN_GROUP = -5279789590
HOOK = "https://example.uz/telegram/webhook/"

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def bot_settings(settings):
    settings.TELEGRAM_BOT_TOKEN = "123456:secret-tail-WXYZ"
    settings.TELEGRAM_CHAT_ID = str(ADMIN_GROUP)
    settings.TELEGRAM_WEBHOOK_SECRET = ""
    settings.SITE_SCHEME = "https"
    settings.SITE_DOMAIN = "example.uz"
    settings.BOT_AUTOPILOT = True
    cache.clear()


class Telegram:
    """httpx.post o'rniga. `down` — token xato (401); `hook` — Telegram'dagi webhook manzili."""

    def __init__(self, down=False, hook=HOOK, group_missing=False):
        self.down, self.hook, self.group_missing = down, hook, group_missing
        self.calls = []

    def __call__(self, url, json=None, timeout=None):
        method = url.rsplit("/", 1)[1]
        self.calls.append((method, json or {}))
        if self.down:
            return self._reply(401, {"ok": False, "description": "Unauthorized"})
        if method == "getChat" and self.group_missing:
            return self._reply(400, {"ok": False, "description": "Bad Request: chat not found"})
        if method == "getWebhookInfo":
            return self._reply(200, {"ok": True, "result": {"url": self.hook}})
        if method == "setWebhook":
            self.hook = json["url"]
        return self._reply(200, {"ok": True, "result": {"username": "testbot"}})

    @staticmethod
    def _reply(status, body):
        return mock.Mock(status_code=status, json=lambda: body, text=str(body))

    def methods(self):
        return [m for m, _p in self.calls]

    def sent_texts(self):
        return [p["text"] for m, p in self.calls if m == "sendMessage"]


def run(tg):
    with mock.patch("apps.bot.api.httpx.post", tg):
        return health.check()


def test_healthy():
    state = run(Telegram())
    assert state["ok"] and state["problem"] == ""


def test_lost_webhook_is_reconnected():
    """BotFather'da token yangilansa Telegram webhook'ni o'chiradi: qorovul o'zi qayta ulaydi."""
    tg = Telegram(hook="")
    assert run(tg)["ok"]
    assert "setWebhook" in tg.methods() and tg.hook == HOOK


def test_broken_token_reported():
    state = run(Telegram(down=True))
    assert not state["ok"] and "Revoke" in state["problem"]


def test_group_missing_reported():
    state = run(Telegram(group_missing=True))
    assert not state["ok"] and "TELEGRAM_CHAT_ID" in state["problem"]


def test_recovery_resends_leads_and_announces():
    run(Telegram(down=True))
    lead = Lead.objects.create(name="Aziz", phone="+998901234567", consent=True)
    tg = Telegram()
    run(tg)
    lead.refresh_from_db()
    assert lead.notified_telegram
    texts = tg.sent_texts()
    assert "Aziz" in texts[0] and "qayta ishlayapti" in texts[-1]


def test_since_kept_while_still_broken():
    first = run(Telegram(down=True))
    second = run(Telegram(down=True))
    assert second["since"] == first["since"] and second["checked"] >= first["checked"]


def test_autopilot_checks_every_15_minutes_and_retries_sooner_when_broken():
    tg = Telegram(down=True)
    with mock.patch("apps.bot.api.httpx.post", tg):
        autopilot.ensure_webhook()
        autopilot.ensure_webhook()  # kesh kaliti bor: ikkinchi marta tekshirilmaydi
    assert tg.methods().count("getMe") == 1
    assert not health.state()["ok"]


def test_admin_shows_red_badge_and_dashboard_alert(admin_client):
    run(Telegram(down=True))
    with mock.patch("apps.bot.api.httpx.post", Telegram(down=True)):
        html = admin_client.get(reverse("admin:index")).content.decode()
    assert html.count("Telegram bot ishlamayapti") >= 2  # tepadagi belgi va bosh sahifa


def test_no_badge_when_healthy(admin_client):
    run(Telegram())
    html = admin_client.get(reverse("admin:index")).content.decode()
    assert "Telegram bot ishlamayapti" not in html


def test_network_error_reported():
    def boom(url, json=None, timeout=None):
        raise httpx.ConnectTimeout("x")

    with mock.patch("apps.bot.api.httpx.post", boom):
        state = health.check()
    assert not state["ok"] and "ConnectTimeout" in state["problem"]
