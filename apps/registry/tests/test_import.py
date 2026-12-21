import datetime as dt
import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from openpyxl import Workbook, load_workbook

from apps.registry import importer, reports
from apps.registry.models import ImportBatch, Person, TrainingParticipation

pytestmark = pytest.mark.django_db


def workbook(*rows) -> SimpleUploadedFile:
    wb = Workbook()
    ws = wb.active
    ws.append([title for _k, title in importer.COLUMNS])
    for row in rows:
        ws.append(list(row))
    buf = io.BytesIO()
    wb.save(buf)
    return SimpleUploadedFile("royxat.xlsx", buf.getvalue())


GOOD = (
    "Aliyev",
    "Vali",
    "G'aniyevich",
    "02.03.1985",
    "Operator",
    '"Yangi" MChJ',
    "300000002",
    "11112222333344",
    "",
    88,
    "ha",
)


def test_template_has_header():
    ws = load_workbook(io.BytesIO(importer.template_workbook())).active
    assert [c.value for c in ws[1]] == [title for _k, title in importer.COLUMNS]


def test_import_creates_people_and_encrypts(group):
    batch = importer.create_batch(workbook(GOOD), group, None)
    assert not batch.has_errors and batch.rows[0]["pinfl_masked"] == "…3344"
    assert "11112222333344" not in str(batch.rows)
    assert importer.apply(batch) == 1
    person = Person.objects.get(last_name="Aliyev")
    assert person.pinfl == "11112222333344" and person.organization.inn == "300000002"
    assert TrainingParticipation.objects.get(person=person, group=group).passed
    batch.refresh_from_db()
    assert batch.status == ImportBatch.Status.IMPORTED and "pinfl_enc" not in batch.rows[0]
    group.refresh_from_db()
    assert group.seats_taken == 1


def test_errors_block_whole_import(group):
    bad = ("", "Ism", "", "32.13.2000", "", "", "123", "12", "", "abc", "")
    batch = importer.create_batch(workbook(GOOD, bad), group, None)
    assert batch.has_errors
    errors = batch.rows[1]["errors"]
    assert len(errors) >= 5
    with pytest.raises(ValueError):
        importer.apply(batch)
    assert not Person.objects.filter(last_name="Aliyev").exists()


def test_duplicate_rows_flagged(group):
    batch = importer.create_batch(workbook(GOOD, GOOD), group, None)
    assert batch.rows[1]["errors"]


def test_existing_person_matched_by_pinfl(group, person):
    row = ("Karimov", "Aziz", "", "", "", '"Namuna" MChJ', "", "12345678901234", "", 70, "ha")
    batch = importer.create_batch(workbook(row), group, None)
    assert batch.rows[0]["existing"] and batch.rows[0]["person_id"] == person.pk
    importer.apply(batch)
    assert Person.objects.filter(last_name="Karimov").count() == 1


def test_existing_person_matched_by_name_birthdate_org(group, person):
    row = ("karimov", "aziz", "", "01.05.1990", "", "", "300000001", "", "", "", "ha")
    row = row[:5] + ('"Namuna" MChJ',) + row[6:]
    batch = importer.create_batch(workbook(row), group, None)
    assert batch.rows[0]["existing"]


def test_organization_report(participation, organization):
    from apps.certificates import services

    services.issue(services.create_training_draft(participation))
    _header, rows = reports.organization_rows(organization)
    assert rows[0][1] == "Karimov Aziz Botirovich"
    csv_bytes = reports.as_csv(organization)
    assert csv_bytes.startswith(b"\xef\xbb\xbf") and b"Karimov" in csv_bytes
    assert load_workbook(io.BytesIO(reports.as_xlsx(organization))).active.max_row >= 2


def test_admin_import_flow_and_bulk_issue(client, group, issuer):
    client.force_login(issuer)
    url = reverse("admin:training_traininggroup_import_excel", args=[group.pk])
    assert client.get(url).status_code == 200
    preview = client.post(url, {"file": workbook(GOOD)})
    assert preview.status_code == 200 and "Aliyev" in preview.content.decode()
    batch = ImportBatch.objects.get()
    assert client.post(url, {"confirm": batch.pk}).status_code == 302
    assert TrainingParticipation.objects.filter(group=group).count() == 1

    issue_url = reverse("admin:training_traininggroup_issue_all", args=[group.pk])
    assert client.get(issue_url).status_code == 200
    assert client.post(issue_url).status_code == 302
    participation = TrainingParticipation.objects.get(group=group)
    assert participation.certificates.filter(status="active").count() == 1

    zip_response = client.get(reverse("admin:training_traininggroup_download_zip", args=[group.pk]))
    assert zip_response.status_code == 200 and zip_response["Content-Type"] == "application/zip"


def test_person_admin_hides_documents_without_permission(client, person, django_user_model):
    from django.contrib.auth.models import Permission

    user = django_user_model.objects.create_user(username="m", password="x", is_staff=True)
    user.user_permissions.add(
        *Permission.objects.filter(codename__in=["view_person", "change_person"])
    )
    client.force_login(user)
    body = client.get(reverse("admin:registry_person_change", args=[person.pk])).content.decode()
    assert "12345678901234" not in body and "AA1234567" not in body


def test_inspection_issue_certificate_action(client, organization, issuer, django_user_model):
    from apps.registry.models import Equipment, EquipmentType, Inspection

    kind = EquipmentType.objects.create(name="Bug' qozoni")
    equipment = Equipment.objects.create(
        organization=organization, equipment_type=kind, name="DKVR", serial_number="Z-1"
    )
    inspector = django_user_model.objects.create_user(
        username="insp", password="x", is_inspector=True
    )
    inspection = Inspection.objects.create(
        equipment=equipment,
        inspector=inspector,
        date=dt.date(2026, 4, 1),
        next_inspection_date=dt.date(2027, 4, 1),
        result="fit",
    )
    client.force_login(issuer)
    response = client.get(
        reverse("admin:registry_inspection_issue_certificate", args=[inspection.pk])
    )
    assert response.status_code == 302
    cert = inspection.certificates.get()
    assert (
        cert.is_draft
        and cert.valid_until == dt.date(2027, 4, 1)
        and cert.data["serial_number"] == "Z-1"
    )
