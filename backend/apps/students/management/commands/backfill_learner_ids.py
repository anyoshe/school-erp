"""
Assign auto learner IDs (PREFIX-YEAR-SEQ) to students with blank learner_id.

  python manage.py backfill_learner_ids
  python manage.py backfill_learner_ids --school-id <uuid>
  python manage.py backfill_learner_ids --dry-run
"""
from django.core.management.base import BaseCommand, CommandError

from apps.school.models import School, generate_unique_learner_id
from apps.students.models import Student


class Command(BaseCommand):
    help = "Backfill empty student learner_id with PREFIX-YEAR-SEQ values."

    def add_arguments(self, parser):
        parser.add_argument("--school-id", type=str, default="")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        dry = bool(options.get("dry_run"))
        school_id = (options.get("school_id") or "").strip()
        qs = Student.objects.filter(learner_id="")
        if school_id:
            school = School.objects.filter(pk=school_id).first()
            if not school:
                raise CommandError(f"School not found: {school_id}")
            qs = qs.filter(school=school)

        total = qs.count()
        self.stdout.write(f"Students with empty learner_id: {total}")
        if dry:
            self.stdout.write(self.style.WARNING("DRY-RUN — no changes"))
            return

        updated = 0
        for student in qs.order_by("school_id", "admission_number", "id"):
            lid = generate_unique_learner_id(student.school)
            student.learner_id = lid
            student.save(update_fields=["learner_id"])
            updated += 1
            self.stdout.write(f"  {student.admission_number} → {lid}")

        self.stdout.write(self.style.SUCCESS(f"Updated {updated} student(s)"))
