from decimal import Decimal
from io import StringIO

from django.http import QueryDict
from django.core.management import call_command
from django.core.exceptions import ValidationError as DjangoValidationError
from django.test import SimpleTestCase, TestCase
from rest_framework.exceptions import ValidationError

from apps.academics.models import Curriculum, GradeLevel
from apps.finance.models import FeeStructure, StudentFeeAssignment
from apps.school.models import School
from apps.students.models import Student
from apps.students.promotion import next_grade_level
from apps.students.management.commands.repair_playgroup_promotion import (
    ordered_grade_plan,
)

from .serializers import StudentCreateUpdateSerializer


class StudentCreateUpdateSerializerInputTests(SimpleTestCase):
    def test_normalizes_multipart_values_to_scalars(self):
        data = QueryDict("first_name=Ana&primary_guardian_phone=0712345678")
        serializer = StudentCreateUpdateSerializer(data=data)

        self.assertEqual(
            serializer._raw_intake_data(),
            {"first_name": "Ana", "primary_guardian_phone": "0712345678"},
        )

    def test_opening_amount_accepts_currency_precision(self):
        serializer = StudentCreateUpdateSerializer()

        self.assertEqual(
            serializer._opening_amount({"amount_paid": "1,200.50"}),
            Decimal("1200.50"),
        )

    def test_opening_amount_rejects_invalid_values_instead_of_defaulting_to_zero(self):
        serializer = StudentCreateUpdateSerializer()

        with self.assertRaises(ValidationError):
            serializer._opening_amount({"amount_paid": "not-a-number"})


class PlayGroupPromotionRepairTests(TestCase):
    def setUp(self):
        self.school = School.objects.create(name="Test School")
        self.curriculum = Curriculum.objects.create(
            school=self.school,
            name="Test Curriculum",
        )
        self.play_group = self.make_grade("Play Group", 1)
        self.pp1 = self.make_grade("PP1", 1)
        self.pp2 = self.make_grade("PP2", 2)
        self.grade_one = self.make_grade("Grade 1", 3)

    def make_grade(self, name, order):
        return GradeLevel.objects.create(
            school=self.school,
            curriculum=self.curriculum,
            name=name,
            order=order,
        )

    def test_order_plan_places_play_group_before_pp1_and_pp2(self):
        plan = ordered_grade_plan(
            [self.pp1, self.play_group, self.pp2, self.grade_one]
        )

        self.assertEqual(
            [(grade.name, order) for grade, order in plan],
            [
                ("Play Group", 1),
                ("PP1", 2),
                ("PP2", 3),
                ("Grade 1", 4),
            ],
        )

    def test_order_plan_can_start_play_group_at_zero(self):
        pre_nursery = self.make_grade("Pre Nursery", 0)
        plan = ordered_grade_plan(
            [pre_nursery, self.pp1, self.play_group, self.pp2, self.grade_one]
        )

        self.assertEqual(
            [(grade.name, order) for grade, order in plan[:3]],
            [("Play Group", 0), ("PP1", 1), ("PP2", 2)],
        )

    def test_command_dry_run_does_not_change_orders_or_students(self):
        student = self.make_candidate()

        call_command("repair_playgroup_promotion", stdout=StringIO())

        self.play_group.refresh_from_db()
        student.refresh_from_db()
        self.assertEqual(self.play_group.order, 1)
        self.assertEqual(student.current_class_id, self.pp2.id)

    def test_command_apply_repairs_orders_and_returns_candidate(self):
        student = self.make_candidate()

        call_command("repair_playgroup_promotion", apply=True, stdout=StringIO())

        for grade, expected_order in (
            (self.play_group, 1),
            (self.pp1, 2),
            (self.pp2, 3),
            (self.grade_one, 4),
        ):
            grade.refresh_from_db()
            self.assertEqual(grade.order, expected_order)
        student.refresh_from_db()
        self.assertEqual(student.current_class_id, self.play_group.id)

    def test_promotion_rejects_duplicate_order_instead_of_skipping(self):
        with self.assertRaises(DjangoValidationError):
            next_grade_level(self.play_group)

    def make_candidate(self):
        student = Student.objects.create(
            school=self.school,
            admission_number="TEST-001",
            first_name="Test",
            last_name="Student",
            current_class=self.pp2,
        )
        fee_structure = FeeStructure.objects.create(
            school=self.school,
            name="Play Group Fees",
            grade_level=self.play_group,
            academic_year="2026",
            period_name="Term 1",
        )
        StudentFeeAssignment.objects.create(
            student=student,
            fee_structure=fee_structure,
        )
        return student
