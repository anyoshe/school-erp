"""
Fee arrears carry-over between terms and academic years.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum


def student_outstanding(
    student,
    *,
    exclude_year: str | None = None,
    exclude_term: str | None = None,
) -> Decimal:
    """Sum unpaid balances. Optionally exclude a target year/term (the new bill period)."""
    from .models import Invoice

    # Admission number is the finance identity. Older imports can leave invoices
    # attached to a duplicate Student row, so include those records as well.
    qs = Invoice.objects.filter(
        school_id=student.school_id,
        student__admission_number__iexact=(student.admission_number or "").strip(),
        is_paid=False,
    )
    if exclude_year and exclude_term:
        qs = qs.exclude(
            academic_year=str(exclude_year)[:9],
            term=str(exclude_term)[:20],
        )
    elif exclude_year:
        qs = qs.exclude(academic_year=str(exclude_year)[:9])
    elif exclude_term:
        qs = qs.exclude(term=str(exclude_term)[:20])
    total = qs.aggregate(t=Sum("balance"))["t"] or Decimal("0")
    return max(Decimal("0"), Decimal(str(total)))


def ensure_arrears_fee_item(school):
    from .models import FeeCategory, FeeItem

    cat, _ = FeeCategory.objects.get_or_create(
        school=school,
        name="Arrears / Balance Brought Forward",
        defaults={
            "description": "Unpaid balances carried from prior terms or years",
            "is_mandatory": True,
            "display_order": 0,
        },
    )
    item, _ = FeeItem.objects.get_or_create(
        category=cat,
        name="Balance brought forward",
        defaults={
            "description": "Outstanding school fees carried into a new term/year",
            "frequency": "one_time",
            "is_active": True,
            "is_optional": False,
        },
    )
    return item


def close_prior_open_invoices(
    student,
    *,
    exclude_year: str,
    exclude_term: str,
    target_invoice_number: str,
    user=None,
) -> Decimal:
    """
    Mark prior unpaid invoices as settled via TRANSFER into the new period invoice.
    Returns total balance closed (should match student_outstanding with same excludes).
    """
    from .models import Invoice, Payment

    qs = (
        Invoice.objects.filter(
            school_id=student.school_id,
            student__admission_number__iexact=(student.admission_number or "").strip(),
            is_paid=False,
        )
        .exclude(academic_year=str(exclude_year)[:9], term=str(exclude_term)[:20])
    )
    closed = Decimal("0")
    for old_inv in qs:
        bal = Decimal(str(old_inv.balance or 0))
        if bal <= 0:
            continue
        Payment.objects.create(
            school=student.school,
            invoice=old_inv,
            amount=bal,
            payment_method="TRANSFER",
            reference_number=f"BF-{target_invoice_number}"[:100],
            notes=f"Balance transferred to {target_invoice_number}",
        )
        closed += bal
    return closed


def attach_balance_brought_forward(
    invoice,
    amount: Decimal,
    *,
    note: str = "",
    user=None,
):
    """
    Add prior arrears as a line on the new period invoice and increase amount_due.
    One invoice then shows: structure fees + carry-over = total balance.
    """
    from .models import InvoiceLine

    amount = Decimal(str(amount or 0))
    if amount <= 0 or invoice is None:
        return invoice

    item = ensure_arrears_fee_item(invoice.school or invoice.student.school)
    desc = (note or f"Balance brought forward ({amount})")[:200]
    # Avoid double-attach if billed twice
    existing = InvoiceLine.objects.filter(invoice=invoice, item=item).first()
    if existing:
        existing.amount = Decimal(str(existing.amount or 0)) + amount
        existing.description = desc
        existing.save(update_fields=["amount", "description"])
    else:
        InvoiceLine.objects.create(
            invoice=invoice,
            item=item,
            description=desc,
            amount=amount,
        )

    invoice.amount_due = Decimal(str(invoice.amount_due or 0)) + amount
    invoice.balance = max(
        Decimal("0"),
        Decimal(str(invoice.amount_due or 0)) - Decimal(str(invoice.amount_paid or 0)),
    )
    invoice.is_paid = Decimal(str(invoice.amount_paid or 0)) >= Decimal(
        str(invoice.amount_due or 0)
    )
    invoice.save(update_fields=["amount_due", "balance", "is_paid"])
    return invoice


@transaction.atomic
def carry_forward_outstanding(
    student,
    *,
    academic_year: str,
    term: str,
    note: str = "",
    user=None,
    close_source_invoices: bool = True,
    fold_into_invoice=None,
):
    """
    Move unpaid prior balances into the new period.

    Preferred: pass fold_into_invoice = the new term Invoice so one bill shows
    structure total + balance brought forward.

    Legacy: if fold_into_invoice is None, creates a standalone arrears invoice
    (kept for opening-balance tools).
    """
    from .models import Invoice, InvoiceLine, Payment, StudentFeeAssignment

    amount = student_outstanding(
        student,
        exclude_year=str(academic_year or "") or None,
        exclude_term=str(term or "") or None,
    )
    if amount <= 0:
        return None

    if fold_into_invoice is not None:
        target = fold_into_invoice
        if close_source_invoices:
            close_prior_open_invoices(
                student,
                exclude_year=str(academic_year or ""),
                exclude_term=str(term or ""),
                target_invoice_number=target.invoice_number,
                user=user,
            )
        attach_balance_brought_forward(
            target,
            amount,
            note=note or f"Balance brought forward ({amount})",
            user=user,
        )
        return target

    assignment = StudentFeeAssignment.objects.filter(student=student).first()
    if not assignment:
        assignment = StudentFeeAssignment.objects.create(
            student=student,
            fee_structure=getattr(student, "fee_structure", None),
            assigned_by=user,
        )

    max_inst = (
        Invoice.objects.filter(student=student, fee_assignment=assignment)
        .order_by("-installment_number")
        .values_list("installment_number", flat=True)
        .first()
    ) or 0

    due = date.today() + timedelta(days=14)
    inv = Invoice.objects.create(
        student=student,
        school=student.school,
        fee_assignment=assignment,
        installment_number=max(int(max_inst) + 1, 90),
        due_date=due,
        term=str(term)[:20],
        academic_year=str(academic_year)[:9],
        amount_due=amount,
        amount_paid=Decimal("0"),
        balance=amount,
        generated_by=user,
    )

    item = ensure_arrears_fee_item(student.school)
    InvoiceLine.objects.create(
        invoice=inv,
        item=item,
        description=(note or f"Balance brought forward ({amount})")[:200],
        amount=amount,
    )

    if close_source_invoices:
        close_prior_open_invoices(
            student,
            exclude_year=str(academic_year or ""),
            exclude_term=str(term or ""),
            target_invoice_number=inv.invoice_number,
            user=user,
        )

    return inv


@transaction.atomic
def reconcile_admission_invoice_balances(student):
    """Rebuild all invoice paid/balance fields for a student's admission account.

    Payments are applied oldest invoice first across all legacy Student rows
    sharing the school and admission number. This keeps the account balance
    coherent even when a receipt was posted against a newer or duplicate invoice.
    """
    from .models import Invoice, Payment

    invoices = list(
        Invoice.objects.select_for_update()
        .filter(
            school_id=student.school_id,
            student__admission_number__iexact=(student.admission_number or "").strip(),
        )
        .order_by("generated_at", "id")
    )
    total_payments = Payment.objects.filter(invoice__in=invoices).aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0")
    remaining = Decimal(str(total_payments))

    for invoice in invoices:
        due = Decimal(str(invoice.current_total_due or 0))
        applied = min(due, remaining)
        remaining -= applied
        invoice.amount_paid = applied
        invoice.balance = max(Decimal("0"), due - applied)
        invoice.is_paid = invoice.balance == 0
        if not invoice.is_paid:
            invoice.paid_at = None
        invoice.save(update_fields=["amount_paid", "balance", "is_paid", "paid_at", "school"])

    return max(Decimal("0"), sum((Decimal(str(i.current_total_due or 0)) for i in invoices), Decimal("0")) - Decimal(str(total_payments)))
