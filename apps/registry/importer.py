"""Guruhga tinglovchilarni Excel'dan yuklash: shablon → tahlil (preview) → import.

Import "hammasi yoki hech narsa": bitta qatorda xato bo'lsa hech narsa saqlanmaydi.
Yuklangan fayl diskda saqlanmaydi. Tahlil natijasida hujjat raqamlari shifrlangan holda turadi.
"""

import datetime as dt
import io
import re

from django.db import transaction
from django.utils.translation import gettext as _
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

from apps.core.crypto import decrypt, encrypt, normalize_document, pii_hash

from .models import ImportBatch, Organization, Person, TrainingParticipation

COLUMNS = [
    ("last_name", "Familiya*"),
    ("first_name", "Ism*"),
    ("middle_name", "Otasining ismi"),
    ("birth_date", "Tug'ilgan sana (kk.oo.yyyy)"),
    ("position", "Lavozimi"),
    ("organization", "Korxona nomi*"),
    ("inn", "Korxona STIR"),
    ("pinfl", "JShShIR (14 raqam)"),
    ("passport", "Pasport"),
    ("exam_score", "Imtihon bali"),
    ("passed", "Imtihondan o'tdi (ha/yo'q)"),
]
YES = {"ha", "xa", "1", "true", "да", "yes", "+", "ҳа"}


def template_workbook() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Tinglovchilar"
    ws.append([title for _key, title in COLUMNS])
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="E7EDF6")
    ws.append(
        [
            "Familiyev",
            "Ism",
            "Otaevich",
            "01.01.1990",
            "Operator",
            '"Korxona" MChJ',
            "300000000",
            "",
            "",
            86,
            "ha",
        ]
    )
    for column, width in zip(
        "ABCDEFGHIJK", (18, 14, 18, 16, 22, 28, 14, 18, 12, 12, 16), strict=True
    ):
        ws.column_dimensions[column].width = width
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def _date(value):
    if value in (None, ""):
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    text = _text(value)
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(text, fmt).date()  # noqa: DTZ007 - faqat sana
        except ValueError:
            continue
    raise ValueError(text)


def _find_person(row: dict) -> Person | None:
    if row["pinfl_hash"]:
        found = Person.objects.filter(pinfl_hash=row["pinfl_hash"]).first()
        if found:
            return found
    if not row["birth_date"]:
        return None
    query = Person.objects.filter(
        last_name__iexact=row["last_name"],
        first_name__iexact=row["first_name"],
        birth_date=row["birth_date"],
    )
    if row["inn"]:
        query = query.filter(organization__inn=row["inn"])
    else:
        query = query.filter(organization__name__iexact=row["organization"])
    return query.first()


def parse(file, group) -> list[dict]:
    """Faylni tahlil qiladi. Har qator: qiymatlar, xatolar ro'yxati va "mavjud xodim" belgisi."""
    try:
        wb = load_workbook(file, read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001 - noto'g'ri fayl har xil xato beradi
        raise ValueError(_("Faylni o'qib bo'lmadi. .xlsx shablondan foydalaning.")) from exc
    ws = wb.worksheets[0]
    rows, seen = [], {}
    for index, values in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        values = list(values) + [None] * (len(COLUMNS) - len(values))
        raw = {key: values[i] for i, (key, _title) in enumerate(COLUMNS)}
        if not any(_text(v) for v in raw.values()):
            continue
        errors = []
        row = {"line": index}
        for key in ("last_name", "first_name", "middle_name", "position", "organization"):
            row[key] = _text(raw[key])
        for key, label in (
            ("last_name", "Familiya"),
            ("first_name", "Ism"),
            ("organization", "Korxona nomi"),
        ):
            if not row[key]:
                errors.append(_("{field} bo'sh").format(field=label))
        try:
            birth = _date(raw["birth_date"])
            row["birth_date"] = birth.isoformat() if birth else ""
        except ValueError:
            row["birth_date"] = ""
            errors.append(_("Tug'ilgan sana noto'g'ri"))
        inn = re.sub(r"\D", "", _text(raw["inn"]))
        if inn and len(inn) != 9:
            errors.append(_("STIR 9 raqam bo'lishi kerak"))
        row["inn"] = inn
        pinfl = normalize_document(_text(raw["pinfl"]))
        if pinfl and not re.fullmatch(r"\d{14}", pinfl):
            errors.append(_("JShShIR 14 raqam bo'lishi kerak"))
        passport = normalize_document(_text(raw["passport"]))
        row["pinfl_enc"] = encrypt(pinfl) if pinfl else ""
        row["passport_enc"] = encrypt(passport) if passport else ""
        row["pinfl_hash"] = pii_hash(pinfl)
        row["pinfl_masked"] = f"…{pinfl[-4:]}" if pinfl else ""
        score = _text(raw["exam_score"])
        if score and not score.isdigit():
            errors.append(_("Imtihon bali son bo'lishi kerak"))
        row["exam_score"] = int(score) if score.isdigit() else None
        row["passed"] = _text(raw["passed"]).casefold() in YES

        key = (
            row["pinfl_hash"]
            or f"{row['last_name'].casefold()}|{row['first_name'].casefold()}|{row['birth_date']}"
        )
        if key in seen:
            errors.append(_("{line}-qator bilan takrorlangan").format(line=seen[key]))
        seen[key] = index

        if not errors:
            existing = _find_person(
                {**row, "birth_date": _date(row["birth_date"]) if row["birth_date"] else None}
            )
            row["person_id"] = existing.pk if existing else None
            row["existing"] = existing is not None
            if (
                existing
                and TrainingParticipation.objects.filter(group=group, person=existing).exists()
            ):
                row["in_group"] = True
        row["errors"] = errors
        rows.append(row)
    if not rows:
        raise ValueError(_("Faylda tinglovchilar yo'q."))
    return rows


def create_batch(file, group, user) -> ImportBatch:
    rows = parse(file, group)
    return ImportBatch.objects.create(
        group=group, filename=getattr(file, "name", "")[:255], uploaded_by=user, rows=rows
    )


@transaction.atomic
def apply(batch: ImportBatch) -> int:
    if batch.status != ImportBatch.Status.PREVIEW:
        raise ValueError(_("Bu import allaqachon bajarilgan."))
    if batch.has_errors:
        raise ValueError(_("Faylda xatolar bor: tuzatib qayta yuklang."))
    count = 0
    for row in batch.rows:
        organization = None
        if row["inn"]:
            organization = Organization.objects.filter(inn=row["inn"]).first()
        if organization is None:
            organization = Organization.objects.filter(name__iexact=row["organization"]).first()
        if organization is None:
            organization = Organization.objects.create(
                name=row["organization"], inn=row["inn"] or None
            )

        person = (
            Person.objects.filter(pk=row.get("person_id")).first() if row.get("person_id") else None
        )
        if person is None:
            person = Person(last_name=row["last_name"], first_name=row["first_name"])
        person.middle_name = row["middle_name"] or person.middle_name
        person.birth_date = (
            dt.date.fromisoformat(row["birth_date"]) if row["birth_date"] else person.birth_date
        )
        person.position = row["position"] or person.position
        person.organization = organization
        if row["pinfl_enc"]:
            person.pinfl = decrypt(row["pinfl_enc"])
        if row["passport_enc"]:
            person.passport = decrypt(row["passport_enc"])
        person.save()

        TrainingParticipation.objects.update_or_create(
            group=batch.group,
            person=person,
            defaults={
                # Korxona va lavozim xodim kartasida (yuqorida yangilandi): bu yerda takrorlanmaydi.
                "organization": None,
                "position": "",
                "exam_score": row["exam_score"],
                "passed": row["passed"],
            },
        )
        count += 1
    batch.status = ImportBatch.Status.IMPORTED
    # Import tugagach shifrlangan hujjat raqamlari ham jurnalda saqlanmaydi.
    batch.rows = [
        {k: v for k, v in r.items() if k not in ("pinfl_enc", "passport_enc", "pinfl_hash")}
        for r in batch.rows
    ]
    batch.save(update_fields=["status", "rows", "updated_at"])
    group = batch.group
    group.seats_taken = group.participations.count()
    group.save(update_fields=["seats_taken"])
    return count


@transaction.atomic
def add_person(group, data: dict) -> tuple[TrainingParticipation, bool]:
    """Bitta tinglovchini guruhga qo'shadi (guruh sahifasidagi tezkor forma).

    Korxona nomi bo'yicha topiladi yoki yaratiladi. Xodim F.I.Sh. va korxona bo'yicha topiladi,
    bo'lmasa yaratiladi. Korxona va lavozim faqat xodim kartasiga yoziladi: o'qish natijasida
    takror saqlanmaydi, sertifikat ularni xodim kartasidan oladi.
    Qaytaradi: (o'qish natijasi, yangi xodim yaratildimi).
    """
    org_name = data["organization"].strip()
    organization = Organization.objects.filter(name__iexact=org_name).first()
    if organization is None:
        organization = Organization.objects.create(name=org_name)

    people = Person.objects.filter(
        last_name__iexact=data["last_name"].strip(),
        first_name__iexact=data["first_name"].strip(),
        middle_name__iexact=(data.get("middle_name") or "").strip(),
        organization=organization,
    )
    if data.get("birth_date"):
        people = people.filter(birth_date=data["birth_date"])
    person = people.first()
    created = person is None
    if created:
        person = Person(
            last_name=data["last_name"].strip(),
            first_name=data["first_name"].strip(),
            middle_name=(data.get("middle_name") or "").strip(),
            organization=organization,
        )
    if data.get("birth_date"):
        person.birth_date = data["birth_date"]
    if data.get("position"):
        person.position = data["position"].strip()
    person.save()

    participation, _created = TrainingParticipation.objects.update_or_create(
        group=group,
        person=person,
        defaults={
            # bo'sh = xodim kartasidagi korxona va lavozim olinadi (yuqorida yangilandi)
            "organization": None,
            "position": "",
            "exam_score": data.get("exam_score"),
            "exam_date": data.get("exam_date"),
            "passed": bool(data.get("passed")),
        },
    )
    group.seats_taken = group.participations.count()
    group.save(update_fields=["seats_taken"])
    return participation, created
