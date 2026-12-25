"""Telegram webhook: Telegram har yangi xabarni shu manzilga POST qiladi.

Faqat to'g'ri maxfiy sarlavha (X-Telegram-Bot-Api-Secret-Token) bilan kelgan so'rov qabul qilinadi.
Javob doim tez va 200: xato bo'lsa ham Telegram bir xil xabarni qayta-qayta yubormasligi uchun.
"""

import hmac
import json
import logging

from django.core.cache import cache
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import api, handlers

logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def webhook(request):
    if not api.configured():
        return HttpResponse(status=404)
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not hmac.compare_digest(secret, api.webhook_secret()):
        return HttpResponseForbidden()
    try:
        update = json.loads(request.body)
    except ValueError:
        return HttpResponse(status=400)
    if not isinstance(update, dict):
        return HttpResponse(status=400)
    update_id = update.get("update_id")
    # Telegram javobni kutolmasa xabarni qayta yuboradi: bir xabarga ikki marta javob bermaymiz.
    if update_id is not None and not cache.add(f"bot:update:{update_id}", 1, 24 * 60 * 60):
        return JsonResponse({"ok": True})
    try:
        handlers.handle_update(update)
    except Exception:
        logger.exception("Telegram xabarini qayta ishlashda xato (update_id=%s)", update_id)
    return JsonResponse({"ok": True})
