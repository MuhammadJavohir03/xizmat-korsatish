"""Telegram'dan kelgan xabarlarga javob: mijozlar (sertifikat tekshirish, muddatlar) va xodimlar (/holat).

Kim ekanini chat ID aniqlaydi: TELEGRAM_CHAT_ID guruhi va admin'da "xodim" belgilangan chatlar
xodim hisoblanadi, qolganlar mijoz. Javob chatning tilida (uz, oz, ru) yoziladi.
"""

import contextlib
import datetime as dt
import logging
from html import escape as _html_escape

from django.conf import settings
from django.core.cache import cache
from django.db.models import F
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.translation import gettext as _
from django.utils.translation import gettext_noop

from apps.certificates.models import Certificate, CertificateSettings, VerificationLog
from apps.certificates.services import abbreviate_name
from apps.certificates.views import STATE_LABELS, find_certificate
from apps.leads.phone import format_phone, normalize_phone
from apps.registry.models import Organization

from . import api, deadlines
from .models import Chat, Language

logger = logging.getLogger(__name__)


def escape(value) -> str:
    """HTML (Telegram parse_mode=HTML) uchun; tutuq belgisi (o'zbekcha) o'zgarmaydi."""
    return _html_escape(str(value), quote=False)


VERIFY_DAILY_LIMIT = 100
VERIFY_LIMIT = 10  # bir chatdan daqiqasiga tekshirishlar
LIST_LIMIT = 15

BTN_CHECK = gettext_noop("🔎 Sertifikatni tekshirish")
BTN_PHONE = gettext_noop("📱 Telefon raqamni yuborish")
BTN_DEADLINES = gettext_noop("📋 Muddatlar")
BTN_LANGUAGE = gettext_noop("🌐 Til")

STATE_ICONS = {"valid": "✅", "expired": "⚠️", "suspended": "⏸", "revoked": "❌"}


# --- yordamchilar ------------------------------------------------------------------------------


def site_url(path: str = "/") -> str:
    return f"{settings.SITE_SCHEME}://{settings.SITE_DOMAIN}{path}"


def fmt_date(value) -> str:
    if isinstance(value, str):
        try:
            value = dt.date.fromisoformat(value)
        except ValueError:
            return value
    return value.strftime("%d.%m.%Y") if value else ""


def company_name() -> str:
    from apps.core.models import SiteSettings

    return SiteSettings.load().name or "MAGRUR TEX NAZORAT"


def is_staff_chat(chat: Chat) -> bool:
    return chat.chat_id == api.admin_group_id() or chat.is_staff


def keyboard() -> dict:
    return {
        "keyboard": [
            [{"text": _(BTN_CHECK)}],
            [{"text": _(BTN_PHONE), "request_contact": True}],
            [{"text": _(BTN_DEADLINES)}, {"text": _(BTN_LANGUAGE)}],
        ],
        "resize_keyboard": True,
        "is_persistent": True,
    }


def button_action(text: str) -> str | None:
    """Tugma matni qaysi tilda bo'lsa ham (foydalanuvchi tilni o'zgartirgan bo'lishi mumkin)."""
    for code, _label in Language.choices:
        with translation.override(code):
            for action, label in (
                ("check", BTN_CHECK),
                ("deadlines", BTN_DEADLINES),
                ("language", BTN_LANGUAGE),
            ):
                if text == _(label):
                    return action
    return None


def reply(chat: Chat, text: str, with_keyboard: bool = True, **extra) -> bool:
    if with_keyboard and chat.kind == Chat.Kind.PRIVATE:
        extra.setdefault("reply_markup", keyboard())
    return api.send(chat.chat_id, text, **extra)


def language_from(code: str | None) -> str:
    code = (code or "").lower()
    if code.startswith("ru"):
        return Language.RU
    return Language.UZ


def upsert_chat(tg_chat: dict, tg_user: dict | None) -> Chat:
    is_private = tg_chat.get("type") == "private"
    if is_private:
        title = " ".join(v for v in (tg_chat.get("first_name"), tg_chat.get("last_name")) if v)
    else:
        title = tg_chat.get("title", "")
    chat, created = Chat.objects.get_or_create(
        chat_id=tg_chat["id"],
        defaults={
            "kind": Chat.Kind.PRIVATE if is_private else Chat.Kind.GROUP,
            "language": language_from((tg_user or {}).get("language_code")) if is_private else "uz",
        },
    )
    chat.title = title[:200]
    chat.username = (tg_chat.get("username") or "")[:64]
    chat.is_active = True
    chat.last_seen = timezone.now()
    chat.save(update_fields=["title", "username", "is_active", "last_seen", "updated_at"])
    return chat


# --- kirish nuqtasi ----------------------------------------------------------------------------


def handle_update(update: dict) -> None:
    if "message" in update:
        handle_message(update["message"])
    elif "callback_query" in update:
        handle_callback(update["callback_query"])
    elif "my_chat_member" in update:
        handle_membership(update["my_chat_member"])


def handle_message(message: dict) -> None:
    tg_chat = message.get("chat") or {}
    if "id" not in tg_chat:
        return
    chat = upsert_chat(tg_chat, message.get("from"))
    with translation.override(chat.language):
        if message.get("contact"):
            if chat.kind == Chat.Kind.PRIVATE:
                on_contact(chat, message)
            return
        text = (message.get("text") or "").strip()
        if not text:
            return
        if text.startswith("/"):
            command, _sep, args = text[1:].partition(" ")
            on_command(chat, command.split("@")[0].lower(), args.strip())
            return
        if chat.kind != Chat.Kind.PRIVATE:
            return  # guruhda oddiy suhbatga aralashmaymiz
        action = button_action(text)
        if action == "check":
            reply(chat, check_prompt())
        elif action == "deadlines":
            reply(chat, deadlines_text(chat))
        elif action == "language":
            ask_language(chat)
        else:
            verify(chat, text)


def handle_callback(query: dict) -> None:
    message = query.get("message") or {}
    data = query.get("data") or ""
    with contextlib.suppress(api.TelegramError):
        api.call("answerCallbackQuery", callback_query_id=query.get("id"))
    if not data.startswith("lang:") or "chat" not in message:
        return
    code = data.partition(":")[2]
    if code not in Language.values:
        return
    chat = upsert_chat(message["chat"], query.get("from"))
    chat.language = code
    chat.save(update_fields=["language", "updated_at"])
    with translation.override(code):
        reply(chat, welcome_text(chat))


def handle_membership(update: dict) -> None:
    """Foydalanuvchi botni bloklasa yoki bot guruhdan chiqarilsa: chat nofaol."""
    tg_chat = update.get("chat") or {}
    status = (update.get("new_chat_member") or {}).get("status")
    if "id" not in tg_chat or not status:
        return
    Chat.objects.filter(chat_id=tg_chat["id"]).update(is_active=status not in ("kicked", "left"))


# --- buyruqlar ---------------------------------------------------------------------------------


def on_command(chat: Chat, command: str, args: str) -> None:
    staff = is_staff_chat(chat)
    if command == "id":
        reply(chat, _("Chat ID: <code>{id}</code>").format(id=chat.chat_id), with_keyboard=False)
    elif command == "holat":
        if staff:
            reply(chat, status_text(), with_keyboard=False)
        else:
            reply(chat, _("Bu buyruq faqat xodimlar uchun."))
    elif chat.kind != Chat.Kind.PRIVATE:
        if command in ("start", "help", "yordam"):
            reply(chat, group_text(staff))
    elif command in ("tekshir", "check"):
        if args:
            verify(chat, args)
        else:
            reply(chat, check_prompt())
    elif command in ("muddatlar", "deadlines"):
        reply(chat, deadlines_text(chat))
    elif command in ("til", "lang", "language"):
        ask_language(chat)
    else:  # /start, /yordam va noma'lum buyruqlar
        reply(chat, welcome_text(chat))


def welcome_text(chat: Chat) -> str:
    text = _(
        "Assalomu alaykum! Bu {company} boti.\n\n"
        "Nima qila olaman:\n"
        "• sertifikat haqiqiyligini tekshiraman: raqami va egasining familiyasini yozing;\n"
        "• telefon raqamingizni yuborsangiz, korxonangiz sertifikatlari va uskunalari tekshiruvi "
        "muddati tugashidan oldin eslatib turaman.\n\n"
        "Pastdagi tugmalardan foydalaning."
    ).format(company=escape(company_name()))
    if is_staff_chat(chat):
        text += "\n\n" + _("Xodimlar uchun: {command} — qisqa hisobot.").format(command="/holat")
    return text


def group_text(staff: bool) -> str:
    if staff:
        return _(
            "Bu guruhga saytdan kelgan arizalar va muddat ogohlantirishlari tushadi.\n"
            "Buyruqlar: {status} — qisqa hisobot, {id} — chat raqami."
        ).format(status="/holat", id="/id")
    return _("Men shaxsiy chatda ishlayman: menga to'g'ridan-to'g'ri yozing.")


def check_prompt() -> str:
    return _(
        "Sertifikat raqamini va egasining familiyasini bitta xabarda yozing. "
        "Uskuna sertifikati uchun familiya o'rniga zavod raqamini yozing.\n\n"
        "Masalan: <code>00015 Karimov</code>"
    )


def ask_language(chat: Chat) -> None:
    buttons = [
        [{"text": label, "callback_data": f"lang:{code}"}] for code, label in Language.choices
    ]
    reply(
        chat,
        _("Tilni tanlang:"),
        with_keyboard=False,
        reply_markup={"inline_keyboard": buttons},
    )


# --- sertifikat tekshirish ---------------------------------------------------------------------


def _within(key: str, limit: int, seconds: int) -> bool:
    if cache.add(key, 1, seconds):
        return True
    try:
        return cache.incr(key) <= limit
    except ValueError:  # kalit shu orada eskirdi
        cache.set(key, 1, seconds)
        return True


def _allowed(chat: Chat) -> bool:
    """Daqiqasiga 10 va kuniga 100 urinish: familiyani terib topishga yo'l qo'ymaslik uchun."""
    return _within(f"bot:verify:{chat.chat_id}", VERIFY_LIMIT, 60) and _within(
        f"bot:verify-day:{chat.chat_id}", VERIFY_DAILY_LIMIT, 24 * 60 * 60
    )


def verify(chat: Chat, text: str) -> None:
    number, _sep, secret = text.strip().partition(" ")
    if not secret.strip():
        reply(chat, check_prompt())
        return
    if not _allowed(chat):
        reply(chat, _("Juda ko'p urinish. Bir daqiqadan keyin qayta urinib ko'ring."))
        return
    certificate = find_certificate(number, secret.strip())
    VerificationLog.objects.create(
        certificate=certificate,
        method=VerificationLog.Method.TELEGRAM,
        success=certificate is not None,
        device_type=VerificationLog.Device.BOT,
    )
    if certificate is None:
        reply(
            chat,
            _(
                "Bunday sertifikat topilmadi. Raqam va familiyani (zavod raqamini) tekshirib, "
                "qayta yozing.\n\nSaytda ham tekshirish mumkin: {url}"
            ).format(url=site_url(reverse("certificates:verify"))),
        )
        return
    Certificate.objects.filter(pk=certificate.pk).update(
        verification_count=F("verification_count") + 1
    )
    reply(chat, certificate_text(certificate))


def certificate_text(certificate: Certificate) -> str:
    state = certificate.public_state
    label, _tone = STATE_LABELS[state]
    data = certificate.data or {}
    lines = [
        f"{STATE_ICONS[state]} <b>{escape(str(label))}</b>",
        _("Sertifikat № {number}").format(number=escape(certificate.number or "")),
    ]
    if certificate.kind == Certificate.Kind.TRAINING:
        holder = abbreviate_name(
            data.get("holder_last_name", ""),
            data.get("holder_first_name", ""),
            data.get("holder_middle_name", ""),
            CertificateSettings.load().abbreviate_person_name,
        )
        lines.append(_("Egasi: {value}").format(value=escape(holder)))
        if data.get("program"):
            lines.append(_("Dastur: {value}").format(value=escape(data["program"])))
    else:
        lines.append(
            _("Uskuna: {value}").format(value=escape(deadlines.certificate_label(certificate)))
        )
    if data.get("organization"):
        lines.append(_("Korxona: {value}").format(value=escape(data["organization"])))
    if certificate.issued_at:
        lines.append(_("Berilgan: {value}").format(value=fmt_date(certificate.issued_at)))
    if certificate.valid_until:
        lines.append(
            _("Amal qilish muddati: {value}").format(value=fmt_date(certificate.valid_until))
        )
    if state == "revoked":
        successor = certificate.successor
        if successor:
            lines.append(_("O'rniga berilgan: № {number}").format(number=escape(successor.number)))
    lines += ["", _("Batafsil: {url}").format(url=certificate.get_verify_url())]
    return "\n".join(lines)


# --- telefon raqam va korxona ------------------------------------------------------------------


def organizations_by_phone(phone: str) -> list[Organization]:
    """Korxona kartasidagi telefon yoki shu raqamdan kelib korxonaga aylangan ariza bo'yicha."""
    found = {}
    for org in Organization.objects.filter(is_active=True).exclude(phone=""):
        parts = org.phone.replace(";", ",").replace("/", ",").split(",")
        if any(normalize_phone(part) == phone for part in parts):
            found[org.pk] = org
    for org in Organization.objects.filter(is_active=True, leads__phone=phone).distinct():
        found.setdefault(org.pk, org)
    return list(found.values())


def on_contact(chat: Chat, message: dict) -> None:
    contact = message["contact"]
    sender = (message.get("from") or {}).get("id")
    if contact.get("user_id") != sender:
        reply(
            chat,
            _(
                'Iltimos, o\'zingizning raqamingizni "Telefon raqamni yuborish" tugmasi orqali yuboring.'
            ),
        )
        return
    raw = contact.get("phone_number", "")
    phone = normalize_phone(raw) or ("+" + "".join(c for c in raw if c.isdigit()))[:16]
    chat.phone = phone
    chat.save(update_fields=["phone", "updated_at"])
    found = organizations_by_phone(phone)
    taken = set(chat.taken_organizations(found).values_list("pk", flat=True))
    busy = [org for org in found if org.pk in taken]
    free = [org for org in found if org.pk not in taken]
    if free:
        chat.organizations.add(*free)
    linked = list(chat.organizations.all())
    if linked:
        names = "\n".join(f"• {escape(org.name)}" for org in linked)
        reply(
            chat,
            _(
                "Rahmat! Siz quyidagi korxona nomidan obuna bo'ldingiz:\n{names}\n\n"
                "Sertifikat va tekshiruv muddatlari tugashidan 30, 7 va 1 kun oldin shu yerga eslatma "
                "keladi. Hozirgi muddatlar: {command}"
            ).format(names=names, command="/muddatlar"),
        )
    elif busy:
        reply(
            chat,
            _(
                "Rahmat, raqamingiz qabul qilindi. Bu korxona nomidan botga boshqa raqam allaqachon "
                "obuna bo'lgan (bitta korxonaga bitta raqam). Mutaxassisimiz tekshirib, shu yerga "
                "xabar beradi."
            ),
        )
    else:
        reply(
            chat,
            _(
                "Rahmat, raqamingiz qabul qilindi. U bazamizdagi korxonalar orasida topilmadi. "
                "Mutaxassisimiz tekshirib, sizni korxonangizga bog'laydi va shu yerga xabar beramiz."
            ),
        )
    notify_staff_new_subscriber(chat, linked, busy)


def admin_change_url(chat: Chat) -> str:
    return site_url(reverse("admin:bot_chat_change", args=[chat.pk]))


def notify_staff_new_subscriber(chat: Chat, organizations, busy=()) -> None:
    with translation.override("uz"):
        who = escape(chat.title or "")
        if chat.username:
            who += f" (@{escape(chat.username)})"
        orgs = ", ".join(escape(o.name) for o in organizations) or _(
            "topilmadi: admin panelda korxonaga bog'lang"
        )
        text = _("📱 Botga yangi obunachi: {who}\nTelefon: {phone}\nKorxona: {orgs}\n{url}").format(
            who=who, phone=format_phone(chat.phone), orgs=orgs, url=admin_change_url(chat)
        )
        if busy:
            text += "\n" + _(
                "⚠️ Avtomatik bog'lanmadi, korxonada boshqa obunachi bor: {orgs}. Kerak bo'lsa "
                "admin panelda bunisini ham bog'lang."
            ).format(orgs=", ".join(escape(o.name) for o in busy))
    for chat_id in api.staff_chat_ids():
        if chat_id != chat.chat_id:
            api.send(chat_id, text)


def notify_staff_change(
    chat: Chat,
    user,
    added=(),
    removed=(),
    filled=(),
    cleared=(),
    staff_changed=False,
    deleted=False,
) -> None:
    """Admin panelda obunachi bo'yicha har o'zgarish xodimlar guruhiga: kim, kimni, qaysi korxona."""

    def names(orgs):
        return ", ".join(escape(o.name) for o in orgs)

    with translation.override("uz"):
        who = escape(chat.title or str(chat.chat_id))
        if chat.username:
            who += f" (@{escape(chat.username)})"
        if chat.phone:
            who += f", {format_phone(chat.phone)}"
        admin_name = escape(user.get_full_name() or user.get_username()) if user else "—"
        lines = [_("👤 Obunachi: {who}").format(who=who)]
        if deleted:
            lines.append(_("🗑 Obunachi o'chirildi"))
        if added:
            lines.append(_("➕ Bog'landi: {orgs}").format(orgs=names(added)))
        if removed:
            lines.append(_("➖ Uzildi: {orgs}").format(orgs=names(removed)))
        if filled:
            lines.append(_("📇 Raqam korxona kartasiga yozildi: {orgs}").format(orgs=names(filled)))
        if cleared:
            lines.append(
                _("📇 Raqam korxona kartasidan o'chirildi: {orgs}").format(orgs=names(cleared))
            )
        if staff_changed:
            lines.append(_("🛡 Endi xodim") if chat.is_staff else _("🛡 Endi xodim emas"))
        lines.append(_("Kim o'zgartirdi: {admin}").format(admin=admin_name))
        if not deleted:
            lines.append(admin_change_url(chat))
        text = "\n".join(lines)
    for chat_id in api.staff_chat_ids():
        if chat_id != chat.chat_id:
            api.send(chat_id, text)


def notify_linked(chat: Chat, organizations) -> bool:
    """Admin chatni korxonaga bog'laganda foydalanuvchiga xabar."""
    if not organizations or not chat.is_active or chat.kind != Chat.Kind.PRIVATE:
        return False
    with translation.override(chat.language):
        names = "\n".join(f"• {escape(org.name)}" for org in organizations)
        return reply(
            chat,
            _(
                "Siz quyidagi korxonaga bog'landingiz:\n{names}\n\n"
                "Endi muddatlar haqida eslatmalar shu yerga keladi. Hozirgi muddatlar: {command}"
            ).format(names=names, command="/muddatlar"),
        )


# --- muddatlar va hisobot ----------------------------------------------------------------------


def deadlines_text(chat: Chat) -> str:
    organizations = list(chat.organizations.filter(is_active=True))
    if not organizations:
        return _(
            "Siz hali biror korxonaga bog'lanmagansiz. Telefon raqamingizni pastdagi "
            '"Telefon raqamni yuborish" tugmasi orqali yuboring.'
        )
    today = timezone.localdate()
    soon = today + dt.timedelta(days=30)
    certificates = list(
        deadlines.certificates_of(organizations)
        .filter(status=Certificate.Status.ACTIVE, valid_until__gte=today)
        .order_by("valid_until", "pk")[: LIST_LIMIT + 1]
    )
    inspections = list(
        deadlines.latest_inspections()
        .filter(equipment__organization__in=organizations, next_inspection_date__gte=today)
        .select_related("equipment")
        .order_by("next_inspection_date", "pk")[: LIST_LIMIT + 1]
    )
    lines = [f"<b>{escape(', '.join(o.name for o in organizations))}</b>"]
    if not certificates and not inspections:
        lines += ["", _("Amaldagi sertifikatlar va rejalashtirilgan tekshiruvlar yo'q.")]
        return "\n".join(lines)

    def mark(day):
        return "⚠️" if day <= soon else "▫️"

    if certificates:
        lines += ["", _("<b>Sertifikatlar</b> (amal qilish muddati):")]
        for cert in certificates[:LIST_LIMIT]:
            lines.append(
                f"{mark(cert.valid_until)} {fmt_date(cert.valid_until)} — "
                f"{escape(deadlines.certificate_label(cert))} (№ {escape(cert.number or '')})"
            )
        if len(certificates) > LIST_LIMIT:
            lines.append(_("… va boshqalar"))
    if inspections:
        lines += ["", _("<b>Navbatdagi tekshiruvlar:</b>")]
        for inspection in inspections[:LIST_LIMIT]:
            lines.append(
                f"{mark(inspection.next_inspection_date)} {fmt_date(inspection.next_inspection_date)} — "
                f"{escape(deadlines.inspection_label(inspection))}"
            )
        if len(inspections) > LIST_LIMIT:
            lines.append(_("… va boshqalar"))
    lines += [
        "",
        _("⚠️ — 30 kundan kam qoldi. Ariza: {url}").format(url=site_url(reverse("leads:submit"))),
    ]
    return "\n".join(lines)


def status_text() -> str:
    from apps.leads.models import Lead

    from .models import Reminder

    today = timezone.localdate()
    leads_today = Lead.objects.filter(created_at__date=today).count()
    leads_new = Lead.objects.filter(status=Lead.Status.NEW).count()
    subscribers = Chat.objects.filter(kind=Chat.Kind.PRIVATE, is_active=True)
    unlinked = subscribers.filter(organizations__isnull=True).count()
    tasks = Reminder.objects.filter(
        is_active=True, due_date__gte=today, due_date__lte=today + dt.timedelta(days=30)
    ).count()
    return _(
        "<b>Qisqa hisobot</b> ({date})\n\n"
        "Arizalar: bugun {leads_today}, ko'rib chiqilmagan {leads_new}\n"
        "30 kun ichida tugaydigan sertifikatlar: {certificates}\n"
        "30 kun ichidagi tekshiruvlar: {inspections}\n"
        "30 kun ichidagi eslatmalar: {tasks}\n"
        "Bot obunachilari: {subscribers} (korxonaga bog'lanmagan: {unlinked})"
    ).format(
        date=fmt_date(today),
        leads_today=leads_today,
        leads_new=leads_new,
        certificates=deadlines.expiring_certificates(30, today).count(),
        inspections=deadlines.due_inspections(30, today).count(),
        tasks=tasks,
        subscribers=subscribers.count(),
        unlinked=unlinked,
    )
