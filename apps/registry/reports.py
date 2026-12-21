"""Korxona bo'yicha hisobot: uskunalar, oxirgi tekshiruv, sertifikatlar va keyingi tekshiruv sanalari."""

import csv
import io

from django.db.models import Q
from django.utils.translation import gettext as _
from openpyxl import Workbook
from openpyxl.styles import Font

from apps.certificates.models import Certificate

from .models import Organization


def organization_rows(organization: Organization) -> tuple[list[str], list[list]]:
    header = [
        _("Bo'lim"),
        _("Nomi / F.I.Sh."),
        _("Zavod raqami / guruh"),
        _("Tekshiruv yoki o'qish sanasi"),
        _("Natija"),
        _("Sertifikat"),
        _("Holati"),
        _("Amal qilish / keyingi tekshiruv"),
    ]
    rows: list[list] = []
    for equipment in organization.equipment.select_related("equipment_type").prefetch_related(
        "inspections"
    ):
        last = equipment.inspections.first()
        cert = (
            Certificate.objects.issued()
            .filter(inspection__equipment=equipment)
            .order_by("-issued_at", "-pk")
            .first()
        )
        rows.append(
            [
                _("Uskuna"),
                f"{equipment.name} ({equipment.equipment_type})",
                equipment.serial_number,
                last.date.strftime("%d.%m.%Y") if last else "",
                last.get_result_display() if last else "",
                cert.number if cert else "",
                cert.get_status_display() if cert else "",
                (
                    last.next_inspection_date.strftime("%d.%m.%Y")
                    if last and last.next_inspection_date
                    else ""
                ),
            ]
        )
    certificates = (
        Certificate.objects.issued()
        .filter(kind=Certificate.Kind.TRAINING)
        .filter(
            Q(participation__organization=organization)
            | Q(
                participation__organization__isnull=True,
                participation__person__organization=organization,
            )
        )
        .select_related("participation__group")
        .order_by("data__holder_name")
    )
    for cert in certificates:
        rows.append(
            [
                _("Xodim"),
                cert.data.get("holder_name", ""),
                cert.participation.group.code if cert.participation else "",
                cert.issued_at.strftime("%d.%m.%Y") if cert.issued_at else "",
                "",
                cert.number,
                cert.get_status_display(),
                cert.valid_until.strftime("%d.%m.%Y") if cert.valid_until else "",
            ]
        )
    return header, rows


def as_csv(organization: Organization) -> bytes:
    header, rows = organization_rows(organization)
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(header)
    writer.writerows(rows)
    return ("\ufeff" + buf.getvalue()).encode("utf-8")  # BOM: Excel UTF-8 ni to'g'ri ochadi


def as_xlsx(organization: Organization) -> bytes:
    header, rows = organization_rows(organization)
    wb = Workbook()
    ws = wb.active
    ws.title = _("Hisobot")[:31]
    ws.append([organization.name])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])
    ws.append(header)
    for cell in ws[3]:
        cell.font = Font(bold=True)
    for row in rows:
        ws.append(row)
    for column, width in zip("ABCDEFGH", (10, 40, 18, 16, 16, 18, 16, 20), strict=True):
        ws.column_dimensions[column].width = width
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
