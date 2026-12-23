"""Admin bosh sahifasi (kartochkalar) va ish bo'yicha guruhlangan chap menyu."""

import pytest
from django.contrib import admin
from django.urls import reverse

from apps.core import admin_menu
from apps.leads.models import Lead

pytestmark = pytest.mark.django_db


@pytest.fixture
def superuser(django_user_model):
    return django_user_model.objects.create_superuser("bosh", "bosh@example.com", "Parol-12345")


def test_dashboard_shows_cards_stats_and_recent(client, superuser, issued):
    Lead.objects.create(name="Mijoz", phone="+998901234567", consent=True)
    client.force_login(superuser)
    html = client.get(reverse("admin:index")).content.decode()
    assert "dash-card" in html
    assert reverse("admin:certificates_certificate_changelist") in html
    assert reverse("admin:training_traininggroup_changelist") in html
    assert "Mijoz" in html  # oxirgi arizalar
    assert f"№ {issued.number}" in html  # oxirgi sertifikatlar
    assert reverse("admin:certificates_certificate_pdf", args=[issued.pk]) in html


def test_dashboard_hides_cards_without_permission(client, issuer):
    """Sertifikat beruvchi rolida arizalar va sayt sozlamalari kartochkasi chiqmaydi."""
    client.force_login(issuer)
    html = client.get(reverse("admin:index")).content.decode()
    assert reverse("admin:certificates_certificate_changelist") in html
    assert reverse("admin:core_sitesettings_changelist") not in html


def test_sidebar_lists_every_registered_model():
    """Yangi model admin'ga qo'shilsa, menyuga ham qo'shilishi kerak (aks holda yashirin qoladi)."""
    registered = {model._meta.label for model in admin.site._registry}
    assert registered - admin_menu.LISTED == set()


def test_sidebar_hides_items_without_permission(rf, issuer):
    request = rf.get("/")
    request.user = issuer
    items = {
        item["link"]: item["permission"](request)
        for group in admin_menu.sidebar(request)
        for item in group["items"]
        if "permission" in item
    }
    assert items[reverse("admin:certificates_certificate_changelist")] is True
    assert items[reverse("admin:core_sitesettings_changelist")] is False
