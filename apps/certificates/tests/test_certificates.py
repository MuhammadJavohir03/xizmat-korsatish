import datetime as dt
import io

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, connection, transaction
from django.urls import reverse
from django.utils import translation

from apps.certificates import services
from apps.certificates.models import Certificate, CertificateSettings, VerificationLog
from apps.registry.models import Person

pytestmark = pytest.mark.django_db
LANGS = ["uz", "oz", "ru"]


def verify_url(cert, lang="uz"):
    with translation.override(lang):
        return reverse("certificates:detail", args=[cert.verify_token])


# --- berish ------------------------------------------------------------------------------
def test_issue_assigns_number_token_dates_and_pdf(issued, course):
    assert issued.status == Certificate.Status.ACTIVE
    assert issued.number == "000001"
    assert len(issued.verify_token) >= 22
    assert issued.issued_at == dt.date(2026, 3, 6)  # guruh tugagan sana
    assert issued.valid_until == dt.date(2029, 3, 6)  # + 36 oy
    assert issued.pdf_file and len(issued.pdf_sha256) == 64
    assert issued.data["holder_name"] == "Karimov Aziz Botirovich"
    assert issued.data["chairman_name"] == "A. Raisov"


def test_tokens_unique_and_numbers_sequential(group, organization):
    certs = []
    for i in range(3):
        person = Person.objects.create(
            last_name=f"Familiya{i}", first_name="Ism", organization=organization
        )
        p = group.participations.create(person=person, passed=True)
        certs.append(services.issue(services.create_training_draft(p), render=False))
    assert [c.number for c in certs] == ["000001", "000002", "000003"]
    assert len({c.verify_token for c in certs}) == 3


def test_issue_group_numbers_follow_list_order(group, organization, issuer):
    """Alifbo emas, ro'yxat (import) tartibi: Yusupov birinchi qo'shilgan bo'lsa, 00001 uniki."""
    for last_name in ("Yusupov", "Aminov", "Karimov"):
        person = Person.objects.create(
            last_name=last_name, first_name="Ism", organization=organization
        )
        group.participations.create(person=person, passed=True)
    certs = services.issue_group(group, issuer, render=False)
    assert [(c.number, c.data["holder_last_name"]) for c in certs] == [
        ("000001", "Yusupov"),
        ("000002", "Aminov"),
        ("000003", "Karimov"),
    ]


def test_not_passed_cannot_get_certificate(participation):
    participation.passed = False
    participation.save()
    with pytest.raises(ValidationError):
        services.create_training_draft(participation)


def test_issued_data_is_frozen(issued):
    with pytest.raises(ValidationError):
        services.update_draft(issued, {"holder_last_name": "Boshqa"})


def test_one_active_certificate_per_participation(issued, participation):
    duplicate = Certificate(
        kind="training",
        participation=participation,
        status="active",
        number="X1",
        verify_token="t" * 22,
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        duplicate.save()


def test_status_change_requires_permission_and_reason(issued, staff_user, issuer):
    with pytest.raises(PermissionDenied):
        services.change_status(issued, "revoked", "sabab", staff_user)
    with pytest.raises(ValidationError):
        services.change_status(issued, "revoked", "  ", issuer)
    services.change_status(issued, "suspended", "Tekshiruv", issuer)
    services.change_status(issued, "active", "", issuer)
    services.change_status(issued, "revoked", "Xato ma'lumot", issuer)
    issued.refresh_from_db()
    assert issued.status == "revoked"
    assert list(issued.status_logs.order_by("pk").values_list("to_status", flat=True)) == [
        "active",
        "suspended",
        "active",
        "revoked",
    ]
    with pytest.raises(ValidationError):  # bekor qilingani qaytmaydi
        services.change_status(issued, "active", "", issuer)


def test_issue_requires_permission(participation, staff_user):
    with pytest.raises(PermissionDenied):
        services.create_training_draft(participation, staff_user)


def test_reissue_revokes_old_and_links_successor(client, issued, issuer):
    draft = services.start_reissue(issued, issuer)
    services.update_draft(draft, {**draft.data, "holder_first_name": "Azizbek"}, issuer)
    new = services.issue(draft, issuer)
    issued.refresh_from_db()
    assert issued.status == "revoked" and new.status == "active"
    assert (
        new.replaces == issued
        and new.number != issued.number
        and new.verify_token != issued.verify_token
    )
    assert new.data["holder_first_name"] == "Azizbek"
    page = client.get(verify_url(issued))
    assert page.status_code == 200
    assert new.number in page.content.decode()
    assert verify_url(new) in page.content.decode()


def test_status_change_does_not_regenerate_pdf(issued, issuer):
    before = issued.pdf_sha256
    services.change_status(issued, "suspended", "Tekshiruv", issuer)
    issued.refresh_from_db()
    assert issued.pdf_sha256 == before


def test_expiring_queryset(issued):
    Certificate.objects.filter(pk=issued.pk).update(
        valid_until=dt.date.today() + dt.timedelta(days=10)
    )
    assert list(Certificate.objects.expiring(30)) == [issued]


# --- QR va PDF ------------------------------------------------------------------------------
def test_qr_decodes_to_verify_url(issued):
    zxingcpp = pytest.importorskip("zxingcpp")
    from PIL import Image

    segno = pytest.importorskip("segno")
    url = issued.get_verify_url()
    assert url == f"https://sertifikat.test/verify/{issued.verify_token}/"
    qr = segno.make(url, error="q")
    assert qr.error == "Q"
    buf = io.BytesIO()
    qr.save(buf, kind="png", scale=8, border=4)
    buf.seek(0)
    results = zxingcpp.read_barcodes(Image.open(buf))
    assert [r.text for r in results] == [url]


def test_certificate_html_contains_qr_and_fonts(issued):
    from apps.certificates.pdf import certificate_context, render_certificate_html

    html = render_certificate_html(issued)
    assert "<svg" in html and issued.number in html and "@font-face" in html
    preview = certificate_context(issued, for_preview=True)
    assert "file://" not in preview["font_css"]


# --- shaxsiy ma'lumotlar ------------------------------------------------------------------------
def test_documents_encrypted_at_rest(person):
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pinfl, passport, pinfl_hash FROM registry_person WHERE id=%s", [person.pk]
        )
        pinfl, passport, pinfl_hash = cursor.fetchone()
    assert "12345678901234" not in pinfl and pinfl.startswith("gAAAA")
    assert "AA1234567" not in passport
    assert len(pinfl_hash) == 64
    assert Person.objects.get(pk=person.pk).pinfl == "12345678901234"


# --- tekshirish sahifasi ------------------------------------------------------------------------
@pytest.mark.parametrize("lang", LANGS)
def test_verify_page_in_all_languages(client, issued, lang):
    response = client.get(verify_url(issued, lang))
    assert response.status_code == 200
    body = response.content.decode()
    assert "sertifikat.test" in body
    assert "noindex" in response["X-Robots-Tag"]
    assert "no-store" in response["Cache-Control"]
    assert "1990" not in body and "12345678901234" not in body and "AA1234567" not in body
    assert VerificationLog.objects.filter(certificate=issued, method="qr", success=True).exists()


def test_verify_short_name(client, issued):
    body = client.get(verify_url(issued)).content.decode()
    assert "Karimov Aziz B." in body and "Botirovich" not in body
    cfg = CertificateSettings.load()
    cfg.abbreviate_person_name = True
    cfg.save()
    body = client.get(verify_url(issued)).content.decode()
    assert "Karimov A. B." in body


def test_unknown_token_404(client, db):
    response = client.get("/uz/verify/" + "x" * 22 + "/")
    assert response.status_code == 404
    assert "noindex" in response["X-Robots-Tag"]


def test_short_redirect_from_qr(client, issued):
    response = client.get(f"/verify/{issued.verify_token}/")
    assert response.status_code == 302 and response["Location"].endswith(verify_url(issued))


@pytest.mark.parametrize("lang", LANGS)
def test_manual_form_page(client, db, lang):
    with translation.override(lang):
        url = reverse("certificates:verify")
    response = client.get(url)
    assert response.status_code == 200 and "noindex" in response["X-Robots-Tag"]


def test_manual_lookup_requires_matching_surname(client, issued):
    url = reverse("certificates:verify")
    wrong = client.post(url, {"number": issued.number, "secret": "Boshqa"})
    assert wrong.status_code == 404
    ok = client.post(url, {"number": f"№ {issued.number}", "secret": "KARIMOV"})
    assert ok.status_code == 302
    client.get(ok["Location"])
    assert VerificationLog.objects.filter(
        certificate=issued, method="manual", success=True
    ).exists()


def test_manual_lookup_ratelimited(client, db):
    url = reverse("certificates:verify")
    codes = [client.post(url, {"number": "1", "secret": "x"}).status_code for _ in range(11)]
    assert codes[:10] == [404] * 10 and codes[10] == 429


def test_ip_is_hashed(client, issued):
    client.get(verify_url(issued), REMOTE_ADDR="203.0.113.5")
    log = VerificationLog.objects.latest("pk")
    assert log.ip_hash and "203.0.113.5" not in log.ip_hash


def test_purge_ip_hashes(issued):
    from django.core.management import call_command
    from django.utils import timezone

    log = VerificationLog.objects.create(
        certificate=issued, method="qr", success=True, ip_hash="abc"
    )
    VerificationLog.objects.filter(pk=log.pk).update(
        created_at=timezone.now() - dt.timedelta(days=400)
    )
    fresh = VerificationLog.objects.create(
        certificate=issued, method="qr", success=True, ip_hash="def"
    )
    call_command("purge_ip_hashes", verbosity=0)
    log.refresh_from_db()
    fresh.refresh_from_db()
    assert log.ip_hash == "" and fresh.ip_hash == "def"


# --- admin ---------------------------------------------------------------------------------------
def admin_url(name, *args):
    return reverse(f"admin:certificates_certificate_{name}", args=args)


def test_admin_editor_issue_and_pdf(client, participation, issuer):
    draft = services.create_training_draft(participation)
    client.force_login(issuer)
    page = client.get(admin_url("change", draft.pk))
    assert page.status_code == 200 and "cert-editor" in page.content.decode()
    data = {key: draft.data.get(key, "") for key, _l, _t in services.TRAINING_FIELDS}
    data["program"] = "Payvandchilar xavfsizligi"
    preview = client.post(admin_url("preview", draft.pk), data)
    assert preview.status_code == 200 and "Payvandchilar xavfsizligi" in preview.content.decode()
    draft.refresh_from_db()
    assert draft.data["program"] != "Payvandchilar xavfsizligi"  # ko'rinish bazaga yozmaydi
    response = client.post(admin_url("change", draft.pk), {**data, "_issue": "1"})
    assert response.status_code == 302
    draft.refresh_from_db()
    assert draft.status == "active" and draft.data["program"] == "Payvandchilar xavfsizligi"
    pdf = client.get(admin_url("pdf", draft.pk))
    assert pdf.status_code == 200 and pdf["Content-Type"] == "application/pdf"


def test_admin_preview_iframe_has_whole_document(client, participation, issuer):
    """Ko'rinish srcdoc atributiga qochirilgan holda tushadi: qo'shtirnoq atributni kesmasin."""
    import html
    import re

    draft = services.create_training_draft(participation)
    client.force_login(issuer)
    page = client.get(admin_url("change", draft.pk)).content.decode()
    srcdoc = html.unescape(re.search(r'id="cert-frame"[^>]*srcdoc="([^"]*)"', page).group(1))
    assert srcdoc.startswith("<!DOCTYPE html>") and "</html>" in srcdoc
    assert participation.person.last_name.upper() in srcdoc.upper()


def test_admin_without_role_cannot_issue(client, participation, django_user_model):
    from django.contrib.auth.models import Permission

    user = django_user_model.objects.create_user(username="menejer", password="x", is_staff=True)
    user.user_permissions.add(Permission.objects.get(codename="view_certificate"))
    draft = services.create_training_draft(participation)
    client.force_login(user)
    assert client.get(admin_url("change", draft.pk)).status_code == 200
    assert client.post(admin_url("change", draft.pk), {"_issue": "1"}).status_code == 403
    draft.refresh_from_db()
    assert draft.is_draft


def test_admin_revoke_needs_reason(client, issued, issuer):
    client.force_login(issuer)
    client.post(admin_url("status", issued.pk), {"to_status": "revoked", "reason": ""})
    issued.refresh_from_db()
    assert issued.status == "active"
    client.post(admin_url("status", issued.pk), {"to_status": "revoked", "reason": "Soxta hujjat"})
    issued.refresh_from_db()
    assert issued.status == "revoked" and issued.status_reason == "Soxta hujjat"


def test_admin_changelist_filters(client, issued, issuer):
    client.force_login(issuer)
    url = reverse("admin:certificates_certificate_changelist")
    for query in ("", "?muddat=soon", "?muddat=expired", "?status__exact=revoked", "?q=Karimov"):
        assert client.get(url + query).status_code == 200


def test_settings_singleton_redirect(client, issuer):
    client.force_login(issuer)
    response = client.get(reverse("admin:certificates_certificatesettings_changelist"))
    assert response.status_code == 302
    assert client.get(response["Location"]).status_code == 200
