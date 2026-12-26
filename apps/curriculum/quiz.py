"""Test: savollarni tanlash, baholash, natijani guruhga yozish va savollarni matndan import qilish.

Natija tinglovchi tugatishi bilan o'qish natijasiga (TrainingParticipation) yoziladi:
exam_score = foiz, passed = foiz >= o'tish bali. Keyin guruhdan odatdagidek sertifikat beriladi.
"""

import random
import re
from dataclasses import dataclass, field
from datetime import timedelta

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.translation import gettext as _

from .models import Choice, Exam, ExamAttempt, Question

# Vaqt tugagach yuborilgan javob ham qabul qilinadi (internet sekin bo'lishi mumkin).
GRACE = timedelta(minutes=2)


def plan_lesson_ids(exam: Exam) -> list[int]:
    """Guruh o'quv rejasidagi mavzular (o'tilmaydiganlari chiqarilgan)."""
    from .slides import plan

    return [
        lesson.pk for _module, lessons in plan(exam.group.course, exam.group) for lesson in lessons
    ]


def usable_questions(lesson_ids):
    """Kamida 2 varianti va aynan 1 to'g'ri javobi bor faol savollar."""
    return (
        Question.objects.filter(lesson_id__in=lesson_ids, is_active=True, lesson__is_active=True)
        .annotate(n=Count("choices"), ok=Count("choices", filter=Q(choices__is_correct=True)))
        .filter(n__gte=2, ok=1)
    )


def question_total(exam: Exam) -> int:
    """Har bir tinglovchiga nechta savol tushadi."""
    available = usable_questions(plan_lesson_ids(exam)).count()
    return min(available, exam.question_count) if exam.question_count else available


def pick_questions(exam: Exam, seed: str | None = None) -> list[int]:
    """seed berilsa tartib doim bir xil (qog'oz varianti va uning javoblar kaliti mos tushsin)."""
    ids = list(
        usable_questions(plan_lesson_ids(exam))
        .order_by("lesson__title", "lesson_id", "order", "pk")
        .values_list("pk", flat=True)
    )
    if exam.shuffle:
        random.Random(seed).shuffle(ids)  # noqa: S311 - tartib uchun, xavfsizlik uchun emas
    if exam.question_count:
        ids = ids[: exam.question_count]
    return ids


def start_attempt(exam: Exam, participation) -> ExamAttempt:
    ids = pick_questions(exam)
    order = {}
    for question_id, choice_id in Choice.objects.filter(question_id__in=ids).values_list(
        "question_id", "pk"
    ):
        order.setdefault(str(question_id), []).append(choice_id)
    if exam.shuffle:
        for choices in order.values():
            random.shuffle(choices)  # noqa: S311
    if participation is not None:  # testga kirgan — shu kuni darsda bo'lgan
        from .documents import mark_present

        mark_present(participation)
    return ExamAttempt.objects.create(
        exam=exam,
        participation=participation,
        name=participation.person.full_name if participation else "",
        question_ids=ids,
        choice_order=order,
        total=len(ids),
    )


def questions_for(attempt: ExamAttempt) -> list[dict]:
    """Tinglovchiga chiqadigan savollar: saqlangan tartibda, javoblari bilan."""
    questions = Question.objects.in_bulk(attempt.question_ids)
    choices = Choice.objects.in_bulk([c for ids in attempt.choice_order.values() for c in ids])
    result = []
    for number, qid in enumerate(attempt.question_ids, 1):
        question = questions.get(qid)
        if question is None:
            continue
        options = [choices[c] for c in attempt.choice_order.get(str(qid), []) if c in choices]
        chosen = attempt.answers.get(str(qid))
        result.append(
            {
                "number": number,
                "q": question,
                "choices": options,
                "chosen": chosen,
                "correct": next((c.pk for c in options if c.is_correct), None),
            }
        )
    return result


def clean_answers(attempt: ExamAttempt, data) -> dict:
    """Formadan kelgan javoblar: faqat shu urinishdagi savol va variantlar."""
    answers = {}
    for qid in attempt.question_ids:
        value = data.get(f"q{qid}")
        allowed = attempt.choice_order.get(str(qid), [])
        if value and str(value).isdigit() and int(value) in allowed:
            answers[str(qid)] = int(value)
    return answers


def accepts_answers(attempt: ExamAttempt, now=None) -> bool:
    if attempt.finished_at or attempt.exam.status != Exam.Status.OPEN:
        return False
    deadline = attempt.deadline
    return deadline is None or (now or timezone.now()) <= deadline + GRACE


def grade(attempt: ExamAttempt) -> None:
    correct_ids = set(
        Choice.objects.filter(question_id__in=attempt.question_ids, is_correct=True).values_list(
            "pk", flat=True
        )
    )
    attempt.correct = sum(1 for c in attempt.answers.values() if c in correct_ids)
    attempt.total = len(attempt.question_ids)
    attempt.score = round(100 * attempt.correct / attempt.total) if attempt.total else 0
    attempt.passed = attempt.score >= attempt.exam.pass_percent


@transaction.atomic
def finish(attempt: ExamAttempt, answers: dict | None = None) -> ExamAttempt:
    if attempt.finished_at:
        return attempt
    if answers is not None:
        attempt.answers = answers
    attempt.finished_at = timezone.now()
    grade(attempt)
    attempt.save()
    participation = attempt.participation
    if participation is not None:
        participation.exam_score = attempt.score
        participation.exam_date = timezone.localdate(attempt.finished_at)
        participation.passed = attempt.passed
        participation.save(update_fields=["exam_score", "exam_date", "passed", "updated_at"])
    return attempt


@transaction.atomic
def reset(attempt: ExamAttempt) -> None:
    """Urinishni bekor qilish (qayta topshirish yoki boshqa odam kirib olgan bo'lsa)."""
    participation = attempt.participation
    if participation is not None and attempt.finished_at:
        participation.exam_score = None
        participation.exam_date = None
        participation.passed = False
        participation.save(update_fields=["exam_score", "exam_date", "passed", "updated_at"])
    attempt.delete()


def open_exam(exam: Exam) -> None:
    exam.status = Exam.Status.OPEN
    exam.opened_at = exam.opened_at or timezone.now()
    exam.closed_at = None
    exam.save(update_fields=["status", "opened_at", "closed_at", "updated_at"])


def close_exam(exam: Exam) -> int:
    """Testni yopadi; tugatmaganlar saqlangan javoblari bo'yicha baholanadi."""
    unfinished = list(
        exam.attempts.filter(finished_at__isnull=True).select_related("participation")
    )
    for attempt in unfinished:
        finish(attempt)
    exam.status = Exam.Status.CLOSED
    exam.closed_at = timezone.now()
    exam.save(update_fields=["status", "closed_at", "updated_at"])
    return len(unfinished)


def lesson_stats(exam: Exam) -> list[dict]:
    """Mavzular bo'yicha to'g'ri javoblar ulushi: qaysi mavzuni qayta tushuntirish kerak."""
    attempts = list(exam.attempts.filter(finished_at__isnull=False))
    ids = {qid for a in attempts for qid in a.question_ids}
    questions = Question.objects.select_related("lesson").in_bulk(ids)
    correct = set(
        Choice.objects.filter(question_id__in=ids, is_correct=True).values_list("pk", flat=True)
    )
    stats: dict = {}
    for attempt in attempts:
        for qid in attempt.question_ids:
            question = questions.get(qid)
            if question is None:
                continue
            key = question.lesson.title
            row = stats.setdefault(key, {"title": key, "asked": 0, "right": 0})
            row["asked"] += 1
            row["right"] += attempt.answers.get(str(qid)) in correct
    for row in stats.values():
        row["percent"] = round(100 * row["right"] / row["asked"]) if row["asked"] else 0
    return sorted(stats.values(), key=lambda r: r["percent"])


# --- Matndan import -------------------------------------------------------------------------
NUMBERING = re.compile(r"^\s*(?:\d+|[A-Za-zА-Яа-я])\s*[.)]\s*")


@dataclass
class Parsed:
    text: str
    choices: list = field(default_factory=list)  # [(matn, to'g'rimi)]
    line: int = 0

    @property
    def error(self) -> str:
        if len(self.choices) < 2:
            return _("kamida 2 ta javob varianti kerak")
        right = sum(1 for _text, ok in self.choices if ok)
        if right != 1:
            return _("aynan bitta to'g'ri javob (+) bo'lishi kerak")
        return ""


def parse_questions(text: str) -> list[Parsed]:
    """Oddiy matn formati (Word'dan nusxa olsa ham bo'ladi):

        1. Savol matni?
        + To'g'ri javob
        - Noto'g'ri javob
        - Noto'g'ri javob

    "+" yoki "*" bilan boshlangan qator — to'g'ri javob, "-" — noto'g'ri. Qolgan qatorlar yangi
    savolni boshlaydi (yoki oldingi savol matnining davomi, agar hali varianti bo'lmasa).
    """
    items: list[Parsed] = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip().replace("\u00a0", " ")
        if not line:
            continue
        marker = line[0]
        if marker in "+*-–—" and items:
            body = line[1:].strip()
            body = NUMBERING.sub("", body, count=1) if NUMBERING.match(body) else body
            if body:
                items[-1].choices.append((body, marker in "+*"))
            continue
        if items and not items[-1].choices:
            items[-1].text += "\n" + line
            continue
        items.append(Parsed(text=NUMBERING.sub("", line, count=1), line=number))
    return items


@transaction.atomic
def import_questions(lesson, parsed: list[Parsed]) -> int:
    start = (
        Question.objects.filter(lesson=lesson)
        .order_by("-order")
        .values_list("order", flat=True)
        .first()
        or 0
    ) + 1
    created = 0
    for offset, item in enumerate(p for p in parsed if not p.error):
        question = Question.objects.create(lesson=lesson, text=item.text, order=start + offset)
        Choice.objects.bulk_create(
            [
                Choice(question=question, text=body, is_correct=ok, order=i)
                for i, (body, ok) in enumerate(item.choices, 1)
            ]
        )
        created += 1
    return created
