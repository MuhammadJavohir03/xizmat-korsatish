""" "Blankadan yangilash": berilgan sertifikatlardagi blanka matni sozlamaga moslanadi, raqam va QR qoladi."""

import pytest
from django.urls import reverse

from apps.certificates import services
from apps.certificates.models import Certificate, CertificateSettings, CertificateStatusLog
from apps.registry.models import Person

pytestmark = pytest.mark.django_db

NEW_LICENSE = "Yangi tasdiqnoma matni 956664 va 2092438"


def set_license(text):
    cfg = CertificateSettings.load()
    cfg.license_text = text
    cfg.save()


@pytest.fixture
def url():
    return reverse("admin:certificates_certificatesettings_refresh_certificates", args=[1])


def test_refresh_updates_text_keeps_number_token_and_rerenders(issued, issuer, monkeypatch):
    # Test dvigateli HTML boshini oladi: PDF matnga bog'liq bo'lishi uchun soddalashtiramiz.
    from apps.certificates import pdf

    monkeypatch.setattr(
        pdf,
        "render_certificate_pdf",
        lambda cert: b"%PDF-1.4\n" + cert.data["license_text"].encode(),
    )
    number, token, sha = issued.number, issued.verify_token, issued.pdf_sha256
    old_pdf = issued.pdf_file.name
    set_license(NEW_LICENSE)
    result = services.refresh_from_blank(issuer)
    assert result == {"updated": 1, "unchanged": 0, "errors": []}
    issued.refresh_from_db()
    assert issued.data["license_text"] == NEW_LICENSE
    assert (issued.number, issued.verify_token) == (number, token)
    assert issued.status == Certificate.Status.ACTIVE
    assert issued.pdf_sha256 != sha
    if issued.pdf_file.name != old_pdf:  # eski fayl o'chirilgan (yangisi o'rnida)
        assert not issued.pdf_file.storage.exists(old_pdf)
    with issued.pdf_file.open("rb") as fh:
        assert fh.read(5) == b"%PDF-"
    assert CertificateStatusLog.objects.filter(
        certificate=issued, reason="Blanka matni yangilandi"
    ).exists()


def test_personal_data_is_not_touched(issued, issuer):
    before = {
        k: v
        for k, v in issued.data.items()
        if k not in services.blank_values(issued.kind, issued.data, CertificateSettings.load())
    }
    set_license(NEW_LICENSE)
    services.refresh_from_blank(issuer)
    issued.refresh_from_db()
    for key, value in before.items():
        assert issued.data[key] == value, key


def test_second_run_changes_nothing(issued, issuer):
    set_license(NEW_LICENSE)
    services.refresh_from_blank(issuer)
    assert services.refresh_from_blank(issuer) == {"updated": 0, "unchanged": 1, "errors": []}


def test_revoked_untouched_draft_updated_without_pdf(issued, issuer, group, organization):
    services.change_status(issued, Certificate.Status.REVOKED, "xato", issuer)
    person = Person.objects.create(last_name="Aminov", first_name="Ali", organization=organization)
    draft = services.create_training_draft(group.participations.create(person=person, passed=True))
    set_license(NEW_LICENSE)
    services.refresh_from_blank(issuer)
    issued.refresh_from_db()
    draft.refresh_from_db()
    assert issued.data["license_text"] != NEW_LICENSE
    assert draft.data["license_text"] == NEW_LICENSE and not draft.pdf_file


def test_admin_button_confirm_and_apply(client, issued, issuer, url):
    set_license(NEW_LICENSE)
    client.force_login(issuer)
    page = client.get(url).content.decode()
    assert f"№ {issued.number}" in page and "Hammasini yangilash" in page
    response = client.post(url, follow=True)
    assert "1 ta sertifikat yangilandi" in response.content.decode()
    issued.refresh_from_db()
    assert issued.data["license_text"] == NEW_LICENSE


def test_button_requires_issue_permission(client, issued, staff_user, url):
    from django.contrib.auth.models import Permission

    staff_user.user_permissions.add(
        Permission.objects.get(codename="view_certificatesettings"),
        Permission.objects.get(codename="change_certificatesettings"),
    )
    client.force_login(staff_user)
    set_license(NEW_LICENSE)
    client.post(url)
    issued.refresh_from_db()
    assert issued.data["license_text"] != NEW_LICENSE
