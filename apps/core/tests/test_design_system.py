import re
from io import BytesIO

import pytest
from django import forms
from django.core.files.uploadedfile import SimpleUploadedFile
from django.template import Context, Template
from django.urls import reverse
from PIL import Image

from apps.core.forms import StyleguideForm

LANGS = ["uz", "oz", "ru"]


def render(src, **ctx):
    return Template("{% load ui %}" + src).render(Context(ctx))


# --- Teglar ------------------------------------------------------------------------


def test_icon_decorative_by_default():
    html = render('{% icon "phone" "size-4" %}')
    assert html.startswith("<svg")
    assert 'aria-hidden="true"' in html
    assert 'class="shrink-0 size-4"' in html
    assert "<!--" not in html


def test_icon_with_label_is_accessible():
    html = render('{% icon "phone" label="Qo‘ng‘iroq" %}')
    assert 'role="img"' in html and 'aria-label="Qo‘ng‘iroq"' in html


def test_icon_rejects_path_traversal():
    from django.template import TemplateSyntaxError

    with pytest.raises(TemplateSyntaxError):
        render('{% icon "../settings" %}')


def test_illustration_svg_is_inline_and_decorative():
    html = render('{% illustration "classroom" cls="w-full" %}')
    # ichki SVG: CSS animatsiyalari kursorga javob berishi uchun
    assert html.startswith('<span class="ill w-full">') and 'class="i-scene i-classroom"' in html
    assert 'aria-hidden="true"' in html and "<title>" not in html
    assert 'width="480"' in html and 'height="360"' in html
    assert "<style" not in html and "style=" not in html  # CSP: inline style taqiqlangan


def test_illustration_with_alt_is_not_hidden():
    html = render('{% illustration "classroom" alt="Dars" %}')
    assert 'role="img" aria-label="Dars"' in html and "<title>Dars</title>" in html
    assert "aria-hidden" not in html


def _uploaded_jpeg(width=1600, height=900):
    buf = BytesIO()
    Image.new("RGB", (width, height), "#2F6F6A").save(buf, "JPEG")
    return SimpleUploadedFile("rasm.jpg", buf.getvalue(), content_type="image/jpeg")


def test_illustration_prefers_uploaded_image_as_webp(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path
    from django.core.files.storage import default_storage

    name = default_storage.save("uploads/rasm.jpg", _uploaded_jpeg())
    image = default_storage.open(name)
    image.name = name

    class Field:  # ImageFieldFile o'rniga yengil o'xshatma
        def __init__(self, f):
            self._f, self.name = f, f.name
            with Image.open(f) as im:
                self.width, self.height = im.size
            self.size = default_storage.size(name)

        def open(self, mode="rb"):
            self._f = default_storage.open(self.name, mode)

        def read(self, *a):
            return self._f.read(*a)

        def seek(self, *a):
            return self._f.seek(*a)

        def tell(self):
            return self._f.tell()

        def close(self):
            self._f.close()

    html = render('{% illustration "classroom" image=img alt="Sex" %}', img=Field(image))
    assert ".webp" in html and "srcset=" in html
    assert "i-scene" not in html
    widths = sorted(int(w) for w in re.findall(r" (\d+)w", html))
    assert widths == [480, 960, 1440]  # asl rasm 1600px: kattaroq yaratilmaydi
    assert len(list((tmp_path / "thumbs").rglob("*.webp"))) == 3


def test_form_field_marks_errors_for_screen_readers():
    form = StyleguideForm(data={})
    assert not form.is_valid()
    html = render("{% include 'components/form_field.html' with field=f %}", f=form["name"])
    assert 'aria-invalid="true"' in html
    assert f'aria-describedby="{form["name"].auto_id}_error"' in html
    assert 'class="field-error"' in html


def test_checkbox_field_renders_label_after_input():
    class F(forms.Form):
        ok = forms.BooleanField(label="Roziman")

    html = render("{% include 'components/form_field.html' with field=f %}", f=F()["ok"])
    assert html.index('type="checkbox"') < html.index("Roziman")


# --- Sahifalar ----------------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("lang", LANGS)
def test_home_has_layout_parts(client, lang):
    html = client.get(f"/{lang}/").content.decode()
    for marker in ('id="content"', 'id="cta-title"', 'id="verify"', "<footer", 'id="mobile-menu"'):
        assert marker in html
    assert "css/main.css" in html and "alpine-csp.min.js" in html


@pytest.mark.django_db
def test_pages_are_csp_clean(client, staff_user):
    """CSP inline skript/stilsiz: sahifalarda <script> faqat src bilan, style="" atributi yo'q.

    Istisno: schema.org JSON-LD (type="application/ld+json") bajarilmaydigan ma'lumot bloki.
    """
    client.force_login(staff_user)
    for url in ["/uz/", "/oz/", "/ru/", reverse("core:styleguide"), "/uz/yoq-sahifa/"]:
        html = client.get(url).content.decode()
        assert not re.search(
            r"<script(?![^>]*\b(?:src=|type=\"application/ld\+json\"))[^>]*>", html
        ), url
        assert not re.search(r"\sstyle=\"", html), url
        assert not re.search(r"\son[a-z]+=\"", html), url  # onclick= va h.k.


@pytest.mark.django_db
def test_styleguide_hidden_from_public(client):
    assert client.get(reverse("core:styleguide")).status_code == 403


@pytest.mark.django_db
def test_styleguide_for_staff(client, staff_user):
    client.force_login(staff_user)
    response = client.get(reverse("core:styleguide"))
    assert response.status_code == 200
    assert b"noindex" in response.content


@pytest.mark.django_db
def test_404_page_uses_design(client):
    response = client.get("/uz/yoq-sahifa/")
    assert response.status_code == 404
    assert b"404" in response.content and b"<footer" in response.content


def test_static_assets_exist(settings):
    static = settings.BASE_DIR / "static"
    for rel in [
        "css/main.css",
        "js/app.js",
        "js/vendor/htmx.min.js",
        "js/vendor/alpine-csp.min.js",
        "fonts/inter-latin.woff2",
        "fonts/inter-cyrillic-ext.woff2",
        "img/logo-mark.png",
        "img/logo-mark-white.png",
        "img/favicon-32.png",
    ]:
        assert (static / rel).exists(), rel
