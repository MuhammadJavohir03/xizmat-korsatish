"""d) bosqichi: kurslar, qonunchilik, blog, FAQ, hududlar va mijozlar sahifalari."""

import datetime as dt

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone, translation

from apps.blog.models import BlogCategory, Post, Tag
from apps.clients.models import Testimonial as ClientReview
from apps.faq.models import FAQCategory, FAQItem
from apps.leads.models import Lead
from apps.legislation.models import DocumentType, FineRule, LegalCategory, LegalDocument
from apps.regions.models import Region
from apps.training.models import Course, TrainingGroup

LANGS = ["uz", "oz", "ru"]
PAGES = [
    "training:list",
    "training:schedule",
    "legislation:list",
    "blog:list",
    "faq:list",
    "regions:list",
    "clients:list",
]


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()


@pytest.fixture
def seeded(db):
    call_command("seed_demo", "--demo-courses", verbosity=0)


@pytest.fixture
def legal(db):
    law = DocumentType.objects.create(name="Qonun")
    rule = DocumentType.objects.create(name="Qoidalar")
    cat = LegalCategory.objects.create(name="Sanoat xavfsizligi")
    doc = LegalDocument.objects.create(
        doc_type=law,
        category=cat,
        number="O'RQ-57",
        date=dt.date(2006, 9, 25),
        title="Xavfli ishlab chiqarish obyektlarining sanoat xavfsizligi to'g'risida",
        changed_at=dt.date(2025, 1, 10),
        change_note="Yangi tahrir",
    )
    LegalDocument.objects.create(
        doc_type=rule, number="123", date=dt.date(2020, 1, 1), title="Kranlar qoidalari"
    )
    LegalDocument.objects.create(doc_type=rule, title="Yashirin hujjat", is_active=False)
    return doc


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", PAGES)
def test_pages_200_empty_db(client, db, lang, name):
    with translation.override(lang):
        url = reverse(name)
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("lang", LANGS)
def test_seeded_detail_pages_200(client, seeded, lang):
    with translation.override(lang):
        urls = [reverse(n) for n in PAGES]
        urls += [c.get_absolute_url() for c in Course.objects.all()]
        urls += [r.get_absolute_url() for r in Region.objects.all()]
    for url in urls:
        assert client.get(url).status_code == 200, url


def test_seed_regions_and_faq(seeded):
    assert Region.objects.count() == 14
    assert Region.objects.filter(is_office=True).count() == 1
    assert FAQItem.objects.filter(show_on_home=True).exists()
    call_command("seed_demo", "--demo-courses", verbosity=0)  # takrorlanmaydi
    assert Region.objects.count() == 14
    assert TrainingGroup.objects.filter(code__startswith="DEMO-").count() == 3


def test_footer_has_regions(client, seeded):
    body = client.get("/uz/").content.decode()
    assert "Farg&#x27;ona viloyati" in body or "Farg'ona viloyati" in body


def test_home_shows_groups_and_faq(client, seeded):
    body = client.get("/uz/").content.decode()
    assert "DEMO-" in body
    assert FAQItem.objects.filter(show_on_home=True).first().question_uz in body.replace(
        "&#x27;", "'"
    )


# --- Kurslar -------------------------------------------------------------------------


def test_schedule_hides_private_finished_and_full(client, course):
    today = timezone.localdate()
    TrainingGroup.objects.create(
        course=course, code="OPEN-1", start_date=today, end_date=today + dt.timedelta(days=3)
    )
    TrainingGroup.objects.create(
        course=course,
        code="HIDDEN-1",
        start_date=today,
        end_date=today + dt.timedelta(days=3),
        is_public=False,
    )
    TrainingGroup.objects.create(
        course=course,
        code="OLD-1",
        start_date=today - dt.timedelta(days=30),
        end_date=today - dt.timedelta(days=25),
    )
    TrainingGroup.objects.create(
        course=course,
        code="FULL-1",
        start_date=today,
        end_date=today + dt.timedelta(days=3),
        seats_total=10,
        seats_taken=10,
    )
    body = client.get(reverse("training:schedule")).content.decode()
    assert "OPEN-1" in body
    assert "HIDDEN-1" not in body
    assert "OLD-1" not in body
    assert "FULL-1" in body and "?kurs=" in body
    assert body.count("guruh=OPEN-1") == 1
    assert "guruh=FULL-1" not in body  # o'rin yo'q: yozilish tugmasi chiqmaydi


def test_inactive_course_404(client, course):
    course.is_active = False
    course.save()
    assert client.get(course.get_absolute_url()).status_code == 404


def test_course_detail_shows_program_and_hours(client, course):
    course.program_uz = "Kirish\n- Xavfni baholash"
    course.hours_managers = 72
    course.save()
    body = client.get(course.get_absolute_url()).content.decode()
    assert "Xavfni baholash" in body
    assert "72" in body
    assert f"?kurs={course.slug}" in body


def test_enroll_link_prefills_course_and_group(client, course):
    today = timezone.localdate()
    group = TrainingGroup.objects.create(
        course=course, code="MM-9", start_date=today, end_date=today + dt.timedelta(days=2)
    )
    body = client.get(reverse("leads:submit") + "?guruh=MM-9").content.decode()
    assert course.title in body and "MM-9" in body
    response = client.post(
        reverse("leads:submit"),
        {
            "name": "Ali Valiyev",
            "phone": "+998 90 123-45-67",
            "consent": "on",
            "training_group": group.pk,
        },
    )
    assert response.status_code == 302
    lead = Lead.objects.get()
    assert lead.training_group == group
    assert lead.course == course  # guruhdan olinadi


def test_enroll_ignores_unknown_or_private_group(client, course):
    today = timezone.localdate()
    TrainingGroup.objects.create(
        course=course,
        code="SECRET",
        start_date=today,
        end_date=today + dt.timedelta(days=2),
        is_public=False,
    )
    body = client.get(reverse("leads:submit") + "?guruh=SECRET").content.decode()
    assert course.title not in body  # yashirin guruh tanlanmaydi


# --- Qonunchilik ---------------------------------------------------------------------


def test_legislation_search_and_filters(client, legal):
    url = reverse("legislation:list")
    body = client.get(url).content.decode()
    assert "O&#x27;RQ-57" in body and "Kranlar qoidalari" in body
    assert "Yashirin hujjat" not in body
    body = client.get(url, {"q": "kran"}).content.decode()
    assert "Kranlar qoidalari" in body and "O&#x27;RQ-57" not in body
    body = client.get(url, {"yil": "2006"}).content.decode()
    assert "O&#x27;RQ-57" in body and "Kranlar qoidalari" not in body
    body = client.get(url, {"bolim": legal.category.slug}).content.decode()
    assert "Kranlar qoidalari" not in body
    body = client.get(
        url, {"tur": "abc", "yil": "x"}
    ).content.decode()  # noto'g'ri qiymat: filtr yo'q
    assert "Kranlar qoidalari" in body


def test_legislation_htmx_returns_partial(client, legal):
    response = client.get(
        reverse("legislation:list"),
        {"q": "kran"},
        HTTP_HX_REQUEST="true",
        HTTP_HX_TARGET="legal-results",
    )
    body = response.content.decode()
    assert response.status_code == 200
    assert body.lstrip().startswith('<div id="legal-results"')
    assert "<html" not in body


def test_legislation_detail_and_changes(client, legal):
    assert client.get(legal.get_absolute_url()).status_code == 200
    body = client.get(reverse("legislation:list")).content.decode()
    assert "Yangi tahrir" in body
    hidden = LegalDocument.objects.get(is_active=False)
    assert client.get(hidden.get_absolute_url()).status_code == 404


def test_fines_in_som_when_bhm_set(client, legal):
    from apps.core.models import SiteSettings

    FineRule.objects.create(violation="Uskunani tekshiruvsiz ishlatish", bhm_min=5, bhm_max=10)
    body = client.get(reverse("legislation:list")).content.decode()
    assert "Uskunani tekshiruvsiz ishlatish" in body
    assert "So&#x27;m" not in body
    settings = SiteSettings.load()
    settings.bhm_amount = 412000
    settings.save()
    body = client.get(reverse("legislation:list")).content.decode()
    assert "2" in body and "060" in body  # 5 × 412 000 = 2 060 000


# --- Blog ----------------------------------------------------------------------------


def test_blog_only_published(client, db):
    cat = BlogCategory.objects.create(name="Yangiliklar")
    tag = Tag.objects.create(name="Kranlar")
    live = Post.objects.create(
        title="Chop etilgan maqola",
        body="<p>" + "so'z " * 450 + "</p>",
        status="published",
        category=cat,
    )
    live.tags.add(tag)
    Post.objects.create(title="Qoralama maqola", status="draft")
    Post.objects.create(
        title="Kelajakdagi maqola",
        status="published",
        published_at=timezone.now() + dt.timedelta(days=1),
    )
    body = client.get(reverse("blog:list")).content.decode()
    assert "Chop etilgan maqola" in body
    assert "Qoralama maqola" not in body and "Kelajakdagi maqola" not in body
    assert live.reading_minutes == 3
    assert client.get(live.get_absolute_url()).status_code == 200
    assert client.get(cat.get_absolute_url()).status_code == 200
    assert client.get(tag.get_absolute_url()).status_code == 200
    assert tag.slug == "kranlar"
    draft = Post.objects.get(status="draft")
    assert client.get(draft.get_absolute_url()).status_code == 404


def test_blog_slug_redirects_to_current_language(client, db):
    post = Post.objects.create(title="Xavfsizlik", title_ru="Безопасность", status="published")
    assert post.slug_ru and post.slug_ru != post.slug_uz
    with translation.override("ru"):
        url = reverse("blog:detail", kwargs={"slug": post.slug_uz})
    response = client.get(url)
    assert response.status_code == 301
    assert post.slug_ru in response["Location"]


# --- FAQ, hududlar, mijozlar ------------------------------------------------------------


def test_faq_search(client, db):
    group = FAQCategory.objects.create(name="Sertifikatlar")
    FAQItem.objects.create(
        category=group, question="QR kodni qanday tekshiraman?", answer="Skanerlang."
    )
    FAQItem.objects.create(category=group, question="Narx qancha?", answer="Kalkulyatorda.")
    body = client.get(reverse("faq:list"), {"q": "qr"}).content.decode()
    assert "QR kodni" in body and "Narx qancha" not in body
    body = client.get(reverse("faq:list"), {"q": "yo'q-narsa"}).content.decode()
    assert "QR kodni" not in body


def test_region_footer_cache_cleared_on_save(client, db):
    region = Region.objects.create(name_uz="Navoiy viloyati")
    assert "Navoiy viloyati" in client.get("/uz/").content.decode()
    region.is_active = False
    region.save()
    assert "Navoiy viloyati" not in client.get("/uz/").content.decode()


def test_testimonials_on_clients_and_about(client, db):
    ClientReview.objects.create(
        author_name="A. Karimov", company="Namuna MChJ", text="Tez va sifatli.", rating=4
    )
    ClientReview.objects.create(author_name="Yashirin", text="...", is_active=False)
    for url in (reverse("clients:list"), reverse("core:about")):
        body = client.get(url).content.decode()
        assert "Tez va sifatli." in body
        assert "Yashirin" not in body


def test_menu_has_no_pending_links(client, db):
    body = client.get("/uz/").content.decode()
    assert 'href="#"' not in body
