"""
Merge duplicate FeeItems (same normalized name per school).

- Items with structure/invoice amounts → merged into the keeper
- Unused duplicates (no amounts) → deleted

Usage:
  python manage.py dedupe_fee_items --dry-run
  python manage.py dedupe_fee_items
  python manage.py dedupe_fee_items --school-id <uuid>
"""
from django.core.management.base import BaseCommand, CommandError

from apps.school.models import School
from apps.finance.fee_catalog import dedupe_fee_items_for_school, dedupe_fee_items_all_schools


class Command(BaseCommand):
    help = "Dedupe fee items: merge used duplicates, delete unused clones."

    def add_arguments(self, parser):
        parser.add_argument("--school-id", type=str, default="")
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Report only; do not write.",
        )

    def handle(self, *args, **options):
        dry = bool(options.get("dry_run"))
        school_id = (options.get("school_id") or "").strip()

        if school_id:
            school = School.objects.filter(pk=school_id).first()
            if not school:
                raise CommandError(f"School not found: {school_id}")
            results = [dedupe_fee_items_for_school(school, dry_run=dry)]
        else:
            results = dedupe_fee_items_all_schools(dry_run=dry)

        total_merged = sum(r.get("merged", 0) for r in results)
        total_deleted = sum(r.get("deleted_unused", 0) for r in results)
        total_groups = sum(r.get("groups_with_dupes", 0) for r in results)

        self.stdout.write(
            self.style.SUCCESS(
                f"{'DRY-RUN ' if dry else ''}"
                f"schools={len(results)} dupe_groups={total_groups} "
                f"merged={total_merged} deleted_unused={total_deleted}"
            )
        )
        for r in results:
            if r.get("groups_with_dupes"):
                self.stdout.write(
                    f"  school {r.get('school_id')}: "
                    f"groups={r['groups_with_dupes']} merged={r['merged']} "
                    f"deleted={r['deleted_unused']}"
                )
                for d in r.get("details") or []:
                    self.stdout.write(f"    · {d.get('name')} → keeper {d.get('winner_category')}")
                    for a in d.get("actions") or []:
                        self.stdout.write(
                            f"      - {a.get('action')} loser={a.get('loser_id')} "
                            f"({a.get('category')})"
                        )
