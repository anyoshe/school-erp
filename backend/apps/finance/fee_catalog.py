"""
Canonical fee categories and items for structures, clearance, and finance kitties.

Each school gets its own FeeCategory / FeeItem rows (multi-tenant), seeded from
this catalogue so names stay uniform (Assessment books, ICT, Tuition, …).
"""
from __future__ import annotations

from typing import Any

OTHER_CATEGORY = "Miscellaneous"

# One-off admission pipeline charges — configured under School settings / ApplicationCharge.
# Do not seed or offer these on term fee structures.
ADMISSION_PIPELINE_FEE_NAMES = frozenset(
    {
        "interview fee",
        "admission / registration fee",
        "admission fee",
        "registration fee",
    }
)
ADMISSION_PIPELINE_CATEGORY = "admission & registration"


def is_admission_pipeline_fee(name: str, category_name: str | None = None) -> bool:
    n = (name or "").strip().lower()
    c = (category_name or "").strip().lower()
    if c == ADMISSION_PIPELINE_CATEGORY:
        return True
    return n in ADMISSION_PIPELINE_FEE_NAMES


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
        "category": "Exams & assessment",
        "display_order": 20,
        "is_mandatory": True,
        "items": (
            {"name": "Exams", "frequency": "per_term", "is_optional": False},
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



# Map legacy / alternate category labels → CORE_CATALOG names (case-insensitive key via _norm)
CATEGORY_ALIASES: dict[str, str] = {
    "books & textbooks": "Books & learning materials",
    "books and textbooks": "Books & learning materials",
    "textbooks": "Books & learning materials",
    "uniforms & supplies": "Uniforms & kit",
    "uniforms and supplies": "Uniforms & kit",
    "boarding / accommodation": "Tuition Fees",
    "boarding & accommodation": "Tuition Fees",
    "boarding": "Tuition Fees",
    "transport / bus fees": "Transport",
    "transport and bus fees": "Transport",
    "bus fees": "Transport",
    "medical & insurance": "Miscellaneous",
    "medical and insurance": "Miscellaneous",
    "examination fees": "Exams & assessment",
    "exam fees": "Exams & assessment",
    "additional charges": "Miscellaneous",
    "co-curricular & activities": "Activities",
    "co-curricular and activities": "Activities",
    "co-curricular": "Activities",
    "miscellaneous / other": "Miscellaneous",
    "miscellaneous/other": "Miscellaneous",
    "other": "Miscellaneous",
    "tuition": "Tuition Fees",
    "tuition fee": "Tuition Fees",
    "tuition fees": "Tuition Fees",
}

# Map alternate item labels → canonical CORE item names
ITEM_ALIASES: dict[str, str] = {
    "fee": "Tuition / school fee",
    "fees": "Tuition / school fee",
    "tuition": "Tuition / school fee",
    "tuition fee": "Tuition / school fee",
    "school fee": "Tuition / school fee",
    "school fees": "Tuition / school fee",
    "exams fee": "Exams",
    "exam fee": "Exams",
    "exam fees": "Exams",
    "examination fee": "Exams",
    "examination fees": "Exams",
    "activity fee": "Activity fee",
    "activities fee": "Activity fee",
    "co-curricular fee": "Activity fee",
    "ict fee": "ICT",
    "computer fee": "ICT",
    "computer": "ICT",
    "lunch": "Lunch / meals",
    "meals": "Lunch / meals",
    "meal fee": "Lunch / meals",
    "transport fee": "School transport",
    "bus fee": "School transport",
    "school bus": "School transport",
    "uniform": "School uniform",
    "uniforms": "School uniform",
    "textbook": "Textbooks / books",
    "textbooks": "Textbooks / books",
    "books": "Textbooks / books",
}


def canonical_category_name(name: str) -> str:
    key = _norm(name)
    if key in CATEGORY_ALIASES:
        return CATEGORY_ALIASES[key]
    for block in CORE_CATALOG:
        if _norm(block["category"]) == key:
            return block["category"]
    return " ".join((name or "").strip().split())


def canonical_item_name(name: str) -> str:
    key = _norm(name)
    if key in ITEM_ALIASES:
        return ITEM_ALIASES[key]
    for block in CORE_CATALOG:
        for spec in block.get("items") or ():
            if _norm(spec["name"]) == key:
                return spec["name"]
    return " ".join((name or "").strip().split())


def consolidate_fee_catalog_for_school(school, *, dry_run: bool = False) -> dict[str, Any]:
    """
    Merge duplicate categories/items (case-insensitive + aliases) into CORE names.
    Re-point structure lines and M2M optionals to survivors; deactivate empties.
    """
    from apps.finance.models import (
        FeeCategory,
        FeeItem,
        FeeStructureItem,
        FeeStructure,
    )

    moved_cats = 0
    merged_items = 0
    deactivated_cats = 0

    # 1) Ensure core categories exist
    core_by_norm: dict[str, Any] = {}
    for block in CORE_CATALOG:
        cat, _ = FeeCategory.objects.get_or_create(
            school=school,
            name=block["category"],
            defaults={
                "is_mandatory": block.get("is_mandatory", False),
                "display_order": block.get("display_order", 100),
            },
        )
        if not dry_run and cat.display_order != block.get("display_order", cat.display_order):
            cat.display_order = block.get("display_order", 100)
            cat.save(update_fields=["display_order"])
        core_by_norm[_norm(block["category"])] = cat

    # 2) Merge non-core categories into canonical
    for cat in list(FeeCategory.objects.filter(school=school)):
        target_name = canonical_category_name(cat.name)
        target = core_by_norm.get(_norm(target_name))
        if target is None:
            # Keep unknown category but normalize casing if duplicate exists
            rivals = FeeCategory.objects.filter(school=school).exclude(pk=cat.pk)
            match = next((r for r in rivals if _norm(r.name) == _norm(cat.name)), None)
            if match and match.pk < cat.pk:
                target = match
            else:
                continue
        if target.pk == cat.pk:
            continue
        # Move items
        for item in list(FeeItem.objects.filter(category=cat)):
            if dry_run:
                moved_cats += 1
                continue
            item.category = target
            item.save(update_fields=["category"])
            moved_cats += 1
        if not dry_run:
            # Drop empty alias category
            if not FeeItem.objects.filter(category=cat).exists():
                cat.delete()
                deactivated_cats += 1

    # 3) Merge items by canonical name within school (across categories after move)
    from collections import defaultdict

    groups: dict[str, list] = defaultdict(list)
    for item in FeeItem.objects.filter(category__school=school).select_related("category"):
        groups[_norm(canonical_item_name(item.name))].append(item)

    for key, group in groups.items():
        if len(group) < 2 and key:
            # Still rename single item to canonical if alias
            sole = group[0]
            canon = canonical_item_name(sole.name)
            if sole.name != canon and not dry_run:
                # Avoid unique collision on (category, name)
                clash = FeeItem.objects.filter(category=sole.category, name=canon).exclude(pk=sole.pk).first()
                if clash:
                    group = [clash, sole]
                else:
                    sole.name = canon
                    sole.save(update_fields=["name"])
                    continue
            else:
                continue
        if not key:
            continue

        # Prefer item already on core category with exact canonical name
        canon_name = canonical_item_name(group[0].name)
        group_sorted = sorted(
            group,
            key=lambda i: (
                0 if i.name == canon_name else 1,
                0 if _norm(i.category.name) in core_by_norm else 1,
                -FeeStructureItem.objects.filter(item=i).count(),
                i.pk,
            ),
        )
        survivor = group_sorted[0]
        if not dry_run:
            if survivor.name != canon_name:
                survivor.name = canon_name
                survivor.save(update_fields=["name"])
            # Prefer core category for survivor
            preferred_cat = None
            for block in CORE_CATALOG:
                for spec in block.get("items") or ():
                    if _norm(spec["name"]) == _norm(canon_name):
                        preferred_cat = core_by_norm.get(_norm(block["category"]))
                        break
            if preferred_cat and survivor.category_id != preferred_cat.id:
                survivor.category = preferred_cat
                survivor.save(update_fields=["category"])

        for dup in group_sorted[1:]:
            if dry_run:
                merged_items += 1
                continue
            # Re-point structure lines
            for line in FeeStructureItem.objects.filter(item=dup):
                exists = FeeStructureItem.objects.filter(
                    structure_id=line.structure_id, item=survivor
                ).first()
                if exists:
                    line.delete()
                else:
                    line.item = survivor
                    line.save(update_fields=["item"])
            # M2M optional on structures
            for st in FeeStructure.objects.filter(
                school=school, available_optional_items=dup
            ):
                st.available_optional_items.remove(dup)
                st.available_optional_items.add(survivor)
            dup.delete()
            merged_items += 1

    # 4) Deactivate empty non-core categories
    core_names = {_norm(b["category"]) for b in CORE_CATALOG}
    for cat in list(FeeCategory.objects.filter(school=school)):
        if _norm(cat.name) in core_names:
            continue
        if not FeeItem.objects.filter(category=cat, is_active=True).exists():
            if not dry_run:
                cat.delete()
            deactivated_cats += 1

    return {
        "items_moved_or_merged": moved_cats,
        "duplicate_items_merged": merged_items,
        "empty_categories_removed": deactivated_cats,
        "dry_run": dry_run,
    }



def ensure_fee_catalog(school, *, force: bool = False) -> dict[str, Any]:
    from apps.finance.models import FeeCategory, FeeItem

    # Fast path: catalogue already present (avoid multi-second work on every form open)
    if not force:
        cat_n = FeeCategory.objects.filter(school=school).count()
        item_n = FeeItem.objects.filter(category__school=school, is_active=True).count()
        if cat_n >= max(3, len(CORE_CATALOG) - 3) and item_n >= 8:
            consolidated = {}
            # Cluttered catalogues (extra alias categories) still need a merge pass
            if cat_n > len(CORE_CATALOG) + 2 or force:
                consolidated = consolidate_fee_catalog_for_school(school, dry_run=False)
            deactivated = deactivate_admission_pipeline_catalogue(school)
            return {
                "categories_created": 0,
                "items_created": 0,
                "categories": FeeCategory.objects.filter(school=school).count(),
                "items": FeeItem.objects.filter(category__school=school, is_active=True).count(),
                "skipped": True,
                "admission_pipeline_items_hidden": deactivated,
                "consolidated": consolidated,
            }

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

    consolidated = consolidate_fee_catalog_for_school(school, dry_run=False)
    deactivated = deactivate_admission_pipeline_catalogue(school)
    return {
        "categories_created": cats_created,
        "items_created": items_created,
        "categories": FeeCategory.objects.filter(school=school).count(),
        "items": FeeItem.objects.filter(category__school=school).count(),
        "admission_pipeline_items_hidden": deactivated,
        "consolidated": consolidated,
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


# ---------------------------------------------------------------------------
# Deduplicate fee items (merge used rows, delete unused clones)
# ---------------------------------------------------------------------------

def _item_usage(item):
    """How heavily this FeeItem is used (amounts / links)."""
    from decimal import Decimal
    from django.db.models import Sum
    from apps.finance.models import FeeStructureItem, InvoiceLine, Expense

    struct = FeeStructureItem.objects.filter(item=item).aggregate(
        n=Sum("amount"), c=Sum("id")
    )
    # count rows
    struct_count = FeeStructureItem.objects.filter(item=item).count()
    struct_sum = FeeStructureItem.objects.filter(item=item).aggregate(s=Sum("amount"))["s"] or Decimal("0")
    inv_count = InvoiceLine.objects.filter(item=item).count()
    inv_sum = InvoiceLine.objects.filter(item=item).aggregate(s=Sum("amount"))["s"] or Decimal("0")
    exp_count = Expense.objects.filter(related_fee_item=item).count()
    total_amount = struct_sum + inv_sum
    return {
        "structure_count": struct_count,
        "structure_sum": struct_sum,
        "invoice_count": inv_count,
        "invoice_sum": inv_sum,
        "expense_count": exp_count,
        "total_amount": total_amount,
        "has_amounts": total_amount > 0 or struct_count > 0 or inv_count > 0 or exp_count > 0,
        "score": float(total_amount) + struct_count * 10 + inv_count * 5 + exp_count * 3,
    }


def _canonical_preferred_category(norm_name: str) -> str | None:
    for block in CORE_CATALOG:
        for spec in block.get("items") or ():
            if _norm(spec["name"]) == norm_name:
                return block["category"]
    for entry in CANONICAL_OPTIONALS:
        if _norm(entry["item"]) == norm_name:
            return entry["category"]
    return None


def _merge_item_into(winner, loser, *, dry_run: bool = False) -> dict:
    """Re-point all FKs from loser -> winner then delete loser."""
    from decimal import Decimal
    from apps.finance.models import (
        FeeStructureItem,
        InvoiceLine,
        Expense,
        FeeStructure,
        StudentFeeAssignment,
    )

    stats = {
        "structure_lines_moved": 0,
        "structure_lines_merged": 0,
        "invoice_lines": 0,
        "expenses": 0,
        "assignments_json": 0,
    }

    if dry_run:
        return stats

    for fsi in list(FeeStructureItem.objects.filter(item=loser).select_related("structure")):
        existing = FeeStructureItem.objects.filter(structure=fsi.structure, item=winner).first()
        if existing:
            if fsi.amount and (not existing.amount or fsi.amount > existing.amount):
                existing.amount = fsi.amount
                existing.save(update_fields=["amount"])
            fsi.delete()
            stats["structure_lines_merged"] += 1
        else:
            fsi.item = winner
            fsi.save(update_fields=["item"])
            stats["structure_lines_moved"] += 1

    stats["invoice_lines"] = InvoiceLine.objects.filter(item=loser).update(item=winner)
    stats["expenses"] = Expense.objects.filter(related_fee_item=loser).update(
        related_fee_item=winner
    )

    for fs in FeeStructure.objects.filter(available_optional_items=loser):
        fs.available_optional_items.remove(loser)
        fs.available_optional_items.add(winner)

    for asg in StudentFeeAssignment.objects.filter(selected_optional_items=loser):
        asg.selected_optional_items.remove(loser)
        asg.selected_optional_items.add(winner)

    loser_key, winner_key = str(loser.id), str(winner.id)
    for asg in StudentFeeAssignment.objects.exclude(item_amounts={}):
        amounts = dict(asg.item_amounts or {})
        if loser_key not in amounts:
            continue
        lost_val = Decimal(str(amounts.pop(loser_key) or 0))
        cur = Decimal(str(amounts.get(winner_key) or 0))
        amounts[winner_key] = str(cur + lost_val)
        asg.item_amounts = amounts
        asg.save(update_fields=["item_amounts"])
        stats["assignments_json"] += 1

    loser.delete()
    return stats


def dedupe_fee_items_for_school(school, *, dry_run: bool = False) -> dict:
    """
    Within one school:
    - Group FeeItems by normalized name
    - If multiple: keep the best (canonical category + highest usage)
    - Merge losers that have amounts/usage into the keeper
    - Delete losers with no amounts and no usage
    """
    from collections import defaultdict
    from apps.finance.models import FeeItem, FeeCategory

    ensure_fee_catalog(school)

    items = list(
        FeeItem.objects.filter(category__school=school).select_related("category")
    )
    groups: dict[str, list] = defaultdict(list)
    for it in items:
        groups[_norm(it.name)].append(it)

    report = {
        "school_id": str(school.id),
        "groups_with_dupes": 0,
        "merged": 0,
        "deleted_unused": 0,
        "kept": 0,
        "details": [],
    }

    for norm_name, group in groups.items():
        if len(group) < 2:
            report["kept"] += len(group)
            continue

        report["groups_with_dupes"] += 1
        preferred_cat = _canonical_preferred_category(norm_name)

        def rank(it):
            u = _item_usage(it)
            cat_bonus = 50 if preferred_cat and it.category.name == preferred_cat else 0
            active_bonus = 5 if it.is_active else 0
            return (u["score"] + cat_bonus + active_bonus, u["has_amounts"], it.id)

        ordered = sorted(group, key=rank, reverse=True)
        winner = ordered[0]
        report["kept"] += 1

        detail = {
            "name": winner.name,
            "winner_id": str(winner.id),
            "winner_category": winner.category.name,
            "actions": [],
        }

        for loser in ordered[1:]:
            usage = _item_usage(loser)
            if usage["has_amounts"]:
                stats = _merge_item_into(winner, loser, dry_run=dry_run)
                report["merged"] += 1
                detail["actions"].append(
                    {
                        "loser_id": str(loser.id),
                        "category": loser.category.name,
                        "action": "merge" if not dry_run else "would_merge",
                        "usage": {k: str(v) for k, v in usage.items() if k != "score"},
                        "stats": stats,
                    }
                )
            else:
                if not dry_run:
                    loser.delete()
                report["deleted_unused"] += 1
                detail["actions"].append(
                    {
                        "loser_id": str(loser.id),
                        "category": loser.category.name,
                        "action": "delete_unused" if not dry_run else "would_delete_unused",
                    }
                )

        report["details"].append(detail)

    return report


def dedupe_fee_items_all_schools(*, dry_run: bool = False) -> list:
    from apps.school.models import School

    results = []
    for school in School.objects.all().order_by("name"):
        results.append(dedupe_fee_items_for_school(school, dry_run=dry_run))
    return results


def deactivate_admission_pipeline_catalogue(school) -> int:
    """
    Hide interview/admission registration catalogue items from fee structures.
    Does not delete rows (may exist on old structures / kitties).
    """
    from apps.finance.models import FeeItem, FeeCategory

    n = 0
    for cat in FeeCategory.objects.filter(school=school):
        if is_admission_pipeline_fee("", cat.name):
            updated = FeeItem.objects.filter(category=cat, is_active=True).update(is_active=False)
            n += updated
            continue
        for item in FeeItem.objects.filter(category=cat, is_active=True):
            if is_admission_pipeline_fee(item.name, cat.name):
                item.is_active = False
                item.save(update_fields=["is_active"])
                n += 1
    return n


def strip_admission_pipeline_from_structures(school=None) -> dict:
    """
    Remove Interview / Admission-registration lines from fee structures.
    Those charges belong in admission settings, not term structures.
    """
    from apps.finance.models import FeeStructureItem, FeeStructure

    qs = FeeStructureItem.objects.select_related("item", "item__category", "structure")
    if school is not None:
        qs = qs.filter(structure__school=school)

    removed = 0
    structures_touched = set()
    details = []
    for line in list(qs):
        item = line.item
        cat = getattr(item, "category", None)
        if not is_admission_pipeline_fee(
            getattr(item, "name", ""),
            getattr(cat, "name", None),
        ):
            continue
        structures_touched.add(str(line.structure_id))
        details.append(
            {
                "structure_id": str(line.structure_id),
                "structure": getattr(line.structure, "name", ""),
                "item": getattr(item, "name", ""),
                "amount": str(line.amount),
            }
        )
        line.delete()
        removed += 1

    return {
        "lines_removed": removed,
        "structures_touched": len(structures_touched),
        "details": details[:50],
    }
