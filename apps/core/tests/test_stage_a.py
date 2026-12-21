import pytest
from django.conf import settings
from django.urls import reverse
from django.utils.translation import get_language_info

LANGS = ["uz", "oz", "ru"]


@pytest.mark.django_db
@pytest.mark.parametrize("lang", LANGS)
def test_home_200_in_all_languages(client, lang):
    response = client.get(f"/{lang}/")
    assert response.status_code == 200
    assert response.headers["Content-Language"] == lang


@pytest.mark.django_db
def test_root_redirects_to_language_prefix(client):
    response = client.get("/", HTTP_ACCEPT_LANGUAGE="ru")
    assert response.status_code == 302
    assert response.headers["Location"] == "/ru/"
    assert client.get("/").headers["Location"] == "/uz/"


@pytest.mark.django_db
def test_html_lang_attribute_for_cyrillic(client):
    assert b'<html lang="uz-Cyrl">' in client.get("/oz/").content
    assert b'<html lang="uz-Latn">' in client.get("/uz/").content


def test_oz_language_info_registered():
    info = get_language_info("oz")
    assert info["name_local"] == "Ўзбекча"
    assert settings.HREFLANG["oz"] == "uz-Cyrl"


@pytest.mark.django_db
def test_unknown_page_404(client):
    assert client.get("/uz/bunday-sahifa-yoq/").status_code == 404


def test_healthz(client):
    assert client.get("/healthz/").content == b"ok"


# --- Admin --------------------------------------------------------------------


@pytest.mark.django_db
def test_admin_lives_at_configured_url(client):
    login_url = reverse("admin:login")
    assert login_url == f"/{settings.ADMIN_URL}login/"
    assert client.get(login_url).status_code == 200


@pytest.mark.django_db
def test_default_admin_url_is_not_exposed(client):
    if settings.ADMIN_URL != "admin/":
        assert client.get("/admin/").status_code == 404


@pytest.mark.django_db
def test_admin_login_ratelimited(client, settings):
    settings.ADMIN_LOGIN_RATELIMIT = "3/m"
    url = reverse("admin:login")
    data = {"username": "x", "password": "noto'g'ri"}
    codes = [client.post(url, data).status_code for _ in range(4)]
    assert codes[:3] == [200, 200, 200]  # noto'g'ri parol: forma qayta chiqadi
    assert codes[3] == 429


@pytest.mark.django_db
def test_staff_can_log_into_admin(client, staff_user):
    response = client.post(reverse("admin:login"), {"username": "xodim", "password": "Parol-12345"})
    assert response.status_code == 302


@pytest.mark.django_db
def test_login_link_is_in_footer(client):
    html = client.get("/uz/").content.decode()
    footer = html.split("<footer>")[1]
    assert reverse("admin:index") in footer
    assert reverse("admin:index") not in html.split("<footer>")[0]


# --- Xavfsizlik sarlavhalari ----------------------------------------------------


@pytest.mark.django_db
def test_csp_on_public_pages_without_unsafe_inline(client):
    csp = client.get("/uz/").headers["Content-Security-Policy"]
    assert "script-src 'self'" in csp
    assert "unsafe-inline" not in csp
    assert "frame-ancestors 'none'" in csp


@pytest.mark.django_db
def test_admin_excluded_from_csp(client):
    assert "Content-Security-Policy" not in client.get(reverse("admin:login")).headers


@pytest.mark.django_db
def test_interface_translated_per_language(client):
    assert "Ускуналарни техник текшириш" in client.get("/oz/").content.decode()
    assert "Техническое освидетельствование" in client.get("/ru/").content.decode()
    assert "Uskunalarni texnik tekshirish" in client.get("/uz/").content.decode()
