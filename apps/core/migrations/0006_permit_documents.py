"""Ruxsatnoma va tasdiqnomalarning PDF'lari xizmatlarning batafsil sahifasiga.

Fayllar apps/core/permit_files/ da (ochiq davlat reyestridagi hujjatlar). Admin'da allaqachon yuklangan
PDF bo'lsa, unga tegilmaydi. №2092438 (mehnat muhofazasi xizmatlari bozori ishtirokchisi) bazada yo'q
bo'lsa yaratiladi va uchta xizmatga bog'lanadi.
"""

from pathlib import Path

from django.core.files import File
from django.db import migrations

FILES = Path(__file__).resolve().parent.parent / "permit_files"

REGISTRY = "https://license.gov.uz/registry/"

DOCUMENTS = {
    "№1853532": {
        "url": REGISTRY + "931249ab-fce5-47dc-a0e6-9c98cb099384",
        "services": ["bosim-ostidagi-qurilmalar"],
    },
    "№1924330": {
        "url": REGISTRY + "040d35e7-9416-4e78-8971-981860ae84e8",
        "services": ["qozonlar"],
    },
    "№1924327": {
        "url": REGISTRY + "55ba4ba1-bb4b-4b2e-b706-cb5fa4559e31",
        "services": ["yuk-kotarish-inshootlari"],
    },
    "№956664": {
        "url": REGISTRY + "cdb1758e-edcf-4dfe-a9e9-19ad36521dcc",
        "services": ["malaka-oshirish-va-qayta-tayyorlash"],
    },
    "№2092438": {
        "url": REGISTRY + "3e3c7413-8c71-4047-a60b-ca727bbb32e0",
        "services": [
            "kadrlar-malakasini-oshirish",
            "mehnat-muhofazasi-xizmati",
            "mehnat-muhofazasi-auditi",
        ],
        "create": {
            "kind": "notice",
            "registry_number": "X-132840879252",
            "title": (
                "Mehnatni muhofaza qilish sohasidagi xizmatlar bozorining professional "
                "ishtirokchisi sifatida faoliyat boshlanganligi to'g'risida tasdiqnoma",
                "Уведомление о начале деятельности профессионального участника рынка услуг "
                "в области охраны труда",
            ),
            "issuer": (
                "O'zbekiston Respublikasi Kambag'allikni qisqartirish va bandlik vazirligi",
                "Министерство по сокращению бедности и занятости Республики Узбекистан",
            ),
            "activity": (
                "Tashkilotlarda mehnatni muhofaza qilish sohasidagi xizmat vazifasini amalga oshirish.\n"
                "Mehnatni muhofaza qilish sohasi mutaxassislarining malakasini oshirish va qayta "
                "tayyorlash.\n"
                "Tashkilotlarda mehnatni muhofaza qilish sohasida audit o'tkazish.",
                "Выполнение функций службы охраны труда в организациях.\n"
                "Повышение квалификации и переподготовка специалистов в области охраны труда.\n"
                "Проведение аудита в области охраны труда в организациях.",
            ),
        },
    },
}


def attach(apps, schema_editor):
    from apps.core.translit import to_cyrillic

    Permit = apps.get_model("core", "Permit")
    Service = apps.get_model("services", "Service")
    for number, data in DOCUMENTS.items():
        permit = Permit.objects.filter(number=number).first()
        if permit is None:
            spec = data.get("create")
            if spec is None:
                continue
            last = Permit.objects.order_by("-order").values_list("order", flat=True).first()
            permit = Permit(
                number=number,
                kind=spec["kind"],
                registry_number=spec["registry_number"],
                order=(last or 0) + 1,
                is_active=True,
            )
            for field in ("title", "issuer", "activity"):
                uz, ru = spec[field]
                setattr(permit, field, uz)
                setattr(permit, f"{field}_uz", uz)
                setattr(permit, f"{field}_oz", to_cyrillic(uz))
                setattr(permit, f"{field}_ru", ru)
            permit.save()
        stem = number.replace("№", "")
        changed = []
        if not permit.official_url:
            permit.official_url = data["url"]
            changed.append("official_url")
        if not permit.file:
            with (FILES / f"{stem}.pdf").open("rb") as fh:
                permit.file.save(f"{stem}.pdf", File(fh), save=False)
            with (FILES / f"{stem}.webp").open("rb") as fh:
                permit.preview.save(f"{stem}.webp", File(fh), save=False)
            changed += ["file", "preview"]
        if changed:
            permit.save(update_fields=changed)
        services = Service.objects.filter(slug_uz__in=data["services"])
        permit.services.add(*services)

    try:
        from django.core.cache import cache

        cache.clear()
    except Exception:  # noqa: BLE001 — kesh bo'lmasa ham migratsiya to'xtamasin
        pass


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0005_permit_services_preview"),
        ("services", "0007_service_objects_title"),
    ]

    operations = [migrations.RunPython(attach, migrations.RunPython.noop)]
