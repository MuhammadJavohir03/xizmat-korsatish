"""g bosqichi: hamma ommaviy sahifa uchala tilda ochiladi (demo kontent bilan).

Ma'lumotlar `seed_demo --demo` bilan yaratiladi: buyruqning o'zi ham shu yerda sinovdan o'tadi.
"""

import io

import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings
from django.urls import reverse
from django.utils import translation

from apps.blog.models import BlogCategory, Post, Tag
from apps.certificates.models import Certificate
from apps.industries.models import Industry
from apps.legislation.models import DocumentType, LegalDocument
from apps.regions.models import Region
from apps.services.models import Service
from apps.training.models import Course

LANGS = ["uz", "oz", "ru"]

NAMED_PAGES = [
    "core:home",
    "core:about",
    "core:contacts",
    "core:licenses",
    "core:privacy",
    "core:terms",
    "core:offer",
    "services:list",
    "industries:list",
    "training:list",
    "training:schedule",
    "legislation:list",
    "blog:list",
    "faq:list",
    "regions:list",
    "clients:list",
    "certificates:verify",
    "leads:submit",
    "leads:calculator",
]


@pytest.fixture
def demo_content(db):
    with override_settings(DEBUG=True):
        call_command("seed_demo", demo=True, stdout=io.StringIO())
    doc_type = DocumentType.objects.first() or DocumentType.objects.create(name_uz="Qonun")
    LegalDocument.objects.create(
        doc_type=doc_type, number="ZRU-1", title_uz="Sanoat xavfsizligi to'g'risida"
    )
    Tag.objects.create(name_uz="xavfsizlik").posts.add(Post.objects.first())


def _detail_objects():
    return [
        Service.objects.active().first(),
        Course.objects.filter(is_active=True).first(),
        Industry.objects.filter(is_active=True).first(),
        Region.objects.filter(is_active=True).first(),
        LegalDocument.objects.active().first(),
        BlogCategory.objects.filter(is_active=True).first(),
        Post.objects.published().first(),
        Tag.objects.first(),
    ]


@pytest.mark.django_db
@pytest.mark.parametrize("lang", LANGS)
def test_every_public_page_opens(client, demo_content, lang):
    with translation.override(lang):
        urls = [reverse(name) for name in NAMED_PAGES]
        objects = _detail_objects()
        assert all(objects), "demo kontentda detail sahifa uchun obyekt yetishmaydi"
        urls += [obj.get_absolute_url() for obj in objects]
    failed = []
    for url in urls:
        response = client.get(url)
        if response.status_code != 200 or response["Content-Language"] != lang:
            failed.append((url, response.status_code))
    assert not failed


@pytest.mark.django_db
@pytest.mark.parametrize("lang", LANGS)
def test_demo_certificate_verify_page(client, demo_content, lang):
    cert = Certificate.objects.get(number__isnull=False, status=Certificate.Status.ACTIVE)
    response = client.get(f"/{lang}/verify/{cert.verify_token}/")
    assert response.status_code == 200
    assert response["X-Robots-Tag"].startswith("noindex")
    assert "Namunaviy" in response.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize("lang", LANGS)
def test_unknown_page_is_404_in_every_language(client, lang):
    assert client.get(f"/{lang}/bunday-sahifa-yoq/").status_code == 404


@pytest.mark.django_db
def test_seed_demo_is_idempotent(demo_content):
    counts = (Service.objects.count(), Course.objects.count(), Certificate.objects.count())
    with override_settings(DEBUG=True):
        call_command("seed_demo", demo=True, stdout=io.StringIO())
    assert (Service.objects.count(), Course.objects.count(), Certificate.objects.count()) == counts


@pytest.mark.django_db
def test_seed_demo_refuses_demo_certificates_in_production(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("seed_demo", demo=True)
    assert not Certificate.objects.exists()


@pytest.mark.django_db
def test_seed_demo_refreshes_cyrillic_company_name():
    from apps.core.models import SiteSettings

    SiteSettings.load()  # standart "Kompaniya nomi" (va uning kirill nusxasi) yaratiladi
    call_command("seed_demo", stdout=io.StringIO())
    company = SiteSettings.objects.get()
    assert company.name_uz == "MAGRUR TEX NAZORAT"
    assert "Компания" not in company.name_oz
