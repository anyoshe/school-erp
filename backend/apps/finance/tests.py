from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase, TestCase

from apps.academics.models import AcademicYear, Curriculum, GradeLevel
from apps.finance.carryover import carry_forward_outstanding, student_outstanding
from apps.finance.models import (
    FeeCategory,
    FeeItem,
    FeeStructure,
    FeeStructureItem,
    Invoice,
    InvoiceLine,
    Payment,
    StudentFeeAssignment,
)
from apps.school.models import School
from apps.students.models import Student
from apps.students.promotion import promote_student

from .clearance import find_fee_structure
from .returning_billing import (
    has_invoice_for_structure_period,
    new_invoice_for_structure_period,
)
from .serializers import (
    FeeItemLiteSerializer,
    FeeStructureItemWriteSerializer,
    InvoiceDetailSerializer,
)


class RelatedList(list):
    def all(self):
        return self


class FindFeeStructureTests(SimpleTestCase):
    def setUp(self):
        self.grade = SimpleNamespace(id=10)
        self.student = SimpleNamespace(
            school_id=1,
            current_class=self.grade,
        )

    def make_structure(self, *, grade_id=10, year="2026", term="Term 3", active=True):
        return SimpleNamespace(
            id=f"{grade_id}-{year}-{term}",
            school_id=1,
            grade_level_id=grade_id,
            academic_year=year,
            period_name=term,
            is_active=active,
        )

    def resolve(self, structures, year="2026", term="Term 3"):
        queryset = Mock()
        queryset.prefetch_related.return_value = structures
        with patch("apps.finance.models.FeeStructure.objects.filter", return_value=queryset):
            return find_fee_structure(
                self.student,
                academic_year=year,
                period_name=term,
            )

    def test_selects_only_the_exact_grade_year_and_term(self):
        wrong_year = self.make_structure(year="2027", term="Term 1")
        wrong_term = self.make_structure(term="Term 1")
        expected = self.make_structure()

        self.assertIs(self.resolve([wrong_year, wrong_term, expected]), expected)

    def test_does_not_fall_back_to_another_period_grade_or_inactive_structure(self):
        alternatives = [
            self.make_structure(year="2027", term="Term 1"),
            self.make_structure(term="Term 1"),
            self.make_structure(grade_id=11),
            self.make_structure(active=False),
        ]

        self.assertIsNone(self.resolve(alternatives))

    def test_requires_an_explicit_year_and_term(self):
        self.assertIsNone(self.resolve([self.make_structure()], year="", term=""))


class InvoiceDetailSerializerTests(SimpleTestCase):
    def test_includes_prior_allocations_and_remaining_per_fee_line(self):
        payment = SimpleNamespace(
            id="payment-1",
            amount=40,
            payment_method="CASH",
            reference_number="",
            receipt_number="R-1",
            paid_at=None,
            payment_date=None,
            line_allocations=[
                {"line_id": "line-1", "description": "Tuition", "amount": 25},
                {"line_id": "line-2", "description": "Transport", "amount": 15},
            ],
        )
        unallocated_payment = SimpleNamespace(
            id="payment-2",
            amount=20,
            payment_method="BANK",
            reference_number="",
            receipt_number="",
            paid_at=None,
            payment_date=None,
            line_allocations=[],
        )
        invoice = SimpleNamespace(
            amount_paid=60,
            lines=RelatedList([
                SimpleNamespace(id="line-1", amount=100, description="Tuition"),
                SimpleNamespace(id="line-2", amount=50, description="Transport"),
            ]),
            payments=RelatedList([payment, unallocated_payment]),
        )
        serializer = InvoiceDetailSerializer()

        lines = serializer.get_lines(invoice)

        self.assertEqual(lines[0]["paid_amount"], 25)
        self.assertEqual(lines[0]["remaining_balance"], 75)
        self.assertEqual(lines[1]["paid_amount"], 15)
        self.assertEqual(lines[1]["remaining_balance"], 35)
        self.assertEqual(serializer.get_unallocated_paid(invoice), 20)
        self.assertEqual(serializer.get_payments(invoice)[0]["line_allocations"], payment.line_allocations)

    def test_counts_payments_without_saved_allocations_as_unallocated(self):
        invoice = SimpleNamespace(
            amount_paid=30,
            lines=RelatedList([
                SimpleNamespace(id="line-1", amount=100, description="Tuition"),
            ]),
            payments=RelatedList([
                SimpleNamespace(line_allocations=[]),
            ]),
        )

        self.assertEqual(InvoiceDetailSerializer().get_unallocated_paid(invoice), 30)


class FeeItemLiteSerializerTests(SimpleTestCase):
    def test_serializes_form_fields_without_nested_grade_details(self):
        item = SimpleNamespace(
            id=7,
            name="Tuition",
            category=SimpleNamespace(
                id=3,
                name="Academic",
                is_mandatory=True,
                display_order=1,
            ),
            frequency="per_term",
            is_active=True,
            is_statutory=False,
            is_optional=False,
        )

        data = FeeItemLiteSerializer(item).data

        self.assertEqual(data["category"]["name"], "Academic")
        self.assertEqual(data["name"], "Tuition")
        self.assertNotIn("grade_levels", data)


class FeeStructureItemWriteSerializerTests(SimpleTestCase):
    def test_represents_related_item_as_its_primary_key_after_an_update(self):
        item = SimpleNamespace(
            item=SimpleNamespace(pk=7),
            item_id=7,
            amount=Decimal("125.00"),
        )

        self.assertEqual(
            FeeStructureItemWriteSerializer(item).data,
            {"item": 7, "amount": "125.00"},
        )


class ReturningBillingCarryoverTests(TestCase):
    def setUp(self):
        self.school = School.objects.create(name="Carryover Test School")
        curriculum = Curriculum.objects.create(
            school=self.school,
            name="Carryover Test Curriculum",
        )
        previous_grade = GradeLevel.objects.create(
            school=self.school,
            curriculum=curriculum,
            name="PP2",
            order=2,
        )
        current_grade = GradeLevel.objects.create(
            school=self.school,
            curriculum=curriculum,
            name="PP1",
            order=1,
        )
        category = FeeCategory.objects.create(
            school=self.school,
            name="Tuition",
        )
        item = FeeItem.objects.create(category=category, name="Tuition")
        self.tuition_item = item
        self.previous_structure = FeeStructure.objects.create(
            school=self.school,
            name="Previous grade fees",
            grade_level=previous_grade,
            academic_year="2026",
            period_name="Term 1",
        )
        self.current_structure = FeeStructure.objects.create(
            school=self.school,
            name="PP1 fees",
            grade_level=current_grade,
            academic_year="2026",
            period_name="Term 1",
        )
        FeeStructureItem.objects.create(
            structure=self.current_structure,
            item=item,
            amount=1200,
        )
        self.student = Student.objects.create(
            school=self.school,
            admission_number="CARRY-001",
            first_name="Carry",
            last_name="Over",
        )
        self.assignment = StudentFeeAssignment.objects.create(
            student=self.student,
            fee_structure=self.previous_structure,
        )
        self.old_invoice = Invoice.objects.create(
            student=self.student,
            fee_assignment=self.assignment,
            school=self.school,
            installment_number=1,
            due_date=date(2026, 1, 15),
            term="Term 1",
            academic_year="2026",
            amount_due=500,
        )
        Payment.objects.create(
            invoice=self.old_invoice,
            school=self.school,
            amount=100,
            payment_method="CASH",
        )
        self.assignment.fee_structure = self.current_structure
        self.assignment.save(update_fields=["fee_structure"])

    def test_returning_bill_preserves_and_carries_open_balance(self):
        outstanding = student_outstanding(self.student)
        source_invoice_ids = list(
            Invoice.objects.filter(
                school_id=self.school.id,
                student__admission_number__iexact=self.student.admission_number,
                is_paid=False,
            ).values_list("id", flat=True)
        )

        from .signals import regenerate_invoices_for_assignment

        regenerate_invoices_for_assignment(
            self.assignment,
            preserve_existing=True,
        )
        current_invoice = Invoice.objects.get(
            fee_assignment=self.assignment,
            academic_year="2026",
            term="Term 1",
            installment_number=2,
        )
        carry_forward_outstanding(
            self.student,
            academic_year="2026",
            term="Term 1",
            outstanding_amount=outstanding,
            source_invoice_ids=source_invoice_ids,
            fold_into_invoice=current_invoice,
        )

        self.old_invoice.refresh_from_db()
        current_invoice.refresh_from_db()
        self.assertTrue(self.old_invoice.is_paid)
        self.assertEqual(self.old_invoice.balance, 0)
        self.assertEqual(current_invoice.amount_due, 1600)
        self.assertEqual(
            current_invoice.lines.filter(item=self.tuition_item).values_list(
                "amount", flat=True
            ).get(),
            1200,
        )
        self.assertEqual(
            current_invoice.lines.filter(
                description__icontains="Balance brought forward"
            ).values_list("amount", flat=True).get(),
            400,
        )

    def test_selects_new_invoice_not_an_existing_same_period_invoice(self):
        new_invoice = Invoice.objects.create(
            student=self.student,
            fee_assignment=self.assignment,
            school=self.school,
            installment_number=2,
            due_date=date(2026, 2, 15),
            term="Term 1",
            academic_year="2026",
            amount_due=1200,
        )

        selected = new_invoice_for_structure_period(
            self.assignment,
            academic_year="2026",
            term="Term 1",
            existing_invoice_ids=[self.old_invoice.pk],
        )

        self.assertEqual(selected.pk, new_invoice.pk)

    def test_lists_a_student_as_already_billed_for_the_structure_period(self):
        InvoiceLine.objects.create(
            invoice=self.old_invoice,
            item=self.tuition_item,
            description="Tuition",
            amount=500,
        )

        self.assertTrue(
            has_invoice_for_structure_period(
                self.assignment,
                self.current_structure,
                "2026",
            )
        )

    def test_arrears_only_invoice_does_not_count_as_structure_billing(self):
        arrears_category = FeeCategory.objects.create(
            school=self.school,
            name="Arrears / Balance Brought Forward",
        )
        arrears_item = FeeItem.objects.create(
            category=arrears_category,
            name="Balance brought forward",
        )
        InvoiceLine.objects.create(
            invoice=self.old_invoice,
            item=arrears_item,
            description="Arrears carried into 2026 (PROMOTE)",
            amount=400,
        )

        self.assertFalse(
            has_invoice_for_structure_period(
                self.assignment,
                self.current_structure,
                "2026",
            )
        )

    def test_promotion_folds_arrears_into_new_invoice_and_preserves_old_receipts(self):
        self.assignment.fee_structure = self.previous_structure
        self.assignment.save(update_fields=["fee_structure"])
        self.student.current_class = self.previous_structure.grade_level
        self.student.save(update_fields=["current_class"])
        year = AcademicYear.objects.create(
            school=self.school,
            name="2026",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            is_active=True,
        )

        result = promote_student(
            self.student,
            academic_year=year,
            target_grade=self.current_structure.grade_level,
            fee_structure=self.current_structure,
        )

        self.old_invoice.refresh_from_db()
        new_invoice = Invoice.objects.get(
            fee_assignment=self.assignment,
            academic_year="2026",
            term="Term 1",
            installment_number=2,
        )
        self.assertEqual(self.old_invoice.balance, 0)
        self.assertTrue(self.old_invoice.is_paid)
        self.assertEqual(
            self.old_invoice.payments.filter(payment_method="CASH").count(),
            1,
        )
        self.assertEqual(new_invoice.amount_due, 1600)
        self.assertEqual(
            new_invoice.lines.filter(item=self.tuition_item).values_list(
                "amount", flat=True
            ).get(),
            1200,
        )
        self.assertEqual(
            new_invoice.lines.filter(
                description__icontains="Balance brought forward"
            ).values_list("amount", flat=True).get(),
            400,
        )
        self.assertEqual(result["invoice_amount_due"], "1600.00")
