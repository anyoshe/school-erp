"""
Undo bogus carry-forward that closed brand-new term invoices with TRANSFER payments
and created duplicate arrears invoices for the same amount/period.

For each student:
  - Find TRANSFER payments whose notes mention Balance transferred and target invoice
  - If the closed invoice is same academic_year+term as the arrears BF invoice and
    amounts match, reverse: delete TRANSFER payment, reset closed invoice unpaid,
    delete the phantom arrears invoice (Balance brought forward only).

Usage:
  python manage.py repair_phantom_carryover --dry-run
  python manage.py repair_phantom_carryover
  python manage.py repair_phantom_carryover --school-id <uuid>
"""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = "Repair invoices wrongly marked Paid by same-period balance transfer"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--school-id", default=None)

    def handle(self, *args, **options):
        from apps.finance.models import Invoice, Payment, InvoiceLine
        from apps.school.models import School

        dry = options["dry_run"]
        school_id = options.get("school_id")
        schools = School.objects.all()
        if school_id:
            schools = schools.filter(pk=school_id)

        fixed = 0
        skipped = 0
        for school in schools.iterator():
            # TRANSFER payments that closed an invoice
            transfers = (
                Payment.objects.filter(
                    school=school,
                    payment_method="TRANSFER",
                    notes__icontains="Balance transferred",
                )
                .select_related("invoice")
                .order_by("paid_at")
            )
            for pay in transfers:
                inv = pay.invoice
                if not inv:
                    continue
                # Find target arrears invoice from reference BF-{number}
                ref = (pay.reference_number or "").strip()
                target_num = ref[3:] if ref.startswith("BF-") else ""
                arrears = None
                if target_num:
                    arrears = Invoice.objects.filter(
                        school=school, invoice_number=target_num
                    ).first()
                if not arrears:
                    skipped += 1
                    continue
                # Same period → phantom carry of the new bill itself
                same_period = (
                    str(inv.academic_year or "") == str(arrears.academic_year or "")
                    and str(inv.term or "") == str(arrears.term or "")
                )
                if not same_period:
                    skipped += 1
                    continue
                # Arrears should be pure BBF (optional check)
                lines = list(InvoiceLine.objects.filter(invoice=arrears))
                only_bbf = all(
                    "brought forward" in (ln.description or "").lower()
                    or (ln.item and "brought forward" in (ln.item.name or "").lower())
                    for ln in lines
                ) if lines else False
                if not only_bbf and abs(Decimal(str(inv.amount_due or 0)) - Decimal(str(arrears.amount_due or 0))) > Decimal("0.05"):
                    skipped += 1
                    continue

                self.stdout.write(
                    f"{'[dry] ' if dry else ''}"
                    f"{school.name}: undo {pay.amount} TRANSFER on {inv.invoice_number} "
                    f"→ delete arrears {arrears.invoice_number}"
                )
                if dry:
                    fixed += 1
                    continue
                with transaction.atomic():
                    pay.delete()
                    # Recompute invoice paid from remaining payments
                    paid = (
                        Payment.objects.filter(invoice=inv).aggregate(
                            t=__import__("django.db.models", fromlist=["Sum"]).Sum("amount")
                        )["t"]
                        or Decimal("0")
                    )
                    inv.amount_paid = paid
                    inv.balance = max(Decimal("0"), Decimal(str(inv.amount_due or 0)) - paid)
                    inv.is_paid = inv.amount_paid >= inv.amount_due
                    if not inv.is_paid:
                        inv.paid_at = None
                    inv.save(update_fields=["amount_paid", "balance", "is_paid", "paid_at"])
                    # Delete arrears and its payments
                    Payment.objects.filter(invoice=arrears).delete()
                    arrears.delete()
                    fixed += 1

        self.stdout.write(self.style.SUCCESS(f"Done fixed={fixed} skipped={skipped}"))
