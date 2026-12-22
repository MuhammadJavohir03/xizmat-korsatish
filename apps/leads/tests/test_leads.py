from decimal import Decimal
from unittest import mock

import httpx
import pytest
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import translation

from apps.leads import notify, pricing
from apps.leads.forms import sign_quote
from apps.leads.models import Lead, LeadStatusChange, PriceModifier, PriceRule, PriceTier
from apps.leads.phone import format_phone, normalize_phone
from apps.services.models import Service

LANGS = ["uz", "oz", "ru"]


def url(name, lang="uz", **kwargs):
    with translation.override(lang):
        return reverse(name, kwargs=kwargs or None)


@pytest.fixture
def service(db):
    return Service.objects.create(title="Qozonlarni tekshirish", is_primary=True)


@pytest.fixture
def rule(service):
    rule = PriceRule.objects.create(
        service=service,
        unit=PriceRule.Unit.EQUIPMENT,
        base_price_per_unit=Decimal(1_000_000),
        min_total=Decimal(2_000_000),
        spread_percent=10,
        max_quantity=100,
    )
    PriceTier.objects.create(rule=rule, min_quantity=5, discount_percent=Decimal(10))
    PriceTier.objects.create(rule=rule, min_quantity=20, discount_percent=Decimal(20))
    return rule


def valid_data(**extra):
    return {
        "name": "Aziz",
        "phone": "+998 (90) 123-45-67",
        "organization_name": '"Namuna" MChJ',
        "message": "Ikkita qozon",
        "consent": "on",
        "source_url": "/uz/xizmatlar/qozonlar/",
        **extra,
    }


# --- telefon ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("+998 90 123-45-67", "+998901234567"),
        ("998901234567", "+998901234567"),
        ("90 123 45 67", "+998901234567"),
        ("+998 01 234 56 78", ""),
        ("+7 900 123 45 67", ""),
        ("12345", ""),
        ("", ""),
    ],
)
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw) == expected


def test_format_phone():
    assert format_phone("+998901234567") == "+998 90 123-45-67"


# --- ariza yuborish ---------------------------------------------------------------------------


@override_settings(TELEGRAM_BOT_TOKEN="t", TELEGRAM_CHAT_ID="1", LEAD_NOTIFY_EMAILS=["m@x.uz"])
def test_submit_saves_and_notifies(client, service, django_capture_on_commit_callbacks):
    with mock.patch("apps.leads.notify.httpx.post") as post:
        post.return_value = mock.Mock(status_code=200, text="{}")
        with django_capture_on_commit_callbacks(execute=True):
            response = client.post(url("leads:submit"), valid_data(service=service.pk))
    assert response.status_code == 302
    assert response.url == url("leads:thanks")
    lead = Lead.objects.get()
    assert lead.phone == "+998901234567"
    assert lead.service == service
    assert lead.language == "uz"
    assert lead.consent is True
    assert len(lead.ip_hash) == 64
    assert lead.source_url == "/uz/xizmatlar/qozonlar/"
    assert lead.notified_telegram and lead.notified_email
    payload = post.call_args.kwargs["json"]
    assert payload["chat_id"] == "1" and "+998 90 123-45-67" in payload["text"]
    assert len(mail.outbox) == 1 and "Aziz" in mail.outbox[0].subject


@override_settings(TELEGRAM_BOT_TOKEN="t", TELEGRAM_CHAT_ID="1", LEAD_NOTIFY_EMAILS=["m@x.uz"])
def test_telegram_failure_keeps_lead(client, db, django_capture_on_commit_callbacks):
    with (
        mock.patch("apps.leads.notify.httpx.post", side_effect=httpx.ConnectTimeout("x")),
        django_capture_on_commit_callbacks(execute=True),
    ):
        response = client.post(url("leads:submit"), valid_data())
    assert response.status_code == 302
    lead = Lead.objects.get()
    assert lead.notified_telegram is False
    assert lead.notified_email is True
    assert "ConnectTimeout" in lead.notify_error
    assert "bott" not in lead.notify_error  # token xato matniga tushmaydi


@override_settings(LEAD_NOTIFY_EMAILS=[])
def test_resend_after_fix(service):
    lead = Lead.objects.create(name="A", phone="+998901234567")
    notify.notify(lead)
    lead.refresh_from_db()
    assert not lead.notified_telegram and "sozlanmagan" in lead.notify_error
    with (
        override_settings(TELEGRAM_BOT_TOKEN="t", TELEGRAM_CHAT_ID="1"),
        mock.patch("apps.leads.notify.httpx.post") as post,
    ):
        post.return_value = mock.Mock(status_code=200, text="{}")
        notify.notify(lead)
    lead.refresh_from_db()
    assert lead.notified_telegram


def test_telegram_text_escapes_html(db):
    lead = Lead.objects.create(name="<b>x</b>", phone="+998901234567", message="a & b")
    text = notify.telegram_text(lead)
    assert "&lt;b&gt;x&lt;/b&gt;" in text and "a &amp; b" in text


def test_consent_required(client, db):
    data = valid_data()
    del data["consent"]
    response = client.post(url("leads:submit"), data)
    assert response.status_code == 400
    assert not Lead.objects.exists()


def test_invalid_phone(client, db):
    response = client.post(url("leads:submit"), valid_data(phone="12-34"))
    assert response.status_code == 400
    assert "+998 90 123-45-67" in response.content.decode()
    assert not Lead.objects.exists()


def test_honeypot_not_saved(client, db):
    response = client.post(url("leads:submit"), valid_data(website="http://spam"))
    assert response.status_code == 302
    assert not Lead.objects.exists()


def test_external_source_url_dropped(client, db):
    client.post(url("leads:submit"), valid_data(source_url="//evil.example/x"))
    assert Lead.objects.get().source_url == ""


def test_htmx_partials(client, db):
    headers = {"HTTP_HX_REQUEST": "true"}
    bad = client.post(url("leads:submit"), valid_data(phone=""), **headers)
    assert bad.status_code == 422
    assert 'id="lead-form-page"' in bad.content.decode()
    ok = client.post(url("leads:submit"), valid_data(variant="calc"), **headers)
    assert ok.status_code == 200
    body = ok.content.decode()
    assert 'id="lead-form-calc"' in body and 'role="status"' in body
    assert "<html" not in body


@override_settings(LEAD_RATELIMIT="5/10m")
def test_ratelimit(client, db):
    for _ in range(5):
        assert client.post(url("leads:submit"), valid_data()).status_code == 302
    assert client.post(url("leads:submit"), valid_data()).status_code == 429
    htmx = client.post(url("leads:submit"), valid_data(), HTTP_HX_REQUEST="true")
    assert htmx.status_code == 429 and "<html" not in htmx.content.decode()
    assert Lead.objects.count() == 5


def test_utm_remembered(client, db):
    client.get(url("core:home") + "?utm_source=google&utm_campaign=qozon")
    client.get(url("core:contacts"))
    client.post(url("leads:submit"), valid_data())
    lead = Lead.objects.get()
    assert (lead.utm_source, lead.utm_campaign) == ("google", "qozon")


def test_service_page_links_to_lead_page(client, service):
    body = client.get(service.get_absolute_url()).content.decode()
    assert f'href="{url("leads:submit")}?xizmat={service.slug}"' in body
    assert 'name="consent"' not in body  # forma faqat /ariza/ sahifasida


def test_lead_page_preselects_service(client, service):
    response = client.get(
        url("leads:submit") + f"?xizmat={service.slug}",
        HTTP_REFERER=f"http://testserver{service.get_absolute_url()}",
    )
    form = response.context["form"]
    assert form.initial["service"] == service.pk
    assert form.initial["source_url"] == service.get_absolute_url()
    assert f'<option value="{service.pk}" selected>' in response.content.decode()


def test_lead_page_ignores_foreign_referer_and_bad_slug(client, service):
    response = client.get(
        url("leads:submit") + "?xizmat=yoq", HTTP_REFERER="https://boshqa.example/x"
    )
    assert "service" not in response.context["form"].initial
    assert response.context["form"].initial["source_url"] == ""


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", ["leads:submit", "leads:thanks", "leads:calculator"])
def test_pages_ok(client, rule, lang, name):
    assert client.get(url(name, lang)).status_code == 200


@pytest.mark.parametrize("lang", LANGS)
def test_buttons_lead_to_lead_page(client, db, lang):
    body = client.get(url("core:home", lang)).content.decode()
    assert "#ariza" not in body
    assert f'href="{url("leads:submit", lang)}"' in body
    assert 'name="consent"' not in body  # sahifa pastida endi forma yo'q, faqat chaqiriq


def test_lead_page_has_no_bottom_band(client, db):
    body = client.get(url("leads:submit")).content.decode()
    assert body.count('name="consent"') == 1
    assert 'id="cta-title"' not in body


# --- kalkulyator ------------------------------------------------------------------------------


def test_tier_discount(rule):
    assert pricing.calculate(rule, 4, []).total == 4_000_000
    q = pricing.calculate(rule, 5, [])  # 5 mln − 10%
    assert (q.total, q.discount_percent) == (4_500_000, "10")
    assert pricing.calculate(rule, 20, []).total == 16_000_000  # eng katta mos pog'ona: 20%


def test_modifiers_and_range(rule):
    a = PriceModifier.objects.create(
        rule=rule, kind=PriceModifier.Kind.FACTOR, name="Shoshilinch", multiplier=Decimal("1.5")
    )
    b = PriceModifier.objects.create(
        rule=rule, kind=PriceModifier.Kind.EQUIPMENT_TYPE, name="Bug'", multiplier=Decimal("1.2")
    )
    q = pricing.calculate(rule, 10, [a, b])  # 10 mln × 0.9 × 1.5 × 1.2
    assert q.total == 16_200_000
    assert (q.low, q.high) == (14_580_000, 17_820_000)
    assert q.modifiers == [("Shoshilinch", "1.5"), ("Bug'", "1.2")]


def test_min_total(rule):
    q = pricing.calculate(rule, 1, [])
    assert q.total == 2_000_000 and q.min_applied
    assert q.low == 2_000_000  # oraliq eng kam summadan pastga tushmaydi


def test_calculate_view(client, rule):
    PriceModifier.objects.create(
        rule=rule, kind=PriceModifier.Kind.FORMAT, name="Oddiy", multiplier=1, order=1
    )
    fast = PriceModifier.objects.create(
        rule=rule, kind=PriceModifier.Kind.FORMAT, name="Tezkor", multiplier=2, order=2
    )
    response = client.post(
        url("leads:calculate"),
        {"rule": rule.pk, "quantity": 5, "mod_format": fast.pk},
        HTTP_HX_REQUEST="true",
    )
    assert response.status_code == 200
    assert response.context["quote"].total == 9_000_000
    assert response.context["lead_form"] is not None


def test_calculator_over_max(client, rule):
    response = client.post(url("leads:calculate"), {"rule": rule.pk, "quantity": 101})
    assert response.context["quote"] is None
    assert response.context["form"].errors["quantity"]


def test_calculator_page_preselects_from_service(client, rule):
    other = Service.objects.create(title="Kranlar")
    PriceRule.objects.create(service=other, unit="equipment", base_price_per_unit=1)
    response = client.get(url("leads:calculator") + f"?xizmat={rule.service.slug}")
    assert response.context["form"].rule == rule
    assert response.context["quote"].quantity == 1


def test_lead_with_signed_quote(client, rule):
    quote = pricing.calculate(rule, 6, []).as_dict()
    client.post(url("leads:submit"), valid_data(calc=sign_quote(quote), variant="calc"))
    lead = Lead.objects.get()
    assert lead.calculator_data["total"] == 5_400_000
    assert lead.equipment_count == 6
    assert lead.service == rule.service


def test_tampered_quote_ignored(client, rule):
    signed = sign_quote(pricing.calculate(rule, 6, []).as_dict())
    client.post(url("leads:submit"), valid_data(calc=signed[:-3] + "abc"))
    lead = Lead.objects.get()
    assert lead.calculator_data == {} and lead.equipment_count is None


# --- admin va holatlar ------------------------------------------------------------------------


def test_status_change_logged(db, staff_user):
    lead = Lead.objects.create(name="A", phone="+998901234567")
    lead = Lead.objects.get(pk=lead.pk)
    lead.status = Lead.Status.CONTACTED
    lead._changed_by = staff_user
    lead.save()
    change = LeadStatusChange.objects.get()
    assert (change.from_status, change.to_status, change.changed_by) == (
        "new",
        "contacted",
        staff_user,
    )


def test_admin_open_marks_seen(client, db, django_user_model):
    from django.contrib.auth.models import Group

    from apps.accounts.roles import MANAGER, sync_roles

    sync_roles()
    manager = django_user_model.objects.create_user(
        username="menejer", password="Parol-12345", is_staff=True
    )
    manager.groups.add(Group.objects.get(name=MANAGER))
    client.force_login(manager)
    lead = Lead.objects.create(name="A", phone="+998901234567")
    response = client.get(reverse("admin:leads_lead_change", args=[lead.pk]))
    assert response.status_code == 200
    lead.refresh_from_db()
    assert lead.status == Lead.Status.SEEN
    assert LeadStatusChange.objects.get().changed_by == manager
    assert client.get(reverse("admin:leads_lead_changelist")).status_code == 200


def test_admin_note_author(client, db, admin_user):
    client.force_login(admin_user)
    lead = Lead.objects.create(name="A", phone="+998901234567", status=Lead.Status.SEEN)
    change_url = reverse("admin:leads_lead_change", args=[lead.pk])
    response = client.get(change_url)
    form = response.context["adminform"].form
    data = {k: v for k, v in form.initial.items() if v is not None}
    data.update(
        {
            "status": "contacted",
            "notes-TOTAL_FORMS": "1",
            "notes-INITIAL_FORMS": "0",
            "notes-0-text": "Qo'ng'iroq qilindi",
            "status_changes-TOTAL_FORMS": "0",
            "status_changes-INITIAL_FORMS": "0",
        }
    )
    data = {k: (v.pk if hasattr(v, "pk") else v) for k, v in data.items()}
    data.pop("calculator_data", None)
    response = client.post(change_url, data)
    assert response.status_code == 302, response.context["adminform"].form.errors
    lead.refresh_from_db()
    assert lead.status == "contacted"
    assert lead.notes.get().author == admin_user


def test_price_rule_admin(client, rule, admin_user):
    client.force_login(admin_user)
    assert client.get(reverse("admin:leads_pricerule_change", args=[rule.pk])).status_code == 200
