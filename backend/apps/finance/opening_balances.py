"""Record opening / migration balances on a unified student invoice."""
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
    Post opening / migration balances onto ONE invoice per admission number.

    Prefer the student's current fee-structure (term) invoice so the list shows
    a single pending bill: structure fees + opening/arrears lines.

    amount > 0  → increase amount due (bill / opening arrears)
    amount < 0  → credit (reduce due / record money already received on books)
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        school = selected_school(request)
        if not school:
            return Response({"detail": "No school selected"}, status=400)

        from apps.finance.carryover import (
            attach_balance_brought_forward,
            ensure_arrears_fee_item,
            find_primary_open_invoice,
            reconcile_admission_invoice_balances,
            unify_open_invoices_for_student,
        )
        from apps.finance.models import Invoice, InvoiceLine, StudentFeeAssignment
        from apps.students.models import Student

        student_id = request.data.get("student_id") or request.data.get("student")
        admission_number = (request.data.get("admission_number") or "").strip()
        amount_raw = request.data.get("amount")
        academic_year = (request.data.get("academic_year") or "").strip()
        term = (request.data.get("term") or "").strip()
        notes = (request.data.get("notes") or "").strip()
        due_raw = request.data.get("due_date")
        unify = str(request.data.get("unify") or "1").lower() in ("1", "true", "yes")

        if not student_id and not admission_number:
            return Response(
                {"detail": "student_id or admission_number is required"}, status=400
            )
        try:
            amount = Decimal(str(amount_raw or 0)).quantize(Decimal("0.01"))
        except Exception:
            return Response({"detail": "Invalid amount"}, status=400)
        if amount == 0:
            return Response({"detail": "Amount cannot be zero"}, status=400)

        student = None
        if admission_number:
            student = Student.objects.filter(
                school=school, admission_number__iexact=admission_number
            ).first()
        if student is None and student_id:
            student = Student.objects.filter(pk=student_id, school=school).first()
        if not student:
            return Response({"detail": "Student not found for this school"}, status=404)

        # Prefer period from fee structure when caller left term/year blank
        fs = getattr(student, "fee_structure", None)
        if not academic_year and fs is not None:
            academic_year = str(getattr(fs, "academic_year", "") or "")
        if not term and fs is not None:
            term = str(getattr(fs, "period_name", "") or "")
        academic_year = (academic_year or str(date.today().year))[:9]
        term = (term or "Term 1")[:20]

        try:
            due = (
                date.fromisoformat(str(due_raw)[:10])
                if due_raw
                else date.today() + timedelta(days=14)
            )
        except Exception:
            due = date.today() + timedelta(days=14)

        user = request.user if getattr(request.user, "is_authenticated", False) else None

        with transaction.atomic():
            assignment, _ = StudentFeeAssignment.objects.get_or_create(
                student=student,
                defaults={
                    "fee_structure": fs,
                    "assigned_by": user,
                },
            )
            if fs is not None and assignment.fee_structure_id != getattr(fs, "id", None):
                assignment.fee_structure = fs
                assignment.save(update_fields=["fee_structure"])

            # Merge existing open invoices for this admission # first
            if unify:
                unify_open_invoices_for_student(
                    student,
                    academic_year=academic_year,
                    term=term,
                    user=user,
                    note="Unified before opening-balance post",
                )

            inv = find_primary_open_invoice(
                student, academic_year=academic_year, term=term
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
                    academic_year=academic_year,
                    term=term,
                    amount_due=Decimal("0"),
                    amount_paid=Decimal("0"),
                    balance=Decimal("0"),
                    is_paid=False,
                    due_date=due,
                    installment_number=int(max_inst) + 1,
                    generated_by=user,
                )
                inv.save()

            item = ensure_arrears_fee_item(school)
            if amount > 0:
                # Bill / opening arrears — increase due on the unified invoice
                attach_balance_brought_forward(
                    inv,
                    amount,
                    note=notes
                    or f"Opening balance / arrears — {term} {academic_year}",
                    user=user,
                )
            else:
                # Credit: money already received / write-down — reduce balance
                credit = abs(amount)
                InvoiceLine.objects.create(
                    invoice=inv,
                    item=item,
                    description=(
                        notes or f"Opening credit / adjustment — {term} {academic_year}"
                    )[:200],
                    amount=-credit,
                )
                inv.amount_due = max(
                    Decimal("0"), Decimal(str(inv.amount_due or 0)) - credit
                )
                inv.balance = max(
                    Decimal("0"),
                    Decimal(str(inv.current_total_due or 0))
                    - Decimal(str(inv.amount_paid or 0)),
                )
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
                "student_name": f"{student.first_name or ''} {student.last_name or ''}".strip(),
                "amount_posted": float(amount),
                "amount_due": float(inv.amount_due or 0),
                "amount_paid": float(inv.amount_paid or 0),
                "balance": float(inv.balance or 0),
                "academic_year": inv.academic_year,
                "term": inv.term,
                "due_date": inv.due_date.isoformat() if inv.due_date else None,
                "unified": True,
            },
            status=201,
        )


class UnifyInvoicesView(APIView):
    """Merge all open invoices for one admission number into a single invoice."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        school = selected_school(request)
        if not school:
            return Response({"detail": "No school selected"}, status=400)

        from apps.finance.carryover import unify_open_invoices_for_student
        from apps.students.models import Student

        admission_number = (request.data.get("admission_number") or "").strip()
        student_id = request.data.get("student_id") or request.data.get("student")
        academic_year = (request.data.get("academic_year") or "").strip() or None
        term = (request.data.get("term") or "").strip() or None

        student = None
        if admission_number:
            student = Student.objects.filter(
                school=school, admission_number__iexact=admission_number
            ).first()
        if student is None and student_id:
            student = Student.objects.filter(pk=student_id, school=school).first()
        if not student:
            return Response({"detail": "Student not found"}, status=404)

        inv = unify_open_invoices_for_student(
            student,
            academic_year=academic_year,
            term=term,
            user=request.user if getattr(request.user, "is_authenticated", False) else None,
        )
        if inv is None:
            return Response(
                {
                    "detail": "No open invoices to unify",
                    "admission_number": student.admission_number,
                }
            )
        return Response(
            {
                "invoice_number": inv.invoice_number,
                "admission_number": student.admission_number,
                "amount_due": float(inv.amount_due or 0),
                "amount_paid": float(inv.amount_paid or 0),
                "balance": float(inv.balance or 0),
                "term": inv.term,
                "academic_year": inv.academic_year,
            }
        )
