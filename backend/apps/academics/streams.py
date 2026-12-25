"""Stream helpers — class groups within a grade (capacity, timetable, marks)."""
from __future__ import annotations

DEFAULT_STREAM_NAME = "Main"


def ensure_default_stream(grade_level, *, capacity: int | None = 40):
    """
    Ensure the grade has at least one active stream.
    If none exist, create DEFAULT_STREAM_NAME (editable later).
    Returns the preferred stream (Main if present, else first active).
    """
    from apps.academics.models import Stream

    if grade_level is None:
        return None

    active = list(
        Stream.objects.filter(grade_level=grade_level, is_active=True).order_by("name")
    )
    if active:
        for s in active:
            if (s.name or "").strip().casefold() == DEFAULT_STREAM_NAME.casefold():
                return s
        return active[0]

    stream, _ = Stream.objects.get_or_create(
        grade_level=grade_level,
        name=DEFAULT_STREAM_NAME,
        defaults={
            "is_active": True,
            "capacity": capacity,
            "description": "Default class group — rename or split when the school grows.",
        },
    )
    if not stream.is_active:
        stream.is_active = True
        stream.save(update_fields=["is_active"])
    return stream


def ensure_streams_for_school(school) -> int:
    """Create Main stream for every grade that has none. Returns grades fixed."""
    from apps.academics.models import GradeLevel

    fixed = 0
    for grade in GradeLevel.objects.filter(school=school):
        before = grade.streams.filter(is_active=True).exists()
        ensure_default_stream(grade)
        if not before:
            fixed += 1
    return fixed


def resolve_stream_for_student(*, grade_level, stream=None, stream_id=None):
    """Pick explicit stream or default Main for the grade."""
    from apps.academics.models import Stream

    if stream is not None:
        return stream
    if stream_id:
        found = Stream.objects.filter(pk=stream_id, grade_level=grade_level).first()
        if found:
            return found
    return ensure_default_stream(grade_level)
