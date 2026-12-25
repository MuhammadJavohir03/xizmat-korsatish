"""Kunlik eslatmalar: `python manage.py bot_reminders` (cron, kuniga bir marta).

Sertifikat va navbatdagi tekshiruv muddati tugashiga 30, 7 va 1 kun qolganda:
- korxonaga bog'langan obunachilarga (o'z tilida) bitta umumiy xabar;
- xodimlarga (admin guruhi va "xodim" chatlar) hamma korxonalar bo'yicha bitta xabar. Botga obuna
  bo'lmagan korxonalar alohida belgilanadi: ularga qo'ng'iroq qilish kerak.
Xodimlar uchun eslatmalar (SMS balansi, domen, hosting, ruxsatnoma) faqat xodimlarga boradi.

Har (obyekt, bosqich) bir marta yuboriladi (ReminderLog). Cron bir kun ishlamay qolsa ham eslatma
yo'qolmaydi: muddatga 5 kun qolganda birinchi marta ko'rilgan sertifikat "7 kun" eslatmasini oladi.
"""

import calendar
import datetime as dt
from collections import defaultdict
from dataclasses import dataclass, field
from html import escape as _html_escape

from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext as _
from django.utils.translation import ngettext

from . import api, deadlines
from .handlers import company_name, fmt_date, site_url
from .models import Chat, Reminder, ReminderLog

THRESHOLDS = (30, 7, 1)


def escape(value) -> str:
    """HTML (Telegram parse_mode=HTML) uchun; tutuq belgisi (o'zbekcha) o'zgarmaydi."""
    return _html_escape(str(value), quote=False)


@dataclass
class Item:
    key: str  # "cert:12", "insp:5", "task:3:2027-01-01"
    kind: str  # certificate | inspection | task
    threshold: int
    date: dt.date
    days_left: int
    label: str
    number: str = ""
    organization: object = None
    note: str = ""
    sent: bool = field(default=False)


def threshold_for(days_left: int) -> int | None:
    if days_left < 0:
        return None
    return min((t for t in THRESHOLDS if days_left <= t), default=None)


def add_months(day: dt.date, months: int) -> dt.date:
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    return day.replace(
        year=year, month=month, day=min(day.day, calendar.monthrange(year, month)[1])
    )


def roll_forward(reminder: Reminder, today: dt.date) -> None:
    """Takrorlanadigan eslatma muddati o'tgan bo'lsa, keyingi davrga suriladi."""
    if not reminder.repeat_months or reminder.due_date >= today:
        return
    due = reminder.due_date
    while due < today:
        due = add_months(due, reminder.repeat_months)
    reminder.due_date = due
    reminder.save(update_fields=["due_date", "updated_at"])


def _already_sent(key: str, threshold: int) -> bool:
    return ReminderLog.objects.filter(key=f"{key}:{threshold}").exists()


def collect(today: dt.date) -> list[Item]:
    items = []
    for cert in deadlines.expiring_certificates(max(THRESHOLDS), today):
        days_left = (cert.valid_until - today).days
        threshold = threshold_for(days_left)
        if threshold is None or deadlines.has_newer(cert):
            continue
        items.append(
            Item(
                key=f"cert:{cert.pk}",
                kind="certificate",
                threshold=threshold,
                date=cert.valid_until,
                days_left=days_left,
                label=deadlines.certificate_label(cert),
                number=cert.number or "",
                organization=deadlines.certificate_organization(cert),
            )
        )
    for inspection in deadlines.due_inspections(max(THRESHOLDS), today):
        days_left = (inspection.next_inspection_date - today).days
        threshold = threshold_for(days_left)
        if threshold is None:
            continue
        items.append(
            Item(
                key=f"insp:{inspection.pk}",
                kind="inspection",
                threshold=threshold,
                date=inspection.next_inspection_date,
                days_left=days_left,
                label=deadlines.inspection_label(inspection),
                organization=inspection.equipment.organization,
            )
        )
    for reminder in Reminder.objects.filter(is_active=True):
        roll_forward(reminder, today)
        days_left = (reminder.due_date - today).days
        threshold = threshold_for(days_left)
        if threshold is None:
            continue
        items.append(
            Item(
                key=f"task:{reminder.pk}:{reminder.due_date.isoformat()}",
                kind="task",
                threshold=threshold,
                date=reminder.due_date,
                days_left=days_left,
                label=reminder.title,
                note=reminder.note,
            )
        )
    return [item for item in items if not _already_sent(item.key, item.threshold)]


def days_left_text(days: int) -> str:
    if days == 0:
        return _("bugun")
    if days == 1:
        return _("ertaga")
    return ngettext("{n} kun qoldi", "{n} kun qoldi", days).format(n=days)


def client_text(items: list[Item]) -> str:
    from apps.core.models import SiteSettings

    lines = [_("⏰ <b>Muddat yaqinlashmoqda</b>"), ""]
    for item in items:
        when = f"{fmt_date(item.date)} ({days_left_text(item.days_left)})"
        if item.kind == "certificate":
            lines.append(
                _("Sertifikat № {number}: {label}\nAmal qilish muddati: {when}").format(
                    number=escape(item.number), label=escape(item.label), when=when
                )
            )
        else:
            lines.append(
                _("Uskuna tekshiruvi: {label}\nKeyingi tekshiruv: {when}").format(
                    label=escape(item.label), when=when
                )
            )
        lines.append("")
    phone = SiteSettings.load().phone
    contact = _("Qayta o'qish yoki tekshiruvga ariza qoldiring: {url}").format(
        url=site_url(reverse("leads:submit"))
    )
    if phone:
        contact += "\n" + _("Telefon: {phone}").format(phone=escape(phone))
    lines.append(contact)
    lines.append("— " + escape(company_name()))
    return "\n".join(lines)


def staff_text(items: list[Item], today: dt.date, subscribed: set[int]) -> str:
    lines = [_("🔔 <b>Muddat eslatmalari</b> ({date})").format(date=fmt_date(today))]
    sections = (
        ("certificate", _("<b>Sertifikatlar:</b>")),
        ("inspection", _("<b>Uskunalar tekshiruvi:</b>")),
        ("task", _("<b>Xodimlar uchun:</b>")),
    )
    for kind, title in sections:
        rows = [item for item in items if item.kind == kind]
        if not rows:
            continue
        lines += ["", title]
        for item in rows:
            row = (
                f"• {fmt_date(item.date)} ({days_left_text(item.days_left)}) — {escape(item.label)}"
            )
            if item.number:
                row += f", № {escape(item.number)}"
            if item.organization is not None:
                row += f", {escape(item.organization.name)}"
                if item.organization.pk not in subscribed:
                    row += " " + _("(botda obunachi yo'q, qo'ng'iroq qiling)")
            if item.note:
                row += f"\n  {escape(item.note)}"
            lines.append(row)
    return "\n".join(lines)


def _mark(item: Item, text: str, recipients: int) -> None:
    for threshold in THRESHOLDS:
        if threshold >= item.threshold:
            ReminderLog.objects.get_or_create(
                key=f"{item.key}:{threshold}",
                defaults={
                    "text": text if threshold == item.threshold else "",
                    "recipients": recipients,
                },
            )


def run(today: dt.date | None = None, dry_run: bool = False) -> dict:
    """Eslatmalarni yuboradi. Natija: {"items": n, "clients": n, "staff": n, "messages": [...]}."""
    today = today or timezone.localdate()
    items = collect(today)
    result = {"items": len(items), "clients": 0, "staff": 0, "messages": []}
    if not items:
        return result

    org_ids = {item.organization.pk for item in items if item.organization is not None}
    chats = (
        Chat.objects.filter(is_active=True, kind=Chat.Kind.PRIVATE, organizations__in=org_ids)
        .prefetch_related("organizations")
        .distinct()
    )
    per_chat: dict[Chat, list[Item]] = defaultdict(list)
    subscribed: set[int] = set()
    for chat in chats:
        chat_orgs = {org.pk for org in chat.organizations.all()}
        subscribed |= chat_orgs
        for item in items:
            if (
                item.kind != "task"
                and item.organization is not None
                and item.organization.pk in chat_orgs
            ):
                per_chat[chat].append(item)

    recipients: dict[str, int] = defaultdict(int)
    for chat, chat_items in per_chat.items():
        with translation.override(chat.language):
            text = client_text(chat_items)
        result["messages"].append((chat.chat_id, text))
        if dry_run:
            continue
        if api.send(chat.chat_id, text):
            result["clients"] += 1
            for item in chat_items:
                item.sent = True
                recipients[item.key] += 1

    languages = dict(Chat.objects.filter(is_staff=True).values_list("chat_id", "language"))
    staff_messages = {}
    for chat_id in api.staff_chat_ids():
        language = languages.get(chat_id, "uz")
        if language not in staff_messages:
            with translation.override(language):
                staff_messages[language] = staff_text(items, today, subscribed)
        text = staff_messages[language]
        result["messages"].append((chat_id, text))
        if dry_run:
            continue
        if api.send(chat_id, text):
            result["staff"] += 1
            for item in items:
                item.sent = True
                recipients[item.key] += 1

    if not dry_run:
        with translation.override("uz"):
            summary = staff_text(items, today, subscribed)
        for item in items:
            if item.sent:
                _mark(item, summary, recipients[item.key])
    return result
