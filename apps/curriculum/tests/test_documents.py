"""Guruh hujjatlari: davomat, imtihon bayonnomasi, korxona uchun paket."""

import datetime as dt
import io
import zipfile

import pytest
from django.contrib.auth.models import Group
from django.urls import reverse

from apps.accounts.roles import TRAINER, sync_roles
from apps.curriculum import documents
from apps.curriculum.models import Attendance, Exam

pytestmark = pytest.mark.django_db


@pytest.fixture
def trainer(django_user_model):
    sync_roles()
    user = django_user_model.objects.create_user(
        username="trener", password="Parol-12345", is_staff=True
    )
    user.groups.add(Group.objects.get(name=TRAINER))
    return user


def test_group_days_skip_sunday(group):
    # 2026-03-02 dushanba ... 2026-03-06 juma; 8-mart yakshanba
    group.end_date = dt.date(2026, 3, 9)
    days = documents.group_days(group)
    assert dt.date(2026, 3, 8) not in days
    assert days[0] == dt.date(2026, 3, 2) and days[-1] == dt.date(2026, 3, 9)
    assert len(days) == 7


def test_marked_day_outside_range_shown(group, participation):
    documents.mark_present(participation, dt.date(2026, 3, 8))
    assert dt.date(2026, 3, 8) in documents.group_days(group)


def test_attendance_save(client, trainer, group, participation):
    client.force_login(trainer)
    url = reverse("admin:curriculum_lesson_attendance", args=[group.pk])
    assert client.get(url).status_code == 200
    client.post(
        url,
        {
            "a": [
                f"{participation.pk}_2026-03-02",
                f"{participation.pk}_2026-03-03",
                "999_2026-03-02",  # begona tinglovchi
                f"{participation.pk}_2030-01-01",  # guruh kuni emas
            ]
        },
    )
    assert sorted(Attendance.objects.values_list("date", flat=True)) == [
        dt.date(2026, 3, 2),
        dt.date(2026, 3, 3),
    ]
    client.post(url, {"a": [f"{participation.pk}_2026-03-03"]})
    assert list(Attendance.objects.values_list("date", flat=True)) == [dt.date(2026, 3, 3)]
    row = documents.attendance_rows(group)[0]
    assert row["present"] == 1


def test_attendance_requires_permission(client, django_user_model, group):
    staff = django_user_model.objects.create_user(username="x", password="x", is_staff=True)
    client.force_login(staff)
    for name in (
        "curriculum_lesson_attendance",
        "curriculum_lesson_attendance_pdf",
        "curriculum_lesson_protocol_pdf",
        "curriculum_lesson_package",
    ):
        assert client.get(reverse(f"admin:{name}", args=[group.pk])).status_code == 403


def test_quiz_marks_attendance(client, group, participation):
    from apps.curriculum import quiz
    from apps.curriculum.models import CurriculumModule, Lesson, ModuleLesson

    lesson = Lesson.objects.create(title="Mavzu")
    module = CurriculumModule.objects.create(course=group.course, title="B")
    ModuleLesson.objects.create(module=module, lesson=lesson)
    quiz.import_questions(lesson, quiz.parse_questions("Savol?\n+ ha\n- yo'q"))
    exam = Exam.objects.create(group=group, status=Exam.Status.OPEN)
    client.post(reverse("quiz_start", args=[exam.token]), {"participation": participation.pk})
    assert Attendance.objects.filter(participation=participation).count() == 1


def test_protocol_content(group, participation, issued):
    html = documents.protocol_html(group)
    assert "IMTIHON BAYONNOMASI" in html
    assert "Karimov Aziz Botirovich" in html
    assert issued.number in html
    assert "A. Raisov" in html  # komissiya guruhdan
    assert "Imtihondan o&#x27;tdi: 1" in html or "Imtihondan o'tdi: 1" in html


def test_documents_download(client, trainer, group, participation):
    client.force_login(trainer)
    for name, kind in (
        ("curriculum_lesson_attendance_pdf", "application/pdf"),
        ("curriculum_lesson_protocol_pdf", "application/pdf"),
    ):
        response = client.get(reverse(f"admin:{name}", args=[group.pk]))
        assert response.status_code == 200 and response["Content-Type"] == kind
    blank = client.get(
        reverse("admin:curriculum_lesson_attendance_pdf", args=[group.pk]) + "?blank=1"
    )
    assert blank.status_code == 200


def test_package_zip(client, trainer, group, participation, issued):
    client.force_login(trainer)
    response = client.get(reverse("admin:curriculum_lesson_package", args=[group.pk]))
    assert response.status_code == 200
    names = zipfile.ZipFile(io.BytesIO(response.content)).namelist()
    assert "01-bayonnoma.pdf" in names and "02-davomat.pdf" in names
    assert any(n.startswith("sertifikatlar/") and issued.number in n for n in names)


def test_group_page_has_document_buttons(client, trainer, group):
    client.force_login(trainer)
    html = client.get(reverse("admin:curriculum_lesson_group", args=[group.pk])).content.decode()
    assert reverse("admin:curriculum_lesson_package", args=[group.pk]) in html
    assert reverse("admin:curriculum_lesson_attendance", args=[group.pk]) in html
