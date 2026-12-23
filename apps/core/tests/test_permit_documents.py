"""Ruxsat hujjatlari xizmatning batafsil sahifasida: PDF, birinchi sahifa rasmi, reyestr havolasi."""

import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from pypdf import PdfWriter

from apps.core.models import Permit
from apps.services.models import Service

pytestmark = pytest.mark.django_db

# Foydalanuvchi bergan moslik: xizmat → hujjat raqami
EXPECTED = {
    "bosim-ostidagi-qurilmalar": ["№1853532"],
    "qozonlar": ["№1924330"],
    "yuk-kotarish-inshootlari": ["№1924327"],
    "kadrlar-malakasini-oshirish": ["№2092438"],
    "malaka-oshirish-va-qayta-tayyorlash": ["№956664"],
    "mehnat-muhofazasi-xizmati": ["№2092438"],
    "mehnat-muhofazasi-auditi": ["№2092438"],
}


def pdf_bytes(width=600, height=840) -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=width, height=height)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


@pytest.fixture
def seeded(db):
    call_command("seed_demo", verbosity=0)


def test_each_service_shows_its_permit_document(client, seeded):
    for slug, numbers in EXPECTED.items():
        service = Service.objects.get(slug_uz=slug)
        assert sorted(service.permits.values_list("number", flat=True)) == numbers, slug
        html = client.get(service.get_absolute_url()).content.decode()
        permit = service.permits.get()
        assert 'id="ruxsat"' in html, slug
        assert permit.file.url in html and permit.preview.url in html, slug
        assert permit.official_url.startswith("https://license.gov.uz/registry/")
        assert permit.official_url in html, slug


def test_permit_files_are_real_pdfs(seeded):
    for permit in Permit.objects.exclude(file=""):
        with permit.file.open("rb") as fh:
            assert fh.read(5) == b"%PDF-", permit.number
        assert permit.preview.name.endswith(".webp")


def test_one_permit_on_several_services(seeded):
    permit = Permit.objects.get(number="№2092438")
    assert permit.services.count() == 3
    assert permit.kind == Permit.Kind.NOTICE
    assert permit.title_ru and permit.issuer_oz  # tarjimalar to'ldirilgan


def test_preview_is_made_from_uploaded_pdf_and_follows_file(db):
    permit = Permit.objects.create(
        kind=Permit.Kind.PERMISSION,
        title="Sinov",
        number="№1",
        issuer="Organ",
        file=SimpleUploadedFile("a.pdf", pdf_bytes(600, 840), content_type="application/pdf"),
    )
    assert permit.preview
    first = permit.preview.name
    permit.file = SimpleUploadedFile("b.pdf", pdf_bytes(840, 600), content_type="application/pdf")
    permit.save()
    assert permit.preview.name != first  # yangi PDF → yangi rasm
    permit.file = ""
    permit.save()
    assert not permit.preview


def test_service_without_permit_has_no_section(client, seeded):
    service = Service.objects.get(slug_uz="qozonlar")
    service.permits.clear()
    assert 'id="ruxsat"' not in client.get(service.get_absolute_url()).content.decode()
