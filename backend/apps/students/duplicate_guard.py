"""
Prevent double registration / admission of the same learner within a school.

Hard matches (when value present):
  - learner_id
  - birth_certificate_number

Soft identity safety net:
  - first_name + last_name + date_of_birth for ACTIVE / PENDING_CLEARANCE

All scoped by school. Blank identifiers never collide.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from rest_framework import serializers


ACTIVE_LIKE = ("ACTIVE", "PENDING_CLEARANCE")

PLACEHOLDER_IDS = {
    "notprovided",
    "notprovide",
    "toprovide",
    "tobeprovided",
    "notavailable",
    "n/a",
    "na",
    "none",
    "null",
    "nil",
    "-",
    "--",
    ".",
    "unknown",
    "tbd",
    "pending",
    "later",
}


def _norm_text(value: Any) -> str:
    return " ".join(str(value or "").strip().split()).casefold()


def _norm_id(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    compact = "".join(raw.split()).casefold()
    if compact in PLACEHOLDER_IDS:
        return ""
    spaced = " ".join(raw.split()).casefold()
    if "provid" in spaced:  # provide / provided / TO PROVIDE / NOT PROVIDE
        return ""
    return compact


def _as_date(value: Any) -> Optional[date]:
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    s = str(value).strip()
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except Exception:
        return None


def find_duplicate_student(
    *,
    school,
    learner_id: Any = "",
    birth_certificate_number: Any = "",
    first_name: Any = "",
    last_name: Any = "",
    date_of_birth: Any = None,
    exclude_student_id=None,
):
    """
    Return matching Student or None.
    Priority: learner_id → birth cert → name+DOB (active-like only).
    """
    if school is None:
        return None

    from apps.students.models import Student

    qs = Student.objects.filter(school=school)
    if exclude_student_id:
        qs = qs.exclude(pk=exclude_student_id)

    lid = _norm_id(learner_id)
    if lid:
        for s in qs.exclude(learner_id="").only(
            "id", "admission_number", "first_name", "last_name", "learner_id", "status"
        ):
            if _norm_id(s.learner_id) == lid:
                return s

    bc = _norm_id(birth_certificate_number)
    if bc:
        for s in qs.exclude(birth_certificate_number="").only(
            "id",
            "admission_number",
            "first_name",
            "last_name",
            "birth_certificate_number",
            "status",
        ):
            if _norm_id(s.birth_certificate_number) == bc:
                return s

    fn = _norm_text(first_name)
    ln = _norm_text(last_name)
    dob = _as_date(date_of_birth)
    if fn and ln and dob is not None:
        active_qs = qs.filter(status__in=ACTIVE_LIKE, date_of_birth=dob)
        for s in active_qs.only(
            "id", "admission_number", "first_name", "last_name", "date_of_birth", "status"
        ):
            if _norm_text(s.first_name) == fn and _norm_text(s.last_name) == ln:
                return s

    return None


def duplicate_error_message(student) -> str:
    adm = getattr(student, "admission_number", "") or "—"
    name = f"{getattr(student, 'first_name', '')} {getattr(student, 'last_name', '')}".strip()
    status = getattr(student, "status", "") or ""
    return (
        f"This learner is already registered in this school "
        f"({name}, admission {adm}, status {status}). "
        f"Open the existing student record instead of creating a duplicate."
    )


def assert_no_duplicate_student(
    *,
    school,
    learner_id: Any = "",
    birth_certificate_number: Any = "",
    first_name: Any = "",
    last_name: Any = "",
    date_of_birth: Any = None,
    exclude_student_id=None,
    as_drf: bool = True,
):
    match = find_duplicate_student(
        school=school,
        learner_id=learner_id,
        birth_certificate_number=birth_certificate_number,
        first_name=first_name,
        last_name=last_name,
        date_of_birth=date_of_birth,
        exclude_student_id=exclude_student_id,
    )
    if match is None:
        return

    msg = duplicate_error_message(match)
    payload = {
        "detail": msg,
        "duplicate_student_id": str(match.pk),
        "admission_number": getattr(match, "admission_number", "") or "",
    }
    if as_drf:
        raise serializers.ValidationError(payload)
    raise DjangoValidationError(payload)
