"""Rollar (Group) va ularning huquqlari: kodda yagona manba.

`sync_roles()` har `migrate`dan keyin avtomatik ishlaydi (post_migrate) va `python manage.py sync_roles`
bilan qo'lda ham ishga tushiriladi. U **qo'shuvchi**: guruhga bu yerda yozilgan huquqlarni qo'shadi,
admin'dan qo'lda qo'shilgan huquqlarni olib tashlamaydi.

Huquq yozuvi:
    "app_label.codename"  aniq huquq
    "app_label.*"         ilovaning hamma huquqlari
    "app_label.view_*"    ilovaning hamma ko'rish huquqlari

Hali yaratilmagan ilovalarning huquqlari jimgina o'tkazib yuboriladi va ilova migratsiya qilinganda qo'shiladi.
"""

from django.contrib.auth.models import Group, Permission

ADMIN = "Admin"
MANAGER = "Menejer"
CONTENT_EDITOR = "Kontent muharriri"
CERTIFICATE_ISSUER = "Sertifikat beruvchi"
INSPECTOR = "Inspektor"
TRAINER = "Trener"

ALL = "__all__"

CONTENT_APPS = [
    "core",
    "services",
    "industries",
    "training",
    "legislation",
    "blog",
    "faq",
    "regions",
    "clients",
]

ROLES: dict[str, list[str] | str] = {
    ADMIN: ALL,
    MANAGER: [
        "leads.*",
        "bot.*",
        "registry.view_*",
        "certificates.view_*",
        "training.view_*",
        "services.view_*",
        "curriculum.view_*",
    ],
    CONTENT_EDITOR: [*(f"{app}.*" for app in CONTENT_APPS), "curriculum.*"],
    CERTIFICATE_ISSUER: [
        "registry.*",
        "certificates.*",  # issue_certificate va revoke_certificate shu yerda
        "training.view_*",
        "curriculum.view_*",
    ],
    # Korxonaga chiqib dars o'tadigan trener: materiallarni tayyorlaydi va ko'radi.
    TRAINER: [
        "curriculum.*",
        "training.view_*",
        "registry.view_organization",
        "registry.view_trainingparticipation",
    ],
    INSPECTOR: [
        "registry.view_organization",
        "registry.view_equipment",
        "registry.add_equipment",
        "registry.change_equipment",
        "registry.view_inspection",
        "registry.add_inspection",
        "registry.change_inspection",
        "registry.view_inspectionattachment",
        "registry.add_inspectionattachment",
        "registry.change_inspectionattachment",
    ],
}


def _resolve(spec: str):
    app_label, _, codename = spec.partition(".")
    qs = Permission.objects.filter(content_type__app_label=app_label)
    if codename == "*":
        return qs
    if codename.endswith("*"):
        return qs.filter(codename__startswith=codename[:-1])
    return qs.filter(codename=codename)


def sync_roles(using: str = "default") -> dict[str, int]:
    """Guruhlarni yaratadi va huquqlarni qo'shadi. Har guruhga qo'shilgan huquqlar sonini qaytaradi."""
    added: dict[str, int] = {}
    for name, specs in ROLES.items():
        group, _ = Group.objects.using(using).get_or_create(name=name)
        if specs == ALL:
            perms = Permission.objects.using(using).all()
        else:
            perms = Permission.objects.none()
            for spec in specs:
                perms = perms | _resolve(spec).using(using)
        existing = set(group.permissions.values_list("pk", flat=True))
        new_ids = set(perms.values_list("pk", flat=True)) - existing
        if new_ids:
            group.permissions.add(*new_ids)
        added[name] = len(new_ids)
    return added
