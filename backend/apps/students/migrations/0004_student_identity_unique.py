from django.db import migrations, models
from django.db.models import Q


PLACEHOLDERS = {
    "not provided",
    "not available",
    "n/a",
    "na",
    "none",
    "null",
    "nil",
    "-",
    "--",
    ".",
    "unknown",
    "tbd",
}


def _is_placeholder(value: str) -> bool:
    raw = (value or "").strip()
    if not raw:
        return True
    compact = "".join(raw.split()).casefold()
    return compact in PLACEHOLDERS


def clean_placeholder_ids(apps, schema_editor):
    Student = apps.get_model("students", "Student")
    for student in Student.objects.all().iterator(chunk_size=500):
        changed = []
        if _is_placeholder(getattr(student, "learner_id", "") or ""):
            if student.learner_id:
                student.learner_id = ""
                changed.append("learner_id")
        if _is_placeholder(getattr(student, "birth_certificate_number", "") or ""):
            if student.birth_certificate_number:
                student.birth_certificate_number = ""
                changed.append("birth_certificate_number")
        if changed:
            student.save(update_fields=changed)


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("students", "0003_filefield_max_length"),
    ]

    operations = [
        migrations.RunPython(clean_placeholder_ids, noop_reverse),
        migrations.AddConstraint(
            model_name="student",
            constraint=models.UniqueConstraint(
                condition=~Q(learner_id=""),
                fields=("school", "learner_id"),
                name="uniq_student_school_learner_id_nonempty",
            ),
        ),
        migrations.AddConstraint(
            model_name="student",
            constraint=models.UniqueConstraint(
                condition=~Q(birth_certificate_number=""),
                fields=("school", "birth_certificate_number"),
                name="uniq_student_school_birth_cert_nonempty",
            ),
        ),
    ]
