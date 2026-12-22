from django.db.models import Prefetch
from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from apps.core.i18n import get_by_any_slug

from .models import Course, CourseCategory, Format, TrainingGroup

# Kurslar sahifasidagi o'zgarmas bloklar. Matnlar tarjima fayllarida.
FORMATS = [
    (
        "building",
        Format.OFFLINE.label,
        gettext_lazy("O'quv markazimizdagi jihozlangan xonalarda, guruh bo'lib."),
    ),
    (
        "smartphone",
        Format.ONLINE.label,
        gettext_lazy("Nazariy qism masofadan, imtihon belgilangan tartibda."),
    ),
    (
        "truck",
        Format.ONSITE.label,
        gettext_lazy("O'qituvchilar korxonangizga chiqib, ish joyida o'qitadi."),
    ),
]


def _active_courses():
    return Course.objects.filter(is_active=True).select_related("category")


def course_list(request):
    courses = list(_active_courses())
    categories = [
        (category, [c for c in courses if c.category_id == category.pk])
        for category in CourseCategory.objects.filter(is_active=True)
    ]
    categories = [(cat, items) for cat, items in categories if items]
    shown = {c.pk for _cat, items in categories for c in items}
    uncategorized = [c for c in courses if c.pk not in shown]
    if uncategorized:
        categories.append((None, uncategorized))
    context = {
        "courses": courses,
        "categories": categories,
        "groups": TrainingGroup.objects.upcoming()[:4],
        "formats": FORMATS,
        "crumbs": [(_("O'quv kurslari"), "")],
    }
    return render(request, "training/list.html", context)


def schedule(request):
    groups = TrainingGroup.objects.upcoming()
    course = request.GET.get("kurs", "")
    courses = Course.objects.filter(is_active=True, groups__in=groups).distinct()
    if course:
        groups = groups.filter(course__slug=course)
    context = {
        "groups": groups,
        "courses": courses,
        "current_course": course,
        "crumbs": [
            (_("O'quv kurslari"), reverse("training:list")),
            (_("Guruhlar jadvali"), ""),
        ],
    }
    return render(request, "training/schedule.html", context)


def course_detail(request, slug):
    queryset = _active_courses().prefetch_related(
        Prefetch("groups", queryset=TrainingGroup.objects.upcoming(), to_attr="upcoming")
    )
    course, redirect_response = get_by_any_slug(queryset, slug)
    if redirect_response:
        return redirect_response
    context = {
        "course": course,
        "seo_object": course,
        "groups": course.upcoming,
        "program": [
            line.strip(" -•\t") for line in course.program.splitlines() if line.strip(" -•\t")
        ],
        "related": _active_courses().exclude(pk=course.pk)[:3],
        "crumbs": [(_("O'quv kurslari"), reverse("training:list")), (course.title, "")],
    }
    return render(request, "training/detail.html", context)
