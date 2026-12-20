from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("academics", "0007_timetable"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="section",
            name="capacity",
        ),
    ]
