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
    source_invoice_ids=None,
    user=None,
) -> Decimal:
    """
    Settle source invoices via TRANSFER into the new period invoice.

    When source_invoice_ids is omitted, close invoices outside the target period.
    When provided, close only those exact invoices, including ones from the target
    year/term that belonged to a previous class or structure.
    """
    from .models import Invoice, Payment

    qs = Invoice.objects.filter(
        school_id=student.school_id,
        student__admission_number__iexact=(student.admission_number or "").strip(),
        is_paid=False,
    )
    if source_invoice_ids is not None:
        qs = qs.filter(pk__in=source_invoice_ids)
    else:
        qs = qs.exclude(
            academic_year=str(exclude_year)[:9],
            term=str(exclude_term)[:20],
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
    outstanding_amount: Decimal | None = None,
    source_invoice_ids=None,
    note: str = "",
    user=None,
    close_source_invoices: bool = True,
    fold_into_invoice=None,
):
    """
    Move unpaid prior balances into the new period.

    Preferred: pass fold_into_invoice = the new term Invoice so one bill shows
    structure total + balance brought forward.
    An explicit outstanding_amount/source_invoice_ids pair preserves a snapshot
    when invoice generation changes the source invoices before carry-over.

    Legacy: if fold_into_invoice is None, creates a standalone arrears invoice
    (kept for opening-balance tools).
    """
    from .models import Invoice, InvoiceLine, Payment, StudentFeeAssignment

    amount = (
        student_outstanding(
            student,
            exclude_year=str(academic_year or "") or None,
            exclude_term=str(term or "") or None,
        )
        if outstanding_amount is None
        else max(Decimal("0"), Decimal(str(outstanding_amount or 0)))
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
                source_invoice_ids=source_invoice_ids,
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
            source_invoice_ids=source_invoice_ids,
            user=user,
        )

    return inv




def invoices_for_admission(student):
    """All invoices for this school + admission number (covers duplicate student rows)."""
    from .models import Invoice

    adm = (getattr(student, "admission_number", None) or "").strip()
    if not adm:
        return Invoice.objects.filter(student=student)
    return Invoice.objects.filter(
        school_id=student.school_id,
        student__admission_number__iexact=adm,
    )


def find_primary_open_invoice(student, *, academic_year=None, term=None):
    """Prefer an unpaid structure invoice for the period; else any open invoice for admission #."""
    from .models import Invoice

    qs = invoices_for_admission(student).filter(is_paid=False).order_by("generated_at", "id")
    year = (str(academic_year or "").strip())[:9] or None
    term_s = (str(term or "").strip())[:20] or None

    if year and term_s:
        hit = qs.filter(academic_year=year, term=term_s).exclude(term__iexact="Opening").first()
        if hit:
            return hit
        hit = qs.filter(academic_year=year, term=term_s).first()
        if hit:
            return hit
    if year:
        hit = qs.filter(academic_year=year).exclude(term__iexact="Opening").first()
        if hit:
            return hit
    # Prefer non-Opening term invoices (structure bills)
    hit = qs.exclude(term__iexact="Opening").first()
    if hit:
        return hit
    return qs.first()


def _is_opening_invoice(inv) -> bool:
    term = (getattr(inv, "term", None) or "").strip().lower()
    return term in ("opening", "arrears", "bf", "b/f", "balance brought forward")


def _real_payments_qs(invoice_ids):
    """Cash-like receipts only — TRANSFER is internal and must not reduce student debt."""
    from .models import Payment

    return Payment.objects.filter(invoice_id__in=invoice_ids).exclude(
        payment_method__iexact="TRANSFER"
    )


@transaction.atomic
def unify_open_invoices_for_student(
    student,
    *,
    academic_year=None,
    term=None,
    user=None,
    note: str = "",
    include_paid_opening: bool = True,
):
    """
    Merge open invoices for this admission number into ONE primary structure bill.

    Opening / arrears invoices contribute their *unpaid balance* to amount_due on
    the primary (not to amount_paid). Internal TRANSFER settlements close the
    secondary invoices but never count as money the student paid.
    """
    from .models import Invoice, InvoiceLine, Payment

    adm = (getattr(student, "admission_number", None) or "").strip()
    base = invoices_for_admission(student).select_for_update()

    open_qs = list(base.filter(is_paid=False).order_by("generated_at", "id"))
    # Also pull paid Opening invoices that still exist as clutter (already "paid"
    # by a bad TRANSFER) so we can fold residual and remove them.
    extra_opening = []
    if include_paid_opening:
        extra_opening = list(
            base.filter(is_paid=True)
            .filter(term__iexact="Opening")
            .order_by("generated_at", "id")
        )

    candidates = open_qs + [i for i in extra_opening if i not in open_qs]
    if not candidates:
        return None

    primary = find_primary_open_invoice(
        student, academic_year=academic_year, term=term
    )
    # Prefer a non-Opening open invoice as primary
    if primary is None or _is_opening_invoice(primary):
        for inv in open_qs:
            if not _is_opening_invoice(inv):
                primary = inv
                break
    if primary is None:
        primary = open_qs[0] if open_qs else candidates[0]

    merged_ids = []
    for inv in candidates:
        if inv.id == primary.id:
            continue
        # Outstanding on this secondary (ignore bogus TRANSFER-paid state for Opening)
        due = Decimal(str(inv.amount_due or 0))
        real_paid = _real_payments_qs([inv.id]).aggregate(t=Sum("amount"))["t"] or Decimal("0")
        bal = max(Decimal("0"), due - Decimal(str(real_paid)))
        if bal <= 0 and not _is_opening_invoice(inv):
            # Fully paid by real money — leave alone
            continue

        if bal > 0:
            from django.db.models import Q

            already = (
                InvoiceLine.objects.filter(invoice=primary)
                .filter(
                    Q(description__icontains="opening")
                    | Q(description__icontains="brought forward")
                    | Q(description__icontains=str(inv.invoice_number))
                    | Q(item__name__icontains="brought forward")
                )
                .aggregate(t=Sum("amount"))["t"]
                or Decimal("0")
            )
            already = Decimal(str(already))
            to_add = bal
            if _is_opening_invoice(inv) and already >= bal:
                to_add = Decimal("0")
            elif _is_opening_invoice(inv) and already > 0:
                to_add = max(Decimal("0"), bal - already)
            if to_add > 0:
                attach_balance_brought_forward(
                    primary,
                    to_add,
                    note=(
                        note
                        or f"Merged from {inv.invoice_number} ({inv.term} {inv.academic_year})"
                    ),
                    user=user,
                )

        # Close secondary without counting as student payment
        # Remove non-TRANSFER payments stay on secondary for audit; TRANSFER closes gap
        still = max(
            Decimal("0"),
            Decimal(str(inv.amount_due or 0)) - Decimal(str(inv.amount_paid or 0)),
        )
        if still > 0:
            Payment.objects.create(
                school=student.school,
                invoice=inv,
                amount=still,
                payment_method="TRANSFER",
                reference_number=f"UNIFY-{primary.invoice_number}"[:100],
                notes=(note or f"Unified into {primary.invoice_number}")[:255],
            )
        inv.refresh_from_db()
        inv.amount_paid = Decimal(str(inv.amount_due or 0))
        inv.balance = Decimal("0")
        inv.is_paid = True
        inv.save(update_fields=["amount_paid", "balance", "is_paid"])
        merged_ids.append(str(inv.invoice_number))

        # Opening rows only clutter the list once folded — delete if no real receipt
        if _is_opening_invoice(inv):
            has_real = _real_payments_qs([inv.id]).exists()
            if not has_real:
                Payment.objects.filter(invoice=inv).delete()
                InvoiceLine.objects.filter(invoice=inv).delete()
                inv.delete()

    # Strip TRANSFER payments wrongly applied to the primary (phantom "paid")
    Payment.objects.filter(invoice=primary, payment_method__iexact="TRANSFER").delete()

    # amount_paid on primary = real receipts only
    real = _real_payments_qs([primary.id]).aggregate(t=Sum("amount"))["t"] or Decimal("0")
    primary.amount_paid = Decimal(str(real))
    primary.balance = max(
        Decimal("0"),
        Decimal(str(primary.current_total_due or 0)) - primary.amount_paid,
    )
    primary.is_paid = primary.balance == 0
    if not primary.is_paid:
        primary.paid_at = None
    primary.save(update_fields=["amount_paid", "balance", "is_paid", "paid_at"])

    reconcile_admission_invoice_balances(student)
    primary.refresh_from_db()
    return primary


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
    # Real receipts only reduce student debt. TRANSFER closes invoices internally
    # (merge/carry) and must not reopen them as unpaid.
    total_real = (
        Payment.objects.filter(invoice__in=invoices)
        .exclude(payment_method__iexact="TRANSFER")
        .aggregate(total=Sum("amount"))["total"]
        or Decimal("0")
    )
    remaining = Decimal(str(total_real))

    for invoice in invoices:
        due = Decimal(str(invoice.current_total_due or 0))
        transfer_on_inv = (
            Payment.objects.filter(invoice=invoice, payment_method__iexact="TRANSFER")
            .aggregate(total=Sum("amount"))["total"]
            or Decimal("0")
        )
        transfer_on_inv = Decimal(str(transfer_on_inv))

        # Prefer applying real money oldest-first
        applied_real = min(due, remaining)
        remaining -= applied_real

        # If TRANSFER covers the rest, invoice is settled internally
        covered = applied_real + transfer_on_inv
        if covered >= due and due > 0:
            invoice.amount_paid = due  # fully settled (real + internal)
            invoice.balance = Decimal("0")
            invoice.is_paid = True
        else:
            invoice.amount_paid = applied_real
            invoice.balance = max(Decimal("0"), due - applied_real)
            invoice.is_paid = invoice.balance == 0
            if not invoice.is_paid:
                invoice.paid_at = None
        invoice.save(update_fields=["amount_paid", "balance", "is_paid", "paid_at", "school"])

    open_bal = sum(
        (
            Decimal(str(i.current_total_due or 0)) - Decimal(str(i.amount_paid or 0))
            for i in invoices
            if not i.is_paid
        ),
        Decimal("0"),
    )
    return max(Decimal("0"), open_bal)
