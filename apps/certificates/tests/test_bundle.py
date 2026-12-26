"""Belgilangan sertifikatlarni bitta PDF qilib yuklash (ro'yxatdan va guruh sahifasidan)."""

import io

import pytest
from django.core.files.base import ContentFile
from django.urls import reverse
from pypdf import PdfReader, PdfWriter

from apps.certificates import services
from apps.certificates.bundle import merged_pdf
from apps.certificates.models import Certificate
from apps.registry.models import Person

pytestmark = pytest.mark.django_db


def real_pdf(width: int) -> bytes:
    """Test dvigateli soxta PDF beradi: birlashtirish uchun haqiqiy bir sahifali PDF kerak.

    Sahifa kengligi sertifikatni ajratib olish uchun belgi vazifasini bajaradi.
    """
    writer = PdfWriter()
    writer.add_blank_page(width=width, height=842)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


@pytest.fixture
def certs(group, organization, issuer):
    for last_name in ("Yusupov", "Aminov", "Karimov"):
        person = Person.objects.create(
            last_name=last_name, first_name="Ism", organization=organization
        )
        group.participations.create(person=person, passed=True)
    issued = services.issue_group(group, issuer, render=False)
    for i, cert in enumerate(issued):
        cert.pdf_file.save(f"{cert.number}.pdf", ContentFile(real_pdf(500 + i)), save=True)
    return issued


def page_widths(data: bytes) -> list[int]:
    return [round(page.mediabox.width) for page in PdfReader(io.BytesIO(data)).pages]


def test_merged_pdf_keeps_given_order(certs):
    assert page_widths(merged_pdf(reversed(certs))) == [502, 501, 500]


def test_admin_action_downloads_one_pdf_sorted_by_number(client, issuer, certs):
    client.force_login(issuer)
    response = client.post(
        reverse("admin:certificates_certificate_changelist"),
        {"action": "download_pdf", "_selected_action": [c.pk for c in certs]},
    )
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert 'filename="sertifikatlar.pdf"' in response["Content-Disposition"]
    assert page_widths(response.content) == [500, 501, 502]  # 000001, 000002, 000003


def test_admin_action_without_pdfs_warns(client, issuer, certs):
    Certificate.objects.update(pdf_file="")
    client.force_login(issuer)
    response = client.post(
        reverse("admin:certificates_certificate_changelist"),
        {"action": "download_pdf", "_selected_action": [c.pk for c in certs]},
        follow=True,
    )
    assert response["Content-Type"].startswith("text/html")
    assert "PDF yo&#x27;q" in response.content.decode() or "PDF yo'q" in response.content.decode()


def test_group_download_pdf(client, issuer, group, certs):
    client.force_login(issuer)
    response = client.get(reverse("admin:training_traininggroup_download_pdf", args=[group.pk]))
    assert response.status_code == 200
    assert f'filename="{group.code}.pdf"' in response["Content-Disposition"]
    assert page_widths(response.content) == [500, 501, 502]


def test_list_has_download_link(client, issuer, certs):
    client.force_login(issuer)
    html = client.get(reverse("admin:certificates_certificate_changelist")).content.decode()
    pdf_url = reverse("admin:certificates_certificate_pdf", args=[certs[0].pk])
    assert f"{pdf_url}?download=1" in html
