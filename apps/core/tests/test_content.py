"""c) bosqichi: sayt sozlamalari, statik sahifalar, ruxsat hujjatlari, avtomatik kirill va slug'lar."""

import datetime as dt

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone, translation

from apps.core.models import Permit, SiteSettings, StaticPage
from apps.core.templatetags.content import rich
from apps.core.translit import to_cyrillic
from apps.services.models import Service

LANGS = ["uz", "oz", "ru"]
PAGES = [
    "core:home",
    "core:about",
    "core:contacts",
    "core:licenses",
    "core:privacy",
    "core:terms",
    "core:offer",
    "services:list",
    "industries:list",
]


@pytest.fixture
def seeded(db):
    call_command("seed_demo", verbosity=0)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", PAGES)
def test_pages_200_in_all_languages_empty_db(client, db, lang, name):
    with translation.override(lang):
        url = reverse(name)
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("lang", LANGS)
def test_all_seeded_pages_200(client, seeded, lang):
    with translation.override(lang):
        urls = [reverse(n) for n in PAGES]
        urls += [s.get_absolute_url() for s in Service.objects.active()]
        from apps.industries.models import Industry

        urls += [i.get_absolute_url() for i in Industry.objects.all()]
    for url in urls:
        response = client.get(url)
        assert response.status_code == 200, url


def test_seed_is_idempotent(seeded):
    call_command("seed_demo", verbosity=0)
    assert Service.objects.filter(is_primary=True).count() == 7
    assert Permit.objects.count() == 5


def test_site_settings_singleton(db):
    first = SiteSettings.load()
    SiteSettings(name="Boshqa").save()
    assert SiteSettings.objects.count() == 1
    assert first.pk == 1
    with pytest.raises(ValidationError):
        first.delete()


def test_site_settings_cache_cleared_on_save(db):
    settings = SiteSettings.load()
    settings.name_uz = "Yangi nom"
    settings.save()
    assert SiteSettings.load().name_uz == "Yangi nom"


def test_company_data_from_settings_in_layout(client, seeded):
    content = client.get("/uz/").content.decode()
    assert "MAGRUR TEX NAZORAT" in content
    assert "312083018" in content


def test_auto_cyrillic_fills_empty_oz(db):
    page = StaticPage.objects.create(
        kind="about", title_uz="Biz haqimizda", lead_uz="Qozonlar va kranlar"
    )
    assert page.title_oz == "Биз ҳақимизда"
    assert page.lead_oz == to_cyrillic("Qozonlar va kranlar")


def test_auto_cyrillic_keeps_manual_oz(db):
    page = StaticPage.objects.create(kind="terms", title_uz="Shartlar", title_oz="Қўлда ёзилган")
    assert page.title_oz == "Қўлда ёзилган"


def test_slugs_generated_per_language_and_unique(db):
    a = Service.objects.create(title_uz="Qozonlar sinovi", title_ru="Испытание котлов")
    b = Service.objects.create(title_uz="Qozonlar sinovi")
    assert a.slug_uz == "qozonlar-sinovi"
    assert a.slug_oz == a.slug_uz  # kirill sahifa ham lotin manzilda
    assert a.slug_ru == "ispytanie-kotlov"
    assert b.slug_uz == "qozonlar-sinovi-2"


def test_other_language_slug_redirects_to_canonical(client, db):
    service = Service.objects.create(title_uz="Qozonlar", title_ru="Котлы", is_active=True)
    with translation.override("ru"):
        canonical = service.get_absolute_url()
        wrong = reverse("services:detail", kwargs={"slug": service.slug_uz})
    response = client.get(wrong)
    assert response.status_code == 301
    assert response.headers["Location"] == canonical
    assert client.get(canonical).status_code == 200


def test_inactive_service_404(client, db):
    service = Service.objects.create(title_uz="Yopiq", is_active=False)
    assert client.get(f"/uz/xizmatlar/{service.slug_uz}/").status_code == 404


def test_language_switch_keeps_object(client, db):
    service = Service.objects.create(title_uz="Kranlar", title_ru="Краны", is_active=True)
    response = client.post(
        "/i18n/setlang/", {"language": "ru", "next": service.get_absolute_url()}, follow=True
    )
    assert response.status_code == 200
    assert (
        response.redirect_chain[-1][0].endswith("/kranyi/")
        or "krany" in response.redirect_chain[-1][0]
    )


def test_permit_status(db):
    today = timezone.localdate()
    assert Permit(valid_until=None).is_valid
    assert Permit(valid_until=today + dt.timedelta(days=10)).expires_soon
    assert not Permit(valid_until=today - dt.timedelta(days=1)).is_valid


def test_licenses_page_lists_permits(client, seeded):
    content = client.get(reverse("core:licenses")).content.decode()
    for number in ["№956664", "№1853532", "№1924330", "№1924327", "№2092438"]:
        assert number in content


def test_rich_filter_strips_scripts():
    html = str(
        rich('<p onclick="x()">Salom<script>alert(1)</script> <a href="javascript:x">a</a></p>')
    )
    assert "script" not in html and "onclick" not in html and "javascript" not in html
    assert "<p>" in html


def test_menu_lists_primary_services(client, seeded):
    content = client.get("/uz/").content.decode()
    assert "/uz/xizmatlar/qozonlar/" in content


def test_admin_pages_open(client, seeded, django_user_model):
    from django.conf import settings

    admin = django_user_model.objects.create_superuser("boss", "b@example.uz", "Parol-12345")
    client.force_login(admin)
    base = f"/{settings.ADMIN_URL}"
    response = client.get(f"{base}core/sitesettings/")
    assert response.status_code == 302  # singleton: tahrirlash sahifasiga
    for path in [
        "core/sitesettings/1/change/",
        "services/service/add/",
        "core/permit/",
        "industries/industry/add/",
        f"services/service/{Service.objects.first().pk}/change/",
    ]:
        assert client.get(base + path).status_code == 200, path


def test_url_segments_translated(seeded):
    with translation.override("ru"):
        assert reverse("services:list") == "/ru/uslugi/"
        assert Service.objects.get(slug_uz="qozonlar").get_absolute_url() == "/ru/uslugi/kotly/"
    with translation.override("oz"):
        assert reverse("services:list") == "/oz/xizmatlar/"


def test_service_detail_blocks(client, seeded):
    service = Service.objects.get(slug_uz="qozonlar")
    service.legal_refs.create(title_uz="Texnik reglament", url="https://lex.uz/")
    content = client.get(service.get_absolute_url()).content.decode()
    assert "Siz nima olasiz" in content
    assert "Qonunchilik asosi" in content
    assert "Talab bajarilmasa" not in content  # bo'sh bo'lsa chiqmaydi


def test_duo_icon_tag():
    from apps.core.templatetags.ui import duo

    svg = duo("factory", 18, label="Korxona")
    assert svg.startswith("<svg") and 'width="18"' in svg and 'aria-label="Korxona"' in svg
    assert 'opacity="0.2"' in svg  # ikki rangli: och fon qatlami
    assert duo("yoq-ikonka") == ""
