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
        return super().login(request, extra_context)
