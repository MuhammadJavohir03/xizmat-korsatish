"""Sertifikat bilan ishlash: qoralama yaratish, berish, holatni o'zgartirish, tuzatib qayta berish.

Hamma o'zgarishlar shu funksiyalar orqali o'tadi (admin, import, testlar), shuning uchun qoidalar bitta joyda.
"""

import datetime as dt
import hashlib

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _

from .models import (
    CURRENT_DESIGN,
    Certificate,
    CertificateNumberSequence,
    CertificateSettings,
    CertificateStatusLog,
    new_token,
)

# --- Muharrir maydonlari ----------------------------------------------------------------
# (kalit, sarlavha, turi). Turi: line | text | date | int. Muharrir formasi va PDF shablon shu ro'yxatdan foydalanadi.
TRAINING_FIELDS = [
    ("holder_last_name", "Familiya", "line"),
    ("holder_first_name", "Ism", "line"),
    ("holder_middle_name", "Otasining ismi", "line"),
    ("organization", "Faoliyat joyi (tashkilot)", "line"),
    ("position", "Kasbi (lavozimi)", "line"),
    ("program", "O'quv dasturi", "text"),
    ("hours", "Hajmi (soat)", "int"),
    ("course_start", "Kurs boshlanishi", "date"),
    ("course_end", "Kurs tugashi", "date"),
    ("curriculum_text", "O'quv rejasi (jumla)", "line"),
    ("issued_at", "Berilgan sana", "date"),
    ("city_text", "Shahar (tuman)", "line"),
    ("valid_until", "Amal qilish muddati (sana)", "date"),
    ("validity_text", "Amal qilish muddati (matn)", "line"),
    ("chairman_position", "Komissiya raisi: lavozimi", "line"),
    ("chairman_name", "Komissiya raisi: F.I.Sh.", "line"),
    ("head_position", "Muassasa rahbari: lavozimi", "line"),
    ("head_name", "Muassasa rahbari: F.I.Sh.", "line"),
    ("inspector_position", "Davlat inspektori: lavozimi", "line"),
    ("inspector_name", "Davlat inspektori: F.I.Sh.", "line"),
    ("country_text", "Yuqori qator", "line"),
    ("title_text", "Sarlavha", "text"),
    ("institution_name", "Ta'lim muassasasi", "text"),
    ("license_text", "Litsenziya / tasdiqnoma", "text"),
    ("legal_text", "Huquqiy asos", "text"),
    ("footer_text", "Pastki qator", "text"),
]
EQUIPMENT_FIELDS = [
    ("organization", "Korxona", "line"),
    ("equipment_name", "Uskuna nomi", "line"),
    ("equipment_type", "Uskuna turi", "line"),
    ("serial_number", "Zavod raqami", "line"),
    ("registration_number", "Ro'yxat raqami", "line"),
    ("location", "O'rnatilgan joyi", "line"),
    ("inspection_type", "Tekshiruv turi", "line"),
    ("inspection_date", "Tekshiruv sanasi", "date"),
    ("result", "Natija", "line"),
    ("conditions", "Shartlar", "text"),
    ("act_number", "Dalolatnoma raqami", "line"),
    ("issued_at", "Berilgan sana", "date"),
    ("valid_until", "Keyingi tekshiruvgacha (sana)", "date"),
    ("inspector_name", "Inspektor", "line"),
    ("head_position", "Rahbar: lavozimi", "line"),
    ("head_name", "Rahbar: F.I.Sh.", "line"),
    ("country_text", "Yuqori qator", "line"),
    ("title_text", "Sarlavha", "text"),
    ("institution_name", "Tashkilot nomi", "text"),
    ("license_text", "Ruxsatnoma matni", "text"),
    ("legal_text", "Huquqiy asos", "text"),
    ("footer_text", "Pastki qator", "text"),
]
FIELDS = {Certificate.Kind.TRAINING: TRAINING_FIELDS, Certificate.Kind.EQUIPMENT: EQUIPMENT_FIELDS}


def _iso(value) -> str:
    return value.isoformat() if value else ""


def _date(value) -> dt.date | None:
    if isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(value) if value else None


def abbreviate_name(last: str, first: str, middle: str = "", abbreviate_first: bool = False) -> str:
    """Tekshirish sahifasi uchun: "Karimov Aziz B." (yoki "Karimov A. B.")."""
    parts = [last.strip()]
    if first.strip():
        parts.append(f"{first.strip()[0]}." if abbreviate_first else first.strip())
    if middle.strip():
        parts.append(f"{middle.strip()[0]}.")
    return " ".join(p for p in parts if p)


# --- Qoralama ma'lumotlari ----------------------------------------------------------------
def curriculum_text(settings: CertificateSettings, hours) -> str:
    template = settings.curriculum_template or "{hours}"
    try:
        return template.format(hours=hours)
    except (KeyError, IndexError, ValueError):
        return template


def training_data(participation, settings: CertificateSettings | None = None) -> dict:
    settings = settings or CertificateSettings.load()
    group, person, course = participation.group, participation.person, participation.group.course
    issued = group.certificate_date or group.end_date or timezone.localdate()
    organization = participation.effective_organization

    def pick(field):  # guruhdagi qiymat, bo'lmasa sozlamadagi
        return getattr(group, field) or getattr(settings, field)

    return {
        "design": CURRENT_DESIGN,
        "holder_last_name": person.last_name,
        "holder_first_name": person.first_name,
        "holder_middle_name": person.middle_name,
        "organization": organization.name if organization else "",
        "position": participation.effective_position,
        "program": course.certificate_title or course.title_uz or course.title,
        "hours": course.hours,
        "course_start": _iso(group.start_date),
        "course_end": _iso(group.end_date),
        "curriculum_text": curriculum_text(settings, course.hours),
        "issued_at": _iso(issued),
        "valid_until": _iso(course.valid_until_from(issued)),
        "validity_text": settings.validity_text,
        **{
            f: pick(f)
            for f in (
                "chairman_position",
                "chairman_name",
                "head_position",
                "head_name",
                "inspector_position",
                "inspector_name",
            )
        },
        "country_text": settings.country_text,
        "title_text": settings.title_text,
        "institution_name": settings.institution_name,
        "city_text": settings.city_text,
        "license_text": settings.license_text,
        "legal_text": settings.legal_text,
        "footer_text": settings.footer_text,
        "group_code": group.code,
    }


def equipment_data(inspection, settings: CertificateSettings | None = None) -> dict:
    settings = settings or CertificateSettings.load()
    equipment = inspection.equipment
    return {
        "organization": equipment.organization.name,
        "equipment_name": equipment.name,
        "equipment_type": equipment.equipment_type.name_uz or str(equipment.equipment_type),
        "serial_number": equipment.serial_number,
        "registration_number": equipment.registration_number,
        "location": equipment.location,
        "inspection_type": str(inspection.get_inspection_type_display()),
        "inspection_date": _iso(inspection.date),
        "result": str(inspection.get_result_display()),
        "conditions": inspection.conditions,
        "act_number": inspection.act_number,
        "issued_at": _iso(inspection.date),
        "valid_until": _iso(inspection.next_inspection_date),
        "inspector_name": inspection.inspector.get_full_name()
        or inspection.inspector.get_username(),
        "head_position": settings.head_position,
        "head_name": settings.head_name,
        "country_text": settings.country_text,
        "title_text": settings.equipment_title_text,
        "institution_name": settings.institution_name,
        "license_text": settings.license_text,
        "legal_text": settings.legal_text,
        "footer_text": settings.footer_text,
    }


def holder_name(data: dict) -> str:
    return " ".join(
        p
        for p in (
            data.get("holder_last_name"),
            data.get("holder_first_name"),
            data.get("holder_middle_name"),
        )
        if p
    )


def _apply_data(cert: Certificate, data: dict) -> None:
    cert.data = {**cert.data, **data}
    if cert.kind == Certificate.Kind.TRAINING:
        cert.data["holder_name"] = holder_name(cert.data)
    cert.issued_at = _date(cert.data.get("issued_at"))
    cert.valid_until = _date(cert.data.get("valid_until"))


def _check(user, perm: str) -> None:
    if user is not None and not user.has_perm(f"certificates.{perm}"):
        raise PermissionDenied(_("Sizda bu amal uchun huquq yo'q."))


def create_training_draft(participation, user=None) -> Certificate:
    _check(user, "issue_certificate")
    if not participation.passed:
        raise ValidationError(_("Imtihondan o'tmagan tinglovchiga sertifikat berilmaydi."))
    cert = Certificate(kind=Certificate.Kind.TRAINING, participation=participation)
    _apply_data(cert, training_data(participation))
    cert.save()
    return cert


def create_equipment_draft(inspection, user=None) -> Certificate:
    _check(user, "issue_certificate")
    if not inspection.can_issue_certificate:
        raise ValidationError(_("Yaroqsiz natijali tekshiruvga sertifikat berilmaydi."))
    cert = Certificate(kind=Certificate.Kind.EQUIPMENT, inspection=inspection)
    _apply_data(cert, equipment_data(inspection))
    cert.save()
    return cert


def update_draft(cert: Certificate, data: dict, user=None) -> Certificate:
    _check(user, "issue_certificate")
    if not cert.is_draft:
        raise ValidationError(
            _(
                "Berilgan sertifikatni o'zgartirib bo'lmaydi: \"Tuzatib qayta berish\"dan foydalaning."
            )
        )
    _apply_data(cert, data)
    cert.save()
    return cert


# --- Raqam --------------------------------------------------------------------------------
def format_number(template: str, prefix: str, year: int, seq: int) -> str:
    return template.format(prefix=prefix, year=year, seq=seq)


def next_number(kind: str, issued: dt.date, settings: CertificateSettings | None = None) -> str:
    return next_number_with_seq(kind, issued, settings)[0]


def next_number_with_seq(
    kind: str, issued: dt.date, settings: CertificateSettings | None = None
) -> tuple[str, int]:
    """Ketma-ket raqam va tartib soni (ro'yxatdan olish raqami).

    select_for_update: bir vaqtda ikki kishi bersa ham raqam takrorlanmaydi.
    """
    settings = settings or CertificateSettings.load()
    if kind == Certificate.Kind.TRAINING:
        template, prefix = settings.number_format_training, settings.prefix_training
    else:
        template, prefix = settings.number_format_equipment, settings.prefix_equipment
    year_key = issued.year if "{year" in template else 0
    seq, _created = CertificateNumberSequence.objects.select_for_update().get_or_create(
        kind=kind, year=year_key
    )
    while True:
        seq.last_value += 1
        number = format_number(template, prefix, issued.year, seq.last_value)
        if not Certificate.objects.filter(
            number=number
        ).exists():  # format o'zgargan bo'lsa ham to'qnashmasin
            break
    seq.save(update_fields=["last_value"])
    return number, seq.last_value


# --- Berish va holat ------------------------------------------------------------------------
def _log(cert, from_status, to_status, reason, user):
    CertificateStatusLog.objects.create(
        certificate=cert,
        from_status=from_status,
        to_status=to_status,
        reason=reason,
        changed_by=user,
    )


@transaction.atomic
def issue(cert: Certificate, user=None, render=True) -> Certificate:
    """Qoralamani beradi: raqam, token, holat, snapshot (data o'zgarmas bo'ladi) va PDF."""
    _check(user, "issue_certificate")
    cert = Certificate.objects.select_for_update().get(pk=cert.pk)
    if not cert.is_draft:
        raise ValidationError(_("Sertifikat allaqachon berilgan."))
    if cert.kind == Certificate.Kind.TRAINING and not (
        cert.data.get("holder_last_name") and cert.data.get("holder_first_name")
    ):
        raise ValidationError(_("Familiya va ism to'ldirilishi shart."))
    if not cert.issued_at:
        cert.issued_at = timezone.localdate()
        cert.data["issued_at"] = _iso(cert.issued_at)

    old = cert.replaces
    if old is not None and old.status != Certificate.Status.REVOKED:
        # Avval eskisini bekor qilamiz: bitta manbaga bitta faol sertifikat cheklovi buzilmasin.
        cert.number, seq = next_number_with_seq(cert.kind, cert.issued_at)
        _set_status(
            old,
            Certificate.Status.REVOKED,
            _("Qayta berildi: № {number}").format(number=cert.number),
            user,
        )
    else:
        cert.number, seq = next_number_with_seq(cert.kind, cert.issued_at)

    cert.verify_token = new_token()
    cert.status = Certificate.Status.ACTIVE
    cert.issued_by = user
    cert.data["number"] = cert.number
    cert.data["registration_number"] = str(seq)
    if cert.kind == Certificate.Kind.TRAINING:
        cert.data["design"] = cert.design  # berilgan dizayn keyin o'zgarmaydi
    cert.save()
    _log(cert, Certificate.Status.DRAFT, Certificate.Status.ACTIVE, "", user)
    if render:
        attach_pdf(cert)
    return cert


def follows_blank(cert: Certificate) -> bool:
    """ "Blankadan yangilash" shu sertifikatga tegadimi: eski dizayndagi o'quv sertifikatlari o'zgarmaydi."""
    return cert.kind != Certificate.Kind.TRAINING or cert.design == CURRENT_DESIGN


def blank_values(kind: str, data: dict, settings: CertificateSettings) -> dict:
    """Sertifikatdagi "Sertifikat blankasi" sozlamasidan olinadigan matnlar (shaxsga oid emas).

    Ism, tashkilot, sana, raqam, imzolovchilar va boshqa ma'lumotlar bu ro'yxatga kirmaydi.
    """
    values = {
        "country_text": settings.country_text,
        "institution_name": settings.institution_name,
        "license_text": settings.license_text,
        "legal_text": settings.legal_text,
        "footer_text": settings.footer_text,
    }
    if kind == Certificate.Kind.TRAINING:
        values["title_text"] = settings.title_text
        values["validity_text"] = settings.validity_text
        values["curriculum_text"] = curriculum_text(settings, data.get("hours"))
        values["city_text"] = settings.city_text
    else:
        values["title_text"] = settings.equipment_title_text
    return values


def refresh_from_blank(user=None, render=True) -> dict:
    """ "Blankadan yangilash": hamma sertifikatlardagi blanka matnlarini hozirgi sozlamaga moslaydi.

    Raqam, QR (token), ism va sanalar o'zgarmaydi. Berilganlarning PDF'i qayta yaratiladi, holat
    tarixiga yoziladi. Bekor qilinganlarga tegilmaydi (tarix sifatida qoladi).
    Natija: {"updated": n, "unchanged": n, "errors": [(raqam, xato), ...]}.
    """
    from .pdf import PdfEngineError

    _check(user, "issue_certificate")
    settings = CertificateSettings.load()
    result = {"updated": 0, "unchanged": 0, "errors": []}
    queryset = Certificate.objects.exclude(status=Certificate.Status.REVOKED).order_by("pk")
    for cert in queryset:
        if not follows_blank(cert):
            continue  # eski dizayndagi sertifikat: matni ham, PDF'i ham o'zgarmaydi
        values = blank_values(cert.kind, cert.data, settings)
        if all(cert.data.get(key) == value for key, value in values.items()):
            result["unchanged"] += 1
            continue
        try:
            with transaction.atomic():
                cert.data.update(values)
                cert.save(update_fields=["data", "updated_at"])
                if not cert.is_draft:
                    if render:
                        _replace_pdf(cert)
                    _log(cert, cert.status, cert.status, _("Blanka matni yangilandi"), user)
        except (PdfEngineError, OSError) as exc:
            result["errors"].append((cert.number or f"#{cert.pk}", str(exc)))
            continue
        result["updated"] += 1
    return result


def _replace_pdf(cert: Certificate) -> None:
    """Yangi PDF avval yaratiladi; muvaffaqiyatli bo'lsa eski PDF va uning rasmi almashtiriladi."""
    from .pdf import render_certificate_pdf

    content = render_certificate_pdf(cert)
    if cert.pdf_file:
        storage, name = cert.pdf_file.storage, cert.pdf_file.name
        storage.delete(name)
        preview = name.rsplit(".", 1)[0] + ".webp"
        if storage.exists(preview):
            storage.delete(preview)
    cert.pdf_sha256 = hashlib.sha256(content).hexdigest()
    cert.pdf_file.save(f"{cert.number}.pdf", ContentFile(content), save=False)
    cert.save(update_fields=["pdf_file", "pdf_sha256", "updated_at"])


def attach_pdf(cert: Certificate) -> None:
    """PDF bir marta, berish paytida yaratiladi. Holat o'zgarsa qayta yaratilmaydi."""
    from .pdf import render_certificate_pdf

    content = render_certificate_pdf(cert)
    cert.pdf_sha256 = hashlib.sha256(content).hexdigest()
    cert.pdf_file.save(f"{cert.number}.pdf", ContentFile(content), save=False)
    cert.save(update_fields=["pdf_file", "pdf_sha256", "updated_at"])


def _set_status(cert: Certificate, to_status: str, reason: str, user) -> None:
    from_status = cert.status
    cert.status = to_status
    cert.status_reason = reason
    cert.save(update_fields=["status", "status_reason", "updated_at"])
    _log(cert, from_status, to_status, reason, user)


@transaction.atomic
def change_status(cert: Certificate, to_status: str, reason: str = "", user=None) -> Certificate:
    _check(user, "revoke_certificate")
    reason = (reason or "").strip()
    allowed = {
        Certificate.Status.ACTIVE: {Certificate.Status.SUSPENDED, Certificate.Status.REVOKED},
        Certificate.Status.SUSPENDED: {Certificate.Status.ACTIVE, Certificate.Status.REVOKED},
    }
    if to_status not in allowed.get(cert.status, set()):
        raise ValidationError(_("Bu holatga o'tkazib bo'lmaydi."))
    if to_status in (Certificate.Status.SUSPENDED, Certificate.Status.REVOKED) and not reason:
        raise ValidationError(_("Sababni yozing."))
    _set_status(cert, to_status, reason, user)
    return cert


def start_reissue(cert: Certificate, user=None) -> Certificate:
    """ "Tuzatib qayta berish": eski ma'lumotlar bilan yangi qoralama. Berilganda eskisi bekor bo'ladi."""
    _check(user, "issue_certificate")
    if cert.is_draft or cert.status == Certificate.Status.REVOKED:
        raise ValidationError(
            _("Faqat amaldagi yoki to'xtatilgan sertifikatni qayta berish mumkin.")
        )
    existing = cert.replaced_by.filter(status=Certificate.Status.DRAFT).first()
    if existing:
        return existing
    # Dizayn ("design") saqlanadi: tuzatilgan sertifikat asli qaysi blankada bo'lsa, shunda chiqadi.
    data = {k: v for k, v in cert.data.items() if k not in ("number", "registration_number")}
    draft = Certificate(
        kind=cert.kind, participation=cert.participation, inspection=cert.inspection, replaces=cert
    )
    _apply_data(draft, data)
    draft.save()
    return draft


@transaction.atomic
def issue_group(group, user=None, render=True) -> list[Certificate]:
    """Guruhda imtihondan o'tgan va faol sertifikati yo'q hamma tinglovchiga sertifikat beradi.

    Raqamlar ro'yxat tartibida (Excel'dagi qatorlar ketma-ketligi, ya'ni qo'shilgan tartib) beriladi:
    qog'ozdagi bayonnoma va reyestr raqamlari bilan mos tushsin.
    """
    _check(user, "issue_certificate")
    issued = []
    for participation in group.participations.select_related(
        "person", "organization", "person__organization"
    ).order_by("pk"):
        if not participation.passed:
            continue
        if participation.certificates.filter(status=Certificate.Status.ACTIVE).exists():
            continue
        draft = participation.certificates.filter(status=Certificate.Status.DRAFT).first()
        if draft is None:
            draft = create_training_draft(participation, user)
        issued.append(issue(draft, user, render=render))
    return issued
