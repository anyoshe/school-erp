"""Merge open invoices per admission number into one primary bill."""
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        "Unify open invoices by admission number. Opening balances fold into the "
        "structure/term invoice as unpaid due (not as amount paid). TRANSFER is internal."
    )

    def add_arguments(self, parser):
        parser.add_argument("--school-id", default="")
        parser.add_argument("--admission-number", default="")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        from apps.finance.carryover import (
            invoices_for_admission,
            unify_open_invoices_for_student,
        )
        from apps.school.models import School
        from apps.students.models import Student

        dry = options["dry_run"]
        school_id = (options.get("school_id") or "").strip()
        adm = (options.get("admission_number") or "").strip()

        schools = School.objects.all()
        if school_id:
            schools = schools.filter(pk=school_id)

        fixed = 0
        for school in schools.iterator():
            qs = Student.objects.filter(school=school).exclude(
                status__in=["WITHDRAWN", "TRANSFERRED", "GRADUATED"]
            )
            if adm:
                qs = qs.filter(admission_number__iexact=adm)
            seen = set()
            for student in qs.iterator():
                key = (student.school_id, (student.admission_number or "").strip().upper())
                if not key[1] or key in seen:
                    continue
                seen.add(key)
                inv_qs = invoices_for_admission(student)
                open_count = inv_qs.filter(is_paid=False).count()
                opening_count = inv_qs.filter(term__iexact="Opening").count()
                if open_count <= 1 and opening_count == 0:
                    continue
                if open_count <= 1 and opening_count <= 1 and open_count + opening_count <= 1:
                    continue
                self.stdout.write(
                    f"{'[dry] ' if dry else ''}{school.name} {student.admission_number} "
                    f"{student.first_name} open={open_count} opening_rows={opening_count}"
                )
                if dry:
                    fixed += 1
                    continue
                inv = unify_open_invoices_for_student(student)
                fixed += 1
                if inv:
                    self.stdout.write(
                        f"  → {inv.invoice_number} due={inv.amount_due} "
                        f"paid={inv.amount_paid} bal={inv.balance}"
                    )
        self.stdout.write(self.style.SUCCESS(f"Done unified={fixed}"))
