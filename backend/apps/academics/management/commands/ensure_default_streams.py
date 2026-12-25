"""
Ensure every grade has a Main stream; assign students missing stream to Main.

  python manage.py ensure_default_streams
  python manage.py ensure_default_streams --school-id <uuid>
"""
from django.core.management.base import BaseCommand, CommandError

from apps.school.models import School
from apps.academics.models import GradeLevel
from apps.academics.streams import ensure_default_stream
from apps.students.models import Student


class Command(BaseCommand):
    help = "Ensure Main stream per grade and place unassigned students."

    def add_arguments(self, parser):
        parser.add_argument("--school-id", type=str, default="")

    def handle(self, *args, **options):
        school_id = (options.get("school_id") or "").strip()
        schools = School.objects.all()
        if school_id:
            schools = schools.filter(pk=school_id)
            if not schools.exists():
                raise CommandError(f"School not found: {school_id}")

        grades_fixed = 0
        students_fixed = 0
        for school in schools:
            for grade in GradeLevel.objects.filter(school=school):
                stream = ensure_default_stream(grade)
                grades_fixed += 1
                updated = (
                    Student.objects.filter(school=school, current_class=grade, stream__isnull=True)
                    .update(stream=stream)
                )
                students_fixed += updated
            self.stdout.write(f"{school.name}: streams ensured, students placed={students_fixed}")
        self.stdout.write(self.style.SUCCESS(f"Done grades≈{grades_fixed} student_updates={students_fixed}"))
