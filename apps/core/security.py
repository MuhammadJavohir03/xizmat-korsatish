"""Qo'shimcha xavfsizlik sarlavhalari.

- Cookie o'rnatgan (CSRF, sessiya) yoki kirgan foydalanuvchiga qaytgan javob umumiy keshga
  (hostingdagi nginx/Engintron) tushmasin: aks holda hamma tashrif buyuruvchi bir xil CSRF
  kalitini oladi va CSRF himoyasi ishlamaydi.
- Permissions-Policy: sayt kamera, mikrofon, joylashuv va to'lov API'larini ishlatmaydi.
"""

from django.conf import settings
from django.utils.cache import patch_cache_control, patch_vary_headers

PERMISSIONS_POLICY = (
    "camera=(), microphone=(), geolocation=(), payment=(), usb=(), serial=(), bluetooth=(), "
    "magnetometer=(), gyroscope=(), accelerometer=(), interest-cohort=()"
)


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        user = getattr(request, "user", None)
        if response.cookies or (user is not None and user.is_authenticated):
            patch_cache_control(response, private=True, no_cache=True)
            patch_vary_headers(response, ("Cookie",))
        response.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        if request.path.startswith(f"/{settings.ADMIN_URL}") or request.path.startswith("/panel/"):
            response["X-Robots-Tag"] = "noindex, nofollow"
        return response
