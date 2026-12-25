"""Korxonaning muddatlari: sertifikatlar va navbatdagi tekshiruvlar. Bot (/muddatlar) va eslatmalar uchun."""

import datetime as dt

from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from apps.certificates.models import Certificate
from apps.registry.models import Inspection


def certificates_of(organizations):
    return Certificate.objects.filter(
        Q(participation__organization__in=organizations)
        | Q(
            participation__organization__isnull=True,
            participation__person__organization__in=organizations,
        )
        | Q(inspection__equipment__organization__in=organizations)
    ).distinct()


def certificate_organization(certificate):
    if certificate.participation_id:
        return certificate.participation.effective_organization
    if certificate.inspection_id:
        return certificate.inspection.equipment.organization
    return None


def has_newer(certificate) -> bool:
    """Shu odam (kurs) yoki uskuna uchun keyinroq tugaydigan amaldagi sertifikat bormi (qayta berilgan)."""
    newer = Certificate.objects.filter(
        status=Certificate.Status.ACTIVE, valid_until__gt=certificate.valid_until
    )
    if certificate.participation_id:
        participation = certificate.participation
        return newer.filter(
            participation__person_id=participation.person_id,
            participation__group__course_id=participation.group.course_id,
        ).exists()
    if certificate.inspection_id:
        return newer.filter(inspection__equipment_id=certificate.inspection.equipment_id).exists()
    return False


def latest_inspections():
    """Har uskunaning oxirgi tekshiruvi (keyingi tekshiruv sanasi shundan olinadi)."""
    later = Inspection.objects.filter(equipment=OuterRef("equipment"), date__gt=OuterRef("date"))
    return Inspection.objects.filter(
        next_inspection_date__isnull=False, equipment__is_active=True
    ).exclude(Exists(later))


def expiring_certificates(days: int, today: dt.date | None = None):
    today = today or timezone.localdate()
    return Certificate.objects.filter(
        status=Certificate.Status.ACTIVE,
        valid_until__gte=today,
        valid_until__lte=today + dt.timedelta(days=days),
    ).select_related(
        "participation__organization",
        "participation__person__organization",
        "participation__group",
        "inspection__equipment__organization",
    )


def due_inspections(days: int, today: dt.date | None = None):
    today = today or timezone.localdate()
    return (
        latest_inspections()
        .filter(
            next_inspection_date__gte=today,
            next_inspection_date__lte=today + dt.timedelta(days=days),
        )
        .select_related("equipment__organization")
    )


def certificate_label(certificate) -> str:
    data = certificate.data or {}
    if certificate.kind == Certificate.Kind.TRAINING:
        name = " ".join(
            v for v in (data.get("holder_last_name"), data.get("holder_first_name")) if v
        )
        return f"{name} — {data.get('program', '')}".strip(" —")
    serial = data.get("serial_number", "")
    return (
        f"{data.get('equipment_name', '')} (№ {serial})"
        if serial
        else data.get("equipment_name", "")
    )


def inspection_label(inspection) -> str:
    equipment = inspection.equipment
    return f"{equipment.name} (№ {equipment.serial_number})"
