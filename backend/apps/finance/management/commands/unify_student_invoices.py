"""Merge open invoices per admission number into one primary bill."""
from django.core.management.base import BaseCommand
from django.db import connection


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

        # Avoid server-side cursors (Neon pooler closes them mid-iteration)
        school_ids = list(
            School.objects.filter(pk=school_id).values_list("id", flat=True)
            if school_id
            else School.objects.values_list("id", flat=True)
        )

        fixed = 0
        for sid in school_ids:
            school = School.objects.filter(pk=sid).first()
            if not school:
                continue
            qs = Student.objects.filter(school_id=sid).exclude(
                status__in=["WITHDRAWN", "TRANSFERRED", "GRADUATED"]
            )
            if adm:
                qs = qs.filter(admission_number__iexact=adm)

            # Materialize ids — no long-lived DB cursor
            student_ids = list(qs.values_list("id", flat=True))
            seen = set()
            for student_id in student_ids:
                student = Student.objects.filter(pk=student_id).first()
                if not student:
                    continue
                key = (student.school_id, (student.admission_number or "").strip().upper())
                if not key[1] or key in seen:
                    continue
                seen.add(key)

                inv_qs = invoices_for_admission(student)
                open_count = inv_qs.filter(is_paid=False).count()
                opening_count = inv_qs.filter(term__iexact="Opening").count()
                if open_count <= 1 and opening_count == 0:
                    continue
                if open_count <= 1 and opening_count <= 1:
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
                # Neon: drop connection between students to avoid stale cursors
                connection.close()

            connection.close()

        self.stdout.write(self.style.SUCCESS(f"Done unified={fixed}"))
