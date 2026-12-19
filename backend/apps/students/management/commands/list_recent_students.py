"""List recent students by school to verify where intake landed."""
from collections import Counter
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from apps.school.models import School
from apps.students.models import Student


class Command(BaseCommand):
    help = "List recent students grouped by school (verify continuing intake)."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=14)
        parser.add_argument("--school-id", type=str, default="")
        parser.add_argument("--name", type=str, default="", help="Filter name contains")

    def handle(self, *args, **options):
        days = int(options.get("days") or 14)
        school_id = (options.get("school_id") or "").strip()
        name = (options.get("name") or "").strip()
        since = timezone.now() - timedelta(days=days)

        qs = Student.objects.select_related("school", "current_class").all()
        field_names = {f.name for f in Student._meta.fields}

        if "created_at" in field_names:
            qs = qs.filter(created_at__gte=since).order_by("-created_at")
        elif "admission_date" in field_names:
            qs = qs.filter(admission_date__gte=since.date()).order_by("-admission_date", "-id")
        else:
            qs = qs.order_by("-id")

        if school_id:
            qs = qs.filter(school_id=school_id)
        if name:
            qs = qs.filter(
                Q(first_name__icontains=name)
                | Q(last_name__icontains=name)
                | Q(admission_number__icontains=name)
            )

        rows = list(qs[:80])
        if not rows:
            rows = list(
                Student.objects.select_related("school", "current_class").order_by("-id")[:50]
            )
            self.stdout.write("No rows in date window; showing last 50 by id.\n")

        counts = Counter(str(s.school_id) for s in rows)
        self.stdout.write("=== Counts by school (in this result set) ===")
        for sid, n in counts.most_common():
            sch = School.objects.filter(pk=sid).first()
            self.stdout.write(f"  {n:3d}  {sch.name if sch else '?'}  id={sid}")

        # Explicit Explorer check
        explorer = School.objects.filter(name__icontains="Explorer").first()
        if explorer:
            total = Student.objects.filter(school=explorer).count()
            pending = Student.objects.filter(school=explorer, status="PENDING_CLEARANCE").count()
            active = Student.objects.filter(school=explorer, status="ACTIVE").count()
            self.stdout.write(
                f"\n=== Explorer snapshot ===\n"
                f"  {explorer.name} id={explorer.id}\n"
                f"  total_students={total} active={active} pending_clearance={pending}"
            )

        self.stdout.write("\n=== Student rows ===")
        for s in rows:
            grade = getattr(s.current_class, "name", None) or "—"
            created = getattr(s, "created_at", None) or getattr(s, "admission_date", None) or "—"
            self.stdout.write(
                f"{s.admission_number} | {s.first_name} {s.last_name} | "
                f"{s.status} | {grade} | school={s.school.name} | {created}"
            )
