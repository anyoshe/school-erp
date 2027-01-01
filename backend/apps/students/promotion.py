"""
Year-end promotion / repeat / graduate with fee arrears carry-over.
"""
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction


def next_grade_level(grade):
    """Next grade by order, rejecting tied order values rather than guessing."""
    if not grade:
        return None
    from apps.academics.models import GradeLevel

    qs = GradeLevel.objects.filter(school_id=grade.school_id, order__gt=grade.order)
    if GradeLevel.objects.filter(
        school_id=grade.school_id, order=grade.order
    ).exclude(pk=grade.pk).exists():
        raise ValidationError(
            f"Cannot promote from {grade.name}: multiple grades use order "
            f"{grade.order}. Run repair_playgroup_promotion or correct grade orders."
        )

    next_grade = qs.order_by("order", "pk").first()
    if next_grade and qs.filter(order=next_grade.order).count() > 1:
        raise ValidationError(
            f"Cannot promote from {grade.name}: multiple grades use next order "
            f"{next_grade.order}. Correct the school's grade orders."
        )
    return next_grade


@transaction.atomic
def promote_student(
    student,
    *,
    academic_year,
    action: str = "PROMOTE",  # PROMOTE | REPEAT | GRADUATE
    target_grade=None,
    section=None,
    pathway=None,
    track=None,
    stream=None,
    carry_fees: bool = True,
    carry_term_label: str = "Term 1",
    fee_structure=None,
    user=None,
):
    """
    action:
      PROMOTE  → next grade (or target_grade)
      REPEAT   → same grade, new year enrollment
      GRADUATE → status GRADUATED, no new active enrollment

    Fee rules:
      - Snapshot unpaid balances before billing changes and preserve existing
        invoices and payment history when assigning a new structure.
      - Carry that snapshot into the new period invoice, or a standalone BBF
        invoice when no new structure invoice is available.
      - After promotion, learners are ACTIVE; remaining debt lives on invoices
        (clearance queue is for first finance clearance after admission).
    """
    from apps.finance.carryover import (
        carry_forward_outstanding,
        student_outstanding,
    )
    from apps.finance.models import Invoice, StudentFeeAssignment
    from .models import Enrollment

    action = (action or "PROMOTE").upper()
    year_name = getattr(academic_year, "name", None) or str(academic_year)
    term_label = carry_term_label or "Term 1"

    outstanding_before = student_outstanding(student) if carry_fees else Decimal("0")
    source_invoice_ids = (
        list(
            Invoice.objects.filter(
                school_id=student.school_id,
                student__admission_number__iexact=(
                    student.admission_number or ""
                ).strip(),
                is_paid=False,
            ).values_list("id", flat=True)
        )
        if carry_fees
        else None
    )

    # Deactivate prior active enrollments
    Enrollment.objects.filter(student=student, is_active=True).update(is_active=False)

    if action == "GRADUATE":
        student.status = "GRADUATED"
        student.save()
        arrears = None
        if carry_fees and outstanding_before > 0:
            arrears = carry_forward_outstanding(
                student,
                academic_year=year_name,
                term="Arrears",
                note="Balance at graduation",
                outstanding_amount=outstanding_before,
                source_invoice_ids=source_invoice_ids,
                user=user,
            )
        return {
            "student_id": str(student.id),
            "action": action,
            "status": student.status,
            "arrears_invoice": getattr(arrears, "invoice_number", None),
            "arrears_amount": str(outstanding_before if arrears else Decimal("0")),
        }

    if action == "REPEAT":
        new_grade = target_grade or student.current_class
    else:
        new_grade = target_grade or next_grade_level(student.current_class)
        if not new_grade:
            return promote_student(
                student,
                academic_year=academic_year,
                action="GRADUATE",
                carry_fees=carry_fees,
                user=user,
            )

    if fee_structure is not None:
        if fee_structure.school_id != student.school_id:
            raise ValidationError("Fee structure must belong to the student's school.")
        if fee_structure.grade_level_id != getattr(new_grade, "id", None):
            raise ValidationError(
                f"Fee structure {fee_structure.name} is not for "
                f"the promoted grade {getattr(new_grade, 'name', '')}."
            )

    enrollment, _ = Enrollment.objects.update_or_create(
        student=student,
        academic_year=academic_year,
        defaults={
            "grade_level": new_grade,
            "section": section or student.section,
            "pathway": pathway or student.pathway,
            "track": track or student.track,
            "stream": stream or student.stream,
            "is_active": True,
        },
    )

    # Keep prior class name for reverse/audit (enrollment is unique per year)
    if student.current_class_id and new_grade and student.current_class_id != new_grade.id:
        student.previous_grade = (student.current_class.name or "")[:50]
    student.current_class = new_grade
    if section is not None:
        student.section = section
    if pathway is not None:
        student.pathway = pathway
    if track is not None:
        student.track = track
    if stream is not None:
        student.stream = stream
    # Promoted / repeating learners are on the roll; debt is tracked on invoices
    was_pending = student.status == "PENDING_CLEARANCE"
    student.status = "ACTIVE"
    student.save()

    period_inv = None
    if fee_structure is not None:
        from apps.finance.signals import regenerate_invoices_for_assignment

        existing_assignment = StudentFeeAssignment.objects.filter(
            student=student
        ).first()
        structure_changed = (
            existing_assignment is None
            or existing_assignment.fee_structure_id != fee_structure.pk
        )
        year_s = str(fee_structure.academic_year or "")
        term_s = str(fee_structure.period_name or "")
        has_target_period_invoice = bool(
            existing_assignment
            and Invoice.objects.filter(
                fee_assignment=existing_assignment,
                academic_year=year_s,
                term=term_s,
            ).exists()
        )
        existing_invoice_ids = list(
            Invoice.objects.filter(fee_assignment__student=student).values_list(
                "pk", flat=True
            )
        )

        assignment, created = StudentFeeAssignment.objects.update_or_create(
            student=student,
            defaults={
                "fee_structure": fee_structure,
                "assigned_by": user,
            },
        )
        if not created and (structure_changed or not has_target_period_invoice):
            regenerate_invoices_for_assignment(
                assignment,
                preserve_existing=True,
            )
        student.fee_structure = fee_structure
        student.save(update_fields=["fee_structure"])
        period_inv = (
            Invoice.objects.filter(
                fee_assignment=assignment,
                academic_year=year_s,
                term=term_s,
            )
            .exclude(pk__in=existing_invoice_ids)
            .order_by("installment_number", "id")
            .first()
        )
        if period_inv is None and has_target_period_invoice:
            period_inv = (
                Invoice.objects.filter(
                    fee_assignment=assignment,
                    academic_year=year_s,
                    term=term_s,
                )
                .order_by("-generated_at", "-id")
                .first()
            )

    arrears = None
    if carry_fees and outstanding_before > 0:
        if period_inv is not None and period_inv.pk not in existing_invoice_ids:
            arrears = carry_forward_outstanding(
                student,
                academic_year=period_inv.academic_year,
                term=period_inv.term,
                note=(
                    f"Balance brought forward on promotion "
                    f"({year_name} · was pending clearance={was_pending})"
                ),
                outstanding_amount=outstanding_before,
                source_invoice_ids=source_invoice_ids,
                fold_into_invoice=period_inv,
                user=user,
            )
        elif period_inv is None:
            # No new structure invoice — use a standalone BBF invoice.
            arrears = carry_forward_outstanding(
                student,
                academic_year=year_name,
                term=term_label,
                note=f"Arrears carried into {year_name} ({action})",
                outstanding_amount=outstanding_before,
                source_invoice_ids=source_invoice_ids,
                user=user,
            )

    return {
        "student_id": str(student.id),
        "action": action,
        "grade": getattr(new_grade, "name", None),
        "enrollment_id": str(enrollment.id),
        "was_pending_clearance": was_pending,
        "arrears_invoice": getattr(arrears, "invoice_number", None),
        "arrears_amount": str(outstanding_before if outstanding_before else Decimal("0")),
        "invoice_amount_due": str(getattr(period_inv or arrears, "amount_due", "") or ""),
    }


@transaction.atomic
def carry_term_balances_for_school(
    school,
    *,
    academic_year_label: str,
    to_term: str,
    student_ids=None,
    user=None,
):
    from apps.finance.carryover import carry_forward_outstanding, student_outstanding

    from .models import Student

    qs = Student.objects.filter(
        school=school, status__in=["ACTIVE", "PENDING_CLEARANCE"]
    )
    if student_ids:
        qs = qs.filter(id__in=student_ids)
    results = []
    for student in qs:
        amt = student_outstanding(student)
        if amt <= 0:
            continue
        inv = carry_forward_outstanding(
            student,
            academic_year=str(academic_year_label),
            term=str(to_term),
            note=f"Term balance carry to {to_term}",
            user=user,
        )
        results.append(
            {
                "student_id": str(student.id),
                "amount": str(amt),
                "invoice": getattr(inv, "invoice_number", None),
            }
        )
    return results
