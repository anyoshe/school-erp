"""Delete Opening invoices that were folded into a term bill (no real payments)."""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = (
        "Remove Opening invoices that still show unpaid after unify, "
        "when the learner already has a non-Opening open/paid term invoice."
    )

    def add_arguments(self, parser):
        parser.add_argument("--admission-number", default="")
        parser.add_argument("--school-id", default="")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        from apps.finance.carryover import invoices_for_admission, unify_open_invoices_for_student
        from apps.finance.models import Invoice, InvoiceLine, Payment
        from apps.school.models import School
        from apps.students.models import Student

        dry = options["dry_run"]
        adm = (options.get("admission_number") or "").strip()
        school_id = (options.get("school_id") or "").strip()

        schools = list(
            School.objects.filter(pk=school_id).values_list("id", flat=True)
            if school_id
            else School.objects.values_list("id", flat=True)
        )
        removed = 0
        for sid in schools:
            qs = Student.objects.filter(school_id=sid)
            if adm:
                qs = qs.filter(admission_number__iexact=adm)
            for student in qs:
                if not (student.admission_number or "").strip():
                    continue
                openings = list(
                    invoices_for_admission(student).filter(term__iexact="Opening")
                )
                if not openings:
                    continue
                # Prefer re-unify first so balances fold correctly
                if not dry:
                    unify_open_invoices_for_student(student)
                    connection.close()
                    openings = list(
                        invoices_for_admission(student).filter(term__iexact="Opening")
                    )
                for inv in openings:
                    real = (
                        Payment.objects.filter(invoice=inv)
                        .exclude(payment_method__iexact="TRANSFER")
                        .exists()
                    )
                    if real:
                        self.stdout.write(
                            f"skip {inv.invoice_number} has real payment"
                        )
                        continue
                    self.stdout.write(
                        f"{'[dry] ' if dry else ''}delete {inv.invoice_number} "
                        f"{student.admission_number} due={inv.amount_due}"
                    )
                    if dry:
                        removed += 1
                        continue
                    Payment.objects.filter(invoice=inv).delete()
                    InvoiceLine.objects.filter(invoice=inv).delete()
                    inv.delete()
                    removed += 1
                connection.close()
        self.stdout.write(self.style.SUCCESS(f"Done removed={removed}"))
