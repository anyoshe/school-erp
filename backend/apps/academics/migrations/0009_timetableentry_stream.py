from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("academics", "0008_remove_section_capacity"),
    ]

    operations = [
        migrations.AlterField(
            model_name="timetableentry",
            name="section",
            field=models.ForeignKey(
                blank=True,
                help_text="Legacy educational-section grid — prefer stream.",
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="timetable_entries",
                to="academics.section",
            ),
        ),
        migrations.AddField(
            model_name="timetableentry",
            name="stream",
            field=models.ForeignKey(
                blank=True,
                help_text="Class stream for this timetable cell.",
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="timetable_entries",
                to="academics.stream",
            ),
        ),
        migrations.AddConstraint(
            model_name="timetableentry",
            constraint=models.UniqueConstraint(
                condition=models.Q(stream__isnull=False),
                fields=("stream", "weekday", "period", "academic_year"),
                name="uniq_timetable_stream_weekday_period_year",
            ),
        ),
    ]
