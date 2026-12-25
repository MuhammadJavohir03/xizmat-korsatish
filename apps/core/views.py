from dataclasses import dataclass

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import cache_page, never_cache

from apps.clients.models import Testimonial
from apps.faq.views import home_items as faq_home_items
from apps.industries.models import Industry
from apps.services.models import Service
from apps.training.models import TrainingGroup

from . import forms, seo
from .models import Feature, HomeSection, Permit, SiteSettings, StaticPage


@dataclass
class Block:
    """Bosh sahifa bloki: admin'dagi HomeSection yoki standart matn."""

    kicker: str = ""
    title: str = ""
    subtitle: str = ""
    illustration: str = ""
    image: object = None


def _blocks(defaults: dict[str, Block]) -> dict[str, Block | None]:
    rows = {row.key: row for row in HomeSection.objects.all()}
    result: dict[str, Block | None] = {}
    for key, default in defaults.items():
        row = rows.get(key)
        if row is None:
            result[key] = default
        elif not row.is_active:
            result[key] = None  # admin'da o'chirilgan blok chiqmaydi
        else:
            result[key] = Block(
                kicker=row.kicker or default.kicker,
                title=row.title or default.title,
                subtitle=row.subtitle or default.subtitle,
                illustration=row.illustration or default.illustration,
                image=row.image or None,
            )
    return result


def home(request):
    blocks = _blocks(
        {
            "hero": Block(
                title=_("Uskunalarni ko'rik va sinovdan o'tkazish, xodimlarni o'qitish"),
                subtitle=_(
                    "Kislorod ballonlari va bosim idishlari, qozonlar hamda yuk ko'tarish inshootlarini ruxsatnoma "
                    "asosida tekshiramiz, mehnat muhofazasi bo'yicha o'qitamiz va QR kod bilan tekshiriladigan "
                    "sertifikat beramiz."
                ),
                illustration="inspector-column",
            ),
            "directions": Block(
                _("Yo'nalishlar"),
                _("Ko'rik, sinov va mehnat muhofazasi"),
                _("Har bir yo'nalish bo'yicha davlat ruxsatnomasi yoki tasdiqnomasi bor."),
            ),
            "permits": Block(
                _("Ruxsat hujjatlari"),
                _("Faoliyatimiz rasmiy hujjatlar asosida"),
                _(
                    "Hujjatlar raqami va amal qilish muddati ochiq. Asl nusxasini rasmiy reyestrda tekshirish mumkin."
                ),
            ),
            "process": Block(_("Ish tartibi"), _("Ariza qoldirgandan sertifikatgacha")),
            "verify": Block(
                _("Sertifikat reyestri"),
                _("Sertifikatning haqiqiyligini tekshiring"),
                _(
                    "Sertifikatdagi QR kodni telefon kamerasi bilan skanerlang yoki raqamini kiriting. "
                    "Natija shu saytda ko'rsatiladi."
                ),
                "certificate-qr",
            ),
            "industries": Block(_("Sohalar"), _("Qaysi korxonalar bilan ishlaymiz")),
            "advantages": Block(_("Nega biz"), _("Ishonchli va tez")),
            "groups": Block(
                _("O'qitish"),
                _("Yaqin o'quv guruhlari"),
                _("Bo'sh o'rin bor guruhga yoziling yoki korxonangiz uchun alohida guruh oching."),
            ),
            "testimonials": Block(_("Fikrlar"), _("Mijozlarimiz nima deydi")),
            "faq": Block(_("Savol-javob"), _("Ko'p beriladigan savollar")),
        }
    )
    services = list(Service.objects.active().prefetch_related("permits"))
    features = list(Feature.objects.filter(is_active=True, group__in=["process", "advantage"]))
    context = {
        "blocks": blocks,
        "primary_services": [s for s in services if s.is_primary],
        "other_services": [s for s in services if not s.is_primary],
        "permits": Permit.objects.filter(is_active=True)[:6],
        "process_steps": [f for f in features if f.group == "process"],
        "advantages": [f for f in features if f.group == "advantage"],
        "industries": Industry.objects.filter(is_active=True)[:12],
        "groups": TrainingGroup.objects.upcoming()[:4],
        "testimonials": Testimonial.objects.filter(is_active=True)[:3],
        "faq_items": faq_home_items(),
        "verify_steps": [
            _("Sertifikatdagi QR kodni skanerlang"),
            _("Ochilgan sahifa manzili shu sayt ekanini tekshiring"),
            _("Holatni ko'ring: amal qiladi, muddati o'tgan yoki bekor qilingan"),
        ],
    }
    return render(request, "core/home.html", context)


def _static_page(kind: str) -> StaticPage:
    """Admin'da sahifa hali yaratilmagan bo'lsa bo'sh qoralama qaytaradi (404 emas)."""
    page = StaticPage.objects.filter(kind=kind).first()
    return page or StaticPage(kind=kind, title=StaticPage.Kind(kind).label)


def about(request):
    page = _static_page("about")
    context = {
        "page": page,
        "crumbs": [(page.title, "")],
        "advantages": Feature.objects.filter(is_active=True, group="advantage"),
        "team": Feature.objects.filter(is_active=True, group="team"),
        "guarantees": Feature.objects.filter(is_active=True, group="guarantee"),
        "permits": Permit.objects.filter(is_active=True),
        "primary_services": Service.objects.active().filter(is_primary=True),
        "testimonials": Testimonial.objects.filter(is_active=True)[:6],
    }
    return render(request, "core/about.html", context)


def contacts(request):
    company = SiteSettings.load()
    # Xarita faqat CSP'da ruxsat etilgan manbadan bo'lsa iframe bilan chiqadi, aks holda havola.
    embed = company.map_embed_url
    map_embed = (
        embed if embed and any(embed.startswith(src) for src in settings.MAP_FRAME_SOURCES) else ""
    )
    context = {
        "map_embed": map_embed,
        "faq_items": faq_home_items(4),
        "crumbs": [(_("Kontaktlar"), "")],
    }
    return render(request, "core/contacts.html", context)


def licenses(request):
    permits = Permit.objects.filter(is_active=True).prefetch_related("items", "services")
    return render(
        request, "core/licenses.html", {"permits": permits, "crumbs": [(_("Litsenziyalar"), "")]}
    )


def legal_page(request, kind):
    page = _static_page(kind)
    return render(request, "core/legal.html", {"page": page, "crumbs": [(page.title, "")]})


def styleguide(request):
    """Dizayn tizimi ko'rgazmasi: faqat DEBUG rejimida yoki xodimlar uchun."""
    if not (settings.DEBUG or request.user.is_staff):
        raise PermissionDenied
    page_obj = Paginator(range(200), 10).get_page(request.GET.get("page", 4))
    form = forms.StyleguideForm(request.POST or None)
    if request.method == "POST":
        form.is_valid()
    icons_dir = settings.BASE_DIR / "templates" / "icons"
    context = {
        "styleguide_crumbs": [(_("Dizayn tizimi"), "")],
        "icons": sorted(p.stem for p in icons_dir.glob("*.svg")),
        "page_obj": page_obj,
        "form": form,
        "illustrations": [
            "inspector-column",
            "pressure-vessel",
            "classroom",
            "certificate-qr",
            "factory",
            "team",
            "gauge-dial",
            "boiler",
            "crane",
        ],
        "faq_demo": [
            (
                _("Uskuna qancha vaqtda tekshiriladi?"),
                _("Odatda 1–3 ish kuni. Muddat uskuna turi va hajmiga bog'liq."),
            ),
            (
                _("Sertifikat qancha muddat amal qiladi?"),
                _("Kurs yoki tekshiruv turiga qarab: 12 oydan 36 oygacha."),
            ),
        ],
        "palette": [
            ("paper", "#F5F7FA"),
            ("surface", "#FFFFFF"),
            ("ink", "#16223A"),
            ("muted", "#526073"),
            ("line", "#D6DDE8"),
            ("accent", "#244579"),
            ("accent-soft", "#E7EDF6"),
            ("signal", "#E8A317"),
            ("ok", "#2E7D4F"),
            ("warn", "#9A6408"),
            ("danger", "#B3261E"),
        ],
    }
    return render(request, "core/styleguide.html", context)


@never_cache
def healthz(request):
    """Docker/nginx uchun sog'liq tekshiruvi.

    X-Proxy-Check: HTTPS va mijoz IP'si proksi ortida to'g'ri aniqlanayotganini tekshirish uchun
    (qiymatlar o'zi emas, faqat bor/yo'qligi va turi).
    """
    import ipaddress

    meta = request.META
    try:
        remote_private = ipaddress.ip_address(meta.get("REMOTE_ADDR", "")).is_private
    except ValueError:
        remote_private = None
    response = HttpResponse("ok", content_type="text/plain")
    response["X-Proxy-Check"] = ";".join(
        [
            f"secure={request.is_secure()}",
            f"scheme={meta.get('wsgi.url_scheme')}",
            f"xfp={meta.get('HTTP_X_FORWARDED_PROTO', '-')[:10]}",
            f"https_env={meta.get('HTTPS', '-')[:5]}",
            f"xfs={meta.get('HTTP_X_FORWARDED_SSL', '-')[:5]}",
            f"remote_private={remote_private}",
            f"xff={'HTTP_X_FORWARDED_FOR' in meta}",
            f"xreal={'HTTP_X_REAL_IP' in meta}",
        ]
    )
    return response


@cache_page(60 * 60)
def robots_txt(request):
    """robots.txt: admin, panel va QR yo'naltirish manzillari yopiq, sitemap manzili ko'rsatiladi."""
    if not settings.SEO_ALLOW_INDEXING:
        lines = ["User-agent: *", "Disallow: /"]
    else:
        lines = [
            "User-agent: *",
            f"Disallow: /{settings.ADMIN_URL}",
            "Disallow: /panel/",
            "Disallow: /i18n/",
            "Disallow: /verify/",
            "Disallow: /*/verify/*/",
            "",
            f"Sitemap: {seo.base_url()}{reverse('sitemap')}",
        ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


def ratelimited(request, exception=None):
    """django-ratelimit bloklaganda (RATELIMIT_VIEW) va admin login cheklovida."""
    if getattr(request, "htmx", False):
        # HTMX formasi (ariza, kalkulyator): butun sahifa emas, forma o'rnida qisqa xabar.
        return render(request, "partials/ratelimited.html", status=429)
    return render(request, "429.html", status=429)
