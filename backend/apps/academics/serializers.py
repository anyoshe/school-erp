# apps/academics/serializers.py
from rest_framework import serializers
from .models import (
    SubjectTeacher,
    Curriculum, GradeLevel, Department, AcademicYear, Term,
    Section, Stream, Subject, SubjectGroup, GradeLevelSubject,
)
from apps.school.models import School


class SchoolMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = School
        fields = ['id', 'name', 'short_name']


class CurriculumTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Curriculum
        fields = ['id', 'name', 'short_code',  'is_active']
        read_only_fields = fields


class CurriculumSerializer(serializers.ModelSerializer):
    school = SchoolMiniSerializer(read_only=True)

    class Meta:
        model = Curriculum
        fields = [
            'id', 'school', 'name', 'short_code', 
            'is_active', 'is_template',
            'term_system', 'number_of_terms',
            'grading_system', 'passing_mark'
        ]
        read_only_fields = ['school', 'is_template']


class CurriculumCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Curriculum
        fields = [
            'id', 'name', 'short_code', 
            'is_active', 'term_system', 'number_of_terms',
            'grading_system', 'passing_mark'
        ]


class SectionSerializer(serializers.ModelSerializer):
    student_count = serializers.SerializerMethodField()
    class_teacher_name = serializers.SerializerMethodField()
    class_teacher_email = serializers.SerializerMethodField()

    class Meta:
        model = Section
        fields = [
            "id",
            "grade_level",
            "name",
            "description",
            "is_active",
            "student_count",
            "class_teacher",
            "class_teacher_name",
            "class_teacher_email",
        ]

    def get_student_count(self, obj):
        try:
            return obj.students.exclude(status__in=["TRANSFERRED", "WITHDRAWN", "GRADUATED"]).count()
        except Exception:
            return 0

    def get_class_teacher_name(self, obj):
        st = getattr(obj, "class_teacher", None)
        if not st:
            return None
        u = getattr(st, "user", None)
        if not u:
            return str(st.id)
        name = f"{getattr(u, 'first_name', '') or ''} {getattr(u, 'last_name', '') or ''}".strip()
        return name or getattr(u, "email", None) or str(st.id)

    def get_class_teacher_email(self, obj):
        st = getattr(obj, "class_teacher", None)
        if not st or not getattr(st, "user", None):
            return None
        return st.user.email


class StreamSerializer(serializers.ModelSerializer):
    student_count = serializers.SerializerMethodField()

    class Meta:
        model = Stream
        fields = ['id', 'grade_level', 'name', 'capacity', 'is_active', 'student_count']

    def get_student_count(self, obj):
        try:
            return obj.students.exclude(
                status__in=["TRANSFERRED", "WITHDRAWN", "GRADUATED", "EXPELLED"]
            ).count()
        except Exception:
            return 0


class GradeLevelLiteSerializer(serializers.ModelSerializer):
    """Minimal grade payload for selects/forms (no N+1 counts or nested trees)."""
    class Meta:
        model = GradeLevel
        fields = ["id", "name", "short_name", "order", "code", "curriculum"]


class GradeLevelSerializer(serializers.ModelSerializer):

    school = SchoolMiniSerializer(read_only=True)
    curriculum_name = serializers.CharField(source='curriculum.name', read_only=True)
    sections = SectionSerializer(many=True, read_only=True)
    streams = StreamSerializer(many=True, read_only=True)
    section_count = serializers.SerializerMethodField()
    student_count = serializers.SerializerMethodField()

    class Meta:
        model = GradeLevel
        fields = [
            'id', 'school', 'curriculum', 'curriculum_name', 'name', 'short_name',
            'order', 'code', 'education_level', 'sections', 'streams',
            'section_count', 'student_count',
        ]
        read_only_fields = ['school']

    def get_section_count(self, obj):
        return obj.sections.filter(is_active=True).count()

    def get_student_count(self, obj):
        try:
            return obj.students.exclude(
                status__in=["TRANSFERRED", "WITHDRAWN", "GRADUATED", "INACTIVE"]
            ).count()
        except Exception:
            return 0


class GradeLevelCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = GradeLevel
        fields = [
            'id', 'curriculum', 'name', 'short_name', 'order',
            'code', 'education_level',
        ]


class DepartmentSerializer(serializers.ModelSerializer):
    school = SchoolMiniSerializer(read_only=True)

    class Meta:
        model = Department
        fields = '__all__'
        read_only_fields = ['school']


class DepartmentCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ['id', 'curriculum', 'name', 'code',  'is_active']


class TermSerializer(serializers.ModelSerializer):
    class Meta:
        model = Term
        fields = ['id', 'academic_year', 'name', 'start_date', 'end_date', 'order', 'is_current', 'is_locked']


class AcademicYearSerializer(serializers.ModelSerializer):
    terms = TermSerializer(many=True, read_only=True)
    term_count = serializers.SerializerMethodField()
    is_current = serializers.SerializerMethodField()

    class Meta:
        model = AcademicYear
        fields = [
            'id', 'school', 'name', 'start_date', 'end_date',
            'is_active', 'terms', 'term_count', 'is_current',
        ]
        read_only_fields = ['school']

    def get_term_count(self, obj):
        return obj.terms.count()

    def get_is_current(self, obj):
        from django.utils import timezone
        today = timezone.now().date()
        return obj.is_active and obj.start_date <= today <= obj.end_date


class AcademicYearCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicYear
        fields = ['id', 'name', 'start_date', 'end_date', 'is_active']


class TermCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Term
        fields = ['id', 'academic_year', 'name', 'start_date', 'end_date', 'order', 'is_current', 'is_locked']


class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = [
            'id', 'school', 'name', 'code', 'department',
            'is_compulsory', 'is_active', 
        ]
        read_only_fields = ['school']


class SubjectCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = [
            'id', 'name', 'code', 'department',
            'is_compulsory', 'is_active', 
        ]

from .models import GradeRequirement




class GradeLevelSubjectSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    subject_code = serializers.CharField(source="subject.code", read_only=True)
    grade_level_name = serializers.CharField(source="grade_level.name", read_only=True)

    class Meta:
        model = GradeLevelSubject
        fields = [
            "id",
            "grade_level",
            "grade_level_name",
            "subject",
            "subject_name",
            "subject_code",
            "is_compulsory",
            "order",
        ]


class GradeLevelSubjectCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = GradeLevelSubject
        fields = ["id", "grade_level", "subject", "is_compulsory", "order"]

class GradeRequirementSerializer(serializers.ModelSerializer):
    grade_level_name = serializers.CharField(source="grade_level.name", read_only=True)

    class Meta:
        model = GradeRequirement
        fields = [
            "id",
            "school",
            "grade_level",
            "grade_level_name",
            "item_text",
            "sort_order",
            "is_active",
        ]
        read_only_fields = ["id"]


class SubjectTeacherSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source="subject.name", read_only=True)
    grade_name = serializers.CharField(source="grade_level.name", read_only=True)
    teacher_name = serializers.SerializerMethodField()
    teacher_email = serializers.EmailField(source="teacher.user.email", read_only=True)
    academic_year_name = serializers.CharField(source="academic_year.name", read_only=True)
    stream_name = serializers.SerializerMethodField()

    class Meta:
        model = SubjectTeacher
        fields = [
            "id",
            "school",
            "subject",
            "subject_name",
            "grade_level",
            "grade_name",
            "stream",
            "stream_name",
            "teacher",
            "teacher_name",
            "teacher_email",
            "academic_year",
            "academic_year_name",
            "is_active",
        ]
        read_only_fields = ["school"]

    def get_teacher_name(self, obj):
        u = getattr(obj.teacher, "user", None)
        if not u:
            return str(obj.teacher_id)
        name = f"{getattr(u, 'first_name', '') or ''} {getattr(u, 'last_name', '') or ''}".strip()
        return name or getattr(u, "email", "") or str(obj.teacher_id)

    def get_stream_name(self, obj):
        return obj.stream.name if obj.stream_id else None


class SubjectTeacherCreateUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubjectTeacher
        fields = [
            "id",
            "subject",
            "grade_level",
            "stream",
            "teacher",
            "academic_year",
            "is_active",
        ]
