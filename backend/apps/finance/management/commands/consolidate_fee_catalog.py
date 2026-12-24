"""
Merge duplicate fee categories/items into the canonical catalogue.

  python manage.py consolidate_fee_catalog
  python manage.py consolidate_fee_catalog --school-id <uuid>
  python manage.py consolidate_fee_catalog --dry-run
"""
from django.core.management.base import BaseCommand, CommandError

from apps.school.models import School
from apps.finance.fee_catalog import ensure_fee_catalog, consolidate_fee_catalog_for_school


class Command(BaseCommand):
    help = "Consolidate fee categories and items to the core catalogue names."

    def add_arguments(self, parser):
        parser.add_argument("--school-id", type=str, default="")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        dry = bool(options.get("dry_run"))
        school_id = (options.get("school_id") or "").strip()
        schools = School.objects.all()
        if school_id:
            schools = schools.filter(pk=school_id)
            if not schools.exists():
                raise CommandError(f"School not found: {school_id}")

        for school in schools:
            if not dry:
                ensure_fee_catalog(school, force=True)
            result = consolidate_fee_catalog_for_school(school, dry_run=dry)
            self.stdout.write(
                f"{school.name}: merged_items={result.get('duplicate_items_merged')} "
                f"moved={result.get('items_moved_or_merged')} "
                f"cats_removed={result.get('empty_categories_removed')} "
                f"{'(dry-run)' if dry else ''}"
            )
