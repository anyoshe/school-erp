"""
python manage.py ensure_platform_seed

Used on Deplexo boot after migrate, and safe to re-run anytime.
"""
from django.core.management.base import BaseCommand

from apps.core.platform_seed import ensure_platform_seed


class Command(BaseCommand):
    help = "Seed curriculum templates, modules, and roles if missing (idempotent)."

    def handle(self, *args, **options):
        result = ensure_platform_seed()
        self.stdout.write(self.style.SUCCESS(str(result)))
