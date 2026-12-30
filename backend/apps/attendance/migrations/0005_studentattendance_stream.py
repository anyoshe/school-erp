from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("academics", "0009_timetableentry_stream"),
        ("attendance", "0004_attendancealert"),
    ]

    operations = [
        migrations.AddField(
            model_name="studentattendance",
            name="stream",
            field=models.ForeignKey(
                blank=True,
                help_text="Class stream for this attendance mark.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="attendance_records",
                to="academics.stream",
            ),
        ),
        migrations.AlterField(
            model_name="studentattendance",
            name="section",
            field=models.ForeignKey(
                blank=True,
                help_text="Legacy educational stage — prefer stream.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="attendance_records",
                to="academics.section",
            ),
        ),
    ]
