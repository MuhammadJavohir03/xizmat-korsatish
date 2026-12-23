"""Saytning bitta faylli demo nusxasi: serversiz, brauzerda ochiladi (ko'rib chiqish uchun).

    python scripts/build_demo_html.py                 # → dist/barkamol-demo.html
    python scripts/build_demo_html.py boshqa/joy.html

Ish tartibi:
1. Vaqtinchalik SQLite bazada migratsiya va `seed_demo --demo` (+ to'xtatilgan va bekor qilingan
   namuna sertifikatlar). Ishchi baza (db.sqlite3), media va private papkalarga tegilmaydi.
2. /uz/, /oz/, /ru/ dan boshlab hamma ichki havolalar test client bilan ochiladi (crawl).
3. Har sahifaning <body> qismi gzip + base64 bilan faylga joylanadi. CSS, JS, shriftlar va
   illyustratsiyalar ham fayl ichida. Serverli qismlar (ariza, kalkulyator, sertifikat tekshirish,
   qidiruv, til almashtirish) scripts/demo/runtime.js da brauzerning o'zida bajariladi.
"""

import base64
import gzip
import json
import os
import re
import sys
import tempfile
from html import unescape
from io import StringIO
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TMP = Path(tempfile.mkdtemp(prefix="barkamol-demo-"))
os.environ.update(
    {
        "DJANGO_SETTINGS_MODULE": "config.settings.dev",
        "DEBUG": "True",
        "DATABASE_URL": f"sqlite:///{(TMP / 'demo.sqlite3').as_posix()}",
        "CACHE_URL": "locmemcache://",
        "MEDIA_ROOT": str(TMP / "media"),
        "PRIVATE_MEDIA_ROOT": str(TMP / "private"),
        "SITE_DOMAIN": "example.uz",
        "SITE_SCHEME": "https",
        "PDF_ENGINE": "dummy",
        "TELEGRAM_BOT_TOKEN": "",
        "EMAIL_URL": "consolemail://",
    }
)
# Kalitlar .env da bo'lmasa ham ishlasin (demo bazada shifrlanadigan ma'lumot yo'q)
for key in ("FIELD_ENCRYPTION_KEY", "PII_HMAC_KEY", "IP_HASH_KEY"):
    os.environ.setdefault(key, base64.urlsafe_b64encode(os.urandom(32)).decode())

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.test import Client  # noqa: E402
from django.urls import reverse, translate_url  # noqa: E402
from django.utils import formats, translation  # noqa: E402
from django.utils.translation import gettext as _  # noqa: E402

LANGS = [code for code, _name in settings.LANGUAGES]
HREFLANG_TO_LANG = {v: k for k, v in settings.HREFLANG.items()}
STATIC = ROOT / "static"
ADMIN_PREFIX = re.escape(settings.ADMIN_URL.strip("/"))
SKIP = re.compile(rf"/(?:pdf|rasm)/$|^/({ADMIN_PREFIX}|i18n|panel|static|media)/")


def seed():
    call_command("migrate", verbosity=0)
    call_command("seed_demo", demo=True, stdout=StringIO())
    extra_certificates()


def extra_certificates():
    """Tekshirish sahifasida hamma holatlar ko'rinsin: to'xtatilgan va bekor qilingan namunalar."""
    from apps.certificates import services
    from apps.certificates.models import Certificate
    from apps.registry.models import Organization, Person, TrainingParticipation
    from apps.training.models import TrainingGroup

    group = TrainingGroup.objects.filter(code__startswith="DEMO-").order_by("code").first()
    organization = Organization.objects.get(inn="000000000")
    for last_name, status, reason in [
        ("Toxtatilgan", Certificate.Status.SUSPENDED, "Namuna: tekshiruv davomida to'xtatilgan"),
        ("Bekorqilingan", Certificate.Status.REVOKED, "Namuna: xato ma'lumot bilan berilgan"),
    ]:
        person = Person.objects.create(
            last_name=last_name, first_name="Namuna", organization=organization
        )
        participation = TrainingParticipation.objects.create(
            group=group, person=person, exam_score=85, passed=True
        )
        cert = services.issue(services.create_training_draft(participation), render=False)
        services.change_status(cert, status, reason)


def clean_url(url: str) -> str | None:
    """Ichki sahifa manzili (yo'l + so'rov) yoki None."""
    url = unescape(url)
    parts = urlsplit(url)
    if parts.scheme or parts.netloc or not parts.path.startswith("/"):
        return None
    path = parts.path
    if not re.match(r"^/(uz|oz|ru)/", path) or SKIP.search(path):
        return None
    return path + (f"?{parts.query}" if parts.query else "")


def crawl(client):
    from apps.certificates.models import Certificate

    queue = [f"/{lang}/" for lang in LANGS]
    # Sertifikat sahifalariga saytda havola yo'q (QR orqali ochiladi): qo'lda qo'shamiz
    tokens = Certificate.objects.exclude(verify_token="").values_list("verify_token", flat=True)
    queue += [f"/{lang}/verify/{token}/" for token in tokens for lang in LANGS]
    pages, seen = {}, set(queue)
    while queue:
        url = queue.pop(0)
        response = client.get(url)
        if response.status_code in (301, 302):
            target = clean_url(response["Location"])
            pages[url] = {"redirect": target}
            if target and target not in seen:
                seen.add(target)
                queue.append(target)
            continue
        if response.status_code not in (200, 404) or "text/html" not in response["Content-Type"]:
            print(f"  o'tkazib yuborildi: {url} ({response.status_code})")
            continue
        html = response.content.decode()
        pages[url] = parse_page(html)
        for href in re.findall(r'href="([^"]+)"', html):
            target = clean_url(href)
            if target and target not in seen:
                seen.add(target)
                queue.append(target)
    return pages


def parse_page(html: str) -> dict:
    title = unescape(re.search(r"<title>(.*?)</title>", html, re.S).group(1).strip())
    body_match = re.search(r"<body([^>]*)>(.*)</body>", html, re.S)
    body_class = re.search(r'class="([^"]*)"', body_match.group(1))
    body = body_match.group(2)
    body = re.sub(r"<script\b[^>]*>.*?</script>", "", body, flags=re.S)
    alternates = {
        HREFLANG_TO_LANG[h]: clean_url(
            urlsplit(u).path + (f"?{urlsplit(u).query}" if urlsplit(u).query else "")
        )
        for h, u in re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', html)
        if h in HREFLANG_TO_LANG
    }
    lang = re.search(r'<html lang="([^"]+)"', html).group(1)
    return {
        "title": title,
        "bodyClass": body_class.group(1) if body_class else "",
        "lang": lang,
        "alternates": alternates,
        "body": body,
    }


def fill_alternates(client, pages):
    """noindex sahifalarda (tekshirish, rahmat) hreflang yo'q: manzil boshqa tilga o'giriladi."""
    for url, page in list(pages.items()):
        if "body" not in page:
            continue
        for lang in LANGS:
            if page["alternates"].get(lang):
                continue
            path = urlsplit(url).path
            with translation.override(lang):
                target = translate_url(path, lang)
            response = client.get(target, follow=True)
            final = response.redirect_chain[-1][0] if response.redirect_chain else target
            page["alternates"][lang] = clean_url(final) or f"/{lang}/"


def extra_pages(client, pages):
    """Forma javoblari: sertifikat topilmadi sahifasi, kalkulyatorning har xizmat uchun formasi."""
    from apps.leads.models import PriceRule

    special = {}
    for lang in LANGS:
        with translation.override(lang):
            verify_url = reverse("certificates:verify")
            calc_url = reverse("leads:calculate")
            thanks_url = reverse("leads:thanks")
        response = client.post(verify_url, {"number": "0", "secret": "-"})
        special[f"verify404:{lang}"] = parse_page(response.content.decode())
        if thanks_url not in pages:
            pages[thanks_url] = parse_page(client.get(thanks_url).content.decode())
        for rule in PriceRule.objects.filter(is_active=True):
            response = client.post(
                calc_url,
                {"rule": rule.pk, "quantity": 1},
                HTTP_HX_REQUEST="true",
                HTTP_HX_TRIGGER_NAME="rule",
                HTTP_HX_TARGET="calculator",
            )
            special[f"calc:{lang}:{rule.pk}"] = {"body": response.content.decode()}
    return special


def calculator_data():
    from apps.leads.models import PriceRule

    rules = {}
    for rule in PriceRule.objects.filter(is_active=True).prefetch_related("tiers", "modifiers"):
        rules[rule.pk] = {
            "base": float(rule.base_price_per_unit),
            "min": float(rule.min_total),
            "spread": rule.spread_percent,
            "max": rule.max_quantity,
            "tiers": sorted(
                [[t.min_quantity, float(t.discount_percent)] for t in rule.tiers.all()],
                key=lambda t: -t[0],
            ),
            "mods": {
                m.pk: {
                    "mult": float(m.multiplier),
                    "name": {lang: getattr(m, f"name_{lang}") or m.name_uz for lang in LANGS},
                }
                for m in rule.modifiers.all()
            },
        }
    labels = {}
    for lang in LANGS:
        with translation.override(lang):
            labels[lang] = {
                "estimate": _("Taxminiy narx"),
                "unit": _("Bir birlik narxi"),
                "qty": _("Soni"),
                "discount": _("Hajm uchun chegirma"),
                "sum": _("so'm"),
                "min": _("Buyurtmaning eng kam summasi qo'llandi."),
                "note": _(
                    "Hisob taxminiy. Aniq narx uskunalar holati va hujjatlar ko'rib chiqilgandan "
                    "keyin shartnomada belgilanadi."
                ),
                "apply": _("Ariza qoldirish"),
                "sep": formats.number_format(1000, 0, use_l10n=True, force_grouping=True)[1:-3]
                or " ",
                "applyUrl": reverse("leads:submit"),
            }
    return {"rules": rules, "labels": labels}


def certificates_data():
    from apps.certificates.models import Certificate
    from apps.core.translit import to_cyrillic

    result = []
    for cert in Certificate.objects.exclude(verify_token=""):
        last = cert.data.get("holder_last_name", "")
        result.append(
            {
                "number": re.sub(r"\W", "", cert.number).lower(),
                "secrets": sorted({last.lower(), to_cyrillic(last).lower()}),
                "token": cert.verify_token,
                "label": {lang: _status_label(cert, last, lang) for lang in LANGS},
            }
        )
    return result


def _status_label(cert, last, lang):
    with translation.override(lang):
        return f"№ {cert.number} · {last} · {cert.get_status_display()}"


def static_assets(pages, special):
    """HTML'dagi /static/... rasmlari va /media/... fayllari (ruxsat hujjati rasmi va PDF'i) → data URI.

    Bir marta joylanadi; rasmlarni runtime almashtiradi, PDF havolasini bosganda ochadi.
    """
    found = set()
    pattern = r"/(?:static|media)/[\w\-./]+\.(?:svg|png|webp|jpg|pdf)"
    for page in [*pages.values(), *special.values()]:
        found.update(re.findall(pattern, page.get("body", "")))
    mime = {
        "svg": "image/svg+xml",
        "png": "image/png",
        "webp": "image/webp",
        "jpg": "image/jpeg",
        "pdf": "application/pdf",
    }
    media = Path(settings.MEDIA_ROOT)
    assets = {}
    for url in sorted(found):
        if url.startswith("/media/"):
            file = media / url.removeprefix(settings.MEDIA_URL)
        else:
            file = STATIC / url.removeprefix("/static/")
        if file.exists():
            data = base64.b64encode(file.read_bytes()).decode()
            assets[url] = f"data:{mime[file.suffix[1:]]};base64,{data}"
    return assets


def inline_css() -> str:
    css = (STATIC / "css" / "main.css").read_text(encoding="utf-8")

    def font(match):
        file = STATIC / "css" / match.group(1)
        data = base64.b64encode(file.resolve().read_bytes()).decode()
        return f"url(data:font/woff2;base64,{data})"

    return re.sub(r"url\((\.\./fonts/[\w\-.]+\.woff2)\)", font, css)


def pack(value) -> str:
    return base64.b64encode(
        gzip.compress(json.dumps(value, ensure_ascii=False).encode(), 9)
    ).decode()


def safe_script(text: str) -> str:
    return text.replace("</script", "<\\/script")


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "barkamol-demo.html"
    print("Demo baza tayyorlanmoqda…")
    seed()
    client = Client(HTTP_HOST="localhost")
    print("Sahifalar yig'ilmoqda…")
    pages = crawl(client)
    special = extra_pages(client, pages)
    fill_alternates(client, pages)
    data = {
        "pages": {url: pack(page) if "body" in page else page for url, page in pages.items()},
        "special": {key: pack(page) for key, page in special.items()},
        "assets": static_assets(pages, special),
        "calc": calculator_data(),
        "certs": certificates_data(),
        "thanks": {lang: _thanks_url(lang) for lang in LANGS},
        "verify": {lang: _url(lang, "certificates:verify") for lang in LANGS},
    }
    template = (ROOT / "scripts" / "demo" / "shell.html").read_text(encoding="utf-8")
    html = (
        template.replace("/*CSS*/", inline_css())
        .replace("/*APP_JS*/", safe_script((STATIC / "js" / "app.js").read_text(encoding="utf-8")))
        .replace(
            "/*ALPINE_JS*/",
            safe_script(
                (STATIC / "js" / "vendor" / "alpine-csp.min.js").read_text(encoding="utf-8")
            ),
        )
        .replace(
            "/*RUNTIME_JS*/",
            safe_script((ROOT / "scripts" / "demo" / "runtime.js").read_text(encoding="utf-8")),
        )
        .replace('"/*DATA*/"', safe_script(json.dumps(data, ensure_ascii=False)))
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    real_pages = sum(1 for p in pages.values() if "body" in p)
    print(f"Tayyor: {out} — {real_pages} sahifa, {out.stat().st_size / 1024 / 1024:.1f} MB")


def _url(lang, name):
    with translation.override(lang):
        return reverse(name)


def _thanks_url(lang):
    return _url(lang, "leads:thanks")


if __name__ == "__main__":
    main()
