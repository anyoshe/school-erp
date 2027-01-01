"""Move learners from one grade to another (fix wrong promotion)."""
from django.core.management.base import BaseCommand
from django.db import connection, transaction


class Command(BaseCommand):
    help = (
        "Move students from one grade to another. "
        "When same-year promotion overwrote enrollment history, use "
        "--previous-structure-grade or --list-candidates to find former Play Group."
    )

    def add_arguments(self, parser):
        parser.add_argument("--school-id", default="")
        parser.add_argument("--from-grade", required=True, help="Current grade (e.g. PP2)")
        parser.add_argument("--to-grade", required=True, help="Correct grade (e.g. PP1)")
        parser.add_argument(
            "--previous-grade",
            default="",
            help="Prior enrollment grade name (works only if history still exists)",
        )
        parser.add_argument(
            "--previous-structure-grade",
            default="",
            help=(
                "Match fee structure's grade (e.g. Play / Play Group). "
                "Useful when enrollment history was overwritten by same-year promote."
            ),
        )
        parser.add_argument(
            "--list-candidates",
            action="store_true",
            help="Only list students in from-grade with enrollment + structure info (no move)",
        )
        parser.add_argument("--admission-number", default="")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        from apps.academics.models import GradeLevel
        from apps.school.models import School
        from apps.students.models import Enrollment, Student

        dry = options["dry_run"]
        list_only = options["list_candidates"]
        school_id = (options.get("school_id") or "").strip()
        adm = (options.get("admission_number") or "").strip()
        from_key = str(options["from_grade"]).strip()
        to_key = str(options["to_grade"]).strip()
        prev_key = str(options.get("previous_grade") or "").strip()
        prev_struct_key = str(options.get("previous_structure_grade") or "").strip()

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

        def name_matches(name: str, key: str) -> bool:
            n = (name or "").lower()
            k = (key or "").lower().strip()
            if not k:
                return False
            if k in n:
                return True
            if k in ("play group", "playgroup", "play"):
                if "play" in n and ("group" in n or "pg" in n):
                    return True
                if n.replace(" ", "") in ("playgroup", "play", "pg", "babyclass", "daycare"):
                    return True
                if "baby" in n or "day care" in n or "daycare" in n:
                    return True
            return False

        def enrollment_grade_names(student):
            names = []
            for e in Enrollment.objects.filter(student=student).select_related("grade_level"):
                if e.grade_level_id:
                    names.append(
                        f"{e.grade_level.name}{'*' if e.is_active else ''}"
                    )
            return names

        def structure_grade_name(student):
            asg = getattr(student, "fee_assignment", None)
            fs = getattr(asg, "fee_structure", None) if asg else None
            gl = getattr(fs, "grade_level", None) if fs else None
            return (getattr(gl, "name", None) or "") if gl else ""

        def prior_enrollment_match(student, prev_grade, prev_name: str) -> bool:
            for e in Enrollment.objects.filter(student=student).select_related("grade_level"):
                g = e.grade_level
                if not g:
                    continue
                if student.current_class_id and g.id == student.current_class_id and e.is_active:
                    continue
                if prev_grade and g.id == prev_grade.id:
                    return True
                if name_matches(g.name, prev_name):
                    return True
            return False

        def structure_match(student, key: str) -> bool:
            return name_matches(structure_grade_name(student), key)

        moved = 0
        skipped = 0
        listed = 0

        for school in schools:
            src = resolve_grade(school, from_key)
            dst = resolve_grade(school, to_key)
            prev = resolve_grade(school, prev_key) if prev_key else None
            if not src:
                self.stdout.write(f"skip {school.name}: from-grade '{from_key}' not found")
                continue
            if not list_only and not dst:
                self.stdout.write(f"skip {school.name}: to-grade '{to_key}' not found")
                continue

            # Show school grade ladder once for diagnosis
            ladder = list(
                GradeLevel.objects.filter(school=school)
                .order_by("order")
                .values_list("order", "name")
            )
            self.stdout.write(
                f"\n=== {school.name} grades: "
                + ", ".join(f"{o}:{n}" for o, n in ladder)
            )

            qs = (
                Student.objects.filter(school=school, current_class=src)
                .select_related(
                    "fee_assignment",
                    "fee_assignment__fee_structure",
                    "fee_assignment__fee_structure__grade_level",
                )
                .order_by("last_name", "first_name")
            )
            if adm:
                qs = qs.filter(admission_number__iexact=adm)

            for student in qs:
                enr_names = enrollment_grade_names(student)
                struct_name = structure_grade_name(student)

                if list_only:
                    self.stdout.write(
                        f"  {student.admission_number} | {student.first_name} {student.last_name} | "
                        f"now={src.name} | previous_grade={getattr(student, 'previous_grade', None) or '—'} | "
                        f"enrollments=[{', '.join(enr_names) or 'none'}] | "
                        f"fee_structure_grade={struct_name or 'none'}"
                    )
                    listed += 1
                    continue

                ok = True
                if prev_key or prev_struct_key:
                    ok = False
                    if prev_key and prior_enrollment_match(student, prev, prev_key):
                        ok = True
                    if prev_struct_key and structure_match(student, prev_struct_key):
                        ok = True
                    # Student.previous_grade field (set on newer promotions)
                    if prev_key and name_matches(getattr(student, "previous_grade", "") or "", prev_key):
                        ok = True
                    if prev_key and structure_match(student, prev_key):
                        ok = True

                if not ok:
                    skipped += 1
                    continue

                self.stdout.write(
                    f"{'[dry] ' if dry else ''}{school.name} "
                    f"{student.admission_number} {student.first_name} {student.last_name} "
                    f"{src.name} → {dst.name} "
                    f"[structure_grade={struct_name or '—'}; enr={','.join(enr_names) or '—'}]"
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

        if list_only:
            self.stdout.write(self.style.SUCCESS(f"Listed={listed}"))
        else:
            self.stdout.write(
                self.style.SUCCESS(f"Done moved={moved} skipped={skipped}")
            )
