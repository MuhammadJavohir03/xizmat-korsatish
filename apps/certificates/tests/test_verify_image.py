"""Tekshirish sahifasi: sertifikatning o'zi (rasm), "Amal qiladi", PDF'ni yuklab olish."""

import io

import pytest
from django.core.files.base import ContentFile
from django.urls import reverse
from pypdf import PdfWriter

from apps.certificates import services
from apps.certificates.models import Certificate, CertificateSettings

pytestmark = pytest.mark.django_db


@pytest.fixture
def cert(issued):
    """Test dvigateli soxta PDF beradi: rasm olish uchun haqiqiy PDF qo'yamiz."""
    writer = PdfWriter()
    writer.add_blank_page(width=595, height=842)
    buf = io.BytesIO()
    writer.write(buf)
    issued.pdf_file.save(f"{issued.number}.pdf", ContentFile(buf.getvalue()), save=True)
    return issued


def test_setting_is_on_by_default(db):
    assert CertificateSettings.load().show_pdf_download is True


def test_page_shows_certificate_image_status_and_download(client, cert):
    html = client.get(cert.get_absolute_url()).content.decode()
    assert "Amal qiladi" in html or "AMAL QILADI" in html.upper()
    assert reverse("certificates:image", args=[cert.verify_token]) in html
    assert reverse("certificates:pdf", args=[cert.verify_token]) + "?download=1" in html


def test_image_is_webp_and_cached_next_to_pdf(client, cert):
    url = reverse("certificates:image", args=[cert.verify_token])
    response = client.get(url)
    assert response.status_code == 200 and response["Content-Type"] == "image/webp"
    assert response.content[:4] == b"RIFF" and response.content[8:12] == b"WEBP"
    assert "no-store" in response["Cache-Control"]
    webp = cert.pdf_file.name.rsplit(".", 1)[0] + ".webp"
    assert cert.pdf_file.storage.exists(webp)
    assert client.get(url).content == response.content  # ikkinchi marta saqlangandan olinadi


def test_download_is_attachment(client, cert):
    url = reverse("certificates:pdf", args=[cert.verify_token])
    assert client.get(url)["Content-Disposition"].startswith("inline")
    assert client.get(url + "?download=1")["Content-Disposition"].startswith("attachment")


def test_revoked_certificate_has_no_image_or_pdf(client, cert, issuer):
    services.change_status(cert, Certificate.Status.REVOKED, "xato", issuer)
    html = client.get(cert.get_absolute_url()).content.decode()
    assert reverse("certificates:image", args=[cert.verify_token]) not in html
    assert client.get(reverse("certificates:image", args=[cert.verify_token])).status_code == 404
    assert client.get(reverse("certificates:pdf", args=[cert.verify_token])).status_code == 404


def test_setting_off_hides_everything(client, cert):
    cfg = CertificateSettings.load()
    cfg.show_pdf_download = False
    cfg.save()
    html = client.get(cert.get_absolute_url()).content.decode()
    assert reverse("certificates:image", args=[cert.verify_token]) not in html
    assert client.get(reverse("certificates:image", args=[cert.verify_token])).status_code == 404
