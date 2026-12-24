from django.db import migrations, models
from django.db.models import Q
from django.utils import timezone
from collections import defaultdict
import re


PLACEHOLDERS = {
    "not provided",
    "not provide",
    "to provide",
    "to be provided",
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
    "pending",
    "later",
}


def _compact(value: str) -> str:
    return "".join((value or "").strip().split()).casefold()


def _is_placeholder(value: str) -> bool:
    """
    True for empty-ish or placeholder text staff typed when the real ID was missing.
    Covers: NOT PROVIDED, TO PROVIDE, NOT PROVIDE, N/A, etc.
    """
    raw = (value or "").strip()
    if not raw:
        return True
    compact = _compact(raw)
    if compact in PLACEHOLDERS:
        return True
    # Phrase-style placeholders
    spaced = " ".join(raw.split()).casefold()
    if "provid" in spaced:  # provide / provided / providing
        return True
    if spaced in {"n a", "not avail", "not available"}:
        return True
    if re.fullmatch(r"[-_.]+", raw):
        return True
    return False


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


def replace_placeholders_and_duplicates(apps, schema_editor):
    """
    1) Replace placeholder learner_id / birth_certificate_number with unique provisional IDs.
    2) For any remaining non-empty duplicates per school, renumber all but the first.
    Staff can edit provisional values when real documents arrive.
    """
    Student = apps.get_model("students", "Student")
    School = apps.get_model("school", "School")
    year = timezone.now().year

    schools = {str(s.pk): s for s in School.objects.all()}
    school_ids = list(Student.objects.values_list("school_id", flat=True).distinct())

    for school_id in school_ids:
        school = schools.get(str(school_id))
        if school is None:
            try:
                school = School.objects.get(pk=school_id)
            except School.DoesNotExist:
                continue

        prefix = _school_prefix(school)
        students = list(
            Student.objects.filter(school_id=school_id).order_by("admission_number", "id")
        )

        used_learner = set()
        used_bc = set()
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
                candidate = f"PBC-{prefix}-{year}-{bc_seq:04d}"
                if candidate not in used_bc:
                    used_bc.add(candidate)
                    return candidate

        # Seed used sets with real (non-placeholder) values
        for s in students:
            lid = (s.learner_id or "").strip()
            bc = (s.birth_certificate_number or "").strip()
            if lid and not _is_placeholder(lid):
                used_learner.add(lid)
            if bc and not _is_placeholder(bc):
                used_bc.add(bc)

        # Pass 1: replace placeholders
        for s in students:
            changed = []
            lid = (s.learner_id or "").strip()
            bc = (s.birth_certificate_number or "").strip()
            if lid and _is_placeholder(lid):
                s.learner_id = next_learner()
                changed.append("learner_id")
            if bc and _is_placeholder(bc):
                s.birth_certificate_number = next_bc()
                changed.append("birth_certificate_number")
            if changed:
                s.save(update_fields=changed)

        # Refresh from DB after pass 1
        students = list(
            Student.objects.filter(school_id=school_id).order_by("admission_number", "id")
        )

        # Pass 2: fix any remaining exact duplicates (non-empty)
        by_lid = defaultdict(list)
        by_bc = defaultdict(list)
        for s in students:
            lid = (s.learner_id or "").strip()
            bc = (s.birth_certificate_number or "").strip()
            if lid:
                by_lid[lid].append(s)
            if bc:
                by_bc[bc].append(s)

        for lid, group in by_lid.items():
            if len(group) < 2:
                continue
            # Keep first; regenerate the rest
            for s in group[1:]:
                s.learner_id = next_learner()
                s.save(update_fields=["learner_id"])

        for bc, group in by_bc.items():
            if len(group) < 2:
                continue
            for s in group[1:]:
                s.birth_certificate_number = next_bc()
                s.save(update_fields=["birth_certificate_number"])


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("students", "0003_filefield_max_length"),
    ]

    operations = [
        migrations.RunPython(replace_placeholders_and_duplicates, noop_reverse),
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
