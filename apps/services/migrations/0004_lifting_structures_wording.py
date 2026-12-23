"""Matn: "yuk ko'tarish kranlari" emas, "yuk ko'tarish inshootlari" (ruxsatnomadagi nom).

Bazadagi mavjud kontentda faqat aniq iboralar almashtiriladi (uz, oz, ru), admin'da yozilgan boshqa
matnlarga tegilmaydi. Slug'lar o'zgarmaydi: eski manzillar ishlashda davom etadi.
Mehnat muhofazasi auditi xizmatining rasmi: o'lchov shkalasi o'rniga hujjat tekshirayotgan auditor.
"""

from django.db import migrations, models

REPLACEMENTS = [
    # uz (lotin)
    ("Yuk ko'tarish kranlari", "Yuk ko'tarish inshootlari"),
    ("yuk ko'tarish kranlari", "yuk ko'tarish inshootlari"),
    ("Kran pasporti", "Inshoot pasporti"),
    # oz (kirill)
    ("Юк кўтариш кранлари", "Юк кўтариш иншоотлари"),
    ("юк кўтариш кранлари", "юк кўтариш иншоотлари"),
    ("Кран паспорти", "Иншоот паспорти"),
    # ru
    ("Грузоподъёмные краны", "Грузоподъёмные сооружения"),
    ("грузоподъёмных кранов", "грузоподъёмных сооружений"),
    ("грузоподъёмные краны", "грузоподъёмные сооружения"),
    ("эксплуатирующие краны", "эксплуатирующие грузоподъёмные сооружения"),
    # sarlavhadagi takror: "inshootlarni (yuk ko'tarish inshootlari)" (yuqoridagilardan keyin)
    (
        "qo'llaniladigan texnik qurilmalar va inshootlarni (yuk ko'tarish inshootlari)",
        "qo'llaniladigan yuk ko'tarish inshootlarini",
    ),
    (
        "қўлланиладиган техник қурилмалар ва иншоотларни (юк кўтариш иншоотлари)",
        "қўлланиладиган юк кўтариш иншоотларини",
    ),
    (
        "технических устройств и сооружений (грузоподъёмных сооружений), применяемых",
        "грузоподъёмных сооружений, применяемых",
    ),
]

MODELS = [
    ("services", "Service"),
    ("services", "ServiceStep"),
    ("services", "ServiceDocument"),
    ("core", "StaticPage"),
    ("core", "HomeSection"),
    ("core", "Feature"),
]


def _replace(text: str) -> str:
    for old, new in REPLACEMENTS:
        text = text.replace(old, new)
    return text


def forwards(apps, schema_editor):
    for app_label, name in MODELS:
        model = apps.get_model(app_label, name)
        fields = [
            f.name
            for f in model._meta.concrete_fields
            if isinstance(f, models.CharField | models.TextField) and not f.name.startswith("slug")
        ]
        for obj in model.objects.all():
            changed = []
            for field in fields:
                value = getattr(obj, field)
                if value and (new := _replace(value)) != value:
                    setattr(obj, field, new)
                    changed.append(field)
            if changed:
                obj.save(update_fields=changed)

    Service = apps.get_model("services", "Service")
    Service.objects.filter(slug_uz="mehnat-muhofazasi-auditi", illustration="gauge-dial").update(
        illustration="document-audit"
    )

    # Menyu va header keshda turadi (bazadagi kesh qayta ishga tushirishda tozalanmaydi).
    from django.core.cache import cache

    try:
        cache.clear()
    except Exception:  # noqa: BLE001 - kesh jadvali hali yaratilmagan bo'lishi mumkin
        pass


class Migration(migrations.Migration):
    dependencies = [
        ("services", "0003_alter_service_illustration"),
        ("core", "0003_alter_homesection_illustration"),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
