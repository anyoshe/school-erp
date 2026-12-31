"""Record opening / migration balances as proper invoices."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.school.support import selected_school


class OpeningBalanceView(APIView):
    """
    Create an arrears / opening-balance invoice for a student
    (paper-book migration, mid-year join, or prior-system balance).
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        school = selected_school(request)
        if not school:
            return Response({"detail": "No school selected"}, status=400)

        from apps.finance.carryover import ensure_arrears_fee_item, reconcile_admission_invoice_balances
        from apps.finance.models import Invoice, InvoiceLine, StudentFeeAssignment
        from apps.students.models import Student

        student_id = request.data.get("student_id") or request.data.get("student")
        admission_number = (request.data.get("admission_number") or "").strip()
        amount_raw = request.data.get("amount")
        academic_year = (request.data.get("academic_year") or "").strip() or str(date.today().year)
        term = (request.data.get("term") or "").strip() or "Opening"
        notes = (request.data.get("notes") or "").strip()
        due_raw = request.data.get("due_date")

        if not student_id and not admission_number:
            return Response({"detail": "student_id or admission_number is required"}, status=400)
        try:
            amount = Decimal(str(amount_raw or 0)).quantize(Decimal("0.01"))
        except Exception:
            return Response({"detail": "Invalid amount"}, status=400)
        if amount <= 0:
            return Response({"detail": "Amount must be greater than zero"}, status=400)

        student = (
            Student.objects.filter(school=school, admission_number__iexact=admission_number).first()
            if admission_number
            else Student.objects.filter(pk=student_id, school=school).first()
        )
        if not student:
            return Response({"detail": "Student not found"}, status=404)

        try:
            due = date.fromisoformat(str(due_raw)[:10]) if due_raw else date.today() + timedelta(days=14)
        except Exception:
            due = date.today() + timedelta(days=14)

        user = request.user if getattr(request.user, "is_authenticated", False) else None
        item = ensure_arrears_fee_item(school)

        with transaction.atomic():
            assignment, _ = StudentFeeAssignment.objects.get_or_create(
                student=student,
                defaults={
                    "fee_structure": getattr(student, "fee_structure", None),
                    "assigned_by": user,
                },
            )
            item = ensure_arrears_fee_item(school)
            inv = (
                Invoice.objects.select_for_update()
                .filter(
                    school=school,
                    student__admission_number__iexact=(student.admission_number or "").strip(),
                    term__iexact="Opening",
                    is_paid=False,
                )
                .order_by("generated_at", "id")
                .first()
            )
            if inv is None:
                max_inst = (
                    Invoice.objects.filter(student=student, fee_assignment=assignment)
                    .order_by("-installment_number")
                    .values_list("installment_number", flat=True)
                    .first()
                ) or 0
                inv = Invoice(
                    student=student,
                    school=school,
                    fee_assignment=assignment,
                    academic_year=academic_year[:9],
                    term="Opening",
                    amount_due=Decimal("0"),
                    amount_paid=Decimal("0"),
                    balance=Decimal("0"),
                    is_paid=False,
                    due_date=due,
                    installment_number=max_inst + 1,
                    generated_by=user,
                )
                inv.save()
            InvoiceLine.objects.create(
                invoice=inv,
                item=item,
                description=(notes or f"Opening balance / arrears — {term} {academic_year}")[:200],
                amount=amount,
            )
            inv.amount_due = Decimal(str(inv.amount_due or 0)) + amount
            inv.balance = max(Decimal("0"), inv.current_total_due - Decimal(str(inv.amount_paid or 0)))
            inv.is_paid = inv.balance == 0
            inv.save(update_fields=["amount_due", "balance", "is_paid"])
            reconcile_admission_invoice_balances(student)
            inv.refresh_from_db()

        return Response(
            {
                "id": str(inv.id),
                "invoice_number": inv.invoice_number,
                "student_id": str(student.id),
                "admission_number": student.admission_number,
                "amount": float(amount),
                "balance": float(inv.balance or amount),
                "academic_year": inv.academic_year,
                "term": inv.term,
                "due_date": inv.due_date.isoformat() if inv.due_date else None,
            },
            status=201,
        )
