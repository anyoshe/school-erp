from django.db import migrations, models
from django.db.models import Q
from django.utils import timezone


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


def _compact(value: str) -> str:
    return "".join((value or "").strip().split()).casefold()


def _is_placeholder_filled(value: str) -> bool:
    """True only for non-empty placeholder text (NOT PROVIDED, N/A, …)."""
    raw = (value or "").strip()
    if not raw:
        return False
    return _compact(raw) in PLACEHOLDERS


def _school_prefix(school) -> str:
    import re

    prefix = (getattr(school, "admission_prefix", None) or "").strip()
    if prefix:
        cleaned = re.sub(r"[^A-Za-z0-9]", "", prefix).upper()[:12]
        if cleaned:
            return cleaned
    short = (getattr(school, "short_name", None) or "").strip()
    if short:
        cleaned = re.sub(r"[^A-Za-z0-9]", "", short).upper()[:12]
        if cleaned:
            return cleaned
    words = re.findall(r"[A-Za-z0-9]+", getattr(school, "name", None) or "")
    if words:
        return "".join(w[0] for w in words[:5]).upper() or "SCH"
    return "SCH"


def replace_placeholders_with_generated_ids(apps, schema_editor):
    """
    Replace placeholder learner_id / birth_certificate_number with unique
    provisional values so partial unique indexes can be created.
    Staff can edit them later when real documents arrive.
    """
    Student = apps.get_model("students", "Student")
    School = apps.get_model("school", "School")
    year = timezone.now().year

    schools = {str(s.pk): s for s in School.objects.all()}

    # Process per school for stable sequences
    school_ids = Student.objects.values_list("school_id", flat=True).distinct()
    for school_id in school_ids:
        school = schools.get(str(school_id))
        if school is None:
            try:
                school = School.objects.get(pk=school_id)
            except School.DoesNotExist:
                continue

        prefix = _school_prefix(school)
        students = list(Student.objects.filter(school_id=school_id).order_by("admission_number", "id"))

        used_learner = {
            (s.learner_id or "").strip()
            for s in students
            if (s.learner_id or "").strip() and not _is_placeholder_filled(s.learner_id)
        }
        used_bc = {
            (s.birth_certificate_number or "").strip()
            for s in students
            if (s.birth_certificate_number or "").strip()
            and not _is_placeholder_filled(s.birth_certificate_number)
        }

        lid_seq = 0
        bc_seq = 0

        def next_learner():
            nonlocal lid_seq
            while True:
                lid_seq += 1
                candidate = f"{prefix}-{year}-{lid_seq:04d}"
                if candidate not in used_learner:
                    used_learner.add(candidate)
                    return candidate

        def next_bc():
            nonlocal bc_seq
            while True:
                bc_seq += 1
                # Provisional birth-cert marker — clearly not a real certificate number
                candidate = f"PBC-{prefix}-{year}-{bc_seq:04d}"
                if candidate not in used_bc:
                    used_bc.add(candidate)
                    return candidate

        for student in students:
            changed = []
            if _is_placeholder_filled(student.learner_id or ""):
                student.learner_id = next_learner()
                changed.append("learner_id")
            if _is_placeholder_filled(student.birth_certificate_number or ""):
                student.birth_certificate_number = next_bc()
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
        migrations.RunPython(replace_placeholders_with_generated_ids, noop_reverse),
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
