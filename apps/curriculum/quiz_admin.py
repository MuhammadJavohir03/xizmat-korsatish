"""Test: admin tomoni — savollarni matndan import, trener ekrani (QR + jonli ro'yxat), natijalar, qog'oz varianti."""

import random

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.utils.text import slugify
from django.utils.translation import gettext as _

from apps.core import seo
from apps.training.models import TrainingGroup

from . import quiz
from .models import Exam, ExamAttempt, Lesson, Question


def _need(request, perm: str) -> None:
    if not (request.user.is_active and request.user.is_staff and request.user.has_perm(perm)):
        raise PermissionDenied


def _exam(request, pk, perm="curriculum.view_exam") -> Exam:
    _need(request, perm)
    return get_object_or_404(Exam.objects.select_related("group__course"), pk=pk)


def public_url(exam: Exam) -> str:
    return seo.absolute(reverse("quiz_start", args=[exam.token]))


# --- Savollarni matndan import -------------------------------------------------------------
def question_import(request):
    _need(request, "curriculum.add_question")
    lesson_id = request.POST.get("lesson") or request.GET.get("lesson") or ""
    text = request.POST.get("text", "")
    parsed = quiz.parse_questions(text) if text.strip() else []
    lesson = Lesson.objects.filter(pk=lesson_id).first() if str(lesson_id).isdigit() else None

    if request.method == "POST" and request.POST.get("save"):
        if lesson is None:
            messages.error(request, _("Mavzuni tanlang."))
        elif not any(not p.error for p in parsed):
            messages.error(request, _("Saqlanadigan to'g'ri savol topilmadi."))
        else:
            created = quiz.import_questions(lesson, parsed)
            skipped = sum(1 for p in parsed if p.error)
            messages.success(
                request,
                _("%(n)s ta savol qo'shildi.") % {"n": created}
                + (
                    " " + _("Xatoli %(n)s tasi o'tkazib yuborildi.") % {"n": skipped}
                    if skipped
                    else ""
                ),
            )
            return redirect(
                reverse("admin:curriculum_question_changelist") + f"?lesson__id__exact={lesson.pk}"
            )

    return render(
        request,
        "admin/curriculum/question_import.html",
        {
            **admin.site.each_context(request),
            "title": _("Savollarni matndan qo'shish"),
            "lessons": Lesson.objects.order_by("title"),
            "lesson": lesson,
            "text": text,
            "parsed": parsed,
            "valid": sum(1 for p in parsed if not p.error),
        },
    )


# --- Guruhdan test ochish ------------------------------------------------------------------
def group_exam(request, group_id):
    """Guruh sahifasidagi "Test" tugmasi: ochiq/boshlanmagan test bo'lsa o'sha, bo'lmasa yangisi."""
    _need(request, "curriculum.view_exam")
    group = get_object_or_404(TrainingGroup, pk=group_id)
    exam = group.exams.exclude(status=Exam.Status.CLOSED).order_by("-created_at").first()
    if exam is None:
        _need(request, "curriculum.add_exam")
        exam = Exam.objects.create(group=group, created_by=request.user)
        messages.info(
            request,
            _(
                "Yangi test tayyorlandi. Sozlamalarni (savollar soni, vaqt) shu yerda o'zgartirish mumkin."
            ),
        )
        return redirect("admin:curriculum_exam_change", exam.pk)
    return redirect("admin:curriculum_exam_screen", exam.pk)


# --- Trener ekrani -------------------------------------------------------------------------
def _rows(exam: Exam) -> list[dict]:
    attempts = {a.participation_id: a for a in exam.attempts.all()}
    rows = []
    for p in exam.group.participations.select_related("person").order_by(
        "person__last_name", "person__first_name", "pk"
    ):
        a = attempts.pop(p.pk, None)
        rows.append({"participation": p, "name": p.person.full_name, "attempt": a})
    for a in attempts.values():  # tinglovchi guruhdan o'chirilgan bo'lsa ham natija ko'rinadi
        rows.append({"participation": None, "name": a.name, "attempt": a})
    return rows


def _row_json(row) -> dict:
    a = row["attempt"]
    if a is None:
        state = "none"
    elif a.finished_at:
        state = "passed" if a.passed else "failed"
    else:
        state = "writing"
    return {
        "name": row["name"],
        "state": state,
        "attempt": a.pk if a else None,
        "score": a.score if a and a.finished_at else None,
        "answered": len(a.answers) if a else 0,
        "total": a.total if a else 0,
    }


def live_data(exam: Exam) -> dict:
    rows = [_row_json(r) for r in _rows(exam)]
    return {
        "status": exam.status,
        "status_label": exam.get_status_display(),
        "people": len(rows),
        "writing": sum(1 for r in rows if r["state"] == "writing"),
        "finished": sum(1 for r in rows if r["state"] in ("passed", "failed")),
        "passed": sum(1 for r in rows if r["state"] == "passed"),
        "rows": rows,
    }


def exam_screen(request, pk):
    from apps.certificates.pdf import qr_svg

    exam = _exam(request, pk)
    if request.method == "POST":
        _need(request, "curriculum.change_exam")
        what = request.POST.get("do")
        if what == "open":
            if not quiz.question_total(exam):
                messages.error(
                    request,
                    _("Rejadagi mavzularda yaroqli savol yo'q: avval mavzularga savol qo'shing."),
                )
            else:
                quiz.open_exam(exam)
        elif what == "close":
            n = quiz.close_exam(exam)
            if n:
                messages.info(
                    request,
                    _("%(n)s ta tugatilmagan test saqlangan javoblar bo'yicha baholandi.")
                    % {"n": n},
                )
            return redirect("admin:curriculum_exam_results", exam.pk)
        elif what == "reset":
            attempt = get_object_or_404(ExamAttempt, pk=request.POST.get("attempt"), exam=exam)
            quiz.reset(attempt)
            messages.success(
                request,
                _("%(name)s: urinish bekor qilindi, qayta topshirishi mumkin.")
                % {"name": attempt.name},
            )
        return redirect("admin:curriculum_exam_screen", exam.pk)

    url = public_url(exam)
    response = render(
        request,
        "admin/curriculum/exam_screen.html",
        {
            "exam": exam,
            "url": url,
            "short_url": url.split("://", 1)[-1],
            "qr": mark_safe(qr_svg(url, size_mm=80)),  # noqa: S308 - segno yasagan SVG
            "count": quiz.question_total(exam),
            "live": live_data(exam),
            "can_change": request.user.has_perm("curriculum.change_exam"),
        },
    )
    response["Cache-Control"] = "private, no-store"
    return response


def exam_live(request, pk):
    exam = _exam(request, pk)
    response = JsonResponse(live_data(exam))
    response["Cache-Control"] = "private, no-store"
    return response


# --- Natijalar -----------------------------------------------------------------------------
def exam_results(request, pk):
    exam = _exam(request, pk)
    rows = _rows(exam)
    finished = [r["attempt"] for r in rows if r["attempt"] and r["attempt"].finished_at]
    return render(
        request,
        "admin/curriculum/exam_results.html",
        {
            **admin.site.each_context(request),
            "title": _("Test natijalari: %(code)s") % {"code": exam.group.code},
            "exam": exam,
            "rows": rows,
            "finished": len(finished),
            "passed": sum(1 for a in finished if a.passed),
            "average": round(sum(a.score or 0 for a in finished) / len(finished))
            if finished
            else None,
            "stats": quiz.lesson_stats(exam),
            "issue_url": reverse("admin:training_traininggroup_issue_all", args=[exam.group_id]),
            "can_issue": request.user.has_perm("certificates.issue_certificate"),
        },
    )


# --- Qog'oz varianti (internet bo'lmasa) ---------------------------------------------------
def exam_paper(request, pk):
    from apps.certificates.pdf import PdfEngineError, font_face_css, html_to_pdf

    exam = _exam(request, pk)
    with_key = request.GET.get("key") == "1"
    ids = quiz.pick_questions(exam, seed=exam.token)
    questions = Question.objects.prefetch_related("choices").in_bulk(ids)
    items = [questions[i] for i in ids if i in questions]
    letters = "ABCDEFGHIJ"
    paper = [
        {
            "number": n,
            "q": q,
            "img": _image_uri(q),
            "choices": [
                (letters[i] if i < len(letters) else str(i + 1), c)
                for i, c in enumerate(_paper_choices(exam, q))
            ],
        }
        for n, q in enumerate(items, 1)
    ]
    html = render_to_string(
        "curriculum/pdf/exam_paper.html",
        {
            "exam": exam,
            "items": paper,
            "with_key": with_key,
            "today": timezone.localdate(),
            "font_css": mark_safe(font_face_css()),  # noqa: S308
        },
    )
    try:
        content = html_to_pdf(html)
    except PdfEngineError as exc:
        return HttpResponse(str(exc), status=503, content_type="text/plain; charset=utf-8")
    name = slugify(f"{exam.group.code}-test")[:60] or "test"
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{name}.pdf"'
    response["Cache-Control"] = "private, no-store"
    return response


def _paper_choices(exam: Exam, question) -> list:
    """Qog'ozda ham variantlar aralashtiriladi, lekin har safar bir xil (kalit mos tushsin)."""
    choices = list(question.choices.all())
    if exam.shuffle:
        random.Random(f"{exam.token}-{question.pk}").shuffle(choices)  # noqa: S311
    return choices


def _image_uri(question) -> str:
    from pathlib import Path

    try:
        return Path(question.image.path).resolve().as_uri() if question.image else ""
    except (ValueError, NotImplementedError):
        return ""
