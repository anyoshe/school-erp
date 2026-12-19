"""
Re-sync student status from invoice balances and ensure billing for linked structures.

- balance > 0 or no billable structure when expected → PENDING_CLEARANCE
- balance <= 0 with invoices OK → ACTIVE

Usage:
  python manage.py sync_clearance_status
  python manage.py sync_clearance_status --school-id <uuid>
  python manage.py sync_clearance_status --dry-run
"""
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q

from apps.school.models import School
from apps.students.models import Student


class Command(BaseCommand):
    help = "Sync ACTIVE/PENDING_CLEARANCE from invoice balances; repair missing bills."

    def add_arguments(self, parser):
        parser.add_argument("--school-id", type=str, default="")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        dry = bool(options.get("dry_run"))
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
            for student in qs:
                # Repair billing when structure is linked but invoices missing
                inv_count = Invoice.objects.filter(student=student, school=school).count()
                if student.fee_structure_id and inv_count == 0:
                    if not dry:
                        try:
                            ensure_student_billing(student, user=None)
                            billed += 1
                        except Exception as exc:
                            self.stderr.write(f"  billing fail {student.id}: {exc}")

                balance = Decimal("0")
                for inv in Invoice.objects.filter(student=student, school=school):
                    try:
                        bal = Decimal(str(getattr(inv, "balance", 0) or 0))
                    except Exception:
                        due = Decimal(str(getattr(inv, "amount_due", 0) or getattr(inv, "total_amount", 0) or 0))
                        paid = Decimal(str(getattr(inv, "amount_paid", 0) or 0))
                        bal = due - paid
                    balance += bal

                if balance > 0:
                    new_status = "PENDING_CLEARANCE"
                elif Invoice.objects.filter(student=student, school=school).exists():
                    new_status = "ACTIVE"
                elif student.fee_structure_id:
                    # structure chosen but still no usable invoice
                    new_status = "PENDING_CLEARANCE"
                else:
                    # no finance attached — leave status unless stuck wrong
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

        self.stdout.write(
            self.style.SUCCESS(
                f"{'DRY-RUN ' if dry else ''}"
                f"billed={billed} →clearance={moved_clearance} →active={moved_active}"
            )
        )
