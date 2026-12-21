"""
Remove interview / admission-registration lines from term fee structures.

Usage:
  python manage.py strip_admission_fees_from_structures
  python manage.py strip_admission_fees_from_structures --school-id <uuid>
  python manage.py strip_admission_fees_from_structures --dry-run
"""
from django.core.management.base import BaseCommand, CommandError

from apps.school.models import School
from apps.finance.fee_catalog import (
    is_admission_pipeline_fee,
    strip_admission_pipeline_from_structures,
    deactivate_admission_pipeline_catalogue,
)
from apps.finance.models import FeeStructureItem


class Command(BaseCommand):
    help = "Strip admission pipeline fee lines from fee structures."

    def add_arguments(self, parser):
        parser.add_argument("--school-id", type=str, default="")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        dry = bool(options.get("dry_run"))
        school_id = (options.get("school_id") or "").strip()
        school = None
        if school_id:
            school = School.objects.filter(pk=school_id).first()
            if not school:
                raise CommandError(f"School not found: {school_id}")

        qs = FeeStructureItem.objects.select_related(
            "item", "item__category", "structure", "structure__school", "structure__grade_level"
        )
        if school is not None:
            qs = qs.filter(structure__school=school)

        candidates = []
        for line in qs:
            item = line.item
            cat = getattr(item, "category", None)
            if is_admission_pipeline_fee(
                getattr(item, "name", ""),
                getattr(cat, "name", None),
            ):
                candidates.append(line)

        self.stdout.write(f"Found {len(candidates)} admission pipeline line(s) on structures")
        for line in candidates[:40]:
            sch = getattr(line.structure, "school", None)
            grade = getattr(line.structure, "grade_level", None)
            self.stdout.write(
                f"  · {getattr(sch, 'name', '?')} | {line.structure.name} | "
                f"{getattr(grade, 'name', '')} | {line.item.name} = {line.amount}"
            )

        if dry:
            self.stdout.write(self.style.WARNING("DRY-RUN — no changes"))
            return

        if school is not None:
            result = strip_admission_pipeline_from_structures(school)
            deactivate_admission_pipeline_catalogue(school)
        else:
            result = strip_admission_pipeline_from_structures(None)
            for s in School.objects.all():
                deactivate_admission_pipeline_catalogue(s)

        self.stdout.write(
            self.style.SUCCESS(
                f"Removed {result['lines_removed']} line(s) "
                f"from {result['structures_touched']} structure(s)"
            )
        )
