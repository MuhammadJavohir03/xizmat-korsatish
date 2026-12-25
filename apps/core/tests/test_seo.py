"""f bosqichi: kanonik manzil, hreflang, OpenGraph, schema.org, sitemap.xml, robots.txt."""

import json
import re

import pytest
from django.test import override_settings

from apps.blog.models import Post
from apps.services.models import Service
from apps.training.models import Course

BASE = "https://sertifikat.test"  # test sozlamalaridagi SITE_SCHEME://SITE_DOMAIN


def _links(html: str) -> dict[str, str]:
    return dict(re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', html))


def _canonical(html: str) -> str | None:
    match = re.search(r'<link rel="canonical" href="([^"]+)">', html)
    return match and match.group(1)


def _schemas(html: str) -> list[dict]:
    return [json.loads(raw) for raw in re.findall(r'ld\+json">(.*?)</script>', html, re.S)]


@pytest.fixture
def service(db):
    return Service.objects.create(
        title_uz="Qozonlar sinovi", title_ru="Испытание котлов", is_active=True, price_from=500000
    )


@pytest.mark.django_db
def test_detail_hreflang_uses_each_language_slug(client, service):
    html = client.get(f"/ru/uslugi/{service.slug_ru}/").content.decode()
    links = _links(html)
    assert links == {
        "uz-Latn": f"{BASE}/uz/xizmatlar/{service.slug_uz}/",
        "uz-Cyrl": f"{BASE}/oz/xizmatlar/{service.slug_oz}/",
        "ru": f"{BASE}/ru/uslugi/{service.slug_ru}/",
        "x-default": f"{BASE}/uz/xizmatlar/{service.slug_uz}/",
    }
    assert _canonical(html) == links["ru"]
    assert service.slug_uz != service.slug_ru


@pytest.mark.django_db
@pytest.mark.parametrize("lang", ["uz", "oz", "ru"])
def test_list_page_alternates_in_all_languages(client, lang):
    html = client.get(f"/{lang}/").content.decode()
    assert set(_links(html)) == {"uz-Latn", "uz-Cyrl", "ru", "x-default"}
    assert _canonical(html) == f"{BASE}/{lang}/"
    assert '<meta property="og:url" content="' + f'{BASE}/{lang}/"' in html


@pytest.mark.django_db
def test_canonical_keeps_page_and_drops_tracking_params(client):
    html = client.get("/uz/blog/?page=2&utm_source=tg&q=x").content.decode()
    assert _canonical(html) == f"{BASE}/uz/blog/?page=2"
    html = client.get("/uz/blog/?page=1").content.decode()
    assert _canonical(html) == f"{BASE}/uz/blog/"


@pytest.mark.django_db
def test_og_title_and_description_match_page(client, service):
    service.meta_description_uz = "Qozonlarni tekshiramiz"
    service.save()
    html = client.get(f"/uz/xizmatlar/{service.slug_uz}/").content.decode()
    title = re.search(r"<title>(.*?)</title>", html).group(1)
    assert "Qozonlar sinovi" in title
    assert f'<meta property="og:title" content="{title}">' in html
    assert '<meta name="description" content="Qozonlarni tekshiramiz">' in html
    assert '<meta property="og:description" content="Qozonlarni tekshiramiz">' in html


@pytest.mark.django_db
def test_service_schema_and_breadcrumbs(client, service):
    url = f"/uz/xizmatlar/{service.slug_uz}/"
    schemas = {s["@type"]: s for s in _schemas(client.get(url).content.decode())}
    assert {"Organization", "Service", "BreadcrumbList"} <= set(schemas)
    assert schemas["Service"]["provider"] == {"@id": f"{BASE}/#organization"}
    assert schemas["Service"]["offers"]["priceCurrency"] == "UZS"
    crumbs = schemas["BreadcrumbList"]["itemListElement"]
    assert [c["position"] for c in crumbs] == [1, 2, 3]
    assert crumbs[-1]["item"] == BASE + url


@pytest.mark.django_db
def test_course_and_post_schema(client):
    course = Course.objects.create(title_uz="Mehnat muhofazasi", hours=40, is_active=True)
    types = {s["@type"] for s in _schemas(client.get(course.get_absolute_url()).content.decode())}
    assert "Course" in types

    post = Post.objects.create(title_uz="Yangilik", status=Post.Status.PUBLISHED)
    html = client.get(post.get_absolute_url()).content.decode()
    post_schema = next(s for s in _schemas(html) if s["@type"] == "BlogPosting")
    assert post_schema["headline"] == "Yangilik"
    assert '<meta property="og:type" content="article">' in html


@pytest.mark.django_db
def test_json_ld_cannot_break_out_of_script(client):
    service = Service.objects.create(title_uz="Test </script><b>x", is_active=True)
    html = client.get(f"/uz/xizmatlar/{service.slug_uz}/").content.decode()
    assert "</script><b>" not in html
    service_schema = next(s for s in _schemas(html) if s["@type"] == "Service")
    assert service_schema["name"] == "Test </script><b>x"


@pytest.mark.django_db
def test_home_has_website_schema(client):
    types = {s["@type"] for s in _schemas(client.get("/uz/").content.decode())}
    assert {"Organization", "WebSite"} <= types


@pytest.mark.django_db
def test_noindex_pages_have_no_canonical_or_alternates(client, issued):
    for url in ["/uz/verify/" + issued.verify_token + "/", "/uz/verify/yoq-token-1234567890abcd/"]:
        html = client.get(url).content.decode()
        assert 'name="robots" content="noindex' in html
        assert _canonical(html) is None
        assert not _links(html)
        assert "ld+json" not in html
    html = client.get("/uz/bunday-sahifa-yoq/").content.decode()
    assert _canonical(html) is None


# --- sitemap.xml ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_sitemap_lists_all_languages_without_verify_tokens(client, service, issued):
    response = client.get("/sitemap.xml")
    assert response.status_code == 200
    xml = response.content.decode()
    for lang in ("uz", "oz", "ru"):
        assert f"<loc>{BASE}/{lang}/</loc>" in xml
    assert f"<loc>{BASE}/ru/uslugi/{service.slug_ru}/</loc>" in xml
    assert f"<loc>{BASE}/uz/xizmatlar/{service.slug_uz}/</loc>" in xml
    assert 'hreflang="uz-Cyrl"' in xml and 'hreflang="oz"' not in xml
    assert f'hreflang="x-default" href="{BASE}/uz/"' in xml
    assert issued.verify_token not in xml
    assert not re.search(r"/verify/[^<\"]+/</loc>", xml)


@pytest.mark.django_db
def test_sitemap_skips_inactive_and_draft(client):
    hidden = Service.objects.create(title_uz="Yopiq xizmat", is_active=False)
    draft = Post.objects.create(title_uz="Qoralama maqola")
    xml = client.get("/sitemap.xml").content.decode()
    assert hidden.slug_uz not in xml
    assert draft.slug_uz not in xml


# --- robots.txt -----------------------------------------------------------------------------


@pytest.mark.django_db
def test_robots_txt(client, settings):
    response = client.get("/robots.txt")
    text = response.content.decode()
    assert response["Content-Type"].startswith("text/plain")
    assert settings.ADMIN_URL.strip("/") not in text  # yashirin manzil oshkor qilinmaydi
    assert "Disallow: /verify/" in text
    assert f"Sitemap: {BASE}/sitemap.xml" in text


@pytest.mark.django_db
@override_settings(SEO_ALLOW_INDEXING=False)
def test_robots_txt_closed_on_staging(client):
    text = client.get("/robots.txt").content.decode()
    assert "Disallow: /\n" in text
    assert "Sitemap" not in text
