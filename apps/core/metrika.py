"""Yandex Metrika tekshiruv rejimi uchun CSP yumshatish.

Metrika'dagi "Проверить счётчик" saytni ?_ym_status-check=<id> (yoki ?_ym_debug=1) bilan ochadi va
natijani inline uslubli oynada ko'rsatadi. Bizning CSP inline uslubni to'sadi, shuning uchun faqat
shu parametrli so'rovlarda style-src'ga 'unsafe-inline' qo'shiladi. Skriptlar qoidasi o'zgarmaydi.
"""

YM_CHECK_PARAMS = ("_ym_status-check", "_ym_debug", "_ym_playback")
YANDEX_STATIC = "https://yastatic.net"


class MetrikaCheckMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.method == "GET" and any(p in request.GET for p in YM_CHECK_PARAMS):
            response._csp_update = {
                "style-src": ["'unsafe-inline'", YANDEX_STATIC],
                "img-src": [YANDEX_STATIC],
            }
        return response
