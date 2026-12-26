"""O'quv materiallari: kutubxona, reja, yopiq fayllar va PDF."""

import io
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from apps.accounts.roles import TRAINER, sync_roles
from apps.curriculum.models import CurriculumModule, Lesson, LessonMedia, ModuleLesson, youtube_id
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
    return Lesson.objects.create(
        title="Elektr xavfsizligi", summary="Asosiy qoidalar", body="<p>Matn</p>", hours=2
    )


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
    assert "Umumiy talablar" in body and "Elektr xavfsizligi" in body
    assert body.index("Qonunchilik asoslari") < body.index("Elektr xavfsizligi")  # tartib
    assert reverse("admin:curriculum_lesson_media", args=[image.pk]) in body
    assert "3.5" in body  # jami soat


def test_lesson_page_and_course_inline(client, trainer, plan, image, lesson):
    LessonMedia.objects.create(
        lesson=lesson, kind="youtube", url="https://youtu.be/dQw4w9WgXcQ", title="Kirish"
    )
    LessonMedia.objects.create(lesson=lesson, kind="local", local_name="katta.mp4")
    client.force_login(trainer)
    body = client.get(reverse("admin:curriculum_lesson_view", args=[lesson.pk])).content.decode()
    assert "youtube-nocookie.com/embed/dQw4w9WgXcQ" in body
    assert "katta.mp4" in body and "data-local-video" in body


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
        reverse("admin:curriculum_curriculummodule_change", args=[plan.pk]),
        reverse("admin:training_course_change", args=[plan.course_id]),
    ):
        assert admin_client.get(url).status_code == 200, url
    body = admin_client.get(
        reverse("admin:training_course_change", args=[plan.course_id])
    ).content.decode()
    assert "Umumiy talablar" in body and "O&#x27;quv rejani ko&#x27;rish" in body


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


def test_group_skip_saved_and_applied(client, trainer, plan, lesson, group):
    from apps.curriculum.models import GroupLessonSkip
    from apps.curriculum.slides import plan as deck_plan

    client.force_login(trainer)
    url = reverse("admin:curriculum_lesson_group", args=[group.pk])
    response = client.get(url)
    assert response.status_code == 200
    assert "Qonunchilik asoslari" in response.content.decode()

    first = plan.lessons.get(title="Qonunchilik asoslari")
    response = client.post(url, {"save": "1", "lessons": [str(lesson.pk)]})
    assert response.status_code == 302
    assert list(
        GroupLessonSkip.objects.filter(group=group).values_list("lesson_id", flat=True)
    ) == [first.pk]

    def titles(*args):
        return [lesson.title for _module, lessons in deck_plan(*args) for lesson in lessons]

    assert titles(group.course, group) == ["Elektr xavfsizligi"]
    # Umumiy kurs rejasi o'zgarmaydi.
    assert titles(group.course) == [
        "Qonunchilik asoslari",
        "Elektr xavfsizligi",
    ]

    # Hammasi qayta tanlansa, chetlatish o'chadi.
    client.post(url, {"save": "1", "lessons": [str(first.pk), str(lesson.pk)]})
    assert not GroupLessonSkip.objects.filter(group=group).exists()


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
