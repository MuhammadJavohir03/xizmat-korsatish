"""Word'dan mavzular: uzun hujjat sarlavhalar bo'yicha mavzu va kartochkalarga bo'linadi.

Manba: .docx fayl (mammoth bilan HTML'ga, rasmlari bilan) yoki nusxa olib qo'yilgan matn.
- Eng yuqori darajadagi sarlavha (masalan Heading 1) — yangi mavzu;
- undan keyingi daraja (Heading 2) — mavzu ichida yangi "Matn" kartochkasi;
- rasmlar — alohida "Rasm" kartochkalari, matndagi o'rnida.
Sarlavha uslubi bo'lmasa: faqat qalin yozilgan qisqa qator yoki "1. Nomi", "# Nomi" kabi qatorlar.

Oldindan ko'rish uchun natija vaqtincha yopiq omborga yoziladi (token), "Yaratish"da
mavzular tuziladi va qoralama o'chiriladi.
"""

import contextlib
import html as html_lib
import json
import os
import re
import secrets
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal, InvalidOperation

import nh3
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone

from apps.core.storage import private_storage

from .models import Lesson, LessonMedia, Tag

MAX_DOCX_MB = 30
MAX_TOPICS = 150
MAX_IMAGES = 300
DRAFT_DIR = "curriculum/import"
DRAFT_TTL = timedelta(days=1)

IMAGE_TYPES = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp"}
TAGS = {
    "h1", "h2", "h3", "h4", "h5", "h6", "p", "br", "ul", "ol", "li", "b", "strong", "i", "em",
    "u", "s", "sub", "sup", "blockquote", "table", "thead", "tbody", "tr", "th", "td", "a", "img",
}  # fmt: skip
ATTRS = {
    "a": {"href"},
    "img": {"src", "alt"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan"},
}

HEADING = re.compile(r"<h([1-6])>(.*?)</h\1>", re.S | re.I)
IMG = re.compile(r'<img[^>]*src="cid:(\d+)"[^>]*>', re.I)
BOLD_LINE = re.compile(r"<p>\s*<(strong|b)>([^<]{2,150})</\1>\s*</p>", re.I)


def _store():
    return private_storage()


@dataclass
class Card:
    kind: str  # "text" | "image"
    title: str = ""
    body: str = ""
    image: int | None = None


@dataclass
class Topic:
    title: str
    cards: list[Card] = field(default_factory=list)

    @property
    def text_count(self) -> int:
        return sum(1 for c in self.cards if c.kind == "text")

    @property
    def image_count(self) -> int:
        return sum(1 for c in self.cards if c.kind == "image")

    @property
    def preview(self) -> str:
        text = " ".join(_text(c.body) for c in self.cards if c.kind == "text")
        return text[:220] + ("…" if len(text) > 220 else "")


def _text(value: str) -> str:
    return " ".join(html_lib.unescape(re.sub(r"<[^>]+>", " ", value or "")).split())


def clean_html(value: str) -> str:
    return nh3.clean(
        value or "",
        tags=TAGS,
        attributes=ATTRS,
        url_schemes={"http", "https", "mailto", "cid"},
        link_rel="noopener noreferrer",
    )


# --- Manbalar ------------------------------------------------------------------------------
def docx_to_html(fileobj) -> tuple[str, list[tuple[str, bytes]]]:
    """.docx → (HTML, rasmlar). Rasm HTML'da cid:N bo'lib qoladi."""
    import mammoth

    images: list[tuple[str, bytes]] = []

    def convert(image):
        ext = IMAGE_TYPES.get(image.content_type)
        if ext is None or len(images) >= MAX_IMAGES:
            return {}  # emf/wmf kabi formatlar brauzerda ko'rinmaydi: tashlab ketiladi
        with image.open() as stream:
            images.append((ext, stream.read()))
        return {"src": f"cid:{len(images) - 1}", "alt": image.alt_text or ""}

    result = mammoth.convert_to_html(fileobj, convert_image=mammoth.images.img_element(convert))
    return result.value, images


_MD = re.compile(r"^(#{1,3})\s+(.+)$")
_NUM1 = re.compile(r"^(\d{1,3})[.)]\s+(\S.{1,148})$")
_NUM2 = re.compile(r"^(\d{1,3}\.\d{1,3})\.?\s+(\S.{1,148})$")
_BULLET = re.compile(r"^[-•*–]\s+(.+)$")


def text_to_html(text: str) -> str:
    """Oddiy matn: "# Nomi" yoki "1. Nomi" — sarlavha, "- band" — ro'yxat, bo'sh qator — paragraf."""
    out, para, items = [], [], []
    markdown = any(
        _MD.match(x.strip()) for x in text.splitlines()
    )  # "#" bo'lsa, raqamlar — oddiy matn

    def flush():
        if para:
            out.append("<p>" + "<br>".join(html_lib.escape(x) for x in para) + "</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{html_lib.escape(x)}</li>" for x in items) + "</ul>")
            items.clear()

    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if not line:
            flush()
            continue
        if m := _MD.match(line):
            flush()
            out.append(f"<h{len(m[1])}>{html_lib.escape(m[2].strip())}</h{len(m[1])}>")
        elif not markdown and _NUM2.match(line) and not line.endswith((".", ":", ";", ",")):
            flush()
            out.append(f"<h2>{html_lib.escape(line)}</h2>")
        elif not markdown and (m := _NUM1.match(line)) and not line.endswith((".", ":", ";", ",")):
            flush()
            out.append(f"<h1>{html_lib.escape(m[2].strip())}</h1>")
        elif m := _BULLET.match(line):
            if para:
                flush()
            items.append(m[1])
        else:
            if items:
                flush()
            para.append(line)
    flush()
    return "\n".join(out)


# --- Bo'lish ---------------------------------------------------------------------------------
def _is_empty(fragment: str) -> bool:
    return not _text(fragment) and "<img" not in fragment and "<table" not in fragment


def _cards(title: str, body: str) -> list[Card]:
    """Bo'lak matni: rasmlar o'z o'rnida alohida kartochka bo'ladi."""
    cards, parts = [], IMG.split(body)
    for i, part in enumerate(parts):
        if i % 2 == 1:
            cards.append(Card(kind="image", image=int(part), title=title if not cards else ""))
            continue
        part = re.sub(r"<p>\s*</p>", "", part).strip()
        if not _is_empty(part):
            cards.append(Card(kind="text", title=title if not cards else "", body=part))
    if not cards and title:
        cards.append(Card(kind="text", title="", body=f"<p>{html_lib.escape(title)}</p>"))
    return cards


def split_topics(html: str, fallback_title: str = "") -> list[Topic]:
    html = clean_html(html)
    if not HEADING.search(html):
        html = BOLD_LINE.sub(lambda m: f"<h1>{m[2].strip()}</h1>", html)
    levels = sorted({int(m[1]) for m in HEADING.finditer(html)})
    if not levels:
        title = fallback_title or (_text(html)[:80] or "Mavzu")
        cards = _cards("", html)
        return [Topic(title=title, cards=cards)] if cards else []
    top = levels[0]
    sub = levels[1] if len(levels) > 1 else None

    topics: list[Topic] = []
    current: Topic | None = None
    card_title, buffer, pos = "", [], 0

    def close_card():
        nonlocal buffer, card_title
        body = "".join(buffer)
        if current is not None:
            current.cards.extend(_cards(card_title, body))
        elif not _is_empty(body):  # birinchi sarlavhagacha bo'lgan kirish qismi
            topics.append(Topic(title=fallback_title or "Kirish", cards=_cards("", body)))
        buffer, card_title = [], ""

    for m in HEADING.finditer(html):
        buffer.append(html[pos : m.start()])
        pos = m.end()
        level, text = int(m[1]), _text(m[2])
        if level == top:
            close_card()
            current = Topic(title=text[:250] or "Mavzu")
            topics.append(current)
        elif level == sub:
            close_card()
            card_title = text[:250]
        else:
            buffer.append(m[0])
    buffer.append(html[pos:])
    close_card()
    return [t for t in topics if t.cards][:MAX_TOPICS]


# --- Qoralama -------------------------------------------------------------------------------
def _draft_path(token: str, name: str) -> str:
    return f"{DRAFT_DIR}/{token}/{name}"


def save_draft(topics: list[Topic], images: list[tuple[str, bytes]]) -> str:
    cleanup_drafts()
    token = secrets.token_hex(12)
    used = {c.image for t in topics for c in t.cards if c.image is not None}
    names = {}
    for index, (ext, content) in enumerate(images):
        if index in used:
            names[index] = _store().save(_draft_path(token, f"{index}.{ext}"), ContentFile(content))
    data = [
        {
            "title": t.title,
            "cards": [
                {"kind": c.kind, "title": c.title, "body": c.body, "image": names.get(c.image)}
                for c in t.cards
                if c.kind == "text" or c.image in names
            ],
        }
        for t in topics
    ]
    _store().save(_draft_path(token, "draft.json"), ContentFile(json.dumps(data).encode()))
    return token


def load_draft(token: str) -> list[dict] | None:
    if not re.fullmatch(r"[0-9a-f]{24}", token or ""):
        return None
    path = _draft_path(token, "draft.json")
    if not _store().exists(path):
        return None
    with _store().open(path, "rb") as fh:
        return json.loads(fh.read().decode())


def delete_draft(token: str) -> None:
    folder = f"{DRAFT_DIR}/{token}"
    try:
        _dirs, files = _store().listdir(folder)
    except FileNotFoundError:
        return
    for name in files:
        _store().delete(f"{folder}/{name}")
    with contextlib.suppress(OSError):
        os.rmdir(_store().path(folder))


def cleanup_drafts() -> None:
    try:
        dirs, _files = _store().listdir(DRAFT_DIR)
    except FileNotFoundError:
        return
    limit = timezone.now() - DRAFT_TTL
    for token in dirs:
        path = _draft_path(token, "draft.json")
        try:
            old = not _store().exists(path) or _store().get_modified_time(path) < limit
        except OSError:
            old = True
        if old:
            delete_draft(token)


def parse_hours(value, default=Decimal("1")) -> Decimal:
    try:
        hours = Decimal(str(value).replace(",", "."))
    except (InvalidOperation, ValueError):
        return default
    return hours if Decimal("0") < hours <= Decimal("100") else default


@transaction.atomic
def create_lessons(draft: list[dict], choices: list[dict], tags=()) -> list[Lesson]:
    """choices: [{"index", "title", "hours"}] — belgilangan mavzular, ekrandagi nomi bilan."""
    lessons = []
    tag_list = list(Tag.objects.filter(pk__in=tags))
    for choice in choices:
        topic = draft[choice["index"]]
        lesson = Lesson.objects.create(
            title=(choice["title"] or topic["title"])[:250], hours=choice["hours"]
        )
        if tag_list:
            lesson.tags.set(tag_list)
        for order, card in enumerate(topic["cards"]):
            media = LessonMedia(lesson=lesson, title=card["title"][:250], order=order)
            if card["kind"] == "image":
                media.kind = LessonMedia.Kind.IMAGE
                with _store().open(card["image"], "rb") as fh:
                    media.file.save(
                        card["image"].rsplit("/", 1)[-1], ContentFile(fh.read()), save=False
                    )
            else:
                media.kind, media.body = LessonMedia.Kind.TEXT, card["body"]
            media.save()
        lessons.append(lesson)
    return lessons
