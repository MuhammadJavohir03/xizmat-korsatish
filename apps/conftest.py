"""Sertifikat, reyestr va o'quv modullari testlari uchun umumiy fixture'lar."""

import datetime as dt

import pytest
from django.contrib.auth.models import Group

from apps.accounts.roles import CERTIFICATE_ISSUER, sync_roles
from apps.registry.models import Organization, Person, TrainingParticipation
from apps.training.models import Course, TrainingGroup


@pytest.fixture
def course(db):
    return Course.objects.create(
        title="Mehnat muhofazasi", hours=40, certificate_validity_months=36
    )


@pytest.fixture
def group(course):
    return TrainingGroup.objects.create(
        course=course,
        code="MM-2026-01",
        start_date=dt.date(2026, 3, 2),
        end_date=dt.date(2026, 3, 6),
        chairman_name="A. Raisov",
        head_name="B. Rahbarov",
        inspector_name="C. Inspektorov",
    )


@pytest.fixture
def organization(db):
    return Organization.objects.create(name='"Namuna" MChJ', inn="300000001")


@pytest.fixture
def person(organization):
    return Person.objects.create(
        last_name="Karimov",
        first_name="Aziz",
        middle_name="Botirovich",
        birth_date=dt.date(1990, 5, 1),
        organization=organization,
        pinfl="12345678901234",
        passport="AA1234567",
    )


@pytest.fixture
def participation(group, person):
    return TrainingParticipation.objects.create(
        group=group, person=person, exam_score=90, passed=True
    )


@pytest.fixture
def issuer(django_user_model):
    sync_roles()
    user = django_user_model.objects.create_user(
        username="beruvchi", password="Parol-12345", is_staff=True
    )
    user.groups.add(Group.objects.get(name=CERTIFICATE_ISSUER))
    return user


@pytest.fixture
def issued(participation):
    from apps.certificates import services

    return services.issue(services.create_training_draft(participation))
