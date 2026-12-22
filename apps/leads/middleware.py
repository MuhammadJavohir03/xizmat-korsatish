"""UTM belgilarini eslab qoladi: mijoz reklamadan kelib, bir necha sahifadan keyin ariza qoldirsa ham manba yo'qolmaydi.

Faqat utm_* parametrli GET so'rovda sessiyaga yoziladi (oxirgi tashrif ustun). Sessiya cookie'si
faqat shunda yaratiladi: oddiy tashrif buyuruvchiga cookie qo'yilmaydi.
"""

UTM_FIELDS = ("utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content")
UTM_SESSION_KEY = "lead_utm"


class UTMMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "GET" and hasattr(request, "session"):
            utm = {k: request.GET[k][:120] for k in UTM_FIELDS if request.GET.get(k)}
            if utm:
                request.session[UTM_SESSION_KEY] = utm
        return self.get_response(request)
