from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("academics", "0009_timetableentry_stream"),
        ("assessments", "0002_exam_hall_sitting_seat"),
    ]

    operations = [
        migrations.AddField(
            model_name="assessment",
            name="stream",
            field=models.ForeignKey(
                blank=True,
                help_text="Class stream for this assessment roster.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="assessments",
                to="academics.stream",
            ),
        ),
        migrations.AlterField(
            model_name="assessment",
            name="section",
            field=models.ForeignKey(
                blank=True,
                help_text="Legacy — prefer stream for class grouping.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="assessments",
                to="academics.section",
            ),
        ),
    ]
