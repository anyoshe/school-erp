"""
python manage.py ensure_platform_seed

Used on Deplexo boot after migrate, and safe to re-run anytime.
"""
from django.core.management.base import BaseCommand, CommandError

from apps.academics.models import Curriculum, GradeLevel
from apps.core.platform_seed import ensure_platform_seed


class Command(BaseCommand):
    help = "Seed curriculum templates, modules, and roles if missing (idempotent)."

    def handle(self, *args, **options):
        result = ensure_platform_seed()
        required_codes = {"KE-CBC", "KE-844"}
        templates = Curriculum.objects.filter(
            is_template=True,
            is_active=True,
            short_code__in=required_codes,
        )
        available_codes = set(templates.values_list("short_code", flat=True))
        missing_codes = required_codes - available_codes
        missing_grade_levels = [
            code
            for code in available_codes
            if not GradeLevel.objects.filter(
                curriculum__short_code=code,
                curriculum__is_template=True,
                school__isnull=True,
            ).exists()
        ]
        failures = []
        curriculum_seed = result.get("curriculum", {})
        if str(curriculum_seed.get("status", "")).startswith("error:"):
            failures.append(f"curriculum seeding failed: {curriculum_seed['status']}")
        if missing_codes:
            failures.append(f"missing templates: {', '.join(sorted(missing_codes))}")
        if missing_grade_levels:
            failures.append(
                "missing grade levels for: "
                + ", ".join(sorted(missing_grade_levels))
            )
        role_seed = result.get("roles", {})
        if role_seed.get("error"):
            failures.append(f"role seeding failed: {role_seed['error']}")
        if failures:
            raise CommandError("; ".join(failures))

        self.stdout.write(self.style.SUCCESS(str(result)))
