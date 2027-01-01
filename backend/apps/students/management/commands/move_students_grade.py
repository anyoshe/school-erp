"""Move learners from one grade to another (fix wrong promotion)."""
from django.core.management.base import BaseCommand
from django.db import connection, transaction
from django.db.models import Q


class Command(BaseCommand):
    help = (
        "Move students from one grade to another and update active enrollment. "
        "Use --previous-grade so only learners who came from that grade are moved "
        "(e.g. only Play Group → wrongly to PP2, not PP1 → PP2)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--school-id", default="")
        parser.add_argument("--from-grade", required=True, help="Current grade (e.g. PP2)")
        parser.add_argument("--to-grade", required=True, help="Correct grade (e.g. PP1)")
        parser.add_argument(
            "--previous-grade",
            default="",
            help="Only move if a prior enrollment was this grade (e.g. Play Group, Playgroup)",
        )
        parser.add_argument("--admission-number", default="")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        from apps.academics.models import GradeLevel
        from apps.school.models import School
        from apps.students.models import Enrollment, Student

        dry = options["dry_run"]
        school_id = (options.get("school_id") or "").strip()
        adm = (options.get("admission_number") or "").strip()
        from_key = str(options["from_grade"]).strip()
        to_key = str(options["to_grade"]).strip()
        prev_key = str(options.get("previous_grade") or "").strip()

        schools = School.objects.all()
        if school_id:
            schools = schools.filter(pk=school_id)

        def resolve_grade(school, key):
            qs = GradeLevel.objects.filter(school=school)
            if not key:
                return None
            if key.isdigit():
                return qs.filter(pk=int(key)).first()
            hit = qs.filter(name__iexact=key).first()
            if hit:
                return hit
            return qs.filter(name__icontains=key).order_by("order").first()

        def prior_was_grade(student, prev_grade, prev_name_fallback: str) -> bool:
            """True if any non-current enrollment matches previous grade."""
            enrs = Enrollment.objects.filter(student=student).select_related("grade_level")
            for e in enrs:
                g = e.grade_level
                if not g:
                    continue
                # Skip the current (wrong) placement
                if student.current_class_id and g.id == student.current_class_id and e.is_active:
                    continue
                if prev_grade and g.id == prev_grade.id:
                    return True
                name = (g.name or "").lower()
                if prev_name_fallback and prev_name_fallback in name:
                    return True
                # Common Play Group aliases
                if prev_name_fallback in ("play group", "playgroup", "play-group"):
                    if "play" in name and "group" in name:
                        return True
                    if name in ("pg", "playgroup", "play group", "baby class", "day care"):
                        return True
            return False

        moved = 0
        skipped = 0
        for school in schools:
            src = resolve_grade(school, from_key)
            dst = resolve_grade(school, to_key)
            prev = resolve_grade(school, prev_key) if prev_key else None
            if not src or not dst:
                self.stdout.write(
                    f"skip {school.name}: from={src} to={dst} (check grade names under Academics)"
                )
                continue
            if src.id == dst.id:
                self.stdout.write(f"skip {school.name}: same grade")
                continue

            if prev_key and not prev:
                self.stdout.write(
                    f"note {school.name}: no exact grade match for previous '{prev_key}' "
                    f"— will match enrollment names containing it"
                )

            qs = Student.objects.filter(school=school, current_class=src)
            if adm:
                qs = qs.filter(admission_number__iexact=adm)

            for student in qs:
                if prev_key:
                    if not prior_was_grade(student, prev, prev_key.lower()):
                        skipped += 1
                        continue

                self.stdout.write(
                    f"{'[dry] ' if dry else ''}{school.name} "
                    f"{student.admission_number} {student.first_name} {student.last_name} "
                    f"{src.name} → {dst.name}"
                    + (f" (was {prev_key})" if prev_key else "")
                )
                if dry:
                    moved += 1
                    continue
                with transaction.atomic():
                    student.current_class = dst
                    student.save(update_fields=["current_class"])
                    enr = (
                        Enrollment.objects.filter(student=student, is_active=True)
                        .order_by("-id")
                        .first()
                    )
                    if enr:
                        enr.grade_level = dst
                        enr.save(update_fields=["grade_level"])
                    else:
                        enr = (
                            Enrollment.objects.filter(student=student)
                            .order_by("-id")
                            .first()
                        )
                        if enr:
                            enr.grade_level = dst
                            enr.is_active = True
                            enr.save(update_fields=["grade_level", "is_active"])
                moved += 1
            connection.close()

        self.stdout.write(
            self.style.SUCCESS(f"Done moved={moved} skipped_not_from_previous={skipped}")
        )
