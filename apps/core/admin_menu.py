"""Admin chap menyusi: texnik ilovalar o'rniga ish bo'yicha guruhlangan bo'limlar.

UNFOLD["SIDEBAR"]["navigation"] shu yerdagi sidebar() ga ishora qiladi (har so'rovda chaqiriladi).
Foydalanuvchida ko'rish huquqi yo'q bo'lim ko'rinmaydi; bo'sh guruh Unfold'da o'zi yashiriladi.
Yangi model admin'ga qo'shilsa, shu ro'yxatga ham qo'shing (test tekshiradi).
"""

from django.apps import apps
from django.contrib import admin
from django.urls import NoReverseMatch, reverse
from django.utils.html import format_html
from django.utils.text import capfirst
from django.utils.translation import gettext_lazy as _

from apps.bot.admin_views import can_see_status

from .admin_views import can_see_metrika

BOT_STATUS = "bot:status"  # model emas: admin_bot_status sahifasi

# Guruh sarlavhasi oldidagi ikonka (Material Symbols), GROUPS tartibida.
GROUP_ICONS = ["handshake", "smart_toy", "school", "engineering", "web", "menu_book", "settings"]

# (guruh nomi, yig'iladimi, [(model, ikonka), ...])
GROUPS = [
    (
        _("Arizalar va mijozlar"),
        False,
        [
            ("leads.Lead", "inbox"),
            ("registry.Organization", "apartment"),
            ("registry.Person", "badge"),
            ("leads.PriceRule", "calculate"),
        ],
    ),
    (
        _("Telegram bot"),
        False,
        [
            (BOT_STATUS, "monitor_heart"),
            ("bot.Chat", "send"),
            ("bot.Reminder", "alarm"),
            ("bot.ReminderLog", "history"),
        ],
    ),
    (
        _("O'qitish va sertifikatlar"),
        False,
        [
            ("training.TrainingGroup", "groups"),
            ("certificates.Certificate", "workspace_premium"),
            ("training.Course", "school"),
            ("curriculum.Lesson", "menu_book"),
            ("curriculum.Tag", "sell"),
            ("curriculum.Question", "quiz"),
            ("curriculum.Exam", "fact_check"),
            ("training.CourseCategory", "category"),
            ("registry.TrainingParticipation", "checklist"),
            ("registry.ImportBatch", "upload_file"),
            ("certificates.VerificationLog", "qr_code_scanner"),
            ("certificates.CertificateSettings", "draw"),
        ],
    ),
    (
        _("Tekshiruvlar va uskunalar"),
        False,
        [
            ("registry.Inspection", "fact_check"),
            ("registry.Equipment", "precision_manufacturing"),
            ("registry.EquipmentType", "category"),
        ],
    ),
    (
        _("Sayt sahifalari"),
        True,
        [
            ("services.Service", "engineering"),
            ("services.ServiceCategory", "category"),
            ("services.MeasuredFactor", "speed"),
            ("industries.Industry", "factory"),
            ("core.HomeSection", "home"),
            ("core.Feature", "view_module"),
            ("core.StaticPage", "description"),
            ("core.Permit", "verified"),
            ("regions.Region", "map"),
            ("clients.ClientLogo", "handshake"),
            ("clients.Testimonial", "reviews"),
        ],
    ),
    (
        _("Blog, qonunchilik, savollar"),
        True,
        [
            ("blog.Post", "article"),
            ("blog.BlogCategory", "folder"),
            ("blog.Tag", "sell"),
            ("legislation.LegalDocument", "gavel"),
            ("legislation.DocumentType", "category"),
            ("legislation.LegalCategory", "folder"),
            ("legislation.FineRule", "payments"),
            ("legislation.OfficialSource", "link"),
            ("faq.FAQItem", "help"),
            ("faq.FAQCategory", "folder"),
        ],
    ),
    (
        _("Sozlamalar"),
        False,
        [
            ("core.SiteSettings", "settings"),
            ("accounts.User", "manage_accounts"),
            ("auth.Group", "admin_panel_settings"),
        ],
    ),
]

# Model nomi menyu uchun noqulay bo'lsa (verbose_name_plural o'rniga).
TITLES = {
    "auth.Group": _("Rollar (huquq guruhlari)"),
    "certificates.CertificateSettings": _("Sertifikat blankasi"),
}

# Ro'yxatdan o'tgan, lekin menyuga chiqarilmaydigan modellar (boshqa sahifadan ochiladi).
HIDDEN = {"curriculum.LessonMedia"}

LISTED = {label for _title, _c, items in GROUPS for label, _icon in items} | HIDDEN


def _permission(model):
    opts = model._meta

    def check(request):
        user = request.user
        return user.has_perm(f"{opts.app_label}.view_{opts.model_name}") or user.has_perm(
            f"{opts.app_label}.change_{opts.model_name}"
        )

    return check


def _item(label, icon):
    if label == BOT_STATUS:
        return {
            "title": _("Bot holati"),
            "icon": icon,
            "link": reverse("admin_bot_status"),
            "permission": lambda request: can_see_status(request.user),
        }
    try:
        model = apps.get_model(label)
    except LookupError:
        return None
    if model not in admin.site._registry:
        return None
    opts = model._meta
    try:
        link = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
    except NoReverseMatch:
        return None
    item = {
        "title": TITLES.get(label) or capfirst(opts.verbose_name_plural),
        "icon": icon,
        "link": link,
        "permission": _permission(model),
    }
    if label == "leads.Lead":
        item["badge"] = "apps.core.admin_menu.new_leads_badge"
    return item


def sidebar(request):
    groups = [
        {
            "title": None,
            "items": [
                {"title": _("Bosh sahifa"), "icon": "dashboard", "link": reverse("admin:index")},
                {
                    "title": _("Sayt statistikasi"),
                    "icon": "monitoring",
                    "link": reverse("admin_metrika"),
                    "permission": lambda request: can_see_metrika(request.user),
                },
            ],
        }
    ]
    for (title, collapsible, items), group_icon in zip(GROUPS, GROUP_ICONS, strict=True):
        built = [item for label, icon in items if (item := _item(label, icon))]
        heading = format_html(
            '<span class="material-symbols-outlined mt-group-icon" aria-hidden="true">{}</span>{}',
            group_icon,
            title,
        )
        groups.append(
            {"title": heading, "collapsible": collapsible, "separator": True, "items": built}
        )
    return groups


def new_leads_badge(request):
    Lead = apps.get_model("leads", "Lead")
    if not request.user.has_perm("leads.view_lead"):
        return None
    return Lead.objects.filter(status=Lead.Status.NEW).count() or None
