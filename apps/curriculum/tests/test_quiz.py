"""Telefondagi test: savollar bazasi, QR sahifalari, baholash, natija guruhga yozilishi, trener ekrani."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils import timezone

from apps.accounts.roles import TRAINER, sync_roles
from apps.curriculum import quiz
from apps.curriculum.models import (
    Choice,
    CurriculumModule,
    Exam,
    ExamAttempt,
    Lesson,
    ModuleLesson,
    Question,
)
from apps.registry.models import Person, TrainingParticipation

pytestmark = pytest.mark.django_db

BANK = """1. Elektr qurilmasida ishlashdan oldin nima qilinadi?
+ Kuchlanish o'chiriladi
- Hech narsa

2) Yong'in o'chirgich
necha oyda tekshiriladi?
- 24 oyda
* 12 oyda
- Tekshirilmaydi

3. Xato savol
- a
- b
"""


@pytest.fixture
def trainer(django_user_model):
    sync_roles()
    user = django_user_model.objects.create_user(
        username="trener", password="Parol-12345", is_staff=True
    )
    user.groups.add(Group.objects.get(name=TRAINER))
    return user


@pytest.fixture
def topic(course):
    """Kutubxonadagi mavzu, kurs rejasiga qo'shilgan."""
    lesson = Lesson.objects.create(title="Elektr xavfsizligi")
    module = CurriculumModule.objects.create(course=course, title="Umumiy", order=1)
    ModuleLesson.objects.create(module=module, lesson=lesson, order=1)
    return lesson


@pytest.fixture
def bank(topic):
    quiz.import_questions(topic, quiz.parse_questions(BANK))
    return list(Question.objects.filter(lesson=topic))


@pytest.fixture
def exam(group, bank, participation):
    return Exam.objects.create(group=group, status=Exam.Status.OPEN, opened_at=timezone.now())


def right_answers(attempt) -> dict:
    return {
        f"q{qid}": Choice.objects.get(question_id=qid, is_correct=True).pk
        for qid in attempt.question_ids
    }


# --- import --------------------------------------------------------------------------------
def test_parse_questions():
    parsed = quiz.parse_questions(BANK)
    assert [p.text for p in parsed] == [
        "Elektr qurilmasida ishlashdan oldin nima qilinadi?",
        "Yong'in o'chirgich\nnecha oyda tekshiriladi?",
        "Xato savol",
    ]
    assert parsed[1].choices == [("24 oyda", False), ("12 oyda", True), ("Tekshirilmaydi", False)]
    assert [bool(p.error) for p in parsed] == [False, False, True]
    assert parsed[2].line == 11


def test_import_skips_invalid(topic, bank):
    assert len(bank) == 2
    assert quiz.usable_questions([topic.pk]).count() == 2
    assert [q.order for q in bank] == [1, 2]


def test_import_page(client, trainer, topic):
    client.force_login(trainer)
    url = reverse("admin:curriculum_question_import")
    assert client.get(url, {"lesson": topic.pk}).status_code == 200
    preview = client.post(url, {"lesson": topic.pk, "text": BANK, "preview": "1"})
    assert "2 ta savolni saqlash" in preview.content.decode()
    assert not Question.objects.exists()
    response = client.post(url, {"lesson": topic.pk, "text": BANK, "save": "1"})
    assert response.status_code == 302
    assert Question.objects.filter(lesson=topic).count() == 2


def test_choice_formset_requires_one_correct(admin_client, topic):
    url = reverse("admin:curriculum_question_add")
    data = {
        "lesson": topic.pk,
        "text": "Savol?",
        "is_active": "on",
        "order": 0,
        "choices-TOTAL_FORMS": 2,
        "choices-INITIAL_FORMS": 0,
        "choices-0-text": "a",
        "choices-0-order": 1,
        "choices-1-text": "b",
        "choices-1-order": 2,
    }
    response = admin_client.post(url, data)
    assert response.status_code == 200
    assert "Aynan bitta javobni" in response.content.decode()
    data["choices-1-is_correct"] = "on"
    assert admin_client.post(url, data).status_code == 302
    assert Question.objects.get().choices.filter(is_correct=True).count() == 1


# --- telefon sahifalari ----------------------------------------------------------------------
def test_full_flow_writes_result_to_group(client, exam, participation):
    start = reverse("quiz_start", args=[exam.token])
    page = client.get(start).content.decode()
    assert "Karimov Aziz Botirovich" in page
    assert "Savollar: 2 ta" in page

    response = client.post(start, {"participation": participation.pk})
    assert response.status_code == 302
    attempt = ExamAttempt.objects.get()
    assert sorted(attempt.question_ids) == sorted(
        q.pk for q in quiz.usable_questions(quiz.plan_lesson_ids(exam))
    )
    assert attempt.name == "Karimov Aziz Botirovich"

    take = reverse("quiz_take", args=[exam.token])
    assert client.get(start).status_code == 302  # cookie bor: savollarga yo'naltiradi
    html = client.get(take).content.decode()
    assert "Elektr qurilmasida" in html

    answers = right_answers(attempt)
    first = next(iter(answers))
    assert (
        client.post(reverse("quiz_save", args=[exam.token]), {first: answers[first]}).status_code
        == 204
    )
    attempt.refresh_from_db()
    assert len(attempt.answers) == 1

    client.post(take, answers)
    attempt.refresh_from_db()
    assert attempt.finished_at and attempt.score == 100 and attempt.passed
    participation.refresh_from_db()
    assert participation.exam_score == 100
    assert participation.passed
    assert participation.exam_date == timezone.localdate()
    assert "100%" in client.get(take).content.decode()


def test_wrong_answers_fail_and_foreign_choices_ignored(client, exam, participation):
    client.post(reverse("quiz_start", args=[exam.token]), {"participation": participation.pk})
    attempt = ExamAttempt.objects.get()
    other = Question.objects.create(lesson=Lesson.objects.create(title="Boshqa"), text="Boshqa")
    foreign = Choice.objects.create(question=other, text="x", is_correct=True)
    wrong = {
        f"q{qid}": Choice.objects.filter(question_id=qid, is_correct=False).first().pk
        for qid in attempt.question_ids
    }
    wrong[f"q{other.pk}"] = foreign.pk
    client.post(reverse("quiz_take", args=[exam.token]), wrong)
    attempt.refresh_from_db()
    assert attempt.score == 0 and not attempt.passed
    assert str(other.pk) not in attempt.answers
    participation.refresh_from_db()
    assert participation.exam_score == 0 and not participation.passed


def test_name_cannot_be_taken_twice(client, exam, participation):
    url = reverse("quiz_start", args=[exam.token])
    client.post(url, {"participation": participation.pk})
    other = client.__class__()
    response = other.post(url, {"participation": participation.pk})
    assert response.status_code == 200
    assert "allaqachon boshlangan" in response.content.decode()
    assert ExamAttempt.objects.count() == 1


def test_participant_from_other_group_rejected(client, exam, course):
    from apps.training.models import TrainingGroup

    group2 = TrainingGroup.objects.create(
        course=course, code="X-2", start_date=exam.group.start_date, end_date=exam.group.end_date
    )
    stranger = TrainingParticipation.objects.create(
        group=group2, person=Person.objects.create(last_name="Begona", first_name="B")
    )
    response = client.post(reverse("quiz_start", args=[exam.token]), {"participation": stranger.pk})
    assert response.status_code == 200
    assert not ExamAttempt.objects.exists()


def test_draft_and_closed_exam_pages(client, exam):
    exam.status = Exam.Status.DRAFT
    exam.save()
    page = client.get(reverse("quiz_start", args=[exam.token]))
    assert "hali boshlanmadi" in page.content.decode()
    assert page["X-Robots-Tag"] == "noindex"
    exam.status = Exam.Status.CLOSED
    exam.save()
    assert "yakunlangan" in client.get(reverse("quiz_start", args=[exam.token])).content.decode()
    assert client.get(reverse("quiz_start", args=["yoq-token"])).status_code == 404


def test_deadline_uses_saved_answers(client, exam, participation):
    client.post(reverse("quiz_start", args=[exam.token]), {"participation": participation.pk})
    attempt = ExamAttempt.objects.get()
    attempt.answers = {k[1:]: v for k, v in right_answers(attempt).items()}
    attempt.save()
    ExamAttempt.objects.filter(pk=attempt.pk).update(
        started_at=timezone.now()
        - timedelta(minutes=exam.duration_minutes)
        - quiz.GRACE
        - timedelta(seconds=5)
    )
    # Kech yuborilgan (bo'sh) forma hisobga olinmaydi, saqlangan javoblar baholanadi.
    client.post(reverse("quiz_take", args=[exam.token]), {})
    attempt.refresh_from_db()
    assert attempt.finished_at and attempt.score == 100
    assert client.post(reverse("quiz_save", args=[exam.token]), {}).status_code == 409


def test_close_grades_unfinished_and_reset(client, exam, participation):
    client.post(reverse("quiz_start", args=[exam.token]), {"participation": participation.pk})
    attempt = ExamAttempt.objects.get()
    assert quiz.close_exam(exam) == 1
    attempt.refresh_from_db()
    assert attempt.finished_at and attempt.score == 0
    exam.refresh_from_db()
    assert exam.status == Exam.Status.CLOSED

    quiz.reset(attempt)
    participation.refresh_from_db()
    assert participation.exam_score is None and not participation.passed
    assert not ExamAttempt.objects.exists()


def test_image_only_for_own_questions(client, exam, participation, bank):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from .test_curriculum import png_bytes

    client.post(reverse("quiz_start", args=[exam.token]), {"participation": participation.pk})
    question = bank[0]
    question.image = SimpleUploadedFile("r.png", png_bytes())
    question.save()
    url = reverse("quiz_image", args=[exam.token, question.pk])
    assert client.get(url).status_code == 200
    assert client.__class__().get(url).status_code == 404  # cookie'siz


# --- trener ekrani va admin ----------------------------------------------------------------
def test_group_button_creates_exam_then_screen(client, trainer, group, bank):
    client.force_login(trainer)
    url = reverse("admin:curriculum_exam_group", args=[group.pk])
    response = client.get(url)
    exam = Exam.objects.get()
    assert response.url == reverse("admin:curriculum_exam_change", args=[exam.pk])
    assert exam.created_by == trainer
    assert client.get(url).url == reverse("admin:curriculum_exam_screen", args=[exam.pk])


def test_screen_open_live_close(client, trainer, exam, participation):
    exam.status = Exam.Status.DRAFT
    exam.save()
    client.force_login(trainer)
    screen = reverse("admin:curriculum_exam_screen", args=[exam.pk])
    html = client.get(screen).content.decode()
    assert f"/t/{exam.token}/" in html
    assert "<svg" in html

    client.post(screen, {"do": "open"})
    exam.refresh_from_db()
    assert exam.status == Exam.Status.OPEN

    phone = client.__class__()
    phone.post(reverse("quiz_start", args=[exam.token]), {"participation": participation.pk})
    live = client.get(reverse("admin:curriculum_exam_live", args=[exam.pk])).json()
    assert live["writing"] == 1
    assert live["rows"][0]["state"] == "writing"

    response = client.post(screen, {"do": "close"})
    assert response.url == reverse("admin:curriculum_exam_results", args=[exam.pk])
    results = client.get(response.url)
    assert results.status_code == 200
    assert "Karimov Aziz Botirovich" in results.content.decode()

    attempt = ExamAttempt.objects.get()
    client.post(screen, {"do": "reset", "attempt": attempt.pk})
    assert not ExamAttempt.objects.exists()


def test_open_refused_without_questions(client, trainer, group):
    exam = Exam.objects.create(group=group)
    client.force_login(trainer)
    client.post(reverse("admin:curriculum_exam_screen", args=[exam.pk]), {"do": "open"})
    exam.refresh_from_db()
    assert exam.status == Exam.Status.DRAFT


def test_admin_pages_need_permission(client, django_user_model, exam):
    staff = django_user_model.objects.create_user(username="x", password="x", is_staff=True)
    client.force_login(staff)
    for name in (
        "curriculum_exam_screen",
        "curriculum_exam_live",
        "curriculum_exam_results",
        "curriculum_exam_paper",
    ):
        assert client.get(reverse(f"admin:{name}", args=[exam.pk])).status_code == 403


def test_paper_and_key_match(exam, bank):
    from apps.curriculum.quiz_admin import _paper_choices

    first = quiz.pick_questions(exam, seed=exam.token)
    assert quiz.pick_questions(exam, seed=exam.token) == first
    q = bank[1]
    assert [c.pk for c in _paper_choices(exam, q)] == [c.pk for c in _paper_choices(exam, q)]


def test_paper_pdf(client, trainer, exam, settings):
    client.force_login(trainer)
    url = reverse("admin:curriculum_exam_paper", args=[exam.pk])
    for query in ("", "?key=1"):
        response = client.get(url + query)
        assert response.status_code == 200
        assert response["Content-Type"] == "application/pdf"


def test_robots_hides_quiz(client, settings):
    settings.SEO_ALLOW_INDEXING = True
    from django.core.cache import cache

    cache.clear()
    assert "Disallow: /t/" in client.get("/robots.txt").content.decode()


def test_admin_lists_open(admin_client, exam, bank):
    for url in (
        reverse("admin:curriculum_question_changelist"),
        reverse("admin:curriculum_question_change", args=[bank[0].pk]),
        reverse("admin:curriculum_exam_changelist"),
        reverse("admin:curriculum_exam_change", args=[exam.pk]),
        reverse("admin:curriculum_exam_add"),
        reverse("admin:training_traininggroup_change", args=[exam.group_id]),
    ):
        assert admin_client.get(url).status_code == 200, url
    page = admin_client.get(
        reverse("admin:curriculum_exam_change", args=[exam.pk])
    ).content.decode()
    assert "bazada 2 ta yaroqli savol" in page


def test_exam_uses_only_plan_lessons(exam, topic, bank, course):
    """Mozaika: testga faqat guruh rejasidagi mavzularning savollari tushadi."""
    outside = Lesson.objects.create(title="Rejada yo'q")
    quiz.import_questions(outside, quiz.parse_questions("Savol?\n+ ha\n- yo'q"))
    assert quiz.question_total(exam) == 2

    extra = Lesson.objects.create(title="Birinchi yordam")
    quiz.import_questions(extra, quiz.parse_questions("Yordam?\n+ ha\n- yo'q"))
    ModuleLesson.objects.create(module=topic.modules.get(), lesson=extra, order=2)
    assert quiz.question_total(exam) == 3

    # Guruhning o'z rejasi: faqat "extra" mavzu
    from apps.curriculum.builder import save_plan

    save_plan([{"id": None, "title": "Qisqa", "lessons": [extra.pk]}], group=exam.group)
    assert quiz.question_total(exam) == 1
    assert {Question.objects.get(pk=i).lesson for i in quiz.pick_questions(exam)} == {extra}


def test_plan_shows_question_count(client, trainer, course, bank):
    client.force_login(trainer)
    html = client.get(reverse("admin:curriculum_lesson_plan", args=[course.pk])).content.decode()
    assert '"question_count": 2' in html
