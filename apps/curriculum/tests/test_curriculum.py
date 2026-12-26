"""O'quv materiallari: kutubxona (mavzu → kartochkalar), reja konstruktori, yopiq fayllar va PDF."""

import io
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from apps.accounts.roles import TRAINER, sync_roles
from apps.curriculum.models import (
    CurriculumModule,
    Lesson,
    LessonMedia,
    ModuleLesson,
    Tag,
    readiness,
    youtube_id,
)
from apps.curriculum.views import lessons_pdf_html

pytestmark = pytest.mark.django_db


def png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "red").save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture
def trainer(django_user_model):
    sync_roles()
    user = django_user_model.objects.create_user(
        username="trener", password="Parol-12345", is_staff=True
    )
    user.groups.add(Group.objects.get(name=TRAINER))
    return user


@pytest.fixture
def lesson():
    lesson = Lesson.objects.create(title="Elektr xavfsizligi", summary="Asosiy qoidalar", hours=2)
    LessonMedia.objects.create(lesson=lesson, kind="text", title="Kirish", body="<p>Matn</p>")
    return lesson


@pytest.fixture
def plan(course, lesson):
    first = Lesson.objects.create(title="Qonunchilik asoslari", hours=Decimal("1.5"))
    module = CurriculumModule.objects.create(course=course, title="Umumiy talablar", order=1)
    ModuleLesson.objects.create(module=module, lesson=first, order=1)
    ModuleLesson.objects.create(module=module, lesson=lesson, order=2)
    return module


@pytest.fixture
def image(lesson):
    return LessonMedia.objects.create(
        lesson=lesson,
        kind=LessonMedia.Kind.IMAGE,
        title="Shit",
        file=SimpleUploadedFile("shit.png", png_bytes()),
    )


@pytest.fixture
def video(lesson):
    return LessonMedia.objects.create(
        lesson=lesson,
        kind=LessonMedia.Kind.VIDEO,
        file=SimpleUploadedFile("dars.mp4", bytes(range(256)) * 4, content_type="video/mp4"),
    )


# --- model --------------------------------------------------------------------------------
@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ?t=10",
        "https://www.youtube.com/shorts/dQw4w9WgXcQ",
        "https://www.youtube.com/watch?list=x&v=dQw4w9WgXcQ",
    ],
)
def test_youtube_id(url):
    assert youtube_id(url) == "dQw4w9WgXcQ"


def test_media_validation(lesson, settings):
    with pytest.raises(ValidationError):
        LessonMedia(lesson=lesson, kind="youtube", url="https://vimeo.com/1").full_clean()
    with pytest.raises(ValidationError):  # rasm turiga PDF
        LessonMedia(
            lesson=lesson, kind="image", file=SimpleUploadedFile("a.pdf", b"%PDF")
        ).full_clean()
    with pytest.raises(ValidationError):  # papka bilan
        LessonMedia(lesson=lesson, kind="local", local_name="C:/video/a.mp4").full_clean()
    with pytest.raises(ValidationError):
        LessonMedia(lesson=lesson, kind="local", local_name="dars.exe").full_clean()
    LessonMedia(lesson=lesson, kind="local", local_name=" dars-1.mp4 ").full_clean()
    settings.CURRICULUM_MAX_UPLOAD_MB = 0
    with pytest.raises(ValidationError, match="katta"):
        LessonMedia(
            lesson=lesson, kind="video", file=SimpleUploadedFile("a.mp4", b"x" * 10)
        ).full_clean()


def test_module_hours(plan):
    assert plan.hours == Decimal("3.5")


def test_lesson_in_use_cannot_be_deleted(plan, lesson):
    from django.db.models import ProtectedError

    with pytest.raises(ProtectedError):
        lesson.delete()


def test_file_removed_with_media(image, django_capture_on_commit_callbacks):
    storage, name = image.file.storage, image.file.name
    assert storage.exists(name)
    with django_capture_on_commit_callbacks(execute=True):
        image.delete()
    assert not storage.exists(name)


# --- sahifalar va huquq ----------------------------------------------------------------
def test_plan_page(client, trainer, plan, image):
    client.force_login(trainer)
    page = client.get(reverse("admin:curriculum_lesson_plan", args=[plan.course_id]))
    body = page.content.decode()
    assert page.status_code == 200
    data = page.context["data"]
    assert data["sections"] == [
        {
            "id": plan.pk,
            "title": "Umumiy talablar",
            "lessons": list(plan.items.values_list("lesson_id", flat=True)),
        }
    ]
    assert {item["title"] for item in data["library"]} >= {
        "Elektr xavfsizligi",
        "Qonunchilik asoslari",
    }
    assert 'id="bd-data"' in body


def test_lesson_page_and_course_inline(client, trainer, plan, image, lesson):
    LessonMedia.objects.create(
        lesson=lesson, kind="youtube", url="https://youtu.be/dQw4w9WgXcQ", title="Kirish"
    )
    LessonMedia.objects.create(lesson=lesson, kind="local", local_name="katta.mp4")
    client.force_login(trainer)
    body = client.get(reverse("admin:curriculum_lesson_view", args=[lesson.pk])).content.decode()
    assert "youtube-nocookie.com/embed/dQw4w9WgXcQ" in body
    assert "katta.mp4" in body and "data-local-video" in body
    assert body.index("Kirish") < body.index("youtube-nocookie")  # kartochkalar tartibida


def test_materials_hidden_from_public_and_other_staff(client, django_user_model, image, plan):
    url = reverse("admin:curriculum_lesson_media", args=[image.pk])
    assert client.get(url).status_code == 302  # login'ga
    other = django_user_model.objects.create_user(username="x", password="p", is_staff=True)
    client.force_login(other)
    assert client.get(url).status_code == 403
    assert (
        client.get(reverse("admin:curriculum_lesson_plan", args=[plan.course_id])).status_code
        == 403
    )
    # Fayl ommaviy media papkasida emas
    from django.conf import settings

    assert str(settings.PRIVATE_MEDIA_ROOT) in image.file.path


def test_image_served(client, trainer, image):
    client.force_login(trainer)
    response = client.get(reverse("admin:curriculum_lesson_media", args=[image.pk]))
    assert response.status_code == 200 and response["Content-Type"] == "image/png"
    assert b"".join(response.streaming_content) == png_bytes()


def test_video_range(client, trainer, video):
    client.force_login(trainer)
    url = reverse("admin:curriculum_lesson_media", args=[video.pk])
    response = client.get(url, HTTP_RANGE="bytes=10-19")
    assert response.status_code == 206
    assert response["Content-Range"] == "bytes 10-19/1024"
    assert b"".join(response.streaming_content) == bytes(range(10, 20))
    tail = client.get(url, HTTP_RANGE="bytes=-4")
    assert b"".join(tail.streaming_content) == bytes(range(252, 256))
    assert client.get(url, HTTP_RANGE="bytes=5000-").status_code == 416


# --- PDF ------------------------------------------------------------------------------------
def test_pdf_from_plan_keeps_selected_order(client, trainer, plan, lesson, image):
    first = plan.items.get(order=1).lesson
    client.force_login(trainer)
    response = client.post(
        reverse("admin:curriculum_lesson_pdf"),
        {"lessons": [lesson.pk, first.pk], "course": plan.course_id},
    )
    assert response.status_code == 200 and response["Content-Type"] == "application/pdf"
    assert "attachment" in response["Content-Disposition"]
    html = lessons_pdf_html([lesson, first], "Reja")
    assert html.index("Elektr xavfsizligi") < html.index("Qonunchilik asoslari")
    assert image.file.path.replace("\\", "/").split("/")[-1] in html  # rasm file:// bilan


def test_pdf_notes_optional_and_youtube_qr(lesson):
    lesson.notes = "Savol bering: kim birinchi yordam ko'rsatadi?"
    lesson.save()
    LessonMedia.objects.create(lesson=lesson, kind="youtube", url="https://youtu.be/dQw4w9WgXcQ")
    lessons = list(Lesson.objects.prefetch_related("media"))
    assert "Savol bering" not in lessons_pdf_html(lessons, "T")
    html = lessons_pdf_html(lessons, "T", with_notes=True)
    assert "Savol bering" in html and "<svg" in html and "youtu.be/dQw4w9WgXcQ" in html


def test_pdf_requires_permission(client, django_user_model, lesson):
    other = django_user_model.objects.create_user(username="x", password="p", is_staff=True)
    client.force_login(other)
    response = client.post(reverse("admin:curriculum_lesson_pdf"), {"lessons": [lesson.pk]})
    assert response.status_code == 403


def test_admin_action_pdf(client, trainer, lesson):
    client.force_login(trainer)
    response = client.post(
        reverse("admin:curriculum_lesson_changelist"),
        {"action": "make_pdf", "_selected_action": [lesson.pk]},
    )
    assert response.status_code == 200 and response["Content-Type"] == "application/pdf"


def test_admin_pages_open(client, trainer, plan, lesson, admin_client):
    admin_client.get(reverse("admin:training_course_change", args=[plan.course_id]))
    for url in (
        reverse("admin:curriculum_lesson_changelist"),
        reverse("admin:curriculum_lesson_change", args=[lesson.pk]),
        reverse("admin:curriculum_lessonmedia_change", args=[lesson.media.first().pk]),
        reverse("admin:curriculum_lessonmedia_add") + f"?lesson={lesson.pk}&kind=note",
        reverse("admin:curriculum_tag_changelist"),
        reverse("admin:training_course_change", args=[plan.course_id]),
    ):
        assert admin_client.get(url).status_code == 200, url
    body = admin_client.get(
        reverse("admin:training_course_change", args=[plan.course_id])
    ).content.decode()
    assert "O&#x27;quv rejani ko&#x27;rish" in body


# --- 2-bosqich: guruh rejasi, dars rejimi, oflayn paket ------------------------------------
@pytest.fixture
def youtube(lesson):
    return LessonMedia.objects.create(
        lesson=lesson, kind=LessonMedia.Kind.YOUTUBE, url="https://youtu.be/dQw4w9WgXcQ"
    )


@pytest.fixture
def local_video(lesson):
    return LessonMedia.objects.create(
        lesson=lesson, kind=LessonMedia.Kind.LOCAL, local_name="elektr.mp4"
    )


def _titles(course, group=None):
    from apps.curriculum.slides import plan as deck_plan

    return [lesson.title for _module, lessons in deck_plan(course, group) for lesson in lessons]


def _post(client, url, payload):
    import json

    return client.post(url, json.dumps(payload), content_type="application/json")


def test_group_own_plan_saved_and_reset(client, trainer, plan, lesson, group):
    client.force_login(trainer)
    url = reverse("admin:curriculum_lesson_group", args=[group.pk])
    response = client.get(url)
    assert response.status_code == 200 and not response.context["own_plan"]
    assert response.context["data"]["sections"][0]["title"] == "Umumiy talablar"

    extra = Lesson.objects.create(title="Birinchi yordam", hours=1)
    sections = [
        {"id": None, "title": "Olmaliq KMK uchun", "lessons": [extra.pk, lesson.pk]},
        {"id": None, "title": "Bo'sh", "lessons": []},
    ]
    response = _post(client, url, {"sections": sections})
    assert response.status_code == 200 and response.json()["ok"]
    assert _titles(group.course, group) == ["Birinchi yordam", "Elektr xavfsizligi"]
    # Umumiy kurs rejasi o'zgarmaydi.
    assert _titles(group.course) == ["Qonunchilik asoslari", "Elektr xavfsizligi"]
    assert client.get(url).context["own_plan"]

    _post(client, url, {"reset": True})
    assert not CurriculumModule.objects.filter(group=group).exists()
    assert _titles(group.course, group) == ["Qonunchilik asoslari", "Elektr xavfsizligi"]


def test_course_plan_saved_in_order(client, trainer, plan, lesson):
    client.force_login(trainer)
    url = reverse("admin:curriculum_lesson_plan", args=[plan.course_id])
    first = plan.lessons.get(title="Qonunchilik asoslari")
    sections = [
        {"id": None, "title": "Yangi bo'lim", "lessons": [lesson.pk]},
        {"id": plan.pk, "title": "Qayta nomlangan", "lessons": [first.pk, 999999, first.pk]},
    ]
    data = _post(client, url, {"sections": sections}).json()["sections"]
    assert [s["title"] for s in data] == ["Yangi bo'lim", "Qayta nomlangan"]
    assert data[1] == {"id": plan.pk, "title": "Qayta nomlangan", "lessons": [first.pk]}
    assert _titles(plan.course) == ["Elektr xavfsizligi", "Qonunchilik asoslari"]

    _post(client, url, {"sections": [data[0]]})  # bo'lim olib tashlandi
    assert not CurriculumModule.objects.filter(pk=plan.pk).exists()
    assert _post(client, url, {"sections": "x"}).status_code == 400
    assert client.post(url, "not json", content_type="application/json").status_code == 400


def test_builder_save_needs_change_permission(client, django_user_model, plan):
    from django.contrib.auth.models import Permission

    viewer = django_user_model.objects.create_user(
        username="kuzatuvchi", password="x", is_staff=True
    )
    viewer.user_permissions.add(Permission.objects.get(codename="view_lesson"))
    client.force_login(viewer)
    url = reverse("admin:curriculum_lesson_plan", args=[plan.course_id])
    page = client.get(url)
    assert page.status_code == 200 and not page.context["can_edit"]
    assert _post(client, url, {"sections": []}).status_code == 403
    assert CurriculumModule.objects.filter(pk=plan.pk).exists()


def test_suggest_by_tags_and_hours(client, trainer):
    from apps.curriculum.builder import suggest_sections

    electric = Tag.objects.create(name="Elektr", kind=Tag.Kind.FIELD)
    fire = Tag.objects.create(name="Yong'in", kind=Tag.Kind.FIELD)
    workers = Tag.objects.create(name="Ishchilar", kind=Tag.Kind.AUDIENCE)
    bosses = Tag.objects.create(name="Rahbarlar", kind=Tag.Kind.AUDIENCE)

    def topic(title, hours, *tags):
        lesson = Lesson.objects.create(title=title, hours=hours)
        lesson.tags.set(tags)
        return lesson

    a = topic("Elektr 1", 2, electric, workers)
    b = topic("Elektr 2", 2, electric)
    topic("Elektr rahbarlar", 2, electric, bosses)
    c = topic("Yong'in 1", 1, fire)
    topic("Boshqa", 1)

    result = suggest_sections([electric.pk, fire.pk, workers.pk], None)
    assert [(s["title"], s["lessons"]) for s in result] == [
        ("Elektr", [a.pk, b.pk]),
        ("Yong'in", [c.pk]),
    ]
    limited = suggest_sections([electric.pk, fire.pk, workers.pk], Decimal("3"))
    assert sum(len(s["lessons"]) for s in limited) == 2  # 2 + 1 soat

    client.force_login(trainer)
    url = reverse("admin:curriculum_lesson_builder_suggest")
    data = client.get(url, {"tags": f"{fire.pk}", "hours": "x"}).json()
    assert data["sections"][0]["lessons"] == [c.pk]


def test_copy_plan_from_source(client, trainer, plan):
    client.force_login(trainer)
    url = reverse("admin:curriculum_lesson_builder_source")
    data = client.get(url, {"from": f"c{plan.course_id}"}).json()["sections"]
    assert data[0]["id"] is None and data[0]["title"] == "Umumiy talablar"
    assert len(data[0]["lessons"]) == 2
    assert client.get(url, {"from": "z1"}).status_code == 404


def test_readiness(lesson, image):
    ready = readiness(lesson)
    assert ready["text"] and ready["image"] and not ready["video"] and not ready["questions"]
    assert not ready["ready"] and ready["score"] == 2


def test_card_add_returns_to_lesson_and_copy(admin_client, lesson, image):
    from apps.curriculum.admin import copy_card

    add = reverse("admin:curriculum_lessonmedia_add")
    page = admin_client.get(add, {"lesson": lesson.pk, "kind": "note"})
    assert page.context["adminform"].form.initial["kind"] == "note"
    response = admin_client.post(
        add, {"lesson": lesson.pk, "kind": "note", "title": "", "body": "<p>Muhim</p>"}
    )
    assert response.status_code == 302
    assert response["Location"].startswith(
        reverse("admin:curriculum_lesson_change", args=[lesson.pk])
    )
    note = lesson.media.get(kind="note")
    assert note.order == lesson.media.order_by("-order").first().order  # oxiriga qo'shildi

    # matnsiz "Matn" kartochkasi qabul qilinmaydi
    assert (
        admin_client.post(add, {"lesson": lesson.pk, "kind": "text", "body": ""}).status_code == 200
    )

    other = Lesson.objects.create(title="Boshqa mavzu")
    copy = copy_card(image, other)
    assert copy.lesson == other and copy.file.name != image.file.name
    assert copy.file.read() == png_bytes()
    url = reverse("admin:curriculum_lessonmedia_copy_to", args=[note.pk])
    assert admin_client.get(url).status_code == 200
    response = admin_client.post(url, {"lesson": other.pk})
    assert response.status_code == 302 and other.media.filter(kind="note").exists()


def test_note_slide(client, trainer, plan, group, lesson):
    LessonMedia.objects.create(lesson=lesson, kind="note", body="<p>Kaska shart</p>")
    client.force_login(trainer)
    html = client.get(
        reverse("admin:curriculum_lesson_present_group", args=[group.pk])
    ).content.decode()
    assert 'class="slide note' in html and "Kaska shart" in html
    assert html.index("Kirish") < html.index("Kaska shart")


def test_group_pages_require_permissions(client, django_user_model, plan, group):
    staff = django_user_model.objects.create_user(username="xodim", password="x", is_staff=True)
    client.force_login(staff)
    for name in (
        "curriculum_lesson_group",
        "curriculum_lesson_present_group",
        "curriculum_lesson_offline",
    ):
        assert client.get(reverse(f"admin:{name}", args=[group.pk])).status_code == 403


def test_present_deck(client, trainer, plan, group, image, youtube, local_video):
    client.force_login(trainer)
    response = client.get(reverse("admin:curriculum_lesson_present_group", args=[group.pk]))
    assert response.status_code == 200
    assert "no-store" in response["Cache-Control"]
    html = response.content.decode()
    for kind in ("cover", "agenda", "title", "image", "youtube", "local", "end"):
        assert f'class="slide {kind}' in html
    assert 'data-yt="dQw4w9WgXcQ"' in html
    assert 'data-local="elektr.mp4"' in html
    assert reverse("admin:curriculum_lesson_media", args=[image.pk]) in html

    course_url = reverse("admin:curriculum_lesson_present_course", args=[group.course.pk])
    assert client.get(course_url).status_code == 200


def test_offline_zip(client, trainer, plan, group, image, video, local_video):
    import zipfile

    client.force_login(trainer)
    url = reverse("admin:curriculum_lesson_offline", args=[group.pk])
    response = client.get(url)
    assert response.status_code == 200
    assert response["Content-Disposition"].startswith("attachment;")
    archive = zipfile.ZipFile(io.BytesIO(b"".join(response.streaming_content)))
    names = archive.namelist()
    assert {"index.html", "OQING.txt", "media/_classroom.svg", "media/_team.svg"} <= set(names)
    media = [n for n in names if n.startswith("media/")]
    assert any(n.endswith(".png") for n in media)
    assert any(n.endswith(".mp4") for n in media)
    html = archive.read("index.html").decode()
    assert "/boshqaruv" not in html  # oflayn sahifa serverga murojaat qilmaydi
    assert 'data-src="video/elektr.mp4"' in html
    assert 'src="media/_classroom.svg"' in html
    assert "elektr.mp4" in archive.read("OQING.txt").decode()
    assert archive.read(next(n for n in media if n.endswith(".png"))) == png_bytes()

    no_video = zipfile.ZipFile(
        io.BytesIO(b"".join(client.get(url + "?videos=0").streaming_content))
    )
    assert not any(n.endswith(".mp4") for n in no_video.namelist() if n.startswith("media/"))
    assert any(n.endswith(".png") for n in no_video.namelist())
