import datetime as dt
from pathlib import Path

import pytest
from django.conf import settings
from django.core.files.base import ContentFile
from django.urls import reverse

pytestmark = pytest.mark.django_db


def test_cookie_responses_are_private_for_shared_cache(client):
    response = client.get("/uz/")
    assert "csrftoken" in response.cookies  # sahifa CSRF kalitini beradi
    cache_control = response.headers.get("Cache-Control", "")
    assert "private" in cache_control and "no-cache" in cache_control
    assert "Cookie" in response.headers.get("Vary", "")


def test_permissions_policy(client):
    assert "camera=()" in client.get("/uz/").headers["Permissions-Policy"]


def test_healthz_proxy_check_has_no_values(client):
    header = client.get("/healthz/").headers["X-Proxy-Check"]
    assert "secure=" in header and "127.0.0.1" not in header


def test_admin_login_limited_per_username(client, settings):
    settings.ADMIN_LOGIN_RATELIMIT = "100/m"
    settings.ADMIN_LOGIN_USER_RATELIMIT = "3/h"
    url = reverse("admin:login")
    codes = [
        client.post(
            url, {"username": "Direktor", "password": "x"}, REMOTE_ADDR=f"10.0.0.{i}"
        ).status_code
        for i in range(4)
    ]
    assert codes[:3] == [200, 200, 200] and codes[3] == 429


@pytest.fixture
def attachment(organization, django_user_model):
    from apps.registry.models import Equipment, EquipmentType, Inspection, InspectionAttachment

    kind = EquipmentType.objects.create(name="Qozon")
    equipment = Equipment.objects.create(
        organization=organization, equipment_type=kind, name="DKVR", serial_number="Z-1"
    )
    inspector = django_user_model.objects.create_user(
        username="insp", password="x", is_inspector=True
    )
    inspection = Inspection.objects.create(
        equipment=equipment, inspector=inspector, date=dt.date(2026, 4, 1), result="fit"
    )
    item = InspectionAttachment(inspection=inspection, title="Akt")
    item.file.save("akt.pdf", ContentFile(b"%PDF-1.4 test"), save=True)
    return item


def test_attachment_stored_privately(attachment):
    path = Path(attachment.file.path)
    assert Path(settings.PRIVATE_MEDIA_ROOT) in path.parents
    assert Path(settings.MEDIA_ROOT) not in path.parents


def test_attachment_only_via_admin(client, admin_client, attachment):
    url = reverse("admin:registry_inspection_attachment", args=[attachment.pk])
    assert client.get(url).status_code == 302  # login'siz: kirish sahifasiga
    response = admin_client.get(url)
    assert response.status_code == 200
    assert b"".join(response.streaming_content).startswith(b"%PDF")
    assert "attachment" in response.headers["Content-Disposition"]


def test_attachment_hidden_without_permission(client, attachment, django_user_model):
    user = django_user_model.objects.create_user(username="bosh", password="x", is_staff=True)
    client.force_login(user)
    url = reverse("admin:registry_inspection_attachment", args=[attachment.pk])
    assert client.get(url).status_code in (403, 404)


def test_attachment_rejects_scripts(attachment):
    from django.core.exceptions import ValidationError

    attachment.file.name = "inspections/2026/evil.html"
    with pytest.raises(ValidationError):
        attachment.full_clean()
