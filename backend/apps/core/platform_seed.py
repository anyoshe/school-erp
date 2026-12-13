"""
Idempotent platform bootstrap for production (Deplexo + Neon, etc.).
"""
from __future__ import annotations

import json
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
    """Ensure built-in curriculum templates, their levels, and departments."""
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
            "name": "Kenya 8-4-4 (Legacy)",
            "short_code": "KE-844",
            "description": "Primary Class 1–8 and Secondary Form 1–4",
            "grades": [
                ("Class 1", "C1", 1, "PRIMARY"),
                ("Class 2", "C2", 2, "PRIMARY"),
                ("Class 3", "C3", 3, "PRIMARY"),
                ("Class 4", "C4", 4, "PRIMARY"),
                ("Class 5", "C5", 5, "PRIMARY"),
                ("Class 6", "C6", 6, "PRIMARY"),
                ("Class 7", "C7", 7, "PRIMARY"),
                ("Class 8", "C8", 8, "PRIMARY"),
                ("Form 1", "F1", 9, "SENIOR"),
                ("Form 2", "F2", 10, "SENIOR"),
                ("Form 3", "F3", 11, "SENIOR"),
                ("Form 4", "F4", 12, "SENIOR"),
            ],
        },
        {
            "name": "Tanzania National Curriculum",
            "short_code": "TZ-NAT",
            "description": "7-4-2-3 system (Primary 7yrs + O-Level 4yrs + A-Level 2yrs)",
            "grades": [
                *((f"Standard {i}", f"Std{i}", i, "PRIMARY") for i in range(1, 8)),
                *((f"Form {i}", f"F{i}", i + 7, "SENIOR") for i in range(1, 7)),
            ],
        },
        {
            "name": "Uganda National Curriculum",
            "short_code": "UG-NAT",
            "description": "7-4-2 system (Primary 7yrs + O-Level 4yrs + A-Level 2yrs)",
            "grades": [
                *((f"Primary {i}", f"P{i}", i, "PRIMARY") for i in range(1, 8)),
                *((f"Senior {i}", f"S{i}", i + 7, "SENIOR") for i in range(1, 7)),
            ],
        },
    ]

    for spec in templates:
        curr = Curriculum.objects.filter(
            school__isnull=True,
            is_template=True,
            short_code=spec["short_code"],
        ).first()
        was_created = False
        if curr is None:
            curr, _ = Curriculum.objects.get_or_create(
                name=spec["name"],
                school=None,
                defaults={
                    "short_code": spec["short_code"],
                    "description": spec["description"],
                    "is_active": True,
                    "is_template": True,
                },
            )
        fields_to_update = []
        if not curr.is_template:
            curr.is_template = True
            fields_to_update.append("is_template")
        if not curr.is_active:
            curr.is_active = True
            fields_to_update.append("is_active")
        if fields_to_update:
            curr.save(update_fields=fields_to_update)

        existing_grade_names = set(
            GradeLevel.objects.filter(
                curriculum=curr,
                school__isnull=True,
            ).values_list("name", flat=True)
        )
        for name, short, order, level in spec["grades"]:
            if name in existing_grade_names:
                continue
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
            existing_grade_names.add(name)

    default_departments = [
        "Languages",
        "Mathematics",
        "Sciences",
        "Humanities",
        "Technical & Applied",
        "Creative Arts",
    ]
    existing_departments = set(
        Department.objects.filter(
            name__in=default_departments,
            school__isnull=True,
        ).values_list("name", flat=True)
    )
    for dept_name in default_departments:
        if dept_name not in existing_departments:
            Department.objects.create(
                name=dept_name,
                school=None,
                curriculum=None,
            )

    return Curriculum.objects.filter(is_template=True).count()


def _seed_missing_fixture_grade_levels() -> int:
    """Restore missing grade levels for curricula shipped in the fixture."""
    from apps.academics.models import Curriculum, GradeLevel

    path = _fixture_path()
    if not os.path.exists(path):
        return 0

    with open(path, encoding="utf-8") as fixture_file:
        fixture = json.load(fixture_file)

    fixture_curricula = {
        item["pk"]: item["fields"]
        for item in fixture
        if item.get("model") == "academics.curriculum"
    }
    templates_by_code = {
        curriculum.short_code: curriculum
        for curriculum in Curriculum.objects.filter(
            school__isnull=True,
            is_template=True,
        )
    }
    existing_grade_names: dict[int, set[str]] = {}
    for curriculum_id, grade_name in GradeLevel.objects.filter(
        curriculum__in=templates_by_code.values(),
        school__isnull=True,
    ).values_list("curriculum_id", "name"):
        existing_grade_names.setdefault(curriculum_id, set()).add(grade_name)
    created = 0

    for item in fixture:
        if item.get("model") != "academics.gradelevel":
            continue

        fields = item["fields"]
        template_fields = fixture_curricula.get(fields["curriculum"])
        if not template_fields:
            continue
        curriculum = templates_by_code.get(template_fields.get("short_code"))
        if not curriculum:
            continue
        curriculum_grade_names = existing_grade_names.setdefault(curriculum.id, set())
        if fields["name"] in curriculum_grade_names:
            continue

        _, was_created = GradeLevel.objects.get_or_create(
            curriculum=curriculum,
            school=None,
            name=fields["name"],
            defaults={
                "short_name": fields.get("short_name", ""),
                "order": fields.get("order", 0),
                "code": fields.get("code", ""),
                "education_level": fields.get("education_level", "PRIMARY"),
            },
        )
        created += int(was_created)
        curriculum_grade_names.add(fields["name"])

    return created


def ensure_curriculum_templates() -> dict[str, Any]:
    from apps.academics.models import Curriculum

    existing = Curriculum.objects.filter(is_template=True, is_active=True).count()
    status = "already_present"
    if existing == 0:
        path = _fixture_path()
        if os.path.exists(path):
            try:
                call_command("loaddata", path, verbosity=0, ignorenonexistent=True)
            except Exception:
                logger.exception("Curriculum fixture load failed")

        if Curriculum.objects.filter(is_template=True, is_active=True).exists():
            status = "fixture"

    # Also repair missing built-in grade levels and departments when curricula
    # already exist, since the fixture does not contain department records.
    try:
        _seed_missing_fixture_grade_levels()
        _seed_templates_programmatically()
    except Exception as exc:
        logger.exception("Programmatic curriculum seed failed: %s", exc)
        return {
            "templates": Curriculum.objects.filter(is_template=True, is_active=True).count(),
            "loaded": False,
            "status": f"error: {exc}",
        }

    if status == "already_present":
        status = "ensured" if existing else "programmatic"

    return {
        "templates": Curriculum.objects.filter(is_template=True, is_active=True).count(),
        "loaded": status != "already_present",
        "status": status,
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
