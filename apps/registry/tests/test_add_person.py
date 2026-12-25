"""Guruh sahifasidagi "Tinglovchi qo'shish": korxona va lavozim bir marta kiritiladi."""

import importlib

import pytest
from django.apps import apps as django_apps
from django.urls import reverse

from apps.certificates import services
from apps.registry import importer
from apps.registry.models import Organization, Person, TrainingParticipation

pytestmark = pytest.mark.django_db

DATA = {
    "last_name": "Rahimov",
    "first_name": "Jasur",
    "middle_name": "",
    "organization": '"Yangi Zavod" MChJ',
    "position": "Payvandchi",
    "exam_score": 90,
    "passed": True,
}


def test_add_person_creates_person_and_org_once(group):
    participation, created = importer.add_person(group, DATA)
    assert created
    person = participation.person
    assert person.organization.name == '"Yangi Zavod" MChJ' and person.position == "Payvandchi"
    # o'qish natijasida takrorlanmaydi, lekin sertifikatga tushadi
    assert participation.organization is None and participation.position == ""
    assert participation.effective_position == "Payvandchi"
    draft = services.create_training_draft(participation)
    assert draft.data["organization"] == '"Yangi Zavod" MChJ'
    assert draft.data["position"] == "Payvandchi"

    # ikkinchi marta: o'sha xodim va korxona qayta ishlatiladi
    _p, created_again = importer.add_person(group, {**DATA, "organization": '"yangi zavod" mchj'})
    assert not created_again
    assert Organization.objects.filter(name__iexact='"Yangi Zavod" MChJ').count() == 1
    assert Person.objects.filter(last_name="Rahimov").count() == 1
    group.refresh_from_db()
    assert group.seats_taken == TrainingParticipation.objects.filter(group=group).count()


def test_admin_add_person_page(client, group, issuer):
    client.force_login(issuer)
    url = reverse("admin:training_traininggroup_add_person", args=[group.pk])
    assert client.get(url).status_code == 200
    response = client.post(url, {**DATA, "passed": "on", "another": "1"})
    assert response.status_code == 200
    body = response.content.decode()
    # keyingi tinglovchi uchun korxona va lavozim eslab qolinadi
    assert 'value="&quot;Yangi Zavod&quot; MChJ"' in body and 'value="Payvandchi"' in body
    assert TrainingParticipation.objects.filter(group=group, person__last_name="Rahimov").exists()
    response = client.post(url, {**DATA, "first_name": "Aziz", "passed": "on"})
    assert response.status_code == 302


def test_import_does_not_duplicate_org_and_position(group):
    from apps.registry.tests.test_import import GOOD, workbook

    batch = importer.create_batch(workbook(GOOD), group, None)
    importer.apply(batch)
    participation = TrainingParticipation.objects.get(group=group)
    assert participation.organization is None and participation.position == ""
    assert participation.effective_position == "Operator"
    assert participation.effective_organization.inn == "300000002"


def test_migration_clears_only_identical_overrides(group, person, organization):
    other = Organization.objects.create(name="Boshqa MChJ")
    same = TrainingParticipation.objects.create(
        group=group, person=person, organization=organization, position=person.position
    )
    person2 = Person.objects.create(last_name="B", first_name="C", organization=organization)
    differs = TrainingParticipation.objects.create(
        group=group, person=person2, organization=other, position="Boshliq"
    )
    module = importlib.import_module("apps.registry.migrations.0002_clear_duplicate_overrides")
    module.clear(django_apps, None)
    same.refresh_from_db()
    differs.refresh_from_db()
    assert same.organization_id is None and same.position == ""
    assert differs.organization_id == other.pk and differs.position == "Boshliq"


def test_group_form_shows_blank_signatures_as_placeholder(admin_client, group):
    from apps.certificates.models import CertificateSettings

    settings = CertificateSettings.load()
    settings.head_name = "N.U.Adilov"
    settings.save()
    body = admin_client.get(
        reverse("admin:training_traininggroup_change", args=[group.pk])
    ).content.decode()
    assert 'placeholder="N.U.Adilov"' in body
