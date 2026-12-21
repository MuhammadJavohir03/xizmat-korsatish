import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from apps.accounts import roles
from apps.accounts.models import User


def test_custom_user_model():
    assert get_user_model() is User


def test_full_name_order():
    user = User(username="u", last_name="Karimov", first_name="Aziz", middle_name="Botirovich")
    assert user.get_full_name() == "Karimov Aziz Botirovich"
    assert str(User(username="faqat_login")) == "faqat_login"


@pytest.mark.django_db
def test_roles_created_after_migrate():
    names = set(Group.objects.values_list("name", flat=True))
    assert set(roles.ROLES) <= names


@pytest.mark.django_db
def test_admin_role_has_all_permissions_and_sync_is_idempotent():
    admin_group = Group.objects.get(name=roles.ADMIN)
    assert admin_group.permissions.filter(codename="add_user").exists()
    assert set(roles.sync_roles().values()) == {0}


@pytest.mark.django_db
def test_sync_roles_keeps_manually_added_permissions():
    from django.contrib.auth.models import Permission

    group = Group.objects.get(name=roles.INSPECTOR)
    perm = Permission.objects.get(codename="view_user")
    group.permissions.add(perm)
    roles.sync_roles()
    assert group.permissions.filter(pk=perm.pk).exists()
