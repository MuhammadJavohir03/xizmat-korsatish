"""issue_batch buyrug'i: spec.json + Excel bo'yicha admin qadamlarini bajaradi."""

import json

import pytest
from django.core.management import CommandError, call_command
from openpyxl import Workbook

from apps.certificates.models import Certificate, CertificateSettings
from apps.registry import importer
from apps.training.models import Course, TrainingGroup

pytestmark = pytest.mark.django_db

PEOPLE = [("Yusupov", "Ali"), ("Aminov", "Bobur"), ("Karimov", "Said")]


@pytest.fixture
def spec(tmp_path, settings):
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "private"
    settings.MEDIA_ROOT = tmp_path / "media"
    wb = Workbook()
    ws = wb.active
    ws.append([title for _k, title in importer.COLUMNS])
    for last, first in PEOPLE:
        ws.append([last, first, "", "", "Direktor", '"Namuna" MCHJ', "", "", "", "", "ha"])
    wb.save(tmp_path / "royxat.xlsx")
    data = {
        "settings": {"number_format_training": "{seq:03d}", "validity_text": "Uch yil"},
        "course": {"title": "Yangi kurs", "certificate_title": "Yangi kurs", "hours": 36},
        "group": {
            "code": "YK-2026-01",
            "start_date": "2026-12-15",
            "end_date": "2026-12-22",
            "certificate_date": "2026-12-22",
            "chairman_name": "A. Raisov",
        },
        "participants": "royxat.xlsx",
        "start_number": 1,
    }
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def run(spec, *args):
    call_command("issue_batch", str(spec), *args)


def test_issues_in_list_order_with_start_number(spec, issuer):
    run(spec, "--user", issuer.username)
    certs = Certificate.objects.order_by("number")
    assert [(c.number, c.data["holder_last_name"]) for c in certs] == [
        ("001", "Yusupov"),
        ("002", "Aminov"),
        ("003", "Karimov"),
    ]
    assert all(c.status == Certificate.Status.ACTIVE and c.pdf_file for c in certs)
    group = TrainingGroup.objects.get(code="YK-2026-01")
    assert group.status == TrainingGroup.Status.FINISHED and not group.is_public
    assert not Course.objects.get(title_uz="Yangi kurs").is_active
    assert CertificateSettings.load().validity_text == "Uch yil"


def test_rerun_is_idempotent(spec, issuer):
    run(spec, "--user", issuer.username)
    run(spec, "--user", issuer.username)
    assert Certificate.objects.count() == 3
    assert TrainingGroup.objects.get(code="YK-2026-01").participations.count() == 3


def test_dry_run_saves_nothing(spec, issuer):
    run(spec, "--user", issuer.username, "--dry-run")
    assert not Certificate.objects.exists()
    assert not TrainingGroup.objects.exists()


def test_taken_numbers_stop_the_run(spec, issuer):
    run(spec, "--user", issuer.username)
    data = json.loads(spec.read_text(encoding="utf-8"))
    data["group"]["code"] = "YK-2026-02"
    spec.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(CommandError, match="band"):
        run(spec, "--user", issuer.username)
    assert not TrainingGroup.objects.filter(code="YK-2026-02").exists()


def test_user_without_permission_is_refused(spec, staff_user):
    with pytest.raises(CommandError, match="huquqi"):
        run(spec, "--user", staff_user.username)
