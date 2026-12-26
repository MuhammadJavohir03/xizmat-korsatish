"""Word'dan mavzular: sarlavhalar bo'yicha bo'lish, rasmlar, oldindan ko'rish va yaratish."""

import io
import zipfile
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.urls import reverse
from PIL import Image

from apps.accounts.roles import TRAINER, sync_roles
from apps.curriculum import word_import as wi
from apps.curriculum.models import Lesson, Tag

pytestmark = pytest.mark.django_db


def png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (6, 6), "blue").save(buf, format="PNG")
    return buf.getvalue()


W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
DRAWING = (
    '<w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
    '<wp:docPr id="1" name="Rasm" descr="Shit"/>'
    '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
    '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
    '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
    '<pic:blipFill><a:blip r:embed="rImg"/></pic:blipFill></pic:pic>'
    "</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>"
)


def para(text, style=None):
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f"<w:p>{ppr}<w:r><w:t>{text}</w:t></w:r></w:p>"


def make_docx() -> bytes:
    body = "".join(
        [
            para("Kirish so'zi"),
            para("Elektr xavfsizligi", "Heading1"),
            para("Asosiy qoidalar matni."),
            f"<w:p>{DRAWING}</w:p>",
            para("Himoya vositalari", "Heading2"),
            para("Qo'lqop va gilamcha."),
            para("Yong'in xavfsizligi", "Heading1"),
            para("O't o'chirgich turlari."),
        ]
    )
    styles = (
        f"<w:styles {W}>"
        '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/></w:style>'
        "</w:styles>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="png" ContentType="image/png"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        z.writestr(
            "_rels/.rels",
            '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="r1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            "</Relationships>",
        )
        z.writestr(
            "word/_rels/document.xml.rels",
            '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rImg" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/image1.png"/>'
            '<Relationship Id="rSt" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            "</Relationships>",
        )
        z.writestr(
            "word/document.xml",
            f'<?xml version="1.0"?><w:document {W} {R}><w:body>{body}</w:body></w:document>',
        )
        z.writestr("word/styles.xml", f'<?xml version="1.0"?>{styles}')
        z.writestr("word/media/image1.png", png_bytes())
    return buf.getvalue()


@pytest.fixture
def trainer(django_user_model):
    sync_roles()
    user = django_user_model.objects.create_user(username="trener", password="x", is_staff=True)
    user.groups.add(Group.objects.get(name=TRAINER))
    return user


def test_split_by_headings():
    html = (
        "<p>Kirish</p><h1>Elektr</h1><p>A</p><h2>Vositalar</h2><p>B</p><h3>Ichki</h3><p>C</p>"
        "<h1>Yong'in</h1><p>D</p><script>alert(1)</script>"
    )
    topics = wi.split_topics(html, "Hujjat")
    assert [t.title for t in topics] == ["Hujjat", "Elektr", "Yong'in"]
    elektr = topics[1]
    assert [(c.title, c.body) for c in elektr.cards] == [
        ("", "<p>A</p>"),
        ("Vositalar", "<p>B</p><h3>Ichki</h3><p>C</p>"),
    ]
    assert "script" not in topics[2].cards[0].body


def test_bold_lines_and_plain_text():
    topics = wi.split_topics(
        "<p><strong>Birinchi</strong></p><p>a</p><p><b>Ikkinchi</b></p><p>b</p>"
    )
    assert [t.title for t in topics] == ["Birinchi", "Ikkinchi"]
    text = "1. Elektr xavfsizligi\nToki xavfli.\n- qo'lqop\n- gilamcha\n\n1.1 Yerga ulash\nMatn\n2. Yong'in\nMatn."
    topics = wi.split_topics(wi.text_to_html(text))
    assert [t.title for t in topics] == ["Elektr xavfsizligi", "Yong'in"]
    assert (
        "<li>qo&#x27;lqop</li>" in topics[0].cards[0].body
        or "<li>qo'lqop</li>" in topics[0].cards[0].body
    )
    assert topics[0].cards[1].title == "1.1 Yerga ulash"
    # "#" ishlatilsa, raqamli qatorlar sarlavha emas
    md = wi.split_topics(wi.text_to_html("# Mavzu\n1. Qadam\n2. Qadam"))
    assert len(md) == 1 and md[0].title == "Mavzu"


def test_docx_flow(client, trainer):
    tag = Tag.objects.create(name="Elektr")
    client.force_login(trainer)
    url = reverse("admin:curriculum_lesson_import")
    assert client.get(url).status_code == 200
    upload = io.BytesIO(make_docx())
    upload.name = "Qo'llanma.docx"
    response = client.post(url, {"step": "preview", "docx": upload})
    assert response.status_code == 302 and "?draft=" in response["Location"]
    page = client.get(response["Location"])
    rows = page.context["rows"]
    assert [r["title"] for r in rows] == ["Qo'llanma", "Elektr xavfsizligi", "Yong'in xavfsizligi"]
    assert rows[1]["images"] == 1 and rows[1]["subtitles"] == ["Himoya vositalari"]

    token = page.context["draft"]
    response = client.post(
        url,
        {
            "step": "create",
            "draft": token,
            "include": ["1", "2"],
            "title_1": "Elektr xavfsizligi (asos)",
            "hours_1": "2,5",
            "hours_2": "abc",
            "tags": [str(tag.pk)],
        },
    )
    assert response.status_code == 302
    lesson = Lesson.objects.get(title="Elektr xavfsizligi (asos)")
    assert lesson.hours == Decimal("2.5") and list(lesson.tags.all()) == [tag]
    kinds = list(lesson.media.values_list("kind", "title"))
    assert kinds == [("text", ""), ("image", ""), ("text", "Himoya vositalari")]
    assert lesson.media.get(kind="image").file.read() == png_bytes()
    assert Lesson.objects.get(title="Yong'in xavfsizligi").hours == 1
    assert not Lesson.objects.filter(title="Qo'llanma").exists()
    assert wi.load_draft(token) is None  # qoralama o'chdi
    assert client.get(f"{url}?draft={token}").context["expired"]


def test_paste_and_errors(client, trainer):
    client.force_login(trainer)
    url = reverse("admin:curriculum_lesson_import")
    response = client.post(
        url, {"step": "preview", "html": "<div>a</div>", "text": "# Bir\nmatn\n# Ikki\nmatn"}
    )
    rows = client.get(response["Location"]).context["rows"]
    assert [r["title"] for r in rows] == ["Bir", "Ikki"]

    bad = io.BytesIO(b"not a zip")
    bad.name = "x.docx"
    response = client.post(url, {"step": "preview", "docx": bad}, follow=True)
    assert "o&#x27;qib bo&#x27;lmadi" in response.content.decode()
    old = io.BytesIO(b"x")
    old.name = "eski.doc"
    response = client.post(url, {"step": "preview", "docx": old}, follow=True)
    assert ".docx" in response.content.decode()
    assert client.get(f"{url}?draft=../../etc").context["expired"]


def test_import_needs_permission(client, django_user_model):
    from django.contrib.auth.models import Permission

    user = django_user_model.objects.create_user(username="v", password="x", is_staff=True)
    user.user_permissions.add(Permission.objects.get(codename="view_lesson"))
    client.force_login(user)
    assert client.get(reverse("admin:curriculum_lesson_import")).status_code == 403


def test_old_drafts_cleaned(settings, tmp_path):
    import os
    import time

    settings.PRIVATE_MEDIA_ROOT = tmp_path
    token = wi.save_draft(wi.split_topics("<h1>A</h1><p>x</p>"), [])
    folder = tmp_path / "curriculum" / "import" / token
    assert (folder / "draft.json").exists()
    old = time.time() - 3 * 86400
    os.utime(folder / "draft.json", (old, old))
    wi.cleanup_drafts()
    assert not folder.exists()
