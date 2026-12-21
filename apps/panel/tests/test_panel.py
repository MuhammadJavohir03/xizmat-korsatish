import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_panel_requires_staff_login(client):
    response = client.get(reverse("panel:index"))
    assert response.status_code == 302
    assert reverse("admin:login") in response.headers["Location"]


@pytest.mark.django_db
def test_panel_open_for_staff(client, staff_user):
    client.force_login(staff_user)
    response = client.get(reverse("panel:index"))
    assert response.status_code == 200
    assert b"noindex" in response.content
