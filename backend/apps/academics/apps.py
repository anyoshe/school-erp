from django.apps import AppConfig
from django.db.models.signals import post_migrate


class AcademicsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.academics"
    verbose_name = "Academics"

    def ready(self):
        post_migrate.connect(on_post_migrate, sender=self)


def on_post_migrate(sender, **kwargs):
    """After migrate (including Deplexo boot), ensure templates exist."""
    try:
        from apps.core.platform_seed import ensure_platform_seed

        ensure_platform_seed()
    except Exception as exc:
        # Never block migrate / boot on seed failure
        print(f"[academics] platform seed skipped: {exc}")
