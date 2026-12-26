"""Guruh hujjatlari: davomat (jadval va chop etish varag'i), imtihon bayonnomasi, korxona uchun yakuniy paket.

Hammasi guruhning o'z ma'lumotidan yasaladi: tinglovchilar, imtihon natijalari (test yoki qo'lda
kiritilgan ball), berilgan sertifikatlar. Komissiya a'zolari guruhda bo'lmasa sertifikat
sozlamalaridan olinadi (sertifikatdagidek).
"""

import io
import zipfile
from datetime import date, timedelta

from django.contrib import admin, messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.utils.text import slugify
from django.utils.translation import gettext as _

from .models import Attendance
from .views import _group

MAX_DAYS = 31
SIGNERS = ("chairman", "head", "inspector")


# --- Kunlar va davomat ---------------------------------------------------------------------
def group_days(group) -> list[date]:
    """O'qish kunlari: boshlanishidan tugashigacha, yakshanbasiz (ko'pi bilan 31 kun).

    Davomat belgilangan boshqa kunlar ham qo'shiladi (masalan, yakshanba yoki test kuni).
    """
    start, end = group.start_date, group.end_date or group.start_date
    if end < start:
        end = start
    marked = set(Attendance.objects.filter(group=group).values_list("date", flat=True).distinct())
    days, current = set(), start
    while current <= end and len(days) < MAX_DAYS:
        if current.weekday() != 6:
            days.add(current)
        current += timedelta(days=1)
    return sorted(days | marked)


def participations(group):
    return group.participations.select_related(
        "person", "organization", "person__organization"
    ).order_by("pk")


def attendance_rows(group, days=None) -> list[dict]:
    days = days if days is not None else group_days(group)
    marks = set(Attendance.objects.filter(group=group).values_list("participation_id", "date"))
    rows = []
    for p in participations(group):
        cells = [(day, (p.pk, day) in marks) for day in days]
        rows.append({"p": p, "cells": cells, "present": sum(1 for _d, ok in cells if ok)})
    return rows


def mark_present(participation, day=None) -> None:
    Attendance.objects.get_or_create(
        group_id=participation.group_id,
        participation=participation,
        date=day or timezone.localdate(),
    )


def attendance_view(request, group_id):
    group = _group(request, group_id)
    days = group_days(group)
    if request.method == "POST":
        if not request.user.has_perm("curriculum.add_attendance"):
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        ids = {p.pk for p in participations(group)}
        allowed = {d.isoformat() for d in days}
        wanted = set()
        for key in request.POST.getlist("a"):
            pid, _sep, day = key.partition("_")
            if pid.isdigit() and int(pid) in ids and day in allowed:
                wanted.add((int(pid), date.fromisoformat(day)))
        existing = set(
            Attendance.objects.filter(group=group, date__in=days).values_list(
                "participation_id", "date"
            )
        )
        for pid, day in existing - wanted:
            Attendance.objects.filter(group=group, participation_id=pid, date=day).delete()
        Attendance.objects.bulk_create(
            [
                Attendance(group=group, participation_id=pid, date=day)
                for pid, day in wanted - existing
            ],
            ignore_conflicts=True,
        )
        messages.success(request, _("Davomat saqlandi."))
        return redirect("admin:curriculum_lesson_attendance", group.pk)
    return render(
        request,
        "admin/curriculum/attendance.html",
        {
            **admin.site.each_context(request),
            "title": _("Davomat: %(code)s") % {"code": group.code},
            "group": group,
            "days": days,
            "rows": attendance_rows(group, days),
            "today": timezone.localdate(),
            "can_change": request.user.has_perm("curriculum.add_attendance"),
        },
    )


# --- PDF hujjatlar -------------------------------------------------------------------------
def _settings():
    from apps.certificates.models import CertificateSettings

    return CertificateSettings.load()


def commission(group) -> list[dict]:
    settings = _settings()
    rows = []
    for key in SIGNERS:
        name = getattr(group, f"{key}_name") or getattr(settings, f"{key}_name")
        position = getattr(group, f"{key}_position") or getattr(settings, f"{key}_position")
        if name or position:
            rows.append({"key": key, "name": name, "position": position})
    return rows


def exam_date(group):
    dates = [p.exam_date for p in group.participations.all() if p.exam_date]
    return max(dates) if dates else (group.certificate_date or group.end_date)


def protocol_rows(group) -> list[dict]:
    from apps.certificates.models import Certificate

    numbers = dict(
        Certificate.objects.filter(
            participation__group=group, status=Certificate.Status.ACTIVE
        ).values_list("participation_id", "number")
    )
    rows = []
    for p in participations(group):
        organization = p.effective_organization
        rows.append(
            {
                "p": p,
                "organization": organization.name if organization else "",
                "position": p.effective_position,
                "certificate": numbers.get(p.pk, ""),
            }
        )
    return rows


def _context(group, **extra) -> dict:
    from apps.certificates.pdf import font_face_css

    settings = _settings()
    return {
        "group": group,
        "course": group.course,
        "institution": settings.institution_name,
        "city": settings.city_text,
        "today": timezone.localdate(),
        "font_css": mark_safe(font_face_css()),  # noqa: S308 - o'zimiz yasagan CSS
        **extra,
    }


def protocol_html(group) -> str:
    rows = protocol_rows(group)
    examined = [r for r in rows if r["p"].exam_score is not None or r["p"].passed]
    return render_to_string(
        "curriculum/pdf/protocol.html",
        _context(
            group,
            rows=rows,
            commission=commission(group),
            date=exam_date(group),
            total=len(rows),
            passed=sum(1 for r in rows if r["p"].passed),
            failed=sum(1 for r in examined if not r["p"].passed),
        ),
    )


def attendance_html(group, blank: bool = False) -> str:
    days = group_days(group)
    return render_to_string(
        "curriculum/pdf/attendance.html",
        _context(group, days=days, rows=attendance_rows(group, days), blank=blank),
    )


def _pdf(html: str, filename: str) -> HttpResponse:
    from apps.certificates.pdf import PdfEngineError, html_to_pdf

    try:
        content = html_to_pdf(html)
    except PdfEngineError as exc:
        return HttpResponse(str(exc), status=503, content_type="text/plain; charset=utf-8")
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "private, no-store"
    return response


def _name(group, suffix: str) -> str:
    return f"{slugify(group.code)[:40] or 'guruh'}-{suffix}"


def protocol_pdf(request, group_id):
    group = _group(request, group_id)
    return _pdf(protocol_html(group), _name(group, "bayonnoma.pdf"))


def attendance_pdf(request, group_id):
    group = _group(request, group_id)
    blank = request.GET.get("blank") == "1"
    return _pdf(attendance_html(group, blank), _name(group, "davomat.pdf"))


# --- Yakuniy paket -------------------------------------------------------------------------
def package_files(group) -> list[tuple[str, bytes]]:
    """Korxonaga yuboriladigan hujjatlar: bayonnoma, davomat, o'quv reja va sertifikatlar."""
    from apps.certificates.models import Certificate
    from apps.certificates.pdf import html_to_pdf
    from apps.certificates.services import holder_name

    from . import slides
    from .views import lessons_pdf_html

    files = [
        ("01-bayonnoma.pdf", html_to_pdf(protocol_html(group))),
        ("02-davomat.pdf", html_to_pdf(attendance_html(group))),
    ]
    lessons = [lesson for _m, items in slides.plan(group.course, group) for lesson in items]
    if lessons:
        files.append(
            ("03-oquv-reja.pdf", html_to_pdf(lessons_pdf_html(lessons, group.course.title)))
        )
    certificates = (
        Certificate.objects.filter(participation__group=group, status=Certificate.Status.ACTIVE)
        .exclude(pdf_file="")
        .order_by("number")
    )
    for cert in certificates:
        holder = holder_name(cert.data)
        safe = "".join(ch if ch.isalnum() else "_" for ch in holder)[:60].strip("_")
        with cert.pdf_file.open("rb") as fh:
            files.append((f"sertifikatlar/{cert.number}_{safe}.pdf", fh.read()))
    return files


def package_zip(request, group_id):
    from apps.certificates.pdf import PdfEngineError

    group = _group(request, group_id)
    try:
        files = package_files(group)
    except PdfEngineError as exc:
        return HttpResponse(str(exc), status=503, content_type="text/plain; charset=utf-8")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files:
            archive.writestr(name, content)
    response = HttpResponse(buf.getvalue(), content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="{_name(group, "hujjatlar.zip")}"'
    response["Cache-Control"] = "private, no-store"
    return response
