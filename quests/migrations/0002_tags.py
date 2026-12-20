from django.db import migrations


def fill_tags(apps, schema_editor):
    tag = apps.get_model("quests", "Tag")
    for name in ("Здоровье", "Учёба", "Спорт", "Работа", "Отдых", "Творчество"):
        tag.objects.get_or_create(name=name)


class Migration(migrations.Migration):
    dependencies = [("quests", "0001_initial")]
    operations = [migrations.RunPython(fill_tags, migrations.RunPython.noop)]
