"""Ruxsat hujjati: bitta xizmat o'rniga bir nechta xizmat (M2M) va PDF'ning birinchi sahifa rasmi.

Eski "tegishli xizmat" bog'lanishi yangi ro'yxatga ko'chiriladi, keyin eski maydon o'chiriladi.
"""

from django.db import migrations, models


def copy_service_to_services(apps, schema_editor):
    Permit = apps.get_model("core", "Permit")
    for permit in Permit.objects.exclude(service=None):
        permit.services_new.add(permit.service_id)


def copy_back(apps, schema_editor):
    Permit = apps.get_model("core", "Permit")
    for permit in Permit.objects.all():
        first = permit.services_new.order_by("order", "pk").first()
        if first:
            permit.service_id = first.pk
            permit.save(update_fields=["service"])


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0004_alter_homesection_illustration"),
        ("services", "0007_service_objects_title"),
    ]

    operations = [
        migrations.AddField(
            model_name="permit",
            name="preview",
            field=models.ImageField(
                blank=True,
                help_text="Bo'sh qoldiring: PDF yuklanganda avtomatik yaratiladi.",
                upload_to="permits/previews/",
                verbose_name="birinchi sahifa rasmi",
            ),
        ),
        migrations.AlterField(
            model_name="permit",
            name="file",
            field=models.FileField(
                blank=True,
                help_text="Xizmat sahifasida ko'rsatiladi. Birinchi sahifasidan rasm avtomatik olinadi.",
                upload_to="permits/",
                verbose_name="PDF fayl",
            ),
        ),
        migrations.AddField(
            model_name="permit",
            name="services_new",
            field=models.ManyToManyField(blank=True, related_name="+", to="services.service"),
        ),
        migrations.RunPython(copy_service_to_services, copy_back),
        migrations.RemoveField(model_name="permit", name="service"),
        migrations.RenameField(model_name="permit", old_name="services_new", new_name="services"),
        migrations.AlterField(
            model_name="permit",
            name="services",
            field=models.ManyToManyField(
                blank=True,
                help_text="Hujjat shu xizmatlarning batafsil sahifasida chiqadi.",
                related_name="permits",
                to="services.service",
                verbose_name="tegishli xizmatlar",
            ),
        ),
    ]
