"""Admin ichidagi sahifalar: mavzuni ko'rish, yopiq fayllar, PDF, dars rejimi, oflayn paket, Word import."""

import mimetypes
import re
from pathlib import Path

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.utils.text import slugify
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.core.templatetags.content import rich
from apps.training.models import Course, TrainingGroup

from . import slides
from .models import Lesson, LessonMedia, Tag, readiness

RANGE = re.compile(r"bytes=(\d*)-(\d*)$")
CHUNK = 512 * 1024


def can_view(user) -> bool:
    return user.is_active and user.is_staff and user.has_perm("curriculum.view_lesson")


def _require(request):
    if not can_view(request.user):
        raise PermissionDenied


def lesson_view(request, pk):
    _require(request)
    lesson = get_object_or_404(Lesson.objects.prefetch_related("media", "tags"), pk=pk)
    return render(
        request,
        "admin/curriculum/lesson.html",
        {
            **admin.site.each_context(request),
            "title": lesson.title,
            "lesson": lesson,
            "cards": list(lesson.media.all()),
            "ready": readiness(lesson),
            "courses": Course.objects.filter(curriculum_modules__items__lesson=lesson).distinct(),
            "groups": TrainingGroup.objects.filter(plan_modules__items__lesson=lesson).distinct(),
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
        cards = []
        for m in lesson.media.all():  # kartochkalar o'z tartibida
            card = {"m": m, "kind": m.kind}
            if m.kind in LessonMedia.TEXT_KINDS:
                card["html"] = rich(m.body)
            elif m.kind == LessonMedia.Kind.IMAGE and m.file:
                card["src"] = _file_uri(m)
            elif m.kind == LessonMedia.Kind.YOUTUBE:
                card["qr"] = mark_safe(qr_svg(m.url, size_mm=22))  # noqa: S308
            cards.append(card)
        items.append({"lesson": lesson, "cards": cards})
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


# --- Guruh: dars rejasi, dars rejimi, oflayn paket ------------------------------------------
def _group(request, group_id):
    _require(request)
    if not request.user.has_perm("training.view_traininggroup"):
        raise PermissionDenied
    return get_object_or_404(
        TrainingGroup.objects.select_related("course", "organization", "trainer"), pk=group_id
    )


def _present(deck):
    response = HttpResponse(slides.render_deck(deck, offline=False))
    response["Cache-Control"] = "private, no-store"
    return response


def present_group(request, group_id):
    group = _group(request, group_id)
    return _present(slides.build_deck(group.course, group))


def present_course(request, course_id):
    _require(request)
    return _present(slides.build_deck(get_object_or_404(Course, pk=course_id)))


def offline_view(request, group_id):
    group = _group(request, group_id)
    deck = slides.build_deck(
        group.course, group, offline=True, with_videos=request.GET.get("videos") != "0"
    )
    path = slides.build_offline_zip(deck)
    handle = path.open("rb")
    # Windows'da ochiq faylni o'chirib bo'lmaydi: javob yopilganda o'chiriladi.
    original_close = handle.close

    def close_and_remove():
        original_close()
        path.unlink(missing_ok=True)

    handle.close = close_and_remove
    name = slugify(f"{group.code}-{group.course.title}")[:80] or "dars"
    response = FileResponse(handle, as_attachment=True, filename=f"{name}-oflayn.zip")
    response["Cache-Control"] = "private, no-store"
    return response


# --- Word'dan mavzular ----------------------------------------------------------------------
def lesson_import(request):
    from . import word_import as wi

    _require(request)
    if not request.user.has_perms(["curriculum.add_lesson", "curriculum.add_lessonmedia"]):
        raise PermissionDenied
    url = reverse("admin:curriculum_lesson_import")
    token = request.POST.get("draft") or request.GET.get("draft") or ""
    draft = wi.load_draft(token) if token else None

    if request.method == "POST" and request.POST.get("step") == "create" and draft is not None:
        choices = []
        for index in request.POST.getlist("include"):
            if index.isdigit() and int(index) < len(draft):
                i = int(index)
                choices.append(
                    {
                        "index": i,
                        "title": request.POST.get(f"title_{i}", "").strip(),
                        "hours": wi.parse_hours(request.POST.get(f"hours_{i}")),
                    }
                )
        if not choices:
            messages.error(request, _("Kamida bitta mavzuni belgilang."))
        else:
            tags = [t for t in request.POST.getlist("tags") if t.isdigit()]
            lessons = wi.create_lessons(draft, choices, tags)
            wi.delete_draft(token)
            messages.success(
                request,
                _(
                    "%(n)s ta mavzu kutubxonaga qo'shildi. Endi ularni o'quv rejaga qo'shishingiz mumkin."
                )
                % {"n": len(lessons)},
            )
            return redirect(reverse("admin:curriculum_lesson_changelist"))

    if request.method == "POST" and request.POST.get("step") == "preview":
        upload = request.FILES.get("docx")
        html, images, name = "", [], ""
        error = None
        if upload:
            name = Path(upload.name).stem
            if not upload.name.lower().endswith(".docx"):
                error = _(
                    "Faqat .docx fayl (Word 2007 va yangi). Eski .doc faylni Word'da .docx qilib saqlang."
                )
            elif upload.size > wi.MAX_DOCX_MB * 1024 * 1024:
                error = _("Fayl juda katta (%(mb)s MB dan oshmasin).") % {"mb": wi.MAX_DOCX_MB}
            else:
                try:
                    html, images = wi.docx_to_html(upload)
                except Exception:  # noqa: BLE001 - buzilgan yoki boshqa formatdagi fayl
                    error = _("Faylni o'qib bo'lmadi. U haqiqiy Word (.docx) hujjatimi?")
        topics = []
        if not error:
            if html:
                topics = wi.split_topics(html, name)
            else:
                pasted, text = request.POST.get("html", ""), request.POST.get("text", "")
                topics = wi.split_topics(pasted) if pasted.strip() else []
                from_text = wi.split_topics(wi.text_to_html(text)) if text.strip() else []
                if len(from_text) > len(topics):
                    topics = from_text
            if not topics:
                error = _("Hujjatda matn topilmadi.")
        if error:
            messages.error(request, error)
            return redirect(url)
        return redirect(f"{url}?draft={wi.save_draft(topics, images)}")

    rows = []
    for i, topic in enumerate(draft or []):
        cards = topic["cards"]
        texts = [c for c in cards if c["kind"] == "text"]
        preview = " ".join(wi._text(c["body"]) for c in texts)
        rows.append(
            {
                "index": i,
                "title": topic["title"],
                "texts": len(texts),
                "images": len(cards) - len(texts),
                "subtitles": [c["title"] for c in cards if c["title"]][:8],
                "preview": preview[:260] + ("…" if len(preview) > 260 else ""),
                "exists": Lesson.objects.filter(title__iexact=topic["title"]).exists(),
            }
        )
    return render(
        request,
        "admin/curriculum/lesson_import.html",
        {
            **admin.site.each_context(request),
            "title": _("Word'dan mavzular qo'shish"),
            "draft": token if draft is not None else "",
            "rows": rows,
            "tags": Tag.objects.all(),
            "expired": bool(token) and draft is None,
            "max_mb": wi.MAX_DOCX_MB,
        },
    )
