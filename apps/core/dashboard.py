"""Admin bosh sahifasi: raqamlar, tezkor bo'limlar (kartochkalar) va oxirgi yozuvlar.

Har bir kartochka faqat foydalanuvchida o'sha bo'limni ko'rish huquqi bo'lsa chiqadi.
"""

import datetime as dt

from django.apps import apps
from django.contrib import admin
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .admin_views import can_see_metrika

# (model, ikonka, sarlavha, izoh). Ikonkalar: Material Symbols (Unfold bilan birga keladi).
SECTIONS = [
    (
        _("Kundalik ish"),
        [
            (
                "leads.Lead",
                "inbox",
                _("Arizalar"),
                _("Saytdan kelgan so'rovlar. Mijozga qo'ng'iroq qiling va holatini belgilang."),
            ),
            (
                "certificates.Certificate",
                "workspace_premium",
                _("Sertifikatlar"),
                _("Qidirish, ko'rish va PDF yuklab olish: bittalab yoki belgilab bitta faylda."),
            ),
            (
                "training.TrainingGroup",
                "groups",
                _("O'quv guruhlari"),
                _("Excel orqali tinglovchilarni qo'shish va o'tganlarga sertifikat berish."),
            ),
            (
                "registry.Organization",
                "apartment",
                _("Korxonalar"),
                _("Mijoz korxonalar, ularning xodimlari va hisobotlari."),
            ),
            (
                "registry.Inspection",
                "fact_check",
                _("Tekshiruvlar"),
                _("Uskunalar tekshiruvi va ularga beriladigan sertifikatlar."),
            ),
            (
                "certificates.VerificationLog",
                "qr_code_scanner",
                _("Tekshirishlar jurnali"),
                _("Sertifikat QR yoki raqam orqali qachon va qanday tekshirilgan."),
            ),
        ],
    ),
    (
        _("Sayt mazmuni"),
        [
            (
                "services.Service",
                "engineering",
                _("Xizmatlar"),
                _("Xizmat sahifalari: matn, rasm, bosqichlar va kerakli hujjatlar."),
            ),
            (
                "training.Course",
                "school",
                _("Kurslar"),
                _("O'quv kurslari, soatlari va sertifikat muddati."),
            ),
            (
                "leads.PriceRule",
                "calculate",
                _("Kalkulyator narxlari"),
                _("Narx kiritilmagan xizmatni saytdagi kalkulyatorda tanlab bo'lmaydi."),
            ),
            (
                "blog.Post",
                "article",
                _("Maqolalar"),
                _("Blog: yangiliklar va foydali maqolalar."),
            ),
            (
                "legislation.LegalDocument",
                "gavel",
                _("Me'yoriy hujjatlar"),
                _("Qonunlar, qarorlar va ularning havolalari."),
            ),
            (
                "faq.FAQItem",
                "help",
                _("Savol-javob"),
                _("Ko'p beriladigan savollar va javoblar."),
            ),
            (
                "clients.ClientLogo",
                "handshake",
                _("Mijozlar logotiplari"),
                _('Bosh sahifadagi "Bizga ishonishadi" bloki.'),
            ),
            (
                "core.Permit",
                "verified",
                _("Ruxsat hujjatlari"),
                _("Litsenziya va tasdiqnomalar ro'yxati."),
            ),
        ],
    ),
    (
        _("Sozlamalar"),
        [
            (
                "core.SiteSettings",
                "settings",
                _("Sayt sozlamalari"),
                _("Telefon, email, manzil, ish vaqti va ijtimoiy tarmoqlar."),
            ),
            (
                "certificates.CertificateSettings",
                "draw",
                _("Sertifikat blankasi"),
                _("Blanka matnlari, raqam formati, imzo, muhr, gerb va fon."),
            ),
            (
                "accounts.User",
                "manage_accounts",
                _("Foydalanuvchilar"),
                _("Xodimlar uchun login, parol va huquqlar."),
            ),
        ],
    ),
]


def _can_view(user, model) -> bool:
    opts = model._meta
    return model in admin.site._registry and (
        user.has_perm(f"{opts.app_label}.view_{opts.model_name}")
        or user.has_perm(f"{opts.app_label}.change_{opts.model_name}")
    )


def _changelist(model, query: str = "") -> str | None:
    opts = model._meta
    try:
        url = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
    except NoReverseMatch:
        return None
    return f"{url}?{query}" if query else url


def _stats(user) -> list[dict]:
    Lead = apps.get_model("leads", "Lead")
    Certificate = apps.get_model("certificates", "Certificate")
    VerificationLog = apps.get_model("certificates", "VerificationLog")
    today = timezone.localdate()
    month_start = today.replace(day=1)
    stats = []
    if _can_view(user, Lead):
        stats.append(
            {
                "icon": "mark_email_unread",
                "label": _("Yangi arizalar"),
                "value": Lead.objects.filter(status=Lead.Status.NEW).count(),
                "url": _changelist(Lead, "status__exact=new"),
                "hint": _("javob kutmoqda"),
            }
        )
    if _can_view(user, Certificate):
        stats.append(
            {
                "icon": "workspace_premium",
                "label": _("Faol sertifikatlar"),
                "value": Certificate.objects.filter(status=Certificate.Status.ACTIVE).count(),
                "url": _changelist(Certificate, "status__exact=active"),
                "hint": _("jami berilgan"),
            }
        )
        stats.append(
            {
                "icon": "event_available",
                "label": _("Shu oy berilgan"),
                "value": Certificate.objects.filter(
                    status=Certificate.Status.ACTIVE, issued_at__gte=month_start
                ).count(),
                "url": _changelist(
                    Certificate, f"status__exact=active&issued_at__gte={month_start.isoformat()}"
                ),
                "hint": month_start.strftime("%m.%Y"),
            }
        )
    if _can_view(user, VerificationLog):
        since = timezone.now() - dt.timedelta(days=30)
        stats.append(
            {
                "icon": "qr_code_scanner",
                "label": _("Tekshirishlar"),
                "value": VerificationLog.objects.filter(created_at__gte=since).count(),
                "url": _changelist(VerificationLog),
                "hint": _("oxirgi 30 kun"),
            }
        )
    return stats


def _sections(user, new_leads: int) -> list[dict]:
    result = []
    for title, items in SECTIONS:
        cards = []
        for label, icon, name, description in items:
            try:
                model = apps.get_model(label)
            except LookupError:
                continue
            if not _can_view(user, model) or not (url := _changelist(model)):
                continue
            badge = new_leads if label == "leads.Lead" and new_leads else None
            cards.append(
                {"icon": icon, "title": name, "text": description, "url": url, "badge": badge}
            )
        if cards:
            result.append({"title": title, "cards": cards})
    return result


def _guide(user) -> list[dict]:
    """Sertifikat berish yo'li: qaysi tugma qayerda (yangi admin uchun)."""
    Group = apps.get_model("training", "TrainingGroup")
    if not _can_view(user, Group):
        return []
    opts = Group._meta
    groups = _changelist(Group)
    can_add = user.has_perm(f"{opts.app_label}.add_{opts.model_name}")
    add = reverse(f"admin:{opts.app_label}_{opts.model_name}_add") if can_add else groups
    return [
        {
            "icon": "group_add",
            "title": _("Guruh oching"),
            "text": _(
                "Kurs va sanalarni tanlang. Imzolar bo'sh qolsa blanka sozlamasidan olinadi."
            ),
            "url": add,
        },
        {
            "icon": "upload_file",
            "title": _("Tinglovchilarni qo'shing"),
            "text": _(
                "Excel shablon orqali yoki qo'lda. Korxona va lavozim xodim kartasidan o'zi olinadi."
            ),
            "url": groups,
        },
        {
            "icon": "fact_check",
            "title": _("Natijani belgilang"),
            "text": _(
                "Guruhning \"O'qish natijalari\" bo'limida \"imtihondan o'tdi\" belgisini qo'ying."
            ),
            "url": groups,
        },
        {
            "icon": "workspace_premium",
            "title": _("Sertifikat bering"),
            "text": _(
                "\"O'tganlarga sertifikat berish\" tugmasi: raqam, QR va PDF o'zi tayyorlanadi."
            ),
            "url": groups,
        },
    ]


def dashboard_callback(request, context):
    user = request.user
    Lead = apps.get_model("leads", "Lead")
    Certificate = apps.get_model("certificates", "Certificate")
    stats = _stats(user)
    new_leads = Lead.objects.filter(status=Lead.Status.NEW).count() if _can_view(user, Lead) else 0

    recent_leads = []
    if _can_view(user, Lead):
        recent_leads = list(Lead.objects.select_related("service", "course")[:5])
    recent_certs = []
    if _can_view(user, Certificate):
        recent_certs = list(
            Certificate.objects.filter(status=Certificate.Status.ACTIVE).order_by(
                "-issued_at", "-pk"
            )[:6]
        )

    from apps.bot import health
    from apps.bot.admin_views import can_see_status

    bot_state = health.state()
    bot_alert = None
    if bot_state and not bot_state["ok"] and user.is_staff:
        bot_alert = {
            **bot_state,
            "url": reverse("admin_bot_status") if can_see_status(user) else None,
        }

    context.update(
        {
            "dash_bot_alert": bot_alert,
            "dash_stats": stats,
            "dash_sections": _sections(user, new_leads),
            "dash_guide": _guide(user),
            "dash_leads": recent_leads,
            "dash_leads_url": _changelist(Lead) if _can_view(user, Lead) else None,
            "dash_certs": recent_certs,
            "dash_certs_url": _changelist(Certificate) if _can_view(user, Certificate) else None,
            "dash_greeting": user.get_short_name() or user.get_username(),
            "dash_metrika_url": reverse("admin_metrika") if can_see_metrika(user) else None,
        }
    )
    return context
