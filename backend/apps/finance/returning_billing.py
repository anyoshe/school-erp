"""Bill promoted / returning students only after they report to school."""
from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.school.support import selected_school


def has_invoice_for_structure_period(assignment, structure, academic_year):
    if not assignment or not structure or not structure.period_name:
        return False
    if str(structure.academic_year or "") != str(academic_year or ""):
        return False

    from apps.finance.models import InvoiceLine

    return InvoiceLine.objects.filter(
        invoice__school_id=assignment.student.school_id,
        invoice__student__admission_number__iexact=(
            assignment.student.admission_number or ""
        ).strip(),
        invoice__academic_year=str(academic_year)[:9],
        invoice__term=str(structure.period_name)[:20],
        item__isnull=False,
    ).exclude(
        item__category__name__iexact="Arrears / Balance Brought Forward"
    ).exists()


def new_invoice_for_structure_period(
    assignment,
    *,
    academic_year,
    term,
    existing_invoice_ids=(),
):
    from apps.finance.models import Invoice

    invoices = Invoice.objects.filter(
        fee_assignment=assignment,
        academic_year=academic_year,
        term=term,
    ).exclude(pk__in=existing_invoice_ids)
    return invoices.order_by("installment_number", "id").first()


class ReturningStudentsView(APIView):
    """
    List ACTIVE learners enrolled for a year (typically after promotion)
    who still need a fee structure for their new grade — bill only those who report.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        school = selected_school(request)
        if not school:
            return Response({"detail": "No school selected"}, status=400)

        from apps.academics.models import AcademicYear
        from apps.finance.carryover import student_outstanding
        from apps.students.models import Enrollment, Student

        year_id = request.query_params.get("academic_year")
        grade_id = request.query_params.get("grade_level")
        only_unbilled = str(request.query_params.get("only_unbilled") or "1").lower() in (
            "1",
            "true",
            "yes",
        )
        # Include clearance so promoted learners still on clearance can be billed
        include_clearance = str(
            request.query_params.get("include_clearance") or "1"
        ).lower() in ("1", "true", "yes")

        statuses = ["ACTIVE"]
        if include_clearance:
            statuses.append("PENDING_CLEARANCE")

        year = None
        if year_id:
            year = AcademicYear.objects.filter(pk=year_id, school=school).first()
        if not year:
            year = AcademicYear.objects.filter(school=school, is_active=True).first()
        if not year:
            year = (
                AcademicYear.objects.filter(school=school)
                .order_by("-start_date", "-id")
                .first()
            )
        if not year:
            return Response(
                {
                    "detail": "No academic year found. Create one under Academics first.",
                    "count": 0,
                    "results": [],
                    "hint": "no_academic_year",
                },
                status=400,
            )

        def row_from_student(s, grade, enrollment_id=None):
            assignment = getattr(s, "fee_assignment", None)
            structure = getattr(assignment, "fee_structure", None) if assignment else None
            structure_grade_id = (
                getattr(structure, "grade_level_id", None) if structure else None
            )
            grade_pk = getattr(grade, "id", None) or grade
            grade_name = getattr(grade, "name", "") if grade is not None else ""
            if grade is None and getattr(s, "current_class", None):
                grade_pk = s.current_class_id
                grade_name = getattr(s.current_class, "name", "") or ""
            matched = bool(structure and structure_grade_id and structure_grade_id == grade_pk)
            already_billed = has_invoice_for_structure_period(
                assignment,
                structure,
                year.name,
            )
            needs_billing = not already_billed
            if only_unbilled and not needs_billing:
                return None
            outstanding = student_outstanding(s)
            return {
                "student_id": str(s.id),
                "admission_number": s.admission_number or "",
                "name": f"{s.first_name or ''} {s.last_name or ''}".strip(),
                "status": s.status,
                "grade_id": grade_pk,
                "grade_name": grade_name,
                "enrollment_id": str(enrollment_id) if enrollment_id else None,
                "has_matching_structure": matched,
                "already_billed": already_billed,
                "structure_name": structure.name if structure else None,
                "structure_id": str(structure.id) if structure else None,
                "outstanding": float(outstanding),
                "needs_billing": needs_billing,
            }

        enr = (
            Enrollment.objects.filter(
                student__school=school,
                academic_year=year,
                student__status__in=statuses,
            )
            .select_related(
                "student",
                "grade_level",
                "student__current_class",
                "student__fee_assignment",
                "student__fee_assignment__fee_structure",
                "student__fee_assignment__fee_structure__grade_level",
            )
            .order_by(
                "grade_level__order",
                "student__last_name",
                "student__first_name",
            )
        )
        if grade_id:
            enr = enr.filter(grade_level_id=grade_id)

        rows = []
        seen = set()
        for e in enr[:500]:
            r = row_from_student(e.student, e.grade_level, e.id)
            if r:
                rows.append(r)
                seen.add(e.student_id)

        # Fallback: promoted learners may have current_class set but no Enrollment
        # row for the selected year (year mismatch / incomplete promote).
        if not rows or True:
            stu_qs = (
                Student.objects.filter(school=school, status__in=statuses)
                .select_related(
                    "current_class",
                    "fee_assignment",
                    "fee_assignment__fee_structure",
                    "fee_assignment__fee_structure__grade_level",
                )
                .order_by("last_name", "first_name")
            )
            if grade_id:
                stu_qs = stu_qs.filter(current_class_id=grade_id)
            for s in stu_qs[:500]:
                if s.id in seen:
                    continue
                r = row_from_student(s, s.current_class, None)
                if r:
                    rows.append(r)
                    seen.add(s.id)

        # Stable sort by grade name then name
        rows.sort(key=lambda r: (r.get("grade_name") or "", r.get("name") or ""))

        return Response(
            {
                "academic_year": {"id": year.id, "name": year.name},
                "count": len(rows),
                "results": rows,
                "hint": None
                if rows
                else "No learners found. Check school switcher, academic year, and that students are Active or on Clearance.",
            }
        )


class ReturningStudentsBillView(APIView):
    """
    Assign fee structure + generate invoices for selected returning students.
    Optionally fold prior unpaid balances into the new period.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        school = selected_school(request)
        if not school:
            return Response({"detail": "No school selected"}, status=400)

        from apps.finance.carryover import carry_forward_outstanding, student_outstanding
        from apps.finance.models import FeeStructure, Invoice, StudentFeeAssignment
        from apps.finance.signals import regenerate_invoices_for_assignment
        from apps.students.models import Student

        ids = request.data.get("student_ids") or []
        structure_id = request.data.get("fee_structure_id")
        carry = str(request.data.get("carry_balances") or "true").lower() in ("1", "true", "yes")
        if not ids:
            return Response({"detail": "Select at least one student who has reported"}, status=400)
        if not structure_id:
            return Response({"detail": "fee_structure_id is required"}, status=400)

        structure = FeeStructure.objects.filter(pk=structure_id, school=school).first()
        if not structure:
            return Response({"detail": "Fee structure not found"}, status=404)

        students = list(
            Student.objects.filter(school=school, id__in=ids, status__in=["ACTIVE", "PENDING_CLEARANCE"]).select_related(
                "fee_assignment"
            )
        )
        if not students:
            return Response({"detail": "No matching students (need Active or Pending clearance)"}, status=400)

        billed = []
        errors = []
        user = request.user if getattr(request.user, "is_authenticated", False) else None

        for student in students:
            try:
                existing_assignment = getattr(student, "fee_assignment", None)
                if has_invoice_for_structure_period(
                    existing_assignment,
                    structure,
                    structure.academic_year,
                ):
                    errors.append(
                        {
                            "student_id": str(student.id),
                            "detail": (
                                f"Already invoiced for {structure.period_name} "
                                f"{structure.academic_year}"
                            ),
                        }
                    )
                    continue

                with transaction.atomic():
                    # Snapshot debt before creating an assignment: its post-save
                    # signal can immediately generate a current-period invoice.
                    year_s = str(structure.academic_year or "")
                    term_s = str(structure.period_name or "Term 1")
                    outstanding = student_outstanding(student) if carry else Decimal("0")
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
                        if carry
                        else None
                    )
                    existing_invoice_ids = list(
                        Invoice.objects.filter(
                            fee_assignment__student=student
                        ).values_list("pk", flat=True)
                    )

                    assignment, created = StudentFeeAssignment.objects.update_or_create(
                        student=student,
                        defaults={
                            "fee_structure": structure,
                            "assigned_by": user,
                        },
                    )
                    student.fee_structure = structure
                    student.save(update_fields=["fee_structure"])

                    # Optional structure items (e.g. Lunch / meals) selected at billing time
                    opt_ids = request.data.get("optional_item_ids") or []
                    include_meals = str(request.data.get("include_meals") or "").lower() in (
                        "1", "true", "yes",
                    )
                    if include_meals:
                        from apps.finance.lunch import (
                            ensure_meals_fee_defaults,
                            is_meals_fee_item,
                        )
                        defaults = ensure_meals_fee_defaults(school)
                        lunch = defaults["item"]
                        # Prefer structure meals lines
                        for si in structure.structure_items.select_related("item").all():
                            if is_meals_fee_item(si.item):
                                assignment.selected_optional_items.add(si.item)
                        assignment.selected_optional_items.add(lunch)
                        structure.available_optional_items.add(lunch)
                    for oid in opt_ids:
                        try:
                            assignment.selected_optional_items.add(oid)
                        except Exception:
                            pass

                    # Measure prior unpaid, generate structure invoice, then fold
                    # carry-over onto the SAME invoice so amount_due = new fees + BBF.
                    regenerate_invoices_for_assignment(
                        assignment,
                        preserve_existing=not created,
                    )

                    period_inv = new_invoice_for_structure_period(
                        assignment,
                        academic_year=year_s,
                        term=term_s,
                        existing_invoice_ids=existing_invoice_ids,
                    )
                    arrears_inv = None
                    if carry and outstanding > 0:
                        arrears_inv = carry_forward_outstanding(
                            student,
                            academic_year=year_s,
                            term=term_s,
                            note=(
                                f"Balance brought forward when billing "
                                f"({structure.name})"
                            ),
                            outstanding_amount=outstanding,
                            source_invoice_ids=source_invoice_ids,
                            user=user,
                            fold_into_invoice=period_inv,  # None → standalone arrears invoice
                        )

                    # Optional transport by route (distance-based term fee)
                    include_transport = str(
                        request.data.get("include_transport") or ""
                    ).lower() in ("1", "true", "yes")
                    route_id = (
                        request.data.get("route_id")
                        or request.data.get("transport_route_id")
                    )
                    transport_meta = None
                    if include_transport and route_id:
                        from apps.transport.models import Route
                        from apps.transport.services import subscribe_student

                        route = Route.objects.filter(
                            pk=route_id, school=school, is_active=True
                        ).first()
                        if not route:
                            raise ValueError("Transport route not found or inactive")
                        amount_override = request.data.get("transport_amount")
                        if amount_override is not None and amount_override != "":
                            amount_override = Decimal(str(amount_override))
                        else:
                            amount_override = None
                        asg, line = subscribe_student(
                            student,
                            route,
                            user=user,
                            academic_year=year_s,
                            term=term_s,
                            amount_override=amount_override,
                            bill=True,
                        )
                        transport_meta = {
                            "route_id": str(route.id),
                            "route_name": route.name,
                            "amount": float(asg.effective_amount()),
                            "line_id": str(line.id) if line else None,
                        }

                    billed.append(
                        {
                            "student_id": str(student.id),
                            "name": f"{student.first_name or ''} {student.last_name or ''}".strip(),
                            "structure": structure.name,
                            "outstanding_before_carry": float(outstanding),
                            "invoice_number": getattr(
                                (arrears_inv or period_inv), "invoice_number", None
                            ),
                            "invoice_amount_due": float(
                                getattr(arrears_inv or period_inv, "amount_due", 0) or 0
                            )
                            if (arrears_inv or period_inv)
                            else None,
                            "carry_included": float(outstanding or 0),
                            "transport": transport_meta,
                        }
                    )
            except Exception as e:
                errors.append({"student_id": str(student.id), "detail": str(e)})

        return Response(
            {
                "billed": len(billed),
                "results": billed,
                "errors": errors[:20],
                "structure": {
                    "id": str(structure.id),
                    "name": structure.name,
                    "grade": getattr(structure.grade_level, "name", None),
                    "period": structure.period_name,
                    "year": structure.academic_year,
                },
            }
        )
