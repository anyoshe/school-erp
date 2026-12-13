"""
Idempotent platform bootstrap for production (Deplexo + Neon, etc.).

Safe to run on every deploy / migrate / first API hit:
- global curriculum templates + template grade levels / departments
- default module catalogue
- system roles (if none exist)
"""
from __future__ import annotations

import logging
import os
from typing import Any

from django.conf import settings
from django.core.management import call_command

logger = logging.getLogger(__name__)


def _fixture_path() -> str:
    return os.path.join(
        settings.BASE_DIR,
        "apps",
        "academics",
        "fixtures",
        "initial_templates.json",
    )


def ensure_curriculum_templates() -> dict[str, Any]:
    """Load CBC / 8-4-4 / etc. templates when the DB has none."""
    from apps.academics.models import Curriculum

    existing = Curriculum.objects.filter(is_template=True).count()
    if existing > 0:
        return {"templates": existing, "loaded": False, "status": "already_present"}

    path = _fixture_path()
    if not os.path.exists(path):
        logger.warning("Curriculum fixture missing: %s", path)
        return {"templates": 0, "loaded": False, "status": "fixture_missing"}

    try:
        call_command(
            "loaddata",
            path,
            verbosity=0,
            ignorenonexistent=True,
        )
    except Exception as exc:
        logger.exception("Curriculum fixture load failed: %s", exc)
        return {
            "templates": Curriculum.objects.filter(is_template=True).count(),
            "loaded": False,
            "status": f"error: {exc}",
        }

    count = Curriculum.objects.filter(is_template=True).count()
    return {
        "templates": count,
        "loaded": count > 0,
        "status": "loaded" if count else "empty_after_load",
    }


def ensure_modules() -> dict[str, Any]:
    from apps.school.module_seed import seed_default_modules
    from apps.school.models import Module

    before = Module.objects.count()
    seed_default_modules()
    after = Module.objects.count()
    return {"modules": after, "created_or_ensured": after >= before}


def ensure_roles() -> dict[str, Any]:
    from apps.accounts.models import Role

    if Role.objects.exists():
        return {"roles": Role.objects.count(), "seeded": False}

    try:
        call_command("seed_roles", verbosity=0)
    except Exception as exc:
        # Fallback: seed_roles may need modules first
        try:
            ensure_modules()
            call_command("seed_roles", "--sync-modules", verbosity=0)
        except Exception as exc2:
            logger.exception("seed_roles failed: %s / %s", exc, exc2)
            return {"roles": Role.objects.count(), "seeded": False, "error": str(exc2)}

    return {"roles": Role.objects.count(), "seeded": True}


def ensure_platform_seed() -> dict[str, Any]:
    """Run all platform seeds. Idempotent."""
    result = {
        "curriculum": ensure_curriculum_templates(),
        "modules": ensure_modules(),
        "roles": ensure_roles(),
    }
    logger.info("ensure_platform_seed: %s", result)
    return result
