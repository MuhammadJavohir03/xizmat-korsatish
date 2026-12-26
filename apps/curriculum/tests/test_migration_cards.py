"""0005: mavzu matni kartochkaga, guruhdagi chetlatishlar guruhning o'z rejasiga o'tadi."""

import datetime

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

pytestmark = pytest.mark.django_db(transaction=True)

BEFORE = [("curriculum", "0004_attendance")]
AFTER = [("curriculum", "0005_cards_tags_group_plan")]


def migrate(targets):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(targets)
    return executor.loader.project_state(targets).apps


def test_body_and_skips_migrated():
    old = migrate(BEFORE)
    Course = old.get_model("training", "Course")
    Group = old.get_model("training", "TrainingGroup")
    Lesson = old.get_model("curriculum", "Lesson")
    Media = old.get_model("curriculum", "LessonMedia")
    Module = old.get_model("curriculum", "CurriculumModule")
    Item = old.get_model("curriculum", "ModuleLesson")
    Skip = old.get_model("curriculum", "GroupLessonSkip")

    course = Course.objects.create(title="Kurs", slug="kurs")
    group = Group.objects.create(
        course=course,
        code="G-1",
        start_date=datetime.date(2026, 1, 1),
        end_date=datetime.date(2026, 1, 2),
    )
    a = Lesson.objects.create(title="A", body="<p>Matn A</p>")
    b = Lesson.objects.create(title="B", body="")
    Media.objects.create(lesson=a, kind="youtube", url="https://youtu.be/dQw4w9WgXcQ", order=0)
    module = Module.objects.create(course=course, title="Bo'lim", order=1)
    Item.objects.create(module=module, lesson=a, order=1)
    Item.objects.create(module=module, lesson=b, order=2)
    Skip.objects.create(group=group, lesson=b)

    new = migrate(AFTER)
    Media = new.get_model("curriculum", "LessonMedia")
    Module = new.get_model("curriculum", "CurriculumModule")
    cards = list(Media.objects.filter(lesson_id=a.pk).order_by("order").values_list("kind", "body"))
    assert cards == [("text", "<p>Matn A</p>"), ("youtube", "")]
    assert not Media.objects.filter(lesson_id=b.pk).exists()
    own = Module.objects.get(group_id=group.pk)
    assert own.course_id is None and own.title == "Bo'lim"
    assert list(own.items.values_list("lesson_id", flat=True)) == [a.pk]
    assert Module.objects.filter(course_id=course.pk).count() == 1
