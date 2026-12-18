"""
Canonical fee categories and items for structures, clearance, and finance kitties.

Each school gets its own FeeCategory / FeeItem rows (multi-tenant), seeded from
this catalogue so names stay uniform (Assessment books, ICT, Tuition, …).
"""
from __future__ import annotations

from typing import Any

OTHER_CATEGORY = "Miscellaneous"

CORE_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "category": "Tuition Fees",
        "display_order": 10,
        "is_mandatory": True,
        "items": (
            {"name": "Tuition / school fee", "frequency": "per_term", "is_optional": False},
            {"name": "Boarding fee", "frequency": "per_term", "is_optional": True},
        ),
    },
    {
        "category": "Admission & registration",
        "display_order": 15,
        "is_mandatory": True,
        "items": (
            {"name": "Interview fee", "frequency": "one_time", "is_optional": False},
            {"name": "Admission / registration fee", "frequency": "one_time", "is_optional": False},
        ),
    },
    {
        "category": "Exams & assessment",
        "display_order": 20,
        "is_mandatory": True,
        "items": (
            {"name": "Exams", "frequency": "per_term", "is_optional": False},
            {"name": "Assessment books", "frequency": "per_term", "is_optional": True},
        ),
    },
    {
        "category": "ICT",
        "display_order": 25,
        "is_mandatory": False,
        "items": (
            {"name": "ICT", "frequency": "per_term", "is_optional": False},
        ),
    },
    {
        "category": "Activities",
        "display_order": 30,
        "is_mandatory": False,
        "items": (
            {"name": "Activity fee", "frequency": "per_term", "is_optional": False},
        ),
    },
    {
        "category": "Books & learning materials",
        "display_order": 40,
        "is_mandatory": False,
        "items": (
            {"name": "Textbooks / books", "frequency": "per_year", "is_optional": True},
            {"name": "Assessment books", "frequency": "per_term", "is_optional": True},
            {"name": "Book fund", "frequency": "per_term", "is_optional": True},
        ),
    },
    {
        "category": "Uniforms & kit",
        "display_order": 50,
        "is_mandatory": False,
        "items": (
            {"name": "School uniform", "frequency": "one_time", "is_optional": True},
        ),
    },
    {
        "category": "Transport",
        "display_order": 60,
        "is_mandatory": False,
        "items": (
            {"name": "School transport", "frequency": "per_term", "is_optional": True},
        ),
    },
    {
        "category": "Meals & catering",
        "display_order": 70,
        "is_mandatory": False,
        "items": (
            {"name": "Lunch / meals", "frequency": "per_term", "is_optional": True},
        ),
    },
    {
        "category": "Miscellaneous",
        "display_order": 90,
        "is_mandatory": False,
        "items": (
            {"name": "Miscellaneous charges", "frequency": "per_term", "is_optional": True},
            {"name": "Caution money", "frequency": "one_time", "is_optional": True},
        ),
    },
)

CANONICAL_OPTIONALS = (
    {
        "code": "meals",
        "category": "Meals & catering",
        "item": "Lunch / meals",
        "keywords": ("meal", "lunch", "catering", "feeding", "kitchen", "canteen"),
        "description": "School lunch / meals program",
        "display_order": 70,
        "auto_rehome": True,
    },
    {
        "code": "books",
        "category": "Books & learning materials",
        "item": "Textbooks / books",
        "keywords": ("textbook", "text book", "course book", "workbook", "text books"),
        "description": "Textbooks and learning materials",
        "display_order": 40,
        "auto_rehome": True,
    },
    {
        "code": "assessment_books",
        "category": "Books & learning materials",
        "item": "Assessment books",
        "keywords": (
            "assessment book",
            "assessment books",
            "assessmentbook",
            "exam book",
            "exam books",
        ),
        "description": "Assessment / exam books",
        "display_order": 41,
        "auto_rehome": True,
    },
    {
        "code": "uniforms",
        "category": "Uniforms & kit",
        "item": "School uniform",
        "keywords": ("uniform", "sports wear", "pe kit", "sweater", "tracksuit"),
        "description": "School uniform and kit",
        "display_order": 50,
        "auto_rehome": True,
    },
    {
        "code": "transport",
        "category": "Transport",
        "item": "School transport",
        "keywords": ("transport", "school bus", "boarding van"),
        "description": "School transport / bus",
        "display_order": 60,
        "auto_rehome": True,
    },
    {
        "code": "misc",
        "category": "Miscellaneous",
        "item": "Miscellaneous charges",
        "keywords": (),
        "description": "Miscellaneous charges",
        "display_order": 90,
        "auto_rehome": False,
    },
)


def _norm(name: str) -> str:
    return " ".join((name or "").strip().lower().split())


def ensure_fee_catalog(school) -> dict[str, Any]:
    from apps.finance.models import FeeCategory, FeeItem

    cats_created = 0
    items_created = 0
    for block in CORE_CATALOG:
        cat, c_new = FeeCategory.objects.get_or_create(
            school=school,
            name=block["category"],
            defaults={
                "is_mandatory": block.get("is_mandatory", False),
                "display_order": block.get("display_order", 100),
                "description": "",
            },
        )
        if c_new:
            cats_created += 1
        else:
            if cat.display_order != block.get("display_order", cat.display_order):
                cat.display_order = block.get("display_order", 100)
                cat.save(update_fields=["display_order"])

        seen_names = set()
        for spec in block.get("items") or ():
            iname = spec["name"]
            key = _norm(iname)
            if key in seen_names:
                continue
            seen_names.add(key)
            item, i_new = FeeItem.objects.get_or_create(
                category=cat,
                name=iname,
                defaults={
                    "frequency": spec.get("frequency", "per_term"),
                    "is_optional": bool(spec.get("is_optional", False)),
                    "is_active": True,
                    "description": "",
                },
            )
            if i_new:
                items_created += 1
            elif not item.is_active:
                item.is_active = True
                item.save(update_fields=["is_active"])

    return {
        "categories_created": cats_created,
        "items_created": items_created,
        "categories": FeeCategory.objects.filter(school=school).count(),
        "items": FeeItem.objects.filter(category__school=school).count(),
    }


def ensure_optional_fee_catalog(school):
    ensure_fee_catalog(school)
    out = []
    from apps.finance.models import FeeCategory, FeeItem

    for entry in CANONICAL_OPTIONALS:
        cat = FeeCategory.objects.filter(school=school, name=entry["category"]).first()
        if not cat:
            continue
        item = FeeItem.objects.filter(
            category=cat, name=entry["item"], is_active=True
        ).first()
        if not item:
            continue
        out.append(
            {
                "code": entry["code"],
                "fee_item_id": str(item.id),
                "name": item.name,
                "category": cat.name,
                "category_id": str(cat.id),
                "is_optional": True,
                "keywords": list(entry.get("keywords") or ()),
            }
        )
    return out


def _text_match(text: str, keywords: tuple) -> bool:
    t = _norm(text)
    return any(k in t for k in keywords if k)


def match_catalog_entry(description: str, allow_misc: bool = True):
    text = _norm(description)
    if not text:
        return None
    for entry in CANONICAL_OPTIONALS:
        if entry["code"] == "misc" and not allow_misc:
            continue
        if _text_match(text, entry.get("keywords") or ()):
            return entry
        if _norm(entry["item"]) == text:
            return entry
    return None


def resolve_fee_item_for_extra(school, *, fee_item_id=None, description: str = ""):
    from apps.finance.models import FeeItem

    ensure_fee_catalog(school)

    if fee_item_id:
        item = (
            FeeItem.objects.filter(
                pk=fee_item_id, category__school=school, is_active=True
            )
            .select_related("category")
            .first()
        )
        if item:
            return item, "selected"

    entry = match_catalog_entry(description, allow_misc=False)
    if entry:
        item = FeeItem.objects.filter(
            category__school=school,
            category__name=entry["category"],
            name=entry["item"],
        ).first()
        if item:
            return item, entry["code"]

    return None, None


def _is_protected_fee_name(name: str) -> bool:
    n = _norm(name)
    protected = (
        "tuition",
        "school fee",
        "exam",
        "ict",
        "activity",
        "interview",
        "admission",
        "registration",
        "boarding",
    )
    return any(p in n for p in protected)


def _find_alias_items(school, entry, canonical_id):
    from apps.finance.models import FeeItem

    if not entry.get("auto_rehome", True):
        return []

    aliases = []
    for fi in FeeItem.objects.filter(category__school=school).select_related("category"):
        if str(fi.id) == str(canonical_id):
            continue
        name = fi.name or ""
        if _is_protected_fee_name(name):
            continue
        matched = match_catalog_entry(name, allow_misc=False)
        if matched and matched["code"] == entry["code"]:
            aliases.append(fi)
        elif _text_match(name, entry.get("keywords") or ()):
            aliases.append(fi)
    return aliases


def merge_alias_fee_items(school, *, codes=None) -> dict:
    from apps.finance.models import FeeItem, FeeStructureItem, InvoiceLine

    ensure_fee_catalog(school)
    merged = 0
    for entry in CANONICAL_OPTIONALS:
        if codes and entry["code"] not in codes:
            continue
        if not entry.get("auto_rehome", True):
            continue
        canonical = FeeItem.objects.filter(
            category__school=school,
            category__name=entry["category"],
            name=entry["item"],
        ).first()
        if not canonical:
            continue
        for alias in _find_alias_items(school, entry, canonical.id):
            FeeStructureItem.objects.filter(item=alias).update(item=canonical)
            try:
                InvoiceLine.objects.filter(item=alias).update(item=canonical)
            except Exception:
                pass
            if alias.id != canonical.id:
                alias.is_active = False
                alias.save(update_fields=["is_active"])
                merged += 1
    return {"merged_aliases": merged}


def ensure_optional_fee_catalog_items(school):
    return ensure_optional_fee_catalog(school)
