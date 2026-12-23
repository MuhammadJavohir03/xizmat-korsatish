"""Tekshirish sahifasida sertifikatning o'zi (rasm) va PDF yuklab olish: endi standart holatda yoqilgan.

Mavjud sozlama ham yoqiladi (buyurtmachining talabi). Admin'da "Sertifikat blankasi → Tekshirish
sahifasi" bo'limida o'chirib qo'yish mumkin.
"""

from django.db import migrations, models


def enable(apps, schema_editor):
    apps.get_model("certificates", "CertificateSettings").objects.update(show_pdf_download=True)
    try:  # sozlama keshlanadi: yangi qiymat darhol ko'rinsin
        from django.core.cache import cache

        cache.clear()
    except Exception:  # noqa: BLE001
        pass


class Migration(migrations.Migration):

    dependencies = [
        ("certificates", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="certificatesettings",
            name="show_pdf_download",
            field=models.BooleanField(
                default=True,
                help_text='Yoqilgan: QR yoki raqam bilan tekshirganda sertifikat rasmi, "Yuklab olish" va "PDF\'ni ochish" tugmalari chiqadi (bekor qilingan va to\'xtatilganlarda chiqmaydi).',
                verbose_name="tekshirish sahifasida sertifikatning o'zi va PDF yuklab olish",
            ),
        ),
        migrations.RunPython(enable, migrations.RunPython.noop),
    ]
