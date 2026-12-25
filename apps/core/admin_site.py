from django.conf import settings
from django_ratelimit.core import is_ratelimited
from unfold.sites import UnfoldAdminSite

from .views import ratelimited


class SiteAdmin(UnfoldAdminSite):
    """Unfold admin sayti, login formasiga IP bo'yicha cheklov qo'yilgan."""

    def login(self, request, extra_context=None):
        if request.method == "POST" and is_ratelimited(
            request,
            group="admin-login",
            key="ip",
            rate=settings.ADMIN_LOGIN_RATELIMIT,
            method="POST",
            increment=True,
        ):
            return ratelimited(request)
        # Ko'p IP'dan bitta login'ga parol terish (taqsimlangan hujum): login bo'yicha ham cheklov.
        if request.method == "POST" and is_ratelimited(
            request,
            group="admin-login-user",
            key=lambda group, req: (req.POST.get("username") or "").strip().casefold()[:150],
            rate=settings.ADMIN_LOGIN_USER_RATELIMIT,
            method="POST",
            increment=True,
        ):
            return ratelimited(request)
        return super().login(request, extra_context)
