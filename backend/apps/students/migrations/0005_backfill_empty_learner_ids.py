from django.db import migrations
from django.utils import timezone
import re


def _school_prefix(school) -> str:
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


def backfill_empty_learner_ids(apps, schema_editor):
    """
    Assign PREFIX-YEAR-SEQ learner IDs to students that still have a blank learner_id.
    Editable later when official UPI / NEMIS is known.
    """
    Student = apps.get_model("students", "Student")
    School = apps.get_model("school", "School")
    year = timezone.now().year

    schools = {str(s.pk): s for s in School.objects.all()}
    school_ids = list(
        Student.objects.filter(learner_id="")
        .values_list("school_id", flat=True)
        .distinct()
    )

    for school_id in school_ids:
        school = schools.get(str(school_id))
        if school is None:
            try:
                school = School.objects.get(pk=school_id)
            except School.DoesNotExist:
                continue

        prefix = _school_prefix(school)
        pattern = f"{prefix}-{year}-"

        used = set(
            Student.objects.filter(school_id=school_id)
            .exclude(learner_id="")
            .values_list("learner_id", flat=True)
        )
        used = {str(x).strip() for x in used if x}

        seq = 0
        for num in used:
            n = str(num).strip()
            if n.upper().startswith(pattern.upper()):
                m = re.search(r"(\d+)$", n)
                if m:
                    try:
                        seq = max(seq, int(m.group(1)))
                    except ValueError:
                        pass

        empty = list(
            Student.objects.filter(school_id=school_id, learner_id="")
            .order_by("admission_number", "id")
        )
        for student in empty:
            while True:
                seq += 1
                candidate = f"{prefix}-{year}-{seq:04d}"
                if candidate not in used:
                    used.add(candidate)
                    student.learner_id = candidate
                    student.save(update_fields=["learner_id"])
                    break


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("students", "0004_student_identity_unique"),
    ]

    operations = [
        migrations.RunPython(backfill_empty_learner_ids, noop_reverse),
    ]
