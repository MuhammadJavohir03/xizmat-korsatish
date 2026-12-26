"""Yangi (v2) blanka: yangi sertifikatlar yangi dizaynda, oldin berilganlar eski dizaynda qoladi."""

import importlib

import pytest
from django.apps import apps as django_apps
from django.urls import reverse
from django.utils import translation

from apps.certificates import services
from apps.certificates.models import CURRENT_DESIGN, DESIGN_LEGACY, Certificate
from apps.certificates.pdf import render_certificate_html, template_name

pytestmark = pytest.mark.django_db


def make_legacy(cert):
    """Migratsiyadan oldin berilgan sertifikat ko'rinishi."""
    cert.data["design"] = DESIGN_LEGACY
    cert.save(update_fields=["data"])
    return cert


def test_new_certificate_uses_new_design(issued):
    assert issued.data["design"] == CURRENT_DESIGN
    assert template_name(issued) == "certificates/pdf/training_v2.html"
    html = render_certificate_html(issued)
    assert "Ro‘yxatdan olish raqami" in html and "Muhr o‘rni" in html
    assert "Faoliyat joyi" not in html  # eski blankaning qatori
    # Kurs sanalari guruhdan: 02.03.2026 – 06.03.2026
    assert issued.data["course_start"] == "2026-03-02" and issued.data["course_end"] == "2026-03-06"
    assert ">Mart<" in html and ">02<" in html and ">06<" in html


def test_number_six_digits_and_registration_number(issued):
    assert issued.number == "000001"
    assert issued.data["registration_number"] == "1"
    assert '">1</div>' in render_certificate_html(issued)


def test_legacy_certificate_keeps_old_template(issued):
    make_legacy(issued)
    assert template_name(issued) == "certificates/pdf/training.html"
    html = render_certificate_html(issued)
    assert "Faoliyat joyi" in html and "Ro‘yxatdan olish raqami" not in html


def test_refresh_from_blank_skips_legacy(issued, issuer, settings):
    make_legacy(issued)
    before, pdf_name = dict(issued.data), issued.pdf_file.name
    cfg = services.CertificateSettings.load()
    cfg.title_text = "Boshqa sarlavha"
    cfg.save()
    result = services.refresh_from_blank(issuer)
    issued.refresh_from_db()
    assert result["updated"] == 0
    assert issued.data == before and issued.pdf_file.name == pdf_name


def test_refresh_from_blank_updates_new_design(issued, issuer):
    cfg = services.CertificateSettings.load()
    cfg.city_text = "Samarqand sh."
    cfg.save()
    assert services.refresh_from_blank(issuer)["updated"] == 1
    issued.refresh_from_db()
    assert issued.data["city_text"] == "Samarqand sh."


def test_reissue_keeps_design(issued, issuer):
    make_legacy(issued)
    draft = services.start_reissue(issued, issuer)
    assert draft.design == DESIGN_LEGACY and "registration_number" not in draft.data
    new = services.issue(draft, issuer)
    assert new.data["design"] == DESIGN_LEGACY and new.data["registration_number"] == "2"


def test_css_numbers_not_localized(issued):
    with translation.override("ru"):
        html = render_certificate_html(issued)
    assert "top:191.36mm" in html and "191,36" not in html


def test_admin_preview_serves_blank_images(client, issued, issuer):
    client.force_login(issuer)
    for name in ("v2-fon", "v2-gerb"):
        url = reverse("admin:certificates_certificatesettings_asset", args=[name])
        response = client.get(url)
        assert response.status_code == 200
        assert b"".join(response.streaming_content).startswith(b"\x89PNG")
    html = render_certificate_html(issued, for_preview=True)
    assert "file://" not in html


def test_migration_marks_issued_as_legacy_and_moves_drafts(participation, issued):
    """0004: berilganlar v1 bo'lib qoladi, qoralama yangi dizaynga va yangi matnlarga o'tadi."""
    migration = importlib.import_module("apps.certificates.migrations.0004_blank_design_v2")
    issued.data.pop("design")
    issued.save(update_fields=["data"])
    services.change_status(issued, Certificate.Status.REVOKED, "test")
    draft = services.create_training_draft(participation)
    draft.data.pop("design")
    draft.data["title_text"] = "ESKI SARLAVHA"
    draft.save(update_fields=["data"])

    migration.forwards(django_apps, None)
    issued.refresh_from_db()
    draft.refresh_from_db()
    cfg = services.CertificateSettings.load()
    cfg.refresh_from_db()
    assert issued.data["design"] == DESIGN_LEGACY
    assert (
        draft.data["design"] == CURRENT_DESIGN and draft.data["title_text"] == migration.NEW_TITLE
    )
    assert cfg.title_text == migration.NEW_TITLE
    assert cfg.institution_name == migration.NEW_INSTITUTION
