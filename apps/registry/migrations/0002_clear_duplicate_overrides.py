"""O'qish natijasidagi korxona/lavozim xodim kartasidagi bilan bir xil bo'lsa tozalanadi.

Sertifikatga tushadigan qiymat o'zgarmaydi (bo'sh bo'lsa xodim kartasidan olinadi), lekin admin
guruh sahifasida ularni ikkinchi marta ko'rmaydi va "qayta kiritish kerak" degan chalkashlik yo'qoladi.
"""

from django.db import migrations


def clear(apps, schema_editor):
    Participation = apps.get_model("registry", "TrainingParticipation")
    for p in Participation.objects.select_related("person"):
        changed = []
        if p.organization_id and p.organization_id == p.person.organization_id:
            p.organization_id = None
            changed.append("organization")
        if p.position and p.position.strip() == (p.person.position or "").strip():
            p.position = ""
            changed.append("position")
        if changed:
            p.save(update_fields=changed)


class Migration(migrations.Migration):
    dependencies = [("registry", "0001_initial")]

    operations = [migrations.RunPython(clear, migrations.RunPython.noop)]
