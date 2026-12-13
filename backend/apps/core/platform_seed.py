"""
Idempotent platform bootstrap for production (Deplexo + Neon, etc.).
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


def _seed_templates_programmatically() -> int:
    """Create core Kenyan templates if fixture cannot load."""
    from apps.academics.models import Curriculum, GradeLevel, Department

    templates = [
        {
            "name": "Kenya Competency Based Curriculum (CBC)",
            "short_code": "KE-CBC",
            "description": "2-6-3-3 system: Pre-Primary, Primary, Junior Secondary, Senior Secondary",
            "grades": [
                ("PP1", "PP1", 1, "PRE_PRIMARY"),
                ("PP2", "PP2", 2, "PRE_PRIMARY"),
                ("Grade 1", "G1", 3, "PRIMARY"),
                ("Grade 2", "G2", 4, "PRIMARY"),
                ("Grade 3", "G3", 5, "PRIMARY"),
                ("Grade 4", "G4", 6, "PRIMARY"),
                ("Grade 5", "G5", 7, "PRIMARY"),
                ("Grade 6", "G6", 8, "PRIMARY"),
                ("Grade 7", "G7", 9, "JUNIOR"),
                ("Grade 8", "G8", 10, "JUNIOR"),
                ("Grade 9", "G9", 11, "JUNIOR"),
                ("Grade 10", "G10", 12, "SENIOR"),
                ("Grade 11", "G11", 13, "SENIOR"),
                ("Grade 12", "G12", 14, "SENIOR"),
            ],
        },
        {
            "name": "Kenya 8-4-4 System",
            "short_code": "KE-844",
            "description": "Primary Standard 1–8 and Secondary Form 1–4",
            "grades": [
                ("Standard 1", "Std1", 1, "PRIMARY"),
                ("Standard 2", "Std2", 2, "PRIMARY"),
                ("Standard 3", "Std3", 3, "PRIMARY"),
                ("Standard 4", "Std4", 4, "PRIMARY"),
                ("Standard 5", "Std5", 5, "PRIMARY"),
                ("Standard 6", "Std6", 6, "PRIMARY"),
                ("Standard 7", "Std7", 7, "PRIMARY"),
                ("Standard 8", "Std8", 8, "PRIMARY"),
                ("Form 1", "F1", 9, "SENIOR"),
                ("Form 2", "F2", 10, "SENIOR"),
                ("Form 3", "F3", 11, "SENIOR"),
                ("Form 4", "F4", 12, "SENIOR"),
            ],
        },
    ]

    created = 0
    for spec in templates:
        curr, was_created = Curriculum.objects.get_or_create(
            name=spec["name"],
            school=None,
            defaults={
                "short_code": spec["short_code"],
                "description": spec["description"],
                "is_active": True,
                "is_template": True,
            },
        )
        if was_created:
            created += 1
        if not curr.is_template:
            curr.is_template = True
            curr.school = None
            curr.is_active = True
            curr.save(update_fields=["is_template", "school", "is_active"])

        for name, short, order, level in spec["grades"]:
            GradeLevel.objects.get_or_create(
                curriculum=curr,
                name=name,
                school=None,
                defaults={
                    "short_name": short,
                    "order": order,
                    "code": short,
                    "education_level": level,
                },
            )

    for dept_name in [
        "Languages",
        "Mathematics",
        "Sciences",
        "Humanities",
        "Technical & Applied",
        "Creative Arts",
    ]:
        Department.objects.get_or_create(name=dept_name, school=None, curriculum=None)

    return Curriculum.objects.filter(is_template=True).count()


def ensure_curriculum_templates() -> dict[str, Any]:
    from apps.academics.models import Curriculum

    existing = Curriculum.objects.filter(is_template=True, is_active=True).count()
    if existing > 0:
        return {"templates": existing, "loaded": False, "status": "already_present"}

    path = _fixture_path()
    if os.path.exists(path):
        try:
            call_command("loaddata", path, verbosity=0, ignorenonexistent=True)
        except Exception as exc:
            logger.exception("Curriculum fixture load failed: %s", exc)

    count = Curriculum.objects.filter(is_template=True, is_active=True).count()
    if count > 0:
        return {"templates": count, "loaded": True, "status": "fixture"}

    # Fallback: pure Python seed (always works on Neon)
    try:
        count = _seed_templates_programmatically()
        return {
            "templates": count,
            "loaded": count > 0,
            "status": "programmatic" if count else "failed",
        }
    except Exception as exc:
        logger.exception("Programmatic curriculum seed failed: %s", exc)
        return {"templates": 0, "loaded": False, "status": f"error: {exc}"}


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
        try:
            ensure_modules()
            call_command("seed_roles", "--sync-modules", verbosity=0)
        except Exception as exc2:
            logger.exception("seed_roles failed: %s / %s", exc, exc2)
            return {"roles": Role.objects.count(), "seeded": False, "error": str(exc2)}

    return {"roles": Role.objects.count(), "seeded": True}


def ensure_platform_seed() -> dict[str, Any]:
    result = {
        "curriculum": ensure_curriculum_templates(),
        "modules": ensure_modules(),
        "roles": ensure_roles(),
    }
    logger.info("ensure_platform_seed: %s", result)
    return result
