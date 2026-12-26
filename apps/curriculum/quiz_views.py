"""Telefondagi test sahifalari (login'siz). Manzil trener ekranidagi QR kod ichida: /t/<token>/.

Kim ekanini tinglovchi ro'yxatdan o'z ismini tanlab bildiradi; urinish brauzer cookie'siga bog'lanadi
(boshqa telefondan shu ism bilan kirib bo'lmaydi — trener ekranda bekor qilib, qayta ochib beradi).
"""

from django.db import IntegrityError
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from . import quiz
from .models import Exam, ExamAttempt, Question

COOKIE_SALT = "curriculum.quiz"
COOKIE_AGE = 7 * 24 * 3600
# Bir sinf bitta korxona IP'sidan chiqadi: cheklov keng, faqat token terishga qarshi.
RATE = "600/m"


def _exam(token):
    return get_object_or_404(Exam.objects.select_related("group__course"), token=token)


def _cookie(exam) -> str:
    return f"qz{exam.pk}"


def _attempt(request, exam):
    key = request.get_signed_cookie(
        _cookie(exam), default=None, salt=COOKIE_SALT, max_age=COOKIE_AGE
    )
    if not key:
        return None
    return ExamAttempt.objects.filter(exam=exam, key=key).select_related("exam").first()


def _page(request, template, context, status=200):
    response = render(request, template, context, status=status)
    response["Cache-Control"] = "private, no-store"
    response["X-Robots-Tag"] = "noindex"
    return response


@never_cache
@ratelimit(key="ip", rate=RATE, block=True)
def start(request, token):
    exam = _exam(token)
    if _attempt(request, exam):
        return redirect("quiz_take", token)
    if exam.status != Exam.Status.OPEN:
        return _page(request, "quiz/wait.html", {"exam": exam})
    count = quiz.question_total(exam)
    if not count:
        return _page(request, "quiz/wait.html", {"exam": exam, "empty": True})

    participations = exam.group.participations.select_related("person").order_by(
        "person__last_name", "person__first_name", "pk"
    )
    taken = set(exam.attempts.values_list("participation_id", flat=True))
    error = ""
    if request.method == "POST":
        pid = request.POST.get("participation", "")
        chosen = participations.filter(pk=pid).first() if pid.isdigit() else None
        if chosen is None:
            error = _("Ro'yxatdan ismingizni tanlang.")
        elif chosen.pk in taken:
            error = _("Bu ism bilan test allaqachon boshlangan. Trenerga ayting.")
        else:
            try:
                attempt = quiz.start_attempt(exam, chosen)
            except IntegrityError:
                error = _("Bu ism bilan test allaqachon boshlangan. Trenerga ayting.")
            else:
                response = redirect("quiz_take", token)
                response.set_signed_cookie(
                    _cookie(exam),
                    attempt.key,
                    salt=COOKIE_SALT,
                    max_age=COOKIE_AGE,
                    httponly=True,
                    samesite="Lax",
                    secure=request.is_secure(),
                )
                return response
    people = [{"p": p, "taken": p.pk in taken} for p in participations]
    return _page(
        request,
        "quiz/start.html",
        {"exam": exam, "people": people, "error": error, "count": count},
    )


@never_cache
@ratelimit(key="ip", rate=RATE, block=True)
def take(request, token):
    exam = _exam(token)
    attempt = _attempt(request, exam)
    if attempt is None:
        return redirect("quiz_start", token)
    if not attempt.finished_at:
        if request.method == "POST":
            answers = (
                quiz.clean_answers(attempt, request.POST) if quiz.accepts_answers(attempt) else None
            )
            quiz.finish(attempt, answers)
            return redirect("quiz_take", token)
        if not quiz.accepts_answers(attempt):
            quiz.finish(attempt)  # vaqt tugagan yoki trener testni yopgan
        else:
            deadline = attempt.deadline
            return _page(
                request,
                "quiz/take.html",
                {
                    "exam": exam,
                    "attempt": attempt,
                    "questions": quiz.questions_for(attempt),
                    # Qolgan soniyalar (telefon soati noto'g'ri bo'lishi mumkin).
                    "seconds_left": max(0, int((deadline - timezone.now()).total_seconds()))
                    if deadline
                    else "",
                },
            )
    return _page(
        request,
        "quiz/result.html",
        {
            "exam": exam,
            "attempt": attempt,
            "questions": quiz.questions_for(attempt) if exam.show_answers else [],
        },
    )


@never_cache
@require_POST
@ratelimit(key="ip", rate="1200/m", block=True)
def save(request, token):
    """Javoblar har tanlovda saqlanadi: telefon o'chib qolsa, qaytib kirganda yo'qolmaydi."""
    exam = _exam(token)
    attempt = _attempt(request, exam)
    if attempt is None or not quiz.accepts_answers(attempt):
        return HttpResponse(status=409)
    attempt.answers = quiz.clean_answers(attempt, request.POST)
    attempt.save(update_fields=["answers"])
    return HttpResponse(status=204)


@never_cache
@ratelimit(key="ip", rate=RATE, block=True)
def image(request, token, question_id):
    exam = _exam(token)
    attempt = _attempt(request, exam)
    if attempt is None or question_id not in attempt.question_ids:
        raise Http404
    question = get_object_or_404(Question, pk=question_id)
    if not question.image:
        raise Http404
    response = FileResponse(question.image.open("rb"))
    response["Cache-Control"] = "private, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response
