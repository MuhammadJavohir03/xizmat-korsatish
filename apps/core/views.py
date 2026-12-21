from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache

from . import forms


def home(request):
    # b) bosqichi: dizayn namunasi. To'liq bosh sahifa (bloklar admin'dan) c) bosqichida.
    context = {
        "hero_points": [
            _("Kolonna, bosim idishi, qozon va kompressorlar"),
            _("Mehnat muhofazasi va sanoat xavfsizligi kurslari"),
            _("Har bir sertifikat reyestrda va QR kod bilan"),
            _("O'zbekistonning barcha hududlarida"),
        ],
        "stats": [
            ("15", "+", _("yillik tajriba")),
            ("2 400", "+", _("tekshirilgan uskuna")),
            ("9 800", "+", _("o'qitilgan xodim")),
            ("14", "", _("hududda ishlaymiz")),
        ],
        "directions": [
            {
                "title": _("Uskunalarni texnik tekshirish"),
                "text": _(
                    "Kolonnalar, bosim idishlari, qozonlar, kompressorlar va quvurlar: ko'rik, o'lchovlar, sinovlar va dalolatnoma."
                ),
                "illustration": "pressure-vessel",
            },
            {
                "title": _("Xodimlarni o'qitish"),
                "text": _(
                    "Mehnat muhofazasi, sanoat va yong'in xavfsizligi kurslari: oflayn va onlayn guruhlar, imtihon bilan."
                ),
                "illustration": "classroom",
            },
            {
                "title": _("Sertifikat berish"),
                "text": _(
                    "O'qishni tugatgan xodimga va tekshiruvdan o'tgan uskunaga: reyestr raqami va QR kod bilan."
                ),
                "illustration": "certificate-qr",
            },
        ],
        "verify_steps": [
            _("Sertifikatdagi QR kodni skanerlang"),
            _("Ochilgan sahifa manzili shu sayt ekanini tekshiring"),
            _("Holatni ko'ring: amal qiladi, muddati o'tgan yoki bekor qilingan"),
        ],
    }
    return render(request, "core/home.html", context)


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
            ("paper", "#F6F5F1"),
            ("surface", "#FFFFFF"),
            ("ink", "#1F2A30"),
            ("muted", "#56626A"),
            ("line", "#D9D6CE"),
            ("accent", "#2F6F6A"),
            ("accent-soft", "#E4EEEC"),
            ("signal", "#E8A317"),
            ("ok", "#2E7D4F"),
            ("warn", "#9A6408"),
            ("danger", "#B3261E"),
        ],
    }
    return render(request, "core/styleguide.html", context)


@never_cache
def healthz(request):
    """Docker/nginx uchun sog'liq tekshiruvi."""
    return HttpResponse("ok", content_type="text/plain")


def ratelimited(request, exception=None):
    """django-ratelimit bloklaganda (RATELIMIT_VIEW) va admin login cheklovida."""
    return render(request, "429.html", status=429)
