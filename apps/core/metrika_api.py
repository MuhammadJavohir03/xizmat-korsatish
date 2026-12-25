"""Yandex Metrika hisobotlari admin bosh sahifasi uchun (Reporting API, faqat o'qish).

Kalit: .env da YANDEX_METRIKA_TOKEN (oauth.yandex.ru, huquq metrika:read). Hisoblagich raqami:
admin -> Sayt sozlamalari -> Statistika. Javob 30 daqiqa keshlanadi; xato bo'lsa None (sahifa
"ulanmagan" yozuvini ko'rsatadi). Token xato matnlariga va logga tushmaydi.
"""

import datetime as dt
import logging

import httpx
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from .models import SiteSettings

logger = logging.getLogger(__name__)

API = "https://api-metrika.yandex.net"
TIMEOUT = 8.0
CACHE_SECONDS = 30 * 60
DAYS = 30
LEAD_GOAL = "lead"


class MetrikaError(Exception):
    pass


def token() -> str:
    return getattr(settings, "YANDEX_METRIKA_TOKEN", "")


def token_hint() -> str:
    """Xatoni tushunish uchun: tokenning boshi va uzunligi (tokenning o'zi ko'rsatilmaydi)."""
    value = token()
    return f"{value[:4]}…{value[-4:]} ({len(value)})" if len(value) > 12 else ""


def counter_id() -> str:
    return SiteSettings.load().yandex_metrika_id


def configured() -> bool:
    return bool(token() and counter_id())


def _get(path: str, **params) -> dict:
    try:
        response = httpx.get(
            f"{API}{path}",
            params=params,
            headers={"Authorization": f"OAuth {token()}"},
            timeout=TIMEOUT,
        )
    except httpx.HTTPError as exc:
        raise MetrikaError(type(exc).__name__) from None
    if response.status_code != 200:
        try:
            message = response.json().get("message", "")
        except ValueError:
            message = ""
        raise MetrikaError(f"{response.status_code}: {message[:200]}")
    return response.json()


def lead_goal_id(counter: str) -> int | None:
    """ "lead" identifikatorli JavaScript-maqsad (Metrika'da qo'lda qo'shilgan)."""
    data = _get(f"/management/v1/counter/{counter}/goals")
    for goal in data.get("goals", []):
        for condition in goal.get("conditions", []):
            if condition.get("url") == LEAD_GOAL:
                return goal["id"]
    return None


def _rows(data: dict, limit: int = 8) -> list[dict]:
    rows = []
    for row in data.get("data", [])[:limit]:
        dims = row.get("dimensions") or [{}]
        rows.append(
            {
                "name": dims[0].get("name") or "—",
                "values": [int(round(v or 0)) for v in row.get("metrics", [])],
            }
        )
    return rows


def _change(current: int, previous: int) -> int | None:
    if not previous:
        return None
    return round((current - previous) * 100 / previous)


def fetch(today: dt.date | None = None) -> dict:
    counter = counter_id()
    today = today or timezone.localdate()
    goal = lead_goal_id(counter)
    visit_metrics = "ym:s:visits" + (f",ym:s:goal{goal}reaches" if goal else "")
    base = {"ids": counter, "accuracy": "full", "lang": "ru"}

    # 60 kun: oxirgi 30 kun va undan oldingi 30 kun bilan solishtirish uchun
    series = _get(
        "/stat/v1/data/bytime",
        metrics=visit_metrics,
        date1=(today - dt.timedelta(days=2 * DAYS - 1)).isoformat(),
        date2=today.isoformat(),
        group="day",
        **base,
    )
    totals = (series.get("data") or [{}])[0].get("metrics") or [[]]
    visits = [int(v or 0) for v in totals[0]] if totals else []
    leads = [int(v or 0) for v in totals[1]] if goal and len(totals) > 1 else []
    visits = ([0] * (2 * DAYS) + visits)[-2 * DAYS :]
    leads = ([0] * (2 * DAYS) + leads)[-2 * DAYS :] if goal else []

    def window(values, days, offset=0):
        end = len(values) - offset
        return sum(values[end - days : end]) if values else 0

    period = {
        "date1": (today - dt.timedelta(days=DAYS - 1)).isoformat(),
        "date2": today.isoformat(),
    }
    sources = _get(
        "/stat/v1/data",
        metrics=visit_metrics,
        dimensions="ym:s:lastTrafficSource",
        sort="-ym:s:visits",
        limit=8,
        **period,
        **base,
    )
    pages = _get(
        "/stat/v1/data",
        metrics="ym:pv:pageviews",
        dimensions="ym:pv:URLPath",
        sort="-ym:pv:pageviews",
        limit=8,
        **period,
        **base,
    )
    regions = _get(
        "/stat/v1/data",
        metrics=visit_metrics,
        dimensions="ym:s:regionCity",
        sort="-ym:s:visits",
        limit=8,
        **period,
        **base,
    )
    devices = _get(
        "/stat/v1/data",
        metrics="ym:s:visits",
        dimensions="ym:s:deviceCategory",
        sort="-ym:s:visits",
        **period,
        **base,
    )

    last30 = visits[-DAYS:]
    days = [today - dt.timedelta(days=DAYS - 1 - i) for i in range(DAYS)]
    peak = max(last30) if last30 else 0
    device_rows = _rows(devices)
    device_total = sum(r["values"][0] for r in device_rows) or 1
    return {
        "counter": counter,
        "has_goal": bool(goal),
        "cards": [
            {
                "label": "today",
                "visits": visits[-1] if visits else 0,
                "leads": leads[-1] if leads else None,
                "change": None,
            },
            {
                "label": "week",
                "visits": window(visits, 7),
                "leads": window(leads, 7) if goal else None,
                "change": _change(window(visits, 7), window(visits, 7, 7)),
            },
            {
                "label": "month",
                "visits": window(visits, DAYS),
                "leads": window(leads, DAYS) if goal else None,
                "change": _change(window(visits, DAYS), window(visits, DAYS, DAYS)),
            },
        ],
        "conversion": (
            round(window(leads, DAYS) * 100 / window(visits, DAYS), 1)
            if goal and window(visits, DAYS)
            else None
        ),
        "chart": [
            {
                "date": day,
                "visits": value,
                "height": round(value * 100 / peak) if peak else 0,
            }
            for day, value in zip(days, last30, strict=True)
        ],
        "chart_peak": peak,
        "sources": _rows(sources),
        "pages": _rows(pages),
        "regions": _rows(regions),
        "devices": [
            {**r, "share": round(r["values"][0] * 100 / device_total)} for r in device_rows
        ],
        "fetched_at": timezone.now(),
    }


def summary(refresh: bool = False) -> dict | None:
    if not configured():
        return None
    key = f"core:metrika:summary:{counter_id()}"
    if not refresh:
        cached = cache.get(key)
        if cached is not None:
            return cached
    try:
        data = fetch()
    except (MetrikaError, KeyError, ValueError, TypeError) as exc:
        logger.warning("Yandex Metrika hisobotini olib bo'lmadi: %s", exc)
        error = {"error": str(exc), "fetched_at": timezone.now()}
        cache.set(key, error, 5 * 60)  # xato bo'lsa Yandex'ga har sahifada urilmaymiz
        return error
    cache.set(key, data, CACHE_SECONDS)
    return data
