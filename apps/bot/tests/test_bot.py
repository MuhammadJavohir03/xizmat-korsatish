import datetime as dt
import json
from unittest import mock

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse

from apps.bot import api, reminders
from apps.bot.models import Chat, Reminder, ReminderLog
from apps.certificates.models import VerificationLog

ADMIN_GROUP = -5279789590
USER_ID = 111222333

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def bot_settings(settings):
    settings.TELEGRAM_BOT_TOKEN = "123:abc"
    settings.TELEGRAM_CHAT_ID = str(ADMIN_GROUP)
    settings.TELEGRAM_WEBHOOK_SECRET = ""
    cache.clear()


class FakeTelegram:
    """httpx.post o'rniga: har chaqiruvni yozib boradi va "ok" qaytaradi."""

    def __init__(self, status=200):
        self.calls = []
        self.status = status

    def __call__(self, url, json=None, timeout=None):
        self.calls.append((url.rsplit("/", 1)[1], json or {}))
        body = {"ok": self.status == 200, "result": {"username": "testbot", "first_name": "Bot"}}
        if self.status != 200:
            body["description"] = "Forbidden: bot was blocked by the user"
        return mock.Mock(status_code=self.status, json=lambda: body, text="")

    def sent(self, chat_id=None):
        return [
            p
            for method, p in self.calls
            if method == "sendMessage" and (chat_id is None or p["chat_id"] == chat_id)
        ]


@pytest.fixture
def tg():
    fake = FakeTelegram()
    with mock.patch("apps.bot.api.httpx.post", fake):
        yield fake


def post_update(client, update, secret=None):
    return client.post(
        reverse("telegram_webhook"),
        data=json.dumps(update),
        content_type="application/json",
        headers={"X-Telegram-Bot-Api-Secret-Token": secret or api.webhook_secret()},
    )


_update_id = iter(range(1, 10_000))


def private_message(text=None, user_id=USER_ID, language="uz", **extra):
    message = {
        "message_id": 1,
        "from": {"id": user_id, "first_name": "Aziz", "language_code": language},
        "chat": {"id": user_id, "type": "private", "first_name": "Aziz", "username": "aziz"},
        **extra,
    }
    if text is not None:
        message["text"] = text
    return {"update_id": next(_update_id), "message": message}


def group_message(text, chat_id=ADMIN_GROUP):
    return {
        "update_id": next(_update_id),
        "message": {
            "message_id": 1,
            "from": {"id": USER_ID, "first_name": "Aziz"},
            "chat": {"id": chat_id, "type": "group", "title": "Arizalar"},
            "text": text,
        },
    }


# --- webhook himoyasi --------------------------------------------------------------------------


def test_webhook_rejects_wrong_secret(client, tg):
    response = post_update(client, private_message("/start"), secret="wrong")
    assert response.status_code == 403
    assert tg.calls == [] and not Chat.objects.exists()


def test_webhook_disabled_without_token(client, settings, tg):
    settings.TELEGRAM_BOT_TOKEN = ""
    assert post_update(client, private_message("/start")).status_code == 404


def test_webhook_only_post(client):
    assert client.get(reverse("telegram_webhook")).status_code == 405


def test_duplicate_update_answered_once(client, tg):
    update = private_message("/start")
    post_update(client, update)
    post_update(client, update)
    assert len(tg.sent()) == 1


def test_handler_error_still_returns_200(client, tg):
    with mock.patch("apps.bot.handlers.handle_message", side_effect=RuntimeError("x")):
        assert post_update(client, private_message("/start")).status_code == 200


# --- /start, til -------------------------------------------------------------------------------


def test_start_creates_chat_and_shows_keyboard(client, tg):
    assert post_update(client, private_message("/start")).status_code == 200
    chat = Chat.objects.get(chat_id=USER_ID)
    assert chat.kind == Chat.Kind.PRIVATE and chat.title == "Aziz" and chat.username == "aziz"
    (message,) = tg.sent(USER_ID)
    assert "Assalomu alaykum" in message["text"]
    buttons = [b for row in message["reply_markup"]["keyboard"] for b in row]
    assert any(b.get("request_contact") for b in buttons)


def test_russian_user_gets_russian(client, tg):
    post_update(client, private_message("/start", language="ru"))
    assert Chat.objects.get().language == "ru"
    assert "Здравствуйте" in tg.sent()[0]["text"]


def test_language_switch(client, tg):
    post_update(client, private_message("/til"))
    markup = tg.sent()[0]["reply_markup"]["inline_keyboard"]
    assert [row[0]["callback_data"] for row in markup] == ["lang:uz", "lang:oz", "lang:ru"]
    post_update(
        client,
        {
            "update_id": next(_update_id),
            "callback_query": {
                "id": "q1",
                "from": {"id": USER_ID},
                "data": "lang:oz",
                "message": {"chat": {"id": USER_ID, "type": "private"}},
            },
        },
    )
    assert Chat.objects.get().language == "oz"
    assert "Ассалому алайкум" in tg.sent()[-1]["text"]


def test_blocked_user_marked_inactive(client):
    Chat.objects.create(chat_id=USER_ID)
    with mock.patch("apps.bot.api.httpx.post", FakeTelegram(status=403)):
        assert api.send(USER_ID, "salom") is False
    assert Chat.objects.get().is_active is False


# --- sertifikat tekshirish ---------------------------------------------------------------------


def test_verify_certificate(client, tg, issued):
    post_update(client, private_message(f"{issued.number} karimov"))
    text = tg.sent()[0]["text"]
    assert "Amal qiladi" in text and issued.number in text
    assert issued.get_verify_url() in text
    assert "1990" not in text  # tug'ilgan sana chiqmaydi
    log = VerificationLog.objects.get()
    assert log.method == "telegram" and log.success and log.certificate == issued
    issued.refresh_from_db()
    assert issued.verification_count == 1


def test_verify_requires_surname(client, tg, issued):
    post_update(client, private_message(issued.number))
    assert "familiyasini" in tg.sent()[0]["text"]
    assert not VerificationLog.objects.exists()


def test_verify_wrong_surname(client, tg, issued):
    post_update(client, private_message(f"{issued.number} Boshqa"))
    assert "topilmadi" in tg.sent()[0]["text"]
    assert VerificationLog.objects.get().success is False


def test_verify_rate_limited(client, tg, issued):
    for _i in range(12):
        post_update(client, private_message(f"{issued.number} Boshqa"))
    assert "Juda ko'p urinish" in tg.sent()[-1]["text"]
    assert VerificationLog.objects.count() == 10


# --- telefon raqam ------------------------------------------------------------------------------


def contact(phone, user_id=USER_ID):
    return private_message(
        contact={"phone_number": phone, "user_id": user_id, "first_name": "Aziz"}
    )


def test_contact_links_organization(client, tg, organization):
    organization.phone = "+998 (90) 123-45-67, 71 200 00 00"
    organization.save()
    post_update(client, contact("998901234567"))
    chat = Chat.objects.get()
    assert chat.phone == "+998901234567"
    assert list(chat.organizations.all()) == [organization]
    assert "obuna bo'ldingiz" in tg.sent(USER_ID)[0]["text"]
    (staff,) = tg.sent(ADMIN_GROUP)
    assert organization.name in staff["text"] or "Namuna" in staff["text"]
    assert "+998 90 123-45-67" in staff["text"]


def test_contact_unknown_phone_asks_staff(client, tg, organization):
    post_update(client, contact("+998911112233"))
    assert not Chat.objects.get().organizations.exists()
    assert "topilmadi" in tg.sent(USER_ID)[0]["text"]
    assert "admin panelda" in tg.sent(ADMIN_GROUP)[0]["text"]


def test_foreign_contact_rejected(client, tg, organization):
    organization.phone = "901234567"
    organization.save()
    post_update(client, contact("+998901234567", user_id=999))
    chat = Chat.objects.get()
    assert chat.phone == "" and not chat.organizations.exists()
    assert tg.sent(ADMIN_GROUP) == []


def test_contact_matches_converted_lead(client, tg, organization):
    from apps.leads.models import Lead

    Lead.objects.create(name="Aziz", phone="+998901234567", organization=organization, consent=True)
    post_update(client, contact("+998901234567"))
    assert list(Chat.objects.get().organizations.all()) == [organization]


def test_deadlines_lists_certificates(client, tg, issued, organization):
    chat = Chat.objects.create(chat_id=USER_ID)
    chat.organizations.add(organization)
    post_update(client, private_message("/muddatlar"))
    text = tg.sent()[0]["text"]
    assert issued.number in text and "Karimov" in text


def test_deadlines_without_organization(client, tg):
    post_update(client, private_message("📋 Muddatlar"))
    assert "bog'lanmagansiz" in tg.sent()[0]["text"]


def test_admin_link_notifies_user(admin_client, tg, organization):
    chat = Chat.objects.create(chat_id=USER_ID, title="Aziz")
    url = reverse("admin:bot_chat_change", args=[chat.pk])
    response = admin_client.post(
        url,
        {"organizations": [organization.pk], "language": "uz", "is_active": "on"},
    )
    assert response.status_code == 302, response.content.decode()[:2000]
    assert list(chat.organizations.all()) == [organization]
    assert "bog'landingiz" in tg.sent(USER_ID)[0]["text"]


def test_one_subscriber_per_organization(client, tg, organization):
    organization.phone = "+998901234567"
    organization.save()
    first = Chat.objects.create(chat_id=555, title="Birinchi")
    first.organizations.add(organization)
    post_update(client, contact("+998901234567"))
    chat = Chat.objects.get(chat_id=USER_ID)
    assert not chat.organizations.exists()
    assert "boshqa raqam allaqachon" in tg.sent(USER_ID)[0]["text"]
    assert "boshqa obunachi bor" in tg.sent(ADMIN_GROUP)[0]["text"]


def test_admin_may_link_second_subscriber(admin_client, tg, organization):
    Chat.objects.create(chat_id=555, title="Birinchi").organizations.add(organization)
    chat = Chat.objects.create(chat_id=USER_ID, title="Aziz", phone="+998901234567")
    response = admin_client.post(
        reverse("admin:bot_chat_change", args=[chat.pk]),
        {"organizations": [organization.pk], "language": "uz", "is_active": "on"},
        follow=True,
    )
    assert "boshqa obunachi ham bor" in response.content.decode()
    assert list(chat.organizations.all()) == [organization]
    (log,) = tg.sent(ADMIN_GROUP)
    assert "Bog'landi" in log["text"] and organization.name in log["text"]
    assert "+998 90 123-45-67" in log["text"] and "Kim o'zgartirdi" in log["text"]


def test_admin_unlink_and_delete_are_logged(admin_client, tg, organization):
    organization.phone = ""
    organization.save()
    chat = Chat.objects.create(chat_id=USER_ID, title="Aziz", phone="+998901234567")
    chat.organizations.add(organization)
    url = reverse("admin:bot_chat_change", args=[chat.pk])
    admin_client.post(url, {"organizations": [], "language": "uz", "is_active": "on"})
    text = tg.sent(ADMIN_GROUP)[-1]["text"]
    assert "Uzildi" in text and "kartasidan o'chirildi" in text

    chat.organizations.add(organization)
    admin_client.post(reverse("admin:bot_chat_delete", args=[chat.pk]), {"post": "yes"})
    assert not Chat.objects.exists()
    text = tg.sent(ADMIN_GROUP)[-1]["text"]
    assert "o'chirildi" in text and organization.name in text
    organization.refresh_from_db()
    assert organization.phone == ""


def test_admin_resave_own_organization_ok(admin_client, tg, organization):
    chat = Chat.objects.create(chat_id=USER_ID, title="Aziz")
    chat.organizations.add(organization)
    response = admin_client.post(
        reverse("admin:bot_chat_change", args=[chat.pk]),
        {"organizations": [organization.pk], "language": "ru", "is_active": "on"},
    )
    assert response.status_code == 302


# --- xodimlar ----------------------------------------------------------------------------------


def test_status_in_admin_group(client, tg, issued):
    post_update(client, group_message("/holat@testbot"))
    text = tg.sent(ADMIN_GROUP)[0]["text"]
    assert "Qisqa hisobot" in text and "Arizalar" in text


def test_status_refused_for_customers(client, tg):
    post_update(client, private_message("/holat"))
    assert "faqat xodimlar" in tg.sent()[0]["text"]


def test_status_for_staff_chat(client, tg):
    Chat.objects.create(chat_id=USER_ID, is_staff=True)
    post_update(client, private_message("/holat"))
    assert "Qisqa hisobot" in tg.sent()[0]["text"]


def test_group_ignores_plain_text(client, tg):
    post_update(client, group_message("salom hammaga"))
    assert tg.sent() == []


# --- eslatmalar --------------------------------------------------------------------------------


def test_certificate_reminders(tg, issued, organization):
    chat = Chat.objects.create(chat_id=USER_ID, language="ru")
    chat.organizations.add(organization)
    day = issued.valid_until - dt.timedelta(days=20)

    result = reminders.run(today=day)
    assert result == {**result, "items": 1, "clients": 1, "staff": 1}
    client_text = tg.sent(USER_ID)[0]["text"]
    assert issued.number in client_text and "20" in client_text
    assert "Сертификат" in client_text  # mijoz tilida
    assert issued.number in tg.sent(ADMIN_GROUP)[0]["text"]
    assert ReminderLog.objects.filter(key=f"cert:{issued.pk}:30").exists()

    assert reminders.run(today=day + dt.timedelta(days=1))["items"] == 0  # takrorlanmaydi
    assert reminders.run(today=issued.valid_until - dt.timedelta(days=5))["items"] == 1  # 7 kun
    assert reminders.run(today=issued.valid_until)["items"] == 1  # 1 kun / bugun
    assert reminders.run(today=issued.valid_until)["items"] == 0


def test_unsubscribed_organization_flagged_for_staff(tg, issued):
    reminders.run(today=issued.valid_until - dt.timedelta(days=3))
    assert tg.sent(USER_ID) == []
    assert "qo'ng'iroq qiling" in tg.sent(ADMIN_GROUP)[0]["text"]


def test_reminder_not_marked_when_sending_fails(issued):
    with mock.patch("apps.bot.api.httpx.post", FakeTelegram(status=500)):
        reminders.run(today=issued.valid_until - dt.timedelta(days=3))
    assert not ReminderLog.objects.exists()  # ertaga qayta urinadi


def test_dry_run_sends_nothing(tg, issued):
    result = reminders.run(today=issued.valid_until - dt.timedelta(days=3), dry_run=True)
    assert result["messages"] and tg.calls == []
    assert not ReminderLog.objects.exists()


def test_staff_task_repeats_yearly(tg):
    task = Reminder.objects.create(
        title="Domen to'lovi", due_date=dt.date(2026, 1, 10), repeat_months=12, note="ahost.uz"
    )
    reminders.run(today=dt.date(2026, 12, 25))
    task.refresh_from_db()
    assert task.due_date == dt.date(2027, 1, 10)
    text = tg.sent(ADMIN_GROUP)[0]["text"]
    assert "Domen to'lovi" in text and "ahost.uz" in text
    assert tg.sent(USER_ID) == []


def test_one_time_task_expires(tg):
    Reminder.objects.create(title="SMS balans", due_date=dt.date(2026, 12, 1))
    assert reminders.run(today=dt.date(2026, 12, 25))["items"] == 0


def test_add_months_end_of_month():
    assert reminders.add_months(dt.date(2026, 1, 31), 1) == dt.date(2026, 2, 28)
    assert reminders.add_months(dt.date(2026, 11, 15), 3) == dt.date(2027, 2, 15)


# --- boshqaruv buyruqlari -----------------------------------------------------------------------


@override_settings(SITE_DOMAIN="magrur.uz", SITE_SCHEME="https")
def test_webhook_command_sets_secret(tg):
    call_command("bot_webhook", "--set", stdout=mock.Mock())
    (params,) = [p for method, p in tg.calls if method == "setWebhook"]
    assert params["url"] == "https://magrur.uz/telegram/webhook/"
    assert params["secret_token"] == api.webhook_secret()
    assert len(api.webhook_secret()) == 64


@override_settings(SITE_DOMAIN="localhost:8000", SITE_SCHEME="http")
def test_webhook_command_requires_https(tg):
    from django.core.management import CommandError

    with pytest.raises(CommandError):
        call_command("bot_webhook", "--set", stdout=mock.Mock())


def test_token_from_env_is_sanitized(monkeypatch):
    import importlib

    import config.settings.base as base

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", ' "123:AbC-d_e\u200b "\n')
    assert importlib.reload(base).TELEGRAM_BOT_TOKEN == "123:AbC-d_e"
    good = "9263608536:AAH" + "x" * 32
    for raw in (f"{good}\n02:11", f"{good} 02:11", f"{good}02:11", f'"{good}"'):
        monkeypatch.setenv("TELEGRAM_BOT_TOKEN", raw)
        assert good == importlib.reload(base).TELEGRAM_BOT_TOKEN, raw
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN")
    importlib.reload(base)


# --- autopilot: webhook va eslatmalar cron'siz ---


def _at(hour):
    from django.utils import timezone

    now = timezone.localtime().replace(hour=hour, minute=5)
    return mock.patch("apps.bot.autopilot.timezone.localtime", return_value=now)


@pytest.fixture
def autopilot_on(settings):
    settings.BOT_AUTOPILOT = True


def test_autopilot_sets_webhook_once(tg, autopilot_on):
    from apps.bot import autopilot

    with _at(8):
        autopilot.tick(sync=True)
        autopilot.tick(sync=True)
    methods = [m for m, _ in tg.calls]
    assert methods.count("getWebhookInfo") == 1
    assert methods.count("setWebhook") == 1
    params = dict(tg.calls)["setWebhook"]
    assert params["url"] == "https://sertifikat.test/telegram/webhook/"
    assert params["secret_token"] == api.webhook_secret()


def test_autopilot_reconnects_right_after_token_change(tg, autopilot_on, settings):
    """BotFather'da yangi token: 6 soat kutmasdan webhook qayta tekshiriladi va ulanadi."""
    from apps.bot import autopilot

    with _at(8):
        autopilot.tick(sync=True)
        settings.TELEGRAM_BOT_TOKEN = "456:new"
        autopilot.tick(sync=True)
    methods = [m for m, _ in tg.calls]
    assert methods.count("getWebhookInfo") == 2
    assert methods.count("setWebhook") == 2


def test_autopilot_skips_set_when_url_matches(autopilot_on):
    from apps.bot import autopilot

    class Fake(FakeTelegram):
        def __call__(self, url, json=None, timeout=None):
            self.calls.append((url.rsplit("/", 1)[1], json or {}))
            body = {"ok": True, "result": {"url": "https://sertifikat.test/telegram/webhook/"}}
            return mock.Mock(status_code=200, json=lambda: body, text="")

    fake = Fake()
    with mock.patch("apps.bot.api.httpx.post", fake), _at(8):
        autopilot.tick(sync=True)
    assert [m for m, _ in fake.calls] == ["getMe", "getWebhookInfo", "getChat"]


def test_autopilot_no_webhook_without_https(tg, autopilot_on, settings):
    from apps.bot import autopilot

    settings.SITE_DOMAIN = "localhost:8000"
    with _at(8):
        autopilot.tick(sync=True)
    assert tg.calls == []


def test_autopilot_reminders_once_per_day_after_hour(tg, autopilot_on):
    from apps.bot import autopilot

    with mock.patch("apps.bot.autopilot.reminders.run", return_value={"items": 0}) as run:
        with _at(8):
            autopilot.tick(sync=True)
        assert run.call_count == 0
        with _at(10):
            autopilot.tick(sync=True)
            autopilot.tick(sync=True)
        assert run.call_count == 1


def test_autopilot_retries_after_failure(tg, autopilot_on):
    from apps.bot import autopilot

    with mock.patch("apps.bot.autopilot.reminders.run", side_effect=RuntimeError("x")) as run:
        with _at(10):
            autopilot.tick(sync=True)
            autopilot.daily_reminders()
        assert run.call_count == 1  # 15 daqiqa band, keyin qayta urinadi
    assert autopilot.RETRY_SECONDS < 86400


def test_autopilot_off_by_default(tg):
    from apps.bot import autopilot

    autopilot.tick(sync=True)
    assert tg.calls == []


def test_middleware_does_not_break_requests(client, tg, autopilot_on):
    with mock.patch("apps.bot.autopilot.tick", side_effect=RuntimeError("x")):
        response = client.get("/robots.txt")
    assert response.status_code in (200, 404)


# --- korxona kartasidagi telefon ---


def test_admin_link_fills_empty_org_phone(admin_client, tg, organization):
    organization.phone = ""
    organization.save()
    chat = Chat.objects.create(chat_id=USER_ID, title="Aziz", phone="+998901234567")
    url = reverse("admin:bot_chat_change", args=[chat.pk])
    admin_client.post(
        url, {"organizations": [organization.pk], "language": "uz", "is_active": "on"}
    )
    organization.refresh_from_db()
    assert organization.phone == "+998901234567"

    admin_client.post(url, {"organizations": [], "language": "uz", "is_active": "on"})
    organization.refresh_from_db()
    assert organization.phone == ""
    assert not chat.phone_filled.exists()


def test_deleting_chat_clears_filled_phone(tg, organization):
    organization.phone = ""
    organization.save()
    chat = Chat.objects.create(chat_id=USER_ID, phone="+998901234567")
    chat.organizations.add(organization)
    chat.delete()
    organization.refresh_from_db()
    assert organization.phone == ""


def test_manual_phone_is_never_cleared(tg, organization):
    organization.phone = "+998 71 200-00-00"
    organization.save()
    chat = Chat.objects.create(chat_id=USER_ID, phone="+998901234567")
    chat.organizations.add(organization)
    organization.refresh_from_db()
    assert organization.phone == "+998 71 200-00-00"  # bo'sh emas edi: tegilmaydi
    chat.delete()
    organization.refresh_from_db()
    assert organization.phone == "+998 71 200-00-00"


def test_phone_edited_by_staff_is_kept(tg, organization):
    organization.phone = ""
    organization.save()
    chat = Chat.objects.create(chat_id=USER_ID, phone="+998901234567")
    chat.organizations.add(organization)
    organization.refresh_from_db()
    organization.phone = "+998 90 765-43-21"  # xodim keyin boshqa raqam yozdi
    organization.save()
    chat.organizations.remove(organization)
    organization.refresh_from_db()
    assert organization.phone == "+998 90 765-43-21"
