"""
Re-sync student status from invoice balances and ensure billing for linked structures.

Usage:
  python manage.py sync_clearance_status
  python manage.py sync_clearance_status --school-id <uuid>
  python manage.py sync_clearance_status --dry-run
  python manage.py sync_clearance_status --verbose
"""
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError

from apps.school.models import School
from apps.students.models import Student


class Command(BaseCommand):
    help = "Sync ACTIVE/PENDING_CLEARANCE from invoice balances; repair missing bills."

    def add_arguments(self, parser):
        parser.add_argument("--school-id", type=str, default="")
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--verbose", action="store_true")

    def handle(self, *args, **options):
        dry = bool(options.get("dry_run"))
        verbose = bool(options.get("verbose"))
        school_id = (options.get("school_id") or "").strip()

        schools = School.objects.all().order_by("name")
        if school_id:
            schools = schools.filter(pk=school_id)
            if not schools.exists():
                raise CommandError(f"School not found: {school_id}")

        from apps.finance.models import Invoice
        from apps.finance.clearance import ensure_student_billing

        moved_clearance = 0
        moved_active = 0
        billed = 0

        for school in schools:
            qs = Student.objects.filter(school=school).exclude(
                status__in=["WITHDRAWN", "TRANSFERRED", "GRADUATED"]
            )
            school_pending_before = qs.filter(status="PENDING_CLEARANCE").count()
            school_changed = []

            for student in qs:
                inv_qs = Invoice.objects.filter(student=student, school=school)
                inv_count = inv_qs.count()

                if student.fee_structure_id and inv_count == 0 and not dry:
                    try:
                        fs = student.fee_structure
                        ensure_student_billing(
                            student,
                            user=None,
                            academic_year=getattr(fs, "academic_year", None),
                            period_name=getattr(fs, "period_name", None),
                        )
                        billed += 1
                        inv_qs = Invoice.objects.filter(student=student, school=school)
                    except Exception as exc:
                        self.stderr.write(f"  billing fail {student.admission_number}: {exc}")

                balance = Decimal("0")
                for inv in inv_qs:
                    try:
                        bal = Decimal(str(getattr(inv, "balance", 0) or 0))
                    except Exception:
                        due = Decimal(
                            str(
                                getattr(inv, "amount_due", 0)
                                or getattr(inv, "total_amount", 0)
                                or 0
                            )
                        )
                        paid = Decimal(str(getattr(inv, "amount_paid", 0) or 0))
                        bal = due - paid
                    if bal < 0:
                        bal = Decimal("0")
                    balance += bal

                # PENDING_CLEARANCE = awaiting first finance clearance only.
                # Do NOT put ACTIVE learners back on clearance for unpaid invoices;
                # those balances belong on the invoice list.
                total_paid = Decimal("0")
                for inv in inv_qs:
                    try:
                        total_paid += Decimal(str(getattr(inv, "amount_paid", 0) or 0))
                    except Exception:
                        pass

                if student.status == "PENDING_CLEARANCE":
                    if total_paid > 0:
                        # Partial or full payment → active; remainder stays on invoices
                        new_status = "ACTIVE"
                    elif balance <= 0 and inv_qs.exists():
                        # Billed with zero balance (waived / fully covered)
                        new_status = "ACTIVE"
                    else:
                        new_status = "PENDING_CLEARANCE"
                elif student.status == "ACTIVE":
                    new_status = "ACTIVE"
                elif student.fee_structure_id and not inv_qs.exists():
                    new_status = "PENDING_CLEARANCE"
                else:
                    new_status = student.status

                if new_status != student.status and new_status in (
                    "ACTIVE",
                    "PENDING_CLEARANCE",
                ):
                    if not dry:
                        student.status = new_status
                        student.save(update_fields=["status"])
                    if new_status == "PENDING_CLEARANCE":
                        moved_clearance += 1
                    else:
                        moved_active += 1
                    school_changed.append(
                        f"{student.admission_number} {student.first_name} "
                        f"{student.status if dry else new_status}→{new_status} bal={balance}"
                    )

            pending_after = Student.objects.filter(
                school=school, status="PENDING_CLEARANCE"
            ).exclude(status__in=[]).count()
            # recount cleanly
            pending_after = Student.objects.filter(
                school=school, status="PENDING_CLEARANCE"
            ).count()

            self.stdout.write(
                f"School: {school.name} id={school.id} "
                f"pending_before≈{school_pending_before} pending_now={pending_after}"
            )
            if verbose or school_changed:
                for line in school_changed[:30]:
                    self.stdout.write(f"  · {line}")

        self.stdout.write(
            self.style.SUCCESS(
                f"{'DRY-RUN ' if dry else ''}"
                f"billed={billed} →clearance={moved_clearance} →active={moved_active}"
            )
        )
        self.stdout.write(
            "Open Finance → Clearance with the SAME school selected in the switcher "
            "(id above). Pending students only show for that school."
        )
