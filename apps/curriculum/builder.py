"""Reja konstruktori: bitta sahifada kutubxona (chapda) va o'quv reja (o'ngda).

Mavzular sudrab qo'yiladi, bo'limlar shu yerda yaratiladi va nomlanadi. Ikki rejim:
- kurs: umumiy o'quv reja (CurriculumModule.course);
- guruh: shu guruhning o'z rejasi (CurriculumModule.group). Guruhda o'zgartirish birinchi marta
  saqlanganda guruhga alohida reja yoziladi; "umumiy rejaga qaytarish" uni o'chiradi.

Avtomatik reja: tanlangan teglar va soat bo'yicha mavzular taklif qilinadi (suggest).
Nusxa: boshqa kurs yoki guruh rejasini konstruktorga yuklash (source).
"""

import json
from decimal import Decimal, InvalidOperation

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.training.models import Course, TrainingGroup

from . import slides
from .models import CurriculumModule, Lesson, LessonMedia, ModuleLesson, Question, Tag, readiness
from .views import _group, _require

MAX_SECTIONS = 50
MAX_LESSONS = 300


def _can_edit(user) -> bool:
    return user.has_perms(["curriculum.add_curriculummodule", "curriculum.change_curriculummodule"])


# --- Ma'lumotlar (JSON) --------------------------------------------------------------------
def library_data() -> list[dict]:
    lessons = list(Lesson.objects.prefetch_related("tags").order_by("title", "pk"))
    kinds: dict[int, set] = {}
    for lesson_id, kind in LessonMedia.objects.values_list("lesson_id", "kind"):
        kinds.setdefault(lesson_id, set()).add(kind)
    questions = dict(
        Question.objects.filter(is_active=True).values_list("lesson_id").annotate(n=Count("pk"))
    )
    plans = dict(
        ModuleLesson.objects.values_list("lesson_id").annotate(n=Count("module", distinct=True))
    )
    data = []
    for lesson in lessons:
        ready = readiness(lesson, kinds.get(lesson.pk, set()), questions.get(lesson.pk, 0))
        data.append(
            {
                "id": lesson.pk,
                "title": lesson.title,
                "summary": lesson.summary,
                "hours": float(lesson.hours),
                "active": lesson.is_active,
                "tags": [t.pk for t in lesson.tags.all()],
                "ready": ready,
                "plans": plans.get(lesson.pk, 0),
                "view": reverse("admin:curriculum_lesson_view", args=[lesson.pk]),
                "edit": reverse("admin:curriculum_lesson_change", args=[lesson.pk]),
            }
        )
    return data


def tags_data() -> list[dict]:
    return [
        {"id": t.pk, "name": t.name, "kind": t.kind, "kind_label": t.get_kind_display()}
        for t in Tag.objects.all()
    ]


def sections_data(modules) -> list[dict]:
    return [
        {
            "id": m.pk,
            "title": m.title,
            "lessons": [item.lesson_id for item in m.items.all()],
        }
        for m in modules.prefetch_related("items")
    ]


def _parse_sections(raw) -> list[dict]:
    if not isinstance(raw, list) or len(raw) > MAX_SECTIONS:
        raise ValueError
    known = set(Lesson.objects.values_list("pk", flat=True))
    sections, total = [], 0
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError
        title = str(item.get("title") or "").strip()[:250] or _("Bo'lim")
        ids = []
        for value in item.get("lessons") or []:
            if isinstance(value, int) and value in known and value not in ids:
                ids.append(value)
        total += len(ids)
        section_id = item.get("id") if isinstance(item.get("id"), int) else None
        sections.append({"id": section_id, "title": title, "lessons": ids})
    if total > MAX_LESSONS:
        raise ValueError
    return sections


@transaction.atomic
def save_plan(sections: list[dict], course=None, group=None) -> None:
    """Rejani to'liq almashtiradi: bo'limlar tartibi, nomi va mavzular tartibi formadagidek."""
    owner = {"group": group} if group is not None else {"course": course}
    existing = {m.pk: m for m in CurriculumModule.objects.filter(**owner)}
    keep = set()
    for order, section in enumerate(sections, start=1):
        module = existing.get(section["id"])
        if module is None:
            module = CurriculumModule.objects.create(title=section["title"], order=order, **owner)
        else:
            module.title, module.order = section["title"], order
            module.save(update_fields=["title", "order"])
        keep.add(module.pk)
        module.items.all().delete()
        ModuleLesson.objects.bulk_create(
            [
                ModuleLesson(module=module, lesson_id=lesson_id, order=i)
                for i, lesson_id in enumerate(section["lessons"], start=1)
            ]
        )
    CurriculumModule.objects.filter(**owner).exclude(pk__in=keep).delete()


def _context(request, *, course, group=None) -> dict:
    own = slides.has_own_plan(group)
    modules = slides.modules_for(course, group)
    courses = (
        Course.objects.filter(curriculum_modules__isnull=False)
        .distinct()
        .order_by("title")
        .values("pk", "title")
    )
    groups = (
        TrainingGroup.objects.filter(plan_modules__isnull=False)
        .exclude(pk=getattr(group, "pk", None))
        .distinct()
        .order_by("-start_date")
        .values("pk", "code")[:50]
    )
    return {
        **admin.site.each_context(request),
        "course": course,
        "group": group,
        "own_plan": own,
        "can_edit": _can_edit(request.user),
        "data": {
            "library": library_data(),
            "tags": tags_data(),
            "sections": sections_data(modules),
            "courseHours": float(course.hours or 0),
            "minQuestions": Lesson.MIN_QUESTIONS,
            "sources": [{"value": f"c{c['pk']}", "label": c["title"]} for c in courses]
            + [
                {"value": f"g{g['pk']}", "label": _("Guruh %(code)s") % {"code": g["code"]}}
                for g in groups
            ],
            "urls": {
                "suggest": reverse("admin:curriculum_lesson_builder_suggest"),
                "source": reverse("admin:curriculum_lesson_builder_source"),
                "newLesson": reverse("admin:curriculum_lesson_add"),
            },
        },
    }


def _save(request, *, course=None, group=None):
    if not _can_edit(request.user):
        raise PermissionDenied
    try:
        payload = json.loads(request.body or b"{}")
        if payload.get("reset") and group is not None:
            CurriculumModule.objects.filter(group=group).delete()
            return JsonResponse({"ok": True, "reload": True})
        sections = _parse_sections(payload.get("sections"))
    except (ValueError, TypeError, AttributeError):
        return HttpResponseBadRequest("bad plan")
    save_plan(sections, course=course, group=group)
    owner = slides.modules_for(course or group.course, group)
    return JsonResponse({"ok": True, "sections": sections_data(owner)})


# --- Sahifalar ------------------------------------------------------------------------------
def course_builder(request, course_id):
    _require(request)
    course = get_object_or_404(Course, pk=course_id)
    if request.method == "POST":
        return _save(request, course=course)
    context = _context(request, course=course)
    context["title"] = _("O'quv reja: %(course)s") % {"course": course.title}
    return render(request, "admin/curriculum/builder.html", context)


def group_builder(request, group_id):
    group = _group(request, group_id)
    if request.method == "POST":
        return _save(request, group=group)
    context = _context(request, course=group.course, group=group)
    context["title"] = _("Dars rejasi: %(code)s") % {"code": group.code}
    return render(request, "admin/curriculum/builder.html", context)


# --- Avtomatik reja va nusxa ---------------------------------------------------------------
def suggest_sections(tag_ids: list[int], hours: Decimal | None) -> list[dict]:
    """Teglar bo'yicha reja taklifi.

    Soha teglari tanlansa, mavzu kamida bittasiga mos bo'lishi kerak; "kimga" teglari tanlansa —
    mos keladigan yoki "kimga" tegi umuman yo'q mavzular. Ko'p teg mos kelgani va tayyori oldinda.
    Soat berilsa, shu soatga sig'adigan qilib tanlanadi. Bo'limlar — soha teglari bo'yicha.
    """
    tags = {t.pk: t for t in Tag.objects.filter(pk__in=tag_ids)}
    fields = [t for t in tags.values() if t.kind == Tag.Kind.FIELD]
    audience = {t.pk for t in tags.values() if t.kind == Tag.Kind.AUDIENCE}
    lessons = Lesson.objects.filter(is_active=True).prefetch_related("tags")
    if fields:
        lessons = lessons.filter(tags__in=fields)
    if audience:
        lessons = lessons.filter(Q(tags__in=audience) | ~Q(tags__kind=Tag.Kind.AUDIENCE))
    lessons = list(lessons.distinct())
    library = {row["id"]: row for row in library_data()}

    def score(lesson):
        own = {t.pk for t in lesson.tags.all()}
        return (-len(own & set(tags)), -library[lesson.pk]["ready"]["score"], lesson.title)

    lessons.sort(key=score)
    chosen, total = [], Decimal("0")
    for lesson in lessons:
        if hours and total + lesson.hours > hours:
            continue
        chosen.append(lesson)
        total += lesson.hours
    order = sorted(fields, key=lambda t: tag_ids.index(t.pk))
    sections = {t.pk: {"id": None, "title": t.name, "lessons": []} for t in order}
    other = {"id": None, "title": _("Umumiy"), "lessons": []}
    for lesson in chosen:
        own = [t.pk for t in lesson.tags.all()]
        target = next((sections[t.pk] for t in order if t.pk in own), other)
        target["lessons"].append(lesson.pk)
    result = [s for s in sections.values() if s["lessons"]]
    if other["lessons"]:
        result.append(other)
    return result


def builder_suggest(request):
    _require(request)
    ids = [int(i) for i in request.GET.get("tags", "").split(",") if i.isdigit()]
    try:
        hours = Decimal(request.GET.get("hours") or "0") or None
    except InvalidOperation:
        hours = None
    return JsonResponse({"sections": suggest_sections(ids, hours)})


def builder_source(request):
    """Boshqa kurs (cNN) yoki guruh (gNN) rejasi: konstruktorga nusxa uchun."""
    _require(request)
    value = request.GET.get("from", "")
    if value[:1] == "c" and value[1:].isdigit():
        modules = CurriculumModule.objects.filter(course_id=int(value[1:]))
    elif value[:1] == "g" and value[1:].isdigit():
        modules = CurriculumModule.objects.filter(group_id=int(value[1:]))
    else:
        raise Http404
    data = sections_data(modules)
    for section in data:
        section["id"] = None  # nusxa: yangi bo'lim bo'lib saqlanadi
    return JsonResponse({"sections": data})
