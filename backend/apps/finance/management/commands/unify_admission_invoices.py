"""Consolidate split invoices for one admission number and billing period.

Usage:
  python manage.py unify_admission_invoices
  python manage.py unify_admission_invoices --apply
  python manage.py unify_admission_invoices --school-id <uuid>
  python manage.py unify_admission_invoices --school-id <uuid> --admission ADM-001
  python manage.py unify_admission_invoices --school-id <uuid> --apply

Without --apply the command only reports what it would merge. It keeps one
invoice per school/admission/year/term and moves lines and payments onto it.
Different academic years and terms remain separate.
"""
from collections import defaultdict
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Sum


class Command(BaseCommand):
    help = "Unify split invoices by school, admission number, academic year, and term."

    def add_arguments(self, parser):
        parser.add_argument("--school-id", default="")
        parser.add_argument("--admission", default="")
        parser.add_argument("--apply", action="store_true", help="Commit changes; default is report only.")

    def handle(self, *args, **options):
        from apps.finance.models import Invoice, InvoiceLine, Payment
        from apps.school.models import School

        school_id = options["school_id"]
        admission = (options.get("admission") or "").strip()
        apply_changes = options["apply"]
        if school_id and not School.objects.filter(pk=school_id).exists():
            raise CommandError(f"School not found: {school_id}")

        invoices = Invoice.objects.select_related("student").order_by(
            "student__admission_number", "academic_year", "term", "generated_at", "id"
        )
        if school_id:
            invoices = invoices.filter(school_id=school_id)
        if admission:
            invoices = invoices.filter(student__admission_number__iexact=admission)

        groups = defaultdict(list)
        for invoice in invoices.iterator():
            key = (
                (invoice.student.admission_number or "").strip().casefold(),
                (invoice.academic_year or "").strip().casefold(),
                (invoice.term or "").strip().casefold(),
            )
            groups[key].append(invoice)

        merged_groups = 0
        merged_invoices = 0
        for key, group in groups.items():
            if len(group) < 2:
                continue
            group.sort(key=lambda inv: (inv.generated_at, str(inv.id)))
            keeper, duplicates = group[0], group[1:]
            admissions = group[0].student.admission_number
            self.stdout.write(
                f"{'APPLY' if apply_changes else 'PLAN'} {admissions} "
                f"{keeper.academic_year} / {keeper.term}: keep {keeper.invoice_number}; "
                f"merge {', '.join(inv.invoice_number for inv in duplicates)}"
            )
            merged_groups += 1
            merged_invoices += len(duplicates)
            if not apply_changes:
                continue

            with transaction.atomic():
                keeper = Invoice.objects.select_for_update().get(pk=keeper.pk)
                duplicate_ids = [inv.pk for inv in duplicates]
                InvoiceLine.objects.filter(invoice_id__in=duplicate_ids).update(invoice=keeper)
                Payment.objects.filter(invoice_id__in=duplicate_ids).update(invoice=keeper)

                # Rebuild charge totals from live invoice lines. Payment.save()
                # history remains intact and all payments now belong to the keeper.
                due = InvoiceLine.objects.filter(invoice=keeper).exclude(is_waived=True).aggregate(
                    total=Sum("amount")
                )["total"] or Decimal("0")
                paid = Payment.objects.filter(invoice=keeper).aggregate(total=Sum("amount"))["total"] or Decimal("0")
                keeper.amount_due = due
                keeper.amount_paid = paid
                keeper.balance = max(Decimal("0"), Decimal(str(due)) - Decimal(str(paid)))
                keeper.is_paid = keeper.balance == 0
                if not keeper.is_paid:
                    keeper.paid_at = None
                keeper.save(update_fields=["amount_due", "amount_paid", "balance", "is_paid", "paid_at"])

                Invoice.objects.filter(pk__in=duplicate_ids).delete()

        mode = "Applied" if apply_changes else "Dry run"
        self.stdout.write(self.style.SUCCESS(
            f"{mode}: groups={merged_groups}, invoices_to_merge={merged_invoices}."
        ))
        if not apply_changes:
            self.stdout.write("Review the plan, then rerun with --apply to commit.")
