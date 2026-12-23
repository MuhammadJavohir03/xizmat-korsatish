"""Yangi yo'nalish: "Kadrlar malakasini oshirish va qayta tayyorlash" (tasdiqnoma №956664).

Faqat seed qilingan bazaga qo'shiladi (mehnat muhofazasi o'qitish xizmati bor bo'lsa); bo'sh bazada
seed_demo o'zi yaratadi. Matnlar shu yerda muzlatilgan (seed_demo.py dagi bilan bir xil).
Tasdiqnoma hali o'qitish xizmatiga bog'langan bo'lsa, yangi yo'nalishga o'tkaziladi.
"""

from django.db import migrations

from apps.core.translit import slugify_any, to_cyrillic

KEY = "malaka-oshirish-va-qayta-tayyorlash"
TRAINING = "kadrlar-malakasini-oshirish"

FIELDS = {
    "title": (
        "Kadrlar malakasini oshirish va qayta tayyorlash",
        "Повышение квалификации и переподготовка кадров",
    ),
    "short_title": ("Kadrlar malakasini oshirish", "Повышение квалификации кадров"),
    "menu_hint": (
        "Malaka oshirish va qayta tayyorlash kurslari",
        "Курсы повышения квалификации и переподготовки",
    ),
    "short_description": (
        "Korxona xodimlarining malakasini oshiramiz va ularni qayta tayyorlaymiz. Kurslar Oliy ta'lim, "
        "fan va innovatsiyalar vazirligi tasdiqnomasi asosida o'tkaziladi.",
        "Повышаем квалификацию и проводим переподготовку работников предприятий. Курсы проводятся "
        "на основании уведомления Министерства высшего образования, науки и инноваций.",
    ),
    "objects_text": (
        "Muhandis-texnik xodimlar\nXavfli ishlab chiqarish obyektlari xodimlari\n"
        "Bo'linma rahbarlari va mutaxassislar\nYangi lavozimga o'tayotgan xodimlar",
        "Инженерно-технические работники\nРаботники опасных производственных объектов\n"
        "Руководители подразделений и специалисты\nРаботники, переходящие на новую должность",
    ),
    "audience": ("Korxona va tashkilotlar xodimlari", "Работники предприятий и организаций"),
    "frequency": ("Kurs dasturiga ko'ra", "По программе курса"),
    "duration": ("Kurs dasturiga ko'ra", "По программе курса"),
    "result": ("Imtihon va QR kodli sertifikat", "Экзамен и сертификат с QR-кодом"),
    "price_unit": ("tinglovchi uchun", "за слушателя"),
    "deliverables_text": (
        "QR kodli sertifikat (reyestrda tekshiriladi)\nImtihon bayonnomasi\nTinglovchilar ro'yxati",
        "Сертификат с QR-кодом (проверяется в реестре)\nПротокол экзамена\nСписок слушателей",
    ),
}
STEPS = [
    ("Ariza", "Xodimlar ro'yxati va o'qitish yo'nalishi aniqlanadi."),
    ("O'qish", "Tasdiqlangan o'quv dasturi bo'yicha nazariy va amaliy mashg'ulotlar."),
    ("Imtihon", "Attestatsiya komissiyasi bilimni tekshiradi."),
    ("Sertifikat", "Har bir tinglovchiga reyestr raqami va QR kodli sertifikat beriladi."),
]
DOCUMENTS = [
    "Xodimlar ro'yxati (F.I.Sh., lavozimi)",
    "Ma'lumoti to'g'risidagi hujjat nusxasi",
    "Korxona rekvizitlari",
    "Shartnoma",
]


def _tr(field: str, uz: str, ru: str = "") -> dict:
    data = {f"{field}_uz": uz, f"{field}_oz": to_cyrillic(uz)}
    if ru:
        data[f"{field}_ru"] = ru
    return data


def forwards(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    ServiceStep = apps.get_model("services", "ServiceStep")
    ServiceDocument = apps.get_model("services", "ServiceDocument")
    Permit = apps.get_model("core", "Permit")

    training = Service.objects.filter(slug_uz=TRAINING).first()
    if training is None or Service.objects.filter(slug_uz=KEY).exists():
        return

    # O'qitish xizmatidan keyingi o'ringa: keyingilarini bittaga suramiz.
    for later in Service.objects.filter(order__gt=training.order).order_by("-order"):
        later.order += 1
        later.save(update_fields=["order"])

    values = {}
    for field, (uz, ru) in FIELDS.items():
        values |= _tr(field, uz, ru)
    service = Service.objects.create(
        **values,
        slug_uz=KEY,
        slug_oz=KEY,
        slug_ru=slugify_any(FIELDS["short_title"][1]),
        icon="book-open",
        illustration="qualification",
        is_primary=True,
        is_active=True,
        order=training.order + 1,
    )
    for i, (title, text) in enumerate(STEPS, 1):
        ServiceStep.objects.create(
            service=service, order=i, **_tr("title", title), **_tr("text", text)
        )
    for i, title in enumerate(DOCUMENTS, 1):
        ServiceDocument.objects.create(service=service, order=i, **_tr("title", title))

    Permit.objects.filter(number="№956664", service=training).update(service=service)

    from django.core.cache import cache

    try:
        cache.clear()
    except Exception:  # noqa: BLE001 - kesh jadvali hali yaratilmagan bo'lishi mumkin
        pass


class Migration(migrations.Migration):
    dependencies = [
        ("services", "0005_alter_service_illustration"),
        ("core", "0004_alter_homesection_illustration"),
    ]

    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
