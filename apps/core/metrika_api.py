"""Yandex Metrika hisobotlari admin'dagi "Sayt statistikasi" sahifasi uchun (Reporting API, o'qish).

Kalit: .env da YANDEX_METRIKA_TOKEN (oauth.yandex.ru, huquq metrika:read). Hisoblagich raqami:
admin -> Sayt sozlamalari -> Statistika. Hisobot davr bo'yicha 30 daqiqa keshlanadi. Har bo'lim
alohida so'rov: bittasi xato bersa qolganlari ko'rinadi. Token xato matnlariga va logga tushmaydi.
"""

import datetime as dt
import logging
import re
from concurrent.futures import ThreadPoolExecutor

import httpx
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import SiteSettings

logger = logging.getLogger(__name__)

API = "https://api-metrika.yandex.net"
TIMEOUT = 10.0
CACHE_SECONDS = 30 * 60
ERROR_CACHE_SECONDS = 5 * 60
PARALLEL = 3  # Metrika: bir foydalanuvchidan 3 tadan ortiq parallel so'rov yo'q
LEAD_GOAL = "lead"
LIST_LIMIT = 10
MAX_GOALS = 9  # bitta so'rovda 20 tagacha metrika: har maqsadga 2 ta

PERIODS = {
    "today": (_("Bugun"), 0, 0),
    "yesterday": (_("Kecha"), 1, 1),
    "7": (_("7 kun"), 6, 0),
    "30": (_("30 kun"), 29, 0),
    "90": (_("90 kun"), 89, 0),
    "365": (_("1 yil"), 364, 0),
}
DEFAULT_PERIOD = "30"

TOTAL_METRICS = [
    ("visits", "ym:s:visits"),
    ("users", "ym:s:users"),
    ("pageviews", "ym:s:pageviews"),
    ("bounce", "ym:s:bounceRate"),
    ("depth", "ym:s:pageDepth"),
    ("duration", "ym:s:avgVisitDurationSeconds"),
    ("new", "ym:s:percentNewVisitors"),
]

# (kalit, sarlavha, o'lchov, guruh). Hamma ro'yxat: tashriflar (+ "lead" bo'lsa arizalar).
LISTS = [
    ("sources", _("Trafik manbalari"), "ym:s:lastTrafficSource", "sources"),
    ("engines", _("Qidiruv tizimlari"), "ym:s:lastSearchEngine", "sources"),
    ("phrases", _("Qidiruv so'zlari"), "ym:s:lastSearchPhrase", "sources"),
    ("sites", _("Qaysi saytlardan o'tishdi"), "ym:s:lastReferalSource", "sources"),
    ("social", _("Ijtimoiy tarmoqlar"), "ym:s:lastSocialNetwork", "sources"),
    ("messengers", _("Messenjerlar"), "ym:s:lastMessenger", "sources"),
    ("utm_source", _("UTM manba (reklama)"), "ym:s:lastUTMSource", "sources"),
    ("utm_campaign", _("UTM kampaniya"), "ym:s:lastUTMCampaign", "sources"),
    ("countries", _("Davlatlar"), "ym:s:regionCountry", "geo"),
    ("areas", _("Viloyatlar"), "ym:s:regionArea", "geo"),
    ("cities", _("Shaharlar"), "ym:s:regionCity", "geo"),
    ("gender", _("Jinsi"), "ym:s:gender", "audience"),
    ("age", _("Yoshi"), "ym:s:ageInterval", "audience"),
    ("devices", _("Qurilma turi"), "ym:s:deviceCategory", "tech"),
    ("os", _("Operatsion tizim"), "ym:s:operatingSystemRoot", "tech"),
    ("browsers", _("Brauzer"), "ym:s:browser", "tech"),
    ("entry", _("Kirish sahifalari"), "ym:s:startURLPath", "content"),
    ("exit", _("Chiqish sahifalari"), "ym:s:endURLPath", "content"),
]
PAGEVIEW_LISTS = [
    ("pages", _("Ko'p ko'rilgan sahifalar"), "ym:pv:URLPath", "content"),
    ("titles", _("Sahifa sarlavhalari"), "ym:pv:title", "content"),
]
PAGEVIEW_KEYS = {key for key, *_rest in PAGEVIEW_LISTS}
GROUPS = [
    ("sources", _("Qayerdan kelishdi")),
    ("geo", _("Geografiya")),
    ("audience", _("Auditoriya")),
    ("tech", _("Qurilmalar va texnika")),
    ("content", _("Sahifalar")),
]


class MetrikaError(Exception):
    pass


def token() -> str:
    return getattr(settings, "YANDEX_METRIKA_TOKEN", "")


def token_hint() -> str:
    """Xatoni tushunish uchun: tokenning boshi, oxiri va uzunligi (tokenning o'zi ko'rsatilmaydi)."""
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


def goals(counter: str) -> list[dict]:
    data = _get(f"/management/v1/counter/{counter}/goals")
    result = []
    for goal in data.get("goals", []):
        urls = [c.get("url") for c in goal.get("conditions", [])]
        result.append(
            {"id": goal["id"], "name": goal.get("name") or "—", "lead": LEAD_GOAL in urls}
        )
    result.sort(key=lambda g: not g["lead"])  # "lead" birinchi
    return result[:MAX_GOALS]


def period_dates(key: str, today: dt.date) -> tuple[dt.date, dt.date, dt.date, dt.date]:
    """(boshi, oxiri, oldingi davr boshi, oldingi davr oxiri)."""
    _label, start_back, end_back = PERIODS.get(key, PERIODS[DEFAULT_PERIOD])
    date2 = today - dt.timedelta(days=end_back)
    date1 = today - dt.timedelta(days=start_back)
    length = (date2 - date1).days + 1
    return date1, date2, date1 - dt.timedelta(days=length), date1 - dt.timedelta(days=1)


def _rows(data: dict, total: float) -> list[dict]:
    rows = []
    for row in data.get("data", [])[:LIST_LIMIT]:
        dims = row.get("dimensions") or [{}]
        values = [v or 0 for v in row.get("metrics", [])]
        first = values[0] if values else 0
        rows.append(
            {
                "name": dims[0].get("name") or str(_("(aniqlanmagan)")),
                "value": int(round(first)),
                "leads": int(round(values[1])) if len(values) > 1 else None,
                "share": round(first * 100 / total) if total else 0,
            }
        )
    return rows


def _change(current, previous):
    if not previous:
        return None
    return round((current - previous) * 100 / previous)


def _duration(seconds: float) -> str:
    seconds = int(round(seconds or 0))
    return f"{seconds // 60}:{seconds % 60:02d}"


def _first_metric(row) -> int:
    return int((row.get("metrics") or [0])[0] or 0)


def build(period: str = DEFAULT_PERIOD, today: dt.date | None = None) -> dict:
    counter = counter_id()
    today = today or timezone.localdate()
    date1, date2, prev1, prev2 = period_dates(period, today)
    base = {"ids": counter, "accuracy": "full", "lang": "ru"}
    span = {"date1": date1.isoformat(), "date2": date2.isoformat()}

    goal_list = goals(counter)  # token xato bo'lsa shu yerda MetrikaError: butun sahifa xabari
    lead = next((g for g in goal_list if g["lead"]), None)
    lead_metric = f",ym:s:goal{lead['id']}reaches" if lead else ""
    total_metrics = ",".join(m for _k, m in TOTAL_METRICS)
    hourly = date1 == date2

    jobs = {
        "totals": ("/stat/v1/data", {"metrics": total_metrics, **span}),
        "previous": (
            "/stat/v1/data",
            {"metrics": total_metrics, "date1": prev1.isoformat(), "date2": prev2.isoformat()},
        ),
        "series": (
            "/stat/v1/data/bytime",
            {
                "metrics": "ym:s:visits,ym:s:users" + lead_metric,
                "group": "hour" if hourly else "day",
                **span,
            },
        ),
        "hours": (
            "/stat/v1/data",
            {"metrics": "ym:s:visits", "dimensions": "ym:s:hour", "sort": "ym:s:hour", **span},
        ),
        "weekdays": (
            "/stat/v1/data",
            {
                "metrics": "ym:s:visits",
                "dimensions": "ym:s:dayOfWeek",
                "sort": "ym:s:dayOfWeek",
                **span,
            },
        ),
    }
    if goal_list:
        metrics = []
        for goal in goal_list:
            metrics += [f"ym:s:goal{goal['id']}reaches", f"ym:s:goal{goal['id']}conversionRate"]
        jobs["goals"] = ("/stat/v1/data", {"metrics": ",".join(metrics), **span})
    for key, _title, dimension, _group in LISTS:
        jobs[key] = (
            "/stat/v1/data",
            {
                "metrics": "ym:s:visits" + lead_metric,
                "dimensions": dimension,
                "sort": "-ym:s:visits",
                "limit": LIST_LIMIT,
                **span,
            },
        )
    for key, _title, dimension, _group in PAGEVIEW_LISTS:
        jobs[key] = (
            "/stat/v1/data",
            {
                "metrics": "ym:pv:pageviews",
                "dimensions": dimension,
                "sort": "-ym:pv:pageviews",
                "limit": LIST_LIMIT,
                **span,
            },
        )

    def run(item):
        key, (path, params) = item
        try:
            return key, _get(path, **params, **base)
        except MetrikaError as exc:
            logger.warning("Metrika %s: %s", key, exc)
            return key, None

    with ThreadPoolExecutor(max_workers=PARALLEL) as pool:
        raw = dict(pool.map(run, jobs.items()))

    def totals_of(data):
        values = (data or {}).get("totals") or []
        return {
            k: (values[i] if i < len(values) else 0) or 0 for i, (k, _m) in enumerate(TOTAL_METRICS)
        }

    current, previous = totals_of(raw.get("totals")), totals_of(raw.get("previous"))
    cards = [
        ("visits", _("Tashriflar"), int(current["visits"]), True),
        ("users", _("Foydalanuvchilar"), int(current["users"]), True),
        ("pageviews", _("Sahifa ko'rishlar"), int(current["pageviews"]), True),
        ("bounce", _("Rad etishlar"), f"{current['bounce']:.1f}%", False),
        ("depth", _("Ko'rish chuqurligi"), f"{current['depth']:.2f}", True),
        ("duration", _("O'rtacha vaqt"), _duration(current["duration"]), True),
        ("new", _("Yangi tashrif buyuruvchilar"), f"{current['new']:.1f}%", None),
    ]
    totals = [
        {
            "key": key,
            "label": label,
            "value": value,
            "change": _change(current[key], previous[key]),
            "good_up": good_up,
        }
        for key, label, value, good_up in cards
    ]

    series = raw.get("series") or {}
    metric_rows = ((series.get("data") or [{}])[0].get("metrics")) or []
    stamps = series.get("time_intervals") or []
    visits = [int(v or 0) for v in (metric_rows[0] if metric_rows else [])]
    users = [int(v or 0) for v in (metric_rows[1] if len(metric_rows) > 1 else [])]
    leads = [int(v or 0) for v in (metric_rows[2] if lead and len(metric_rows) > 2 else [])]
    peak = max(visits) if visits else 0
    chart = []
    for i, value in enumerate(visits):
        stamp = stamps[i][0] if i < len(stamps) else ""
        chart.append(
            {
                "label": stamp[11:16] if hourly else f"{stamp[8:10]}.{stamp[5:7]}",
                "visits": value,
                "users": users[i] if i < len(users) else 0,
                "leads": leads[i] if i < len(leads) else 0,
                "height": round(value * 100 / peak) if peak else 0,
            }
        )

    hours_map = {}
    for row in ((raw.get("hours") or {}).get("data")) or []:
        dim = (row.get("dimensions") or [{}])[0]
        digits = re.match(r"\d+", str(dim.get("id") or dim.get("name") or ""))
        if digits:
            hours_map[int(digits.group())] = _first_metric(row)
    hour_values = [hours_map.get(h, 0) for h in range(24)]
    hour_peak = max(hour_values) or 1
    hours = [
        {"label": f"{h:02d}", "value": v, "height": round(v * 100 / hour_peak)}
        for h, v in enumerate(hour_values)
    ]
    weekday_rows = ((raw.get("weekdays") or {}).get("data")) or []
    weekday_peak = max((_first_metric(r) for r in weekday_rows), default=0) or 1
    weekdays = [
        {
            "label": (r.get("dimensions") or [{}])[0].get("name") or "—",
            "value": _first_metric(r),
            "height": round(_first_metric(r) * 100 / weekday_peak),
        }
        for r in weekday_rows
    ]

    goal_rows = []
    goal_values = ((raw.get("goals") or {}).get("totals")) or []
    for i, goal in enumerate(goal_list):
        if 2 * i + 1 < len(goal_values):
            goal_rows.append(
                {
                    **goal,
                    "reaches": int(goal_values[2 * i] or 0),
                    "conversion": round(goal_values[2 * i + 1] or 0, 2),
                }
            )

    visits_total = current["visits"] or 0
    pageviews_total = current["pageviews"] or 0
    sections = []
    for group, group_title in GROUPS:
        boxes = []
        for key, title, _dimension, item_group in LISTS + PAGEVIEW_LISTS:
            if item_group != group:
                continue
            is_pv = key in PAGEVIEW_KEYS
            data = raw.get(key)
            boxes.append(
                {
                    "key": key,
                    "title": title,
                    "rows": _rows(data, pageviews_total if is_pv else visits_total) if data else [],
                    "failed": data is None,
                    "with_leads": bool(lead) and not is_pv,
                }
            )
        sections.append({"key": group, "title": group_title, "boxes": boxes})

    return {
        "counter": counter,
        "period": period,
        "date1": date1,
        "date2": date2,
        "lead": lead,
        "lead_total": sum(leads),
        "conversion": round(sum(leads) * 100 / visits_total, 2) if lead and visits_total else None,
        "totals": totals,
        "chart": chart,
        "chart_peak": peak,
        "hourly": hourly,
        "hours": hours,
        "weekdays": weekdays,
        "goals": goal_rows,
        "sections": sections,
        "failed": sorted(k for k, v in raw.items() if v is None),
        "fetched_at": timezone.now(),
    }


def report(period: str = DEFAULT_PERIOD, refresh: bool = False) -> dict | None:
    if not configured():
        return None
    if period not in PERIODS:
        period = DEFAULT_PERIOD
    key = f"core:metrika:report:{counter_id()}:{period}:{timezone.localdate().isoformat()}"
    if not refresh:
        cached = cache.get(key)
        if cached is not None:
            return cached
    try:
        data = build(period)
    except (MetrikaError, KeyError, ValueError, TypeError) as exc:
        logger.warning("Yandex Metrika hisobotini olib bo'lmadi: %s", exc)
        error = {"error": str(exc), "fetched_at": timezone.now(), "period": period}
        cache.set(key, error, ERROR_CACHE_SECONDS)
        return error
    cache.set(key, data, CACHE_SECONDS)
    return data
