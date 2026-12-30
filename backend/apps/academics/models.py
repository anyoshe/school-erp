# apps/academics/models.py

from django.db import models
from django.core.exceptions import ValidationError
from apps.school.models import School


# =========================================================
# CURRICULUM
# =========================================================

class Curriculum(models.Model):
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="curricula",
        null=True,
        blank=True,
        help_text="Null for global templates"
    )

    name = models.CharField(max_length=120)

    short_code = models.CharField(
        max_length=20,
        blank=True
    )

    description = models.TextField(blank=True)

    is_active = models.BooleanField(
        default=True
    )

    is_template = models.BooleanField(
        default=False,
        help_text="True if global template"
    )

    # Optional overrides
    term_system = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    number_of_terms = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    grading_system = models.CharField(
        max_length=20,
        blank=True,
        null=True
    )

    passing_mark = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    class Meta:
        ordering = ["-is_template", "name"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    models.Q(school__isnull=True, is_template=True) |
                    models.Q(school__isnull=False, is_template=False)
                ),
                name="curriculum_template_school_consistency",
            ),
            models.UniqueConstraint(
                fields=['school', 'name'],
                condition=models.Q(school__isnull=False),
                name="curriculum_unique_name_per_school"
            ),
            models.UniqueConstraint(
                fields=['name'],
                condition=models.Q(school__isnull=True, is_template=True),
                name="curriculum_unique_template_name"
            ),
        ]

    def clean(self):

        if self.is_template and self.school is not None:
            raise ValidationError(
                "Templates must have school = null"
            )

        if not self.is_template and self.school is None:
            raise ValidationError(
                "School-specific curricula must have a school"
            )

    def __str__(self):

        if self.is_template:
            return f"[Template] {self.name}"

        return f"{self.name} ({self.school})"



# =========================================================
# GRADE LEVEL
# =========================================================

class GradeLevel(models.Model):

    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="grade_levels",
        null=True,  
        blank=True
    )

    curriculum = models.ForeignKey(
        Curriculum,
        on_delete=models.CASCADE,
        related_name="grade_levels"
    )

    name = models.CharField(
        max_length=80
    )

    short_name = models.CharField(
        max_length=30,
        blank=True
    )

    order = models.PositiveIntegerField(
        default=0
    )

    code = models.CharField(
        max_length=20,
        blank=True
    )


    EDUCATION_LEVEL_CHOICES = [

        ('PRE_PRIMARY', 'Pre-Primary'),

        ('PRIMARY', 'Primary'),

        ('JUNIOR', 'Junior Secondary'),

        ('SENIOR', 'Senior Secondary'),

        ('TERTIARY', 'College / University'),

        ('OTHER', 'Other'),

    ]

    education_level = models.CharField(
        max_length=20,
        choices=EDUCATION_LEVEL_CHOICES,
        default='PRIMARY'
    )

    class Meta:

        ordering = ["order"]

        unique_together = (
            "school",
            "name"
        )

    def __str__(self):

        return self.name



# =========================================================
# STREAM
# =========================================================

class Stream(models.Model):
    """
    Class group within one grade (e.g. Grade 1 East / Blue / A).
    Capacity applies here — not on educational sections.
    """

    grade_level = models.ForeignKey(
        GradeLevel,
        on_delete=models.CASCADE,
        related_name="streams"
    )

    name = models.CharField(
        max_length=100,
        help_text="Class group name within this grade, e.g. A, Blue, East",
    )

    description = models.TextField(
        blank=True
    )

    capacity = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Maximum learners in this stream/class (e.g. 40)",
    )

    is_active = models.BooleanField(
        default=True
    )

    class Meta:

        unique_together = (
            "grade_level",
            "name"
        )

        ordering = ["name"]

    def __str__(self):

        return f"{self.grade_level.name} - {self.name}"



# =========================================================
# SECTION
# =========================================================

class Section(models.Model):
    """
    Educational stage / band for a grade (e.g. Lower Primary, Junior School).
    Same stage name may be set on several grades (Grade 1–3 → Lower Primary).
    No capacity — use Stream for class size limits.
    """

    grade_level = models.ForeignKey(
        GradeLevel,
        on_delete=models.CASCADE,
        related_name="sections"
    )

    name = models.CharField(
        max_length=100,
        help_text="Educational stage, e.g. Lower Primary, Senior School",
    )

    description = models.TextField(
        blank=True
    )
    is_active = models.BooleanField(
        default=True
    )

    # Stage coordinator (optional) — class teachers belong on streams
    class_teacher = models.ForeignKey(
        "staff.Staff",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="class_sections",
        help_text="Optional stage coordinator (not class capacity). Class teachers use streams.",
    )

    class Meta:

        unique_together = (
            "grade_level",
            "name"
        )

        ordering = ["name"]

    def __str__(self):

        return f"{self.grade_level.name} - {self.name}"



# =========================================================
# PATHWAY (Senior Secondary / University)
# =========================================================

class Pathway(models.Model):

    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="pathways",
        null=True,
        blank=True
    )

    name = models.CharField(
        max_length=50
    )

    short_code = models.CharField(
        max_length=20,
        blank=True
    )

    description = models.TextField(
        blank=True
    )

    is_active = models.BooleanField(
        default=True
    )

    class Meta:

        unique_together = (
            "school",
            "name"
        )

    def __str__(self):

        return self.name



# =========================================================
# TRACK (Inside Pathway)
# =========================================================

class Track(models.Model):

    pathway = models.ForeignKey(
        Pathway,
        on_delete=models.CASCADE,
        related_name="tracks"
    )

    name = models.CharField(
        max_length=100
    )

    description = models.TextField(
        blank=True
    )

    is_active = models.BooleanField(
        default=True
    )

    def __str__(self):

        return f"{self.pathway.name} - {self.name}"



# =========================================================
# DEPARTMENT
# =========================================================
class Department(models.Model):

    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="departments",
        null=True,
        blank=True
    )

    curriculum = models.ForeignKey(
        Curriculum,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="departments"
    )

    # NEW (optional linkage)
    pathway = models.ForeignKey(
        'Pathway',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="departments"
    )

    track = models.ForeignKey(
        'Track',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="departments"
    )

    name = models.CharField(
        max_length=120
    )

    short_name = models.CharField(
        max_length=50,
        blank=True
    )

    code = models.CharField(
        max_length=20,
        blank=True
    )

    is_academic = models.BooleanField(
        default=True,
        help_text="False for admin departments (Finance, HR, etc.)"
    )

    class Meta:

        ordering = ["name"]

        unique_together = (
            "school",
            "name"
        )

    def __str__(self):

        return self.name

# =========================================================
# SUBJECT GROUP (Optional but Powerful)
# =========================================================

class SubjectGroup(models.Model):
    """
    Used to group subjects logically.

    Examples:
        Languages
        Sciences
        Humanities
        Electives
    """

    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="subject_groups",
        null=True,
        blank=True
    )

    name = models.CharField(
        max_length=100
    )

    description = models.TextField(
        blank=True
    )

    is_active = models.BooleanField(
        default=True
    )

    class Meta:

        ordering = ["name"]

        unique_together = (
            "school",
            "name"
        )

    def __str__(self):

        return self.name



# =========================================================
# SUBJECT
# =========================================================

class Subject(models.Model):
    """
    Master subject list.

    Subjects belong to departments.
    Can be reused across multiple grade levels.
    """

    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="subjects",
        null=True,
        blank=True
    )

    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subjects"
    )

    subject_group = models.ForeignKey(
        SubjectGroup,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subjects"
    )

    name = models.CharField(
        max_length=120
    )

    short_name = models.CharField(
        max_length=50,
        blank=True
    )

    code = models.CharField(
        max_length=20,
        blank=True
    )

    is_compulsory = models.BooleanField(
        default=True
    )

    is_active = models.BooleanField(
        default=True
    )

    class Meta:

        ordering = ["name"]

        unique_together = (
            "school",
            "name"
        )

    def __str__(self):

        return self.name



# =========================================================
# GRADE LEVEL SUBJECT ASSIGNMENT
# =========================================================

class GradeLevelSubject(models.Model):
    """
    Assign subjects to grade levels.

    This is CRITICAL for flexibility.
    """

    grade_level = models.ForeignKey(
        GradeLevel,
        on_delete=models.CASCADE,
        related_name="grade_subjects"
    )

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="grade_subjects"
    )

    pathway = models.ForeignKey(
        Pathway,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="grade_subjects"
    )


    is_compulsory = models.BooleanField(
        default=True
    )

    order = models.PositiveIntegerField(
        default=0
    )

    class Meta:

        ordering = ["order"]

        unique_together = (
            "grade_level",
            "subject"
        )

    def __str__(self):

        return f"{self.grade_level.name} - {self.subject.name}"

# =========================================================
# ACADEMIC YEAR
# =========================================================

class AcademicYear(models.Model):

    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="academic_years",
        null=True,
        blank=True
    )

    name = models.CharField(
        max_length=20
    )

    start_date = models.DateField()

    end_date = models.DateField()

    is_active = models.BooleanField(
        default=False
    )

    class Meta:

        ordering = ["-start_date"]

        unique_together = (
            "school",
            "name"
        )

    def __str__(self):

        return self.name

# =========================================================
# SUBJECT TEACHER ASSIGNMENT
# =========================================================
class SubjectTeacher(models.Model):

    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="subject_teachers",
        null=True,
        blank=True
    )

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="teachers"
    )

    grade_level = models.ForeignKey(
        GradeLevel,
        on_delete=models.CASCADE,
        related_name="subject_teachers"
    )

    stream = models.ForeignKey(
        Stream,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    teacher = models.ForeignKey(
        "staff.Staff",
        on_delete=models.CASCADE,
        related_name="subject_assignments"
    )

    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.CASCADE
    )

    is_active = models.BooleanField(
        default=True
    )

    class Meta:

        unique_together = (
            "teacher",
            "subject",
            "grade_level",
            "stream",
            "academic_year"
        )
# =========================================================
# TERM / SEMESTER
# =========================================================

class Term(models.Model):

    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.CASCADE,
        related_name="terms"
    )

    name = models.CharField(
        max_length=50
    )

    start_date = models.DateField()

    end_date = models.DateField()

    order = models.PositiveIntegerField(
        default=1
    )

    # System "current term" for dashboards, finance, enrollment defaults
    is_current = models.BooleanField(
        default=False,
        help_text="When true, this is the school's current teaching term (within the active year).",
    )
    is_locked = models.BooleanField(
        default=False,
        help_text="When true, marks for this term are view-only (no new entry or edits).",
    )

    class Meta:

        ordering = ["order"]

        unique_together = (
            "academic_year",
            "name"
        )

    def __str__(self):

        return f"{self.academic_year.name} — {self.name}"


class GradeRequirement(models.Model):
    """
    Items a learner needs for a given grade (uniforms, books, stationery).
    Shown on the admission offer letter (page 1) before the fee schedule.
    """
    school = models.ForeignKey(
        School,
        on_delete=models.CASCADE,
        related_name="grade_requirements",
    )
    grade_level = models.ForeignKey(
        "GradeLevel",
        on_delete=models.CASCADE,
        related_name="admission_requirements",
    )
    item_text = models.CharField(max_length=255)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["grade_level__order", "sort_order", "id"]
        indexes = [
            models.Index(fields=["school", "grade_level"]),
        ]

    def __str__(self):
        return f"{self.grade_level}: {self.item_text[:40]}"


# =========================================================
# TIMETABLE (MVP)
# =========================================================


class Period(models.Model):
    """School-defined period slots (e.g. P1 08:00–08:40)."""

    school = models.ForeignKey(
        School, on_delete=models.CASCADE, related_name="timetable_periods"
    )
    name = models.CharField(max_length=40)  # P1, Break, P2
    order = models.PositiveIntegerField(default=1)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    is_break = models.BooleanField(default=False)

    class Meta:
        ordering = ["order", "id"]
        unique_together = ("school", "name")

    def __str__(self):
        return f"{self.name}"


class TimetableEntry(models.Model):
    """One cell: stream (class) × weekday × period → subject (+ optional teacher).

    section is legacy; new grids use stream. Prefer stream when both set.
    """

    class Weekday(models.IntegerChoices):
        MON = 1, "Monday"
        TUE = 2, "Tuesday"
        WED = 3, "Wednesday"
        THU = 4, "Thursday"
        FRI = 5, "Friday"
        SAT = 6, "Saturday"

    school = models.ForeignKey(
        School, on_delete=models.CASCADE, related_name="timetable_entries"
    )
    section = models.ForeignKey(
        Section,
        on_delete=models.CASCADE,
        related_name="timetable_entries",
        null=True,
        blank=True,
        help_text="Legacy educational-section grid — prefer stream.",
    )
    stream = models.ForeignKey(
        Stream,
        on_delete=models.CASCADE,
        related_name="timetable_entries",
        null=True,
        blank=True,
        help_text="Class stream for this timetable cell.",
    )
    weekday = models.PositiveSmallIntegerField(choices=Weekday.choices)
    period = models.ForeignKey(
        Period, on_delete=models.CASCADE, related_name="entries"
    )
    subject = models.ForeignKey(
        Subject, on_delete=models.CASCADE, related_name="timetable_entries"
    )
    teacher = models.ForeignKey(
        "staff.Staff",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="timetable_entries",
    )
    room = models.CharField(max_length=60, blank=True, default="")
    academic_year = models.ForeignKey(
        AcademicYear,
        on_delete=models.CASCADE,
        related_name="timetable_entries",
        null=True,
        blank=True,
    )
    term = models.ForeignKey(
        Term,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="timetable_entries",
    )
    notes = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        ordering = ["weekday", "period__order"]
        # Legacy unique on section kept for old rows; stream uniqueness via migration constraint
        unique_together = ("section", "weekday", "period", "academic_year")
        indexes = [
            models.Index(fields=["school", "section"]),
            models.Index(fields=["school", "stream"]),
            models.Index(fields=["school", "weekday"]),
        ]

    def __str__(self):
        target = self.stream_id or self.section_id
        return f"{target} D{self.weekday} {self.period_id}"
