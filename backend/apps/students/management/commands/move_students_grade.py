"""Move learners from one grade to another (fix wrong promotion)."""
from django.core.management.base import BaseCommand
from django.db import connection, transaction


class Command(BaseCommand):
    help = (
        "Move students from one grade level to another and update active enrollment. "
        "Use after a wrong mass promotion (e.g. Play Group → PP2 instead of PP1)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--school-id", default="")
        parser.add_argument("--from-grade", required=True, help="Name or id of current grade (e.g. PP2)")
        parser.add_argument("--to-grade", required=True, help="Name or id of target grade (e.g. PP1)")
        parser.add_argument(
            "--admission-number",
            default="",
            help="Optional: only this admission number",
        )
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

        schools = School.objects.all()
        if school_id:
            schools = schools.filter(pk=school_id)

        def resolve_grade(school, key):
            qs = GradeLevel.objects.filter(school=school)
            if key.isdigit():
                return qs.filter(pk=int(key)).first()
            hit = qs.filter(name__iexact=key).first()
            if hit:
                return hit
            return qs.filter(name__icontains=key).order_by("order").first()

        moved = 0
        for school in schools:
            src = resolve_grade(school, from_key)
            dst = resolve_grade(school, to_key)
            if not src or not dst:
                self.stdout.write(
                    f"skip {school.name}: from={src} to={dst} (check grade names under Academics)"
                )
                continue
            if src.id == dst.id:
                self.stdout.write(f"skip {school.name}: same grade")
                continue

            qs = Student.objects.filter(school=school, current_class=src)
            if adm:
                qs = qs.filter(admission_number__iexact=adm)

            for student in qs:
                self.stdout.write(
                    f"{'[dry] ' if dry else ''}{school.name} "
                    f"{student.admission_number} {student.first_name} "
                    f"{src.name} → {dst.name}"
                )
                if dry:
                    moved += 1
                    continue
                with transaction.atomic():
                    student.current_class = dst
                    student.save(update_fields=["current_class"])
                    # Active enrollment for this learner
                    enr = (
                        Enrollment.objects.filter(student=student, is_active=True)
                        .order_by("-id")
                        .first()
                    )
                    if enr:
                        enr.grade_level = dst
                        enr.save(update_fields=["grade_level"])
                    else:
                        # Any latest enrollment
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

        self.stdout.write(self.style.SUCCESS(f"Done moved={moved}"))
