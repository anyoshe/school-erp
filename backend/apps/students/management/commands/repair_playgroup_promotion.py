"""Repair Play Group → PP1 → PP2 order and undo matching wrong promotions."""
import re

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.academics.models import GradeLevel
from apps.school.models import School
from apps.students.models import Enrollment, Student


def grade_role(name):
    normalized = re.sub(r"[^a-z0-9]", "", (name or "").casefold())
    if normalized in {"play", "playgroup", "pg", "babyclass", "daycare"}:
        return "play_group"
    if normalized in {"pp1", "preprimary1"}:
        return "pp1"
    if normalized in {"pp2", "preprimary2"}:
        return "pp2"
    return None


def ordered_grade_plan(grades):
    """Return a unique, sequential order plan with Play Group before PP1/PP2."""
    grades = sorted(grades, key=lambda grade: (grade.order, grade.pk))
    by_role = {}
    for grade in grades:
        role = grade_role(grade.name)
        if role:
            by_role.setdefault(role, []).append(grade)

    required = ("play_group", "pp1", "pp2")
    if any(len(by_role.get(role, [])) != 1 for role in required):
        return None

    special_grades = [by_role[role][0] for role in required]
    remaining = [grade for grade in grades if grade not in special_grades]
    ordered = special_grades + remaining
    start_order = 0 if grades[0].order == 0 else 1
    return [(grade, start_order + index) for index, grade in enumerate(ordered)]


class Command(BaseCommand):
    help = (
        "Across all schools, repair Play Group → PP1 → PP2 order and move "
        "PP2 students with a Play Group fee structure back to Play Group."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Save the changes. Without this flag, only show the planned changes.",
        )

    def handle(self, *args, **options):
        apply_changes = options["apply"]
        grade_updates = 0
        student_moves = 0

        for school in School.objects.all().order_by("name"):
            grades = list(
                GradeLevel.objects.filter(school=school).order_by("order", "pk")
            )
            plan = ordered_grade_plan(grades)
            if plan is None:
                self.stdout.write(
                    f"Skip {school.name}: expected exactly one Play Group, PP1, and PP2."
                )
                continue

            grade_by_role = {grade_role(grade.name): grade for grade in grades}
            play_group = grade_by_role["play_group"]
            pp2 = grade_by_role["pp2"]
            changed_orders = [
                (grade, new_order)
                for grade, new_order in plan
                if grade.order != new_order
            ]
            candidates = list(
                Student.objects.filter(
                    school=school,
                    current_class=pp2,
                    fee_assignment__fee_structure__grade_level=play_group,
                )
                .select_related("fee_assignment__fee_structure")
                .order_by("admission_number")
            )

            if not changed_orders and not candidates:
                self.stdout.write(f"No changes needed: {school.name}")
                continue

            self.stdout.write(f"\n{school.name}")
            for grade, new_order in changed_orders:
                self.stdout.write(
                    f"  grade order: {grade.name} {grade.order} → {new_order}"
                )
            for student in candidates:
                self.stdout.write(
                    f"  student: {student.admission_number} "
                    f"{student.first_name} {student.last_name} "
                    f"PP2 → {play_group.name}"
                )

            if not apply_changes:
                continue

            with transaction.atomic():
                for grade, new_order in changed_orders:
                    grade.order = new_order
                    grade.save(update_fields=["order"])
                for student in candidates:
                    student.current_class = play_group
                    student.save(update_fields=["current_class"])

                    enrollment = (
                        Enrollment.objects.filter(student=student, is_active=True)
                        .order_by("-id")
                        .first()
                    )
                    if enrollment is None:
                        enrollment = (
                            Enrollment.objects.filter(student=student)
                            .order_by("-id")
                            .first()
                        )
                    if enrollment:
                        enrollment.grade_level = play_group
                        enrollment.is_active = True
                        enrollment.save(update_fields=["grade_level", "is_active"])

            grade_updates += len(changed_orders)
            student_moves += len(candidates)

        mode = "Applied" if apply_changes else "Dry run"
        self.stdout.write(
            self.style.SUCCESS(
                f"{mode}: grade_orders_updated={grade_updates} "
                f"students_returned_to_play_group={student_moves}"
            )
        )
