"""Admin panelda faolsizlik bo'yicha avtomatik chiqish (auto-logout).

Ikki qatlam:
1. Brauzer (static/js/admin-idle.js): sichqoncha, klaviatura, skroll, teginish kuzatiladi.
   ADMIN_IDLE_TIMEOUT (5 daqiqa) davomida hech narsa bo'lmasa sahifa o'zi chiqib ketadi,
   oxirgi daqiqada ogohlantirish chiqadi. Bir nechta tab bir-biri bilan localStorage orqali
   kelishadi: bitta tabda ishlansa, qolganlari ham "faol" hisoblanadi.
2. Server (shu middleware): admin'ga kelgan har so'rov sessiyaga vaqt yozadi. Brauzer yopilgan,
   JS o'chirilgan yoki kompyuter uxlab qolgan bo'lsa ham, keyingi so'rovda muddat tekshiriladi.
   Server brauzerdan ADMIN_IDLE_GRACE soniya kechroq chiqaradi: faol foydalanuvchining
   so'rovi "ping" kechikkani uchun chiqarib yuborilmasin.

Faqat admin manzillari (ADMIN_URL) uchun ishlaydi, ommaviy saytga ta'sir qilmaydi.
"""

import time
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponse
from django.templatetags.static import static
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

SESSION_KEY = "admin_last_activity"
# Har so'rovda sessiyani yozmaslik uchun: vaqt shuncha soniyadan eskirgandagina yangilanadi.
WRITE_EVERY = 15


def _timeout() -> int:
    return int(getattr(settings, "ADMIN_IDLE_TIMEOUT", 0) or 0)


def _expired_message(request) -> None:
    minutes = max(1, round(_timeout() / 60))
    messages.warning(
        request,
        _("%(minutes)s daqiqa faolsizlik sababli tizimdan chiqdingiz. Qaytadan kiring.")
        % {"minutes": minutes},
    )


class AdminIdleLogoutMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        timeout = _timeout()
        if timeout and request.path.startswith("/" + settings.ADMIN_URL):
            response = self._check(request, timeout)
            if response is not None:
                return response
        return self.get_response(request)

    def _check(self, request, timeout):
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return None
        now = int(time.time())
        last = request.session.get(SESSION_KEY)
        if isinstance(last, int) and now - last > timeout + settings.ADMIN_IDLE_GRACE:
            logout(request)
            _expired_message(request)
            if request.path == reverse("admin_idle_ping") or request.headers.get("HX-Request"):
                return HttpResponse(status=401)
            return redirect_to_login(request.get_full_path(), reverse("admin:login"))
        if not isinstance(last, int) or now - last >= WRITE_EVERY:
            request.session[SESSION_KEY] = now
        return None


@never_cache
def ping(request):
    """Brauzer foydalanuvchi faol ekanini bildiradi. Vaqtni middleware yozadi, bu yer javob beradi."""
    if not request.user.is_authenticated:
        return HttpResponse(status=401)
    return HttpResponse(status=204)


@never_cache
@require_POST
def idle_logout(request):
    """Brauzer 5 daqiqa faolsizlikni sezganda shu yerga POST qiladi (CSRF bilan)."""
    if request.user.is_authenticated:
        logout(request)
        _expired_message(request)
    return HttpResponse(status=204)


def script_url(request) -> str:
    """UNFOLD["SCRIPTS"] uchun: sozlamalar skriptga URL parametrlari orqali beriladi."""
    url = static("js/admin-idle.js")
    timeout = _timeout()
    user = getattr(request, "user", None)
    if not timeout or user is None or not user.is_authenticated:
        return url  # login sahifasi: skript hech narsa qilmaydi
    params = {
        "t": timeout,
        "ping": reverse("admin_idle_ping"),
        "out": reverse("admin_idle_logout"),
        "login": reverse("admin:login"),
    }
    return f"{url}?{urlencode(params)}"
