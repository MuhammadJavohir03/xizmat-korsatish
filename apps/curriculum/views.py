"""Admin ichidagi sahifalar: o'quv rejani ko'rish, mavzuni ko'rish, yopiq fayllarni berish."""

import mimetypes
import re
from pathlib import Path

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.utils.text import slugify
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.training.models import Course

from .models import CurriculumModule, Lesson, LessonMedia

RANGE = re.compile(r"bytes=(\d*)-(\d*)$")
CHUNK = 512 * 1024


def can_view(user) -> bool:
    return user.is_active and user.is_staff and user.has_perm("curriculum.view_lesson")


def _require(request):
    if not can_view(request.user):
        raise PermissionDenied


def plan_modules(course):
    """Reja: bo'limlar, ularning mavzulari va materiallari (bitta so'rovlar to'plami bilan)."""
    modules = list(
        CurriculumModule.objects.filter(course=course).prefetch_related("items__lesson__media")
    )
    for module in modules:
        module.lesson_list = [item.lesson for item in module.items.all()]
        module.total_hours = sum((lesson.hours for lesson in module.lesson_list), 0)
    return modules


def plan_view(request, course_id):
    _require(request)
    course = get_object_or_404(Course, pk=course_id)
    modules = plan_modules(course)
    total = sum((m.total_hours for m in modules), 0)
    lessons = [lesson for m in modules for lesson in m.lesson_list]
    counts = {kind: 0 for kind in LessonMedia.Kind.values}
    for lesson in lessons:
        for media in lesson.media.all():
            counts[media.kind] += 1
    return render(
        request,
        "admin/curriculum/plan.html",
        {
            **admin.site.each_context(request),
            "title": _("O'quv reja: %(course)s") % {"course": course.title},
            "course": course,
            "modules": modules,
            "total_hours": total,
            "hours_mismatch": bool(course.hours) and total != course.hours,
            "lesson_count": len(lessons),
            "counts": counts,
            "Kind": LessonMedia.Kind,
        },
    )


def lesson_view(request, pk):
    _require(request)
    lesson = get_object_or_404(Lesson.objects.prefetch_related("media"), pk=pk)
    media = list(lesson.media.all())
    return render(
        request,
        "admin/curriculum/lesson.html",
        {
            **admin.site.each_context(request),
            "title": lesson.title,
            "lesson": lesson,
            "images": [m for m in media if m.kind == LessonMedia.Kind.IMAGE],
            "videos": [m for m in media if m.is_video],
            "files": [m for m in media if m.kind == LessonMedia.Kind.FILE],
            "courses": Course.objects.filter(curriculum_modules__items__lesson=lesson).distinct(),
            "Kind": LessonMedia.Kind,
        },
    )


def media_view(request, pk):
    """Yopiq fayl. Video uchun Range: brauzer videoni oldinga/orqaga sura olsin."""
    _require(request)
    media = get_object_or_404(LessonMedia, pk=pk)
    if not media.file:
        raise Http404
    storage, name = media.file.storage, media.file.name
    if not storage.exists(name):
        raise Http404
    size = storage.size(name)
    content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
    download = request.GET.get("download") == "1" or media.kind == LessonMedia.Kind.FILE
    match = RANGE.match(request.headers.get("Range", ""))
    if match and media.kind == LessonMedia.Kind.VIDEO:
        start_s, end_s = match.groups()
        if start_s:
            start, end = int(start_s), int(end_s) if end_s else size - 1
        else:  # "bytes=-500": oxirgi 500 bayt
            start, end = max(size - int(end_s or 0), 0), size - 1
        end = min(end, size - 1)
        if start > end:
            response = StreamingHttpResponse(iter(()), status=416)
            response["Content-Range"] = f"bytes */{size}"
            return response
        handle = storage.open(name, "rb")
        handle.seek(start)

        def chunks(remaining=end - start + 1):
            try:
                while remaining > 0:
                    data = handle.read(min(CHUNK, remaining))
                    if not data:
                        break
                    remaining -= len(data)
                    yield data
            finally:
                handle.close()

        response = StreamingHttpResponse(chunks(), status=206, content_type=content_type)
        response["Content-Range"] = f"bytes {start}-{end}/{size}"
        response["Content-Length"] = str(end - start + 1)
    else:
        response = FileResponse(
            storage.open(name, "rb"),
            content_type=content_type,
            as_attachment=download,
            filename=media.filename,
        )
    response["Accept-Ranges"] = "bytes"
    response["Cache-Control"] = "private, max-age=600"
    response["X-Content-Type-Options"] = "nosniff"
    return response


# --- PDF: tanlangan mavzulardan bitta hujjat -------------------------------------------------
def _file_uri(media) -> str:
    try:
        return Path(media.file.path).resolve().as_uri()
    except (ValueError, NotImplementedError):
        return ""


def lessons_pdf_html(lessons, title: str, with_notes: bool = False) -> str:
    from apps.certificates.pdf import font_face_css, qr_svg

    items = []
    for lesson in lessons:
        media = list(lesson.media.all())
        videos = []
        for m in media:
            if m.kind == LessonMedia.Kind.YOUTUBE:
                videos.append({"m": m, "qr": mark_safe(qr_svg(m.url, size_mm=22))})  # noqa: S308
            elif m.is_video:
                videos.append({"m": m, "qr": ""})
        items.append(
            {
                "lesson": lesson,
                "images": [
                    {"m": m, "src": _file_uri(m)}
                    for m in media
                    if m.kind == LessonMedia.Kind.IMAGE and m.file
                ],
                "videos": videos,
                "files": [m for m in media if m.kind == LessonMedia.Kind.FILE],
            }
        )
    return render_to_string(
        "curriculum/pdf/lessons.html",
        {
            "title": title,
            "items": items,
            "total_hours": sum((i["lesson"].hours for i in items), 0),
            "with_notes": with_notes,
            "today": timezone.localdate(),
            "font_css": mark_safe(font_face_css()),  # noqa: S308 - o'zimiz yasagan CSS
            "Kind": LessonMedia.Kind,
        },
    )


def selected_lessons(ids) -> list:
    """Tanlangan mavzular, formadagi tartibda (takrorlar olib tashlanadi)."""
    order = list(dict.fromkeys(int(i) for i in ids if str(i).isdigit()))
    found = Lesson.objects.prefetch_related("media").in_bulk(order)
    return [found[pk] for pk in order if pk in found]


def pdf_response(lessons, title: str, with_notes: bool = False) -> HttpResponse:
    from apps.certificates.pdf import PdfEngineError, html_to_pdf

    try:
        content = html_to_pdf(lessons_pdf_html(lessons, title, with_notes))
    except PdfEngineError as exc:
        return HttpResponse(str(exc), status=503, content_type="text/plain; charset=utf-8")
    name = (slugify(title, allow_unicode=False) or "oquv-materiallar")[:80]
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{name}.pdf"'
    response["Cache-Control"] = "private, no-store"
    return response


@require_POST
def export_pdf(request):
    _require(request)
    lessons = selected_lessons(request.POST.getlist("lessons"))
    if not lessons:
        raise Http404
    course = Course.objects.filter(pk=request.POST.get("course") or 0).first()
    title = (
        course.title
        if course
        else (lessons[0].title if len(lessons) == 1 else _("O'quv materiallari"))
    )
    return pdf_response(lessons, title, with_notes=request.POST.get("notes") == "1")
