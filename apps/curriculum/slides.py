"""Dars rejimi (proyektor uchun slaydlar) va oflayn paket (ZIP).

Bitta shablon (curriculum/present.html) ikki joyda ishlaydi:
- onlayn: admin ichida, fayllar huquq bilan admin manzilidan;
- oflayn: ZIP ichidagi index.html, fayllar yonidagi media/ papkasidan, internetsiz ochiladi.
"Trener kompyuterida" turidagi video paketga kirmaydi: trener uni video/ papkasiga qo'yadi
(yoki dars paytida papkani bir marta tanlaydi).
"""

import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from django.conf import settings
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.utils.text import slugify

from apps.core.templatetags.content import rich

from .models import CurriculumModule, LessonMedia


@dataclass
class Deck:
    title: str
    course: object
    group: object = None
    modules: list = field(default_factory=list)  # [(module, [lesson, ...])]
    slides: list = field(default_factory=list)
    media: list = field(default_factory=list)  # paketga kiradigan fayllar


def offline_name(media: LessonMedia) -> str:
    stem = slugify(Path(media.filename).stem)[:60] or "fayl"
    return f"media/{media.pk}-{stem}{Path(media.filename).suffix.lower()}"


def has_own_plan(group) -> bool:
    return group is not None and CurriculumModule.objects.filter(group=group).exists()


def modules_for(course, group=None):
    """Guruhning o'z rejasi bo'lsa o'sha, bo'lmasa kursning umumiy rejasi."""
    if has_own_plan(group):
        return CurriculumModule.objects.filter(group=group)
    return CurriculumModule.objects.filter(course=course)


def plan(course, group=None) -> list:
    """[(bo'lim, [mavzu, ...])] — nofaol mavzularsiz, takrorsiz."""
    seen, result = set(), []
    for module in modules_for(course, group).prefetch_related("items__lesson__media"):
        lessons = []
        for item in module.items.all():
            lesson = item.lesson
            if not lesson.is_active or lesson.pk in seen:
                continue
            seen.add(lesson.pk)
            lessons.append(lesson)
        if lessons:
            result.append((module, lessons))
    return result


def build_deck(course, group=None, offline=False, with_videos=True) -> Deck:
    from apps.certificates.pdf import qr_svg

    deck = Deck(title=course.title, course=course, group=group, modules=plan(course, group))

    def src(media):
        if offline:
            return offline_name(media)
        return reverse("admin:curriculum_lesson_media", args=[media.pk])

    slides = [{"type": "cover"}]
    if deck.modules:
        slides.append({"type": "agenda"})
    number = 0
    for module_no, (module, lessons) in enumerate(deck.modules, start=1):
        for lesson in lessons:
            number += 1
            base = {"module": module, "module_no": module_no, "lesson": lesson, "number": number}
            slides.append({**base, "type": "title"})
            files = []

            def flush_files(files=files, base=base):
                if files:
                    slides.append({**base, "type": "files", "files": list(files)})
                    files.clear()

            K = LessonMedia.Kind
            for media in lesson.media.all():  # har kartochka — bitta slayd, o'z tartibida
                kind = media.kind
                if kind != K.FILE:
                    flush_files()
                if kind in (K.TEXT, K.NOTE) and media.body.strip():
                    slides.append({**base, "type": kind, "m": media, "html": rich(media.body)})
                elif kind == K.IMAGE and media.file:
                    slides.append({**base, "type": "image", "m": media, "src": src(media)})
                    deck.media.append(media)
                elif kind == K.VIDEO and media.file:
                    packed = not offline or with_videos
                    slides.append(
                        {**base, "type": "video", "m": media, "src": src(media) if packed else ""}
                    )
                    if packed:
                        deck.media.append(media)
                elif kind == K.YOUTUBE and media.youtube_id:
                    slides.append(
                        {
                            **base,
                            "type": "youtube",
                            "m": media,
                            "qr": mark_safe(qr_svg(media.url, size_mm=40)),  # noqa: S308
                        }
                    )
                elif kind == K.LOCAL and media.local_name:
                    slides.append({**base, "type": "local", "m": media})
                elif kind == K.FILE and media.file:
                    files.append({"m": media, "src": src(media)})
                    deck.media.append(media)
            flush_files()
    slides.append({"type": "end"})
    for index, slide in enumerate(slides, start=1):
        slide["index"] = index
    deck.slides = slides
    return deck


# Storyset rasmlari (bosh sahifadagi bilan bir to'plam): muqova va oxirgi slayd.
ART = {"cover": "classroom", "end": "team"}


def art_path(name: str) -> Path:
    return Path(settings.BASE_DIR) / "static" / "illustrations" / f"{name}.svg"


def art_urls(offline: bool) -> dict:
    if offline:
        return {key: f"media/_{name}.svg" for key, name in ART.items()}
    return {key: static(f"illustrations/{name}.svg") for key, name in ART.items()}


def render_deck(deck: Deck, offline: bool) -> str:
    local_videos = sorted(
        {s["m"].local_name for s in deck.slides if s["type"] == "local"}, key=str.lower
    )
    return render_to_string(
        "curriculum/present.html",
        {
            "deck": deck,
            "course": deck.course,
            "group": deck.group,
            "slides": deck.slides,
            "offline": offline,
            "local_videos": local_videos,
            "art": art_urls(offline),
            "generated": timezone.localtime(),
            "Kind": LessonMedia.Kind,
        },
    )


README = """{title}

1. Papkani kompyuterga (yoki fleshkaga) to'liq ko'chiring.
2. index.html faylini brauzerda oching (Chrome, Edge yoki Firefox). Internet kerak emas.
3. Boshqarish: → / Probel — keyingi, ← — oldingi, F — to'liq ekran, N — trener eslatmasi,
   T — mundarija, Home/End — boshi/oxiri.
{local}
YouTube videolari faqat internet bo'lsa ochiladi; internet yo'q bo'lsa ekranda QR kod chiqadi.
"""


def build_offline_zip(deck: Deck) -> Path:
    """ZIP vaqtinchalik faylga yoziladi (video katta bo'lishi mumkin: xotiraga yuklanmaydi)."""
    tmp = tempfile.NamedTemporaryFile(prefix="dars-", suffix=".zip", delete=False)  # noqa: SIM115
    tmp.close()
    path = Path(tmp.name)
    local = sorted({s["m"].local_name for s in deck.slides if s["type"] == "local"})
    local_text = ""
    if local:
        names = "\n".join(f"   - {name}" for name in local)
        local_text = (
            f"4. Trener kompyuteridagi videolarni shu papkadagi video/ ichiga qo'ying:\n{names}\n"
        )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("index.html", render_deck(deck, offline=True))
        archive.writestr("OQING.txt", README.format(title=deck.title, local=local_text))
        archive.writestr("video/.joy", "Bu papkaga trener kompyuteridagi videolarni qo'ying.\n")
        for name in ART.values():
            if art_path(name).exists():
                archive.write(art_path(name), f"media/_{name}.svg")
        written = set()
        for media in deck.media:
            name = offline_name(media)
            if name in written:
                continue
            written.add(name)
            storage = media.file.storage
            if not storage.exists(media.file.name):
                continue
            # Rasm va video allaqachon siqilgan: qayta siqmaymiz (ZipInfo standarti: ZIP_STORED).
            info = zipfile.ZipInfo(name, date_time=timezone.localtime().timetuple()[:6])
            with storage.open(media.file.name, "rb") as src, archive.open(info, "w") as dst:
                while chunk := src.read(1024 * 1024):
                    dst.write(chunk)
    return path
