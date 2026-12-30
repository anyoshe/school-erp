# apps/academics/views.py
from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.decorators import action
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.db.models import Q
from .models import Curriculum, GradeLevel, Department, Section
from .serializers import (
    CurriculumSerializer, CurriculumCreateUpdateSerializer,
    CurriculumTemplateSerializer,
    GradeLevelSerializer, GradeLevelLiteSerializer, GradeLevelCreateUpdateSerializer,
    DepartmentSerializer, DepartmentCreateUpdateSerializer,
)
from apps.school.models import School
from apps.school.support import accessible_school_ids, selected_school


class CurriculumSeedUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Curriculum setup data is temporarily unavailable."


class CurriculumTemplateViewSet(viewsets.ReadOnlyModelViewSet):
    """
    List global curriculum templates (CBC, 8-4-4, Cambridge, ...).
    Ensure the built-in curricula are present even when other templates exist.
    """
    serializer_class = CurriculumTemplateSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    def get_queryset(self):
        from apps.core.platform_seed import ensure_curriculum_templates

        seed_result = ensure_curriculum_templates()
        qs = Curriculum.objects.filter(is_template=True, is_active=True)
        required_codes = {"KE-CBC", "KE-844"}
        available_codes = set(
            qs.filter(short_code__in=required_codes).values_list("short_code", flat=True)
        )
        if (
            str(seed_result.get("status", "")).startswith("error:")
            or not required_codes.issubset(available_codes)
        ):
            raise CurriculumSeedUnavailable()
        return qs

    @action(detail=False, methods=["post"], url_path="ensure-seed")
    def ensure_seed(self, request):
        """Force curriculum template seed (fixture + programmatic fallback)."""
        from apps.core.platform_seed import ensure_curriculum_templates
        result = ensure_curriculum_templates()
        if str(result.get("status", "")).startswith("error:"):
            return Response({"seed": result}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        qs = Curriculum.objects.filter(is_template=True, is_active=True)
        required_codes = {"KE-CBC", "KE-844"}
        available_codes = set(
            qs.filter(short_code__in=required_codes).values_list("short_code", flat=True)
        )
        if not required_codes.issubset(available_codes):
            return Response(
                {"detail": "Required CBC and 8-4-4 templates are unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        data = CurriculumTemplateSerializer(qs, many=True).data
        return Response({"seed": result, "count": len(data), "results": data})


class PublicSetupTemplatesView(APIView):
    """Return shared grade and department options for initial school setup."""
    permission_classes = [AllowAny]

    def get(self, request):
        from apps.core.platform_seed import ensure_curriculum_templates

        seed_result = ensure_curriculum_templates()
        if str(seed_result.get("status", "")).startswith("error:"):
            return Response(
                {"detail": "Could not ensure academic setup templates.", "seed": seed_result},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        curriculum = get_object_or_404(
            Curriculum,
            pk=request.query_params.get("curriculum"),
            is_template=True,
            is_active=True,
        )
        grade_levels = GradeLevel.objects.filter(
            curriculum=curriculum,
            school__isnull=True,
        ).order_by("order", "name")
        if not grade_levels.exists():
            return Response(
                {"detail": "No grade levels are available for this curriculum yet."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        departments = Department.objects.filter(
            school__isnull=True,
        ).order_by("name")
        return Response({
            "grade_levels": GradeLevelLiteSerializer(grade_levels, many=True).data,
            "departments": DepartmentSerializer(departments, many=True).data,
        })


class CurriculumViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return CurriculumCreateUpdateSerializer
        return CurriculumSerializer

    def get_queryset(self):
        return Curriculum.objects.filter(
            school_id__in=accessible_school_ids(self.request)
        )

    def perform_create(self, serializer):
        serializer.save(school=selected_school(self.request))

class CopyCurriculumTemplateAPIView(APIView):
    """
    Clones a curriculum template and its associated grade levels 
    making them owned by the specific school.
    """
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        school = selected_school(request)
        school_id = school.id
        if not school_id:
            return Response({"error": "X-School-ID header required"}, status=400)

        template_id = request.data.get('template_id')
        grade_level_ids = request.data.get('grade_level_ids')
        department_ids = request.data.get('department_ids')
        
        if not template_id:
            return Response({"error": "template_id is required"}, status=400)
        
        template = get_object_or_404(Curriculum, pk=template_id, is_template=True)
        grade_qs = GradeLevel.objects.filter(curriculum=template)
        dept_qs = Department.objects.filter(
            Q(school__isnull=True) | Q(curriculum=template)
        )

        for field_name, selected_ids, source_qs, label in (
            ("grade_level_ids", grade_level_ids, grade_qs, "grade level"),
            ("department_ids", department_ids, dept_qs, "department"),
        ):
            if selected_ids is None:
                continue
            if not isinstance(selected_ids, list) or any(
                not isinstance(selected_id, int) for selected_id in selected_ids
            ):
                return Response(
                    {"error": f"{field_name} must be a list of IDs."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            matching_ids = set(
                source_qs.filter(pk__in=selected_ids).values_list("pk", flat=True)
            )
            if matching_ids != set(selected_ids):
                return Response(
                    {"error": f"One or more selected {label}s do not belong to this template."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # 1. Clone or get existing curriculum for this school
        curriculum, created = Curriculum.objects.get_or_create(
            school=school,
            name=template.name,
            defaults={
                'short_code': template.short_code,
                'description': template.description,
                'is_active': True,
                'is_template': False,
                'term_system': template.term_system,
                'number_of_terms': template.number_of_terms,
                'grading_system': template.grading_system,
                'passing_mark': template.passing_mark,
            }
        )

        action = "Created" if created else "Found existing"

        # 2. Clone Grade Levels with explicit school + curriculum linkage
        # An empty selection means copy none; an omitted selection means copy all.
        if grade_level_ids is not None:
            grade_qs = grade_qs.filter(pk__in=grade_level_ids)
        
        grades_created = 0
        grades_existing = 0
        
        for gl in grade_qs:
            grade, grade_created = GradeLevel.objects.get_or_create(
                school=school,              # ← CRITICAL: Explicit school ownership
                curriculum=curriculum,       # ← Link to school-specific curriculum
                name=gl.name,
                defaults={
                    'short_name': gl.short_name or '',
                    'order': gl.order,
                    'code': gl.code or '',
                    'education_level': gl.education_level,
                }
            )
            if grade_created:
                grades_created += 1
            else:
                grades_existing += 1

            # Educational section is chosen once per grade in Academics (not all stages).

        # 3. Clone Departments (with department_ids filter)
        if department_ids is not None:
            dept_qs = dept_qs.filter(pk__in=department_ids)
        
        depts_created = 0
        depts_existing = 0
        
        for dep in dept_qs:
            dept, dept_created = Department.objects.get_or_create(
                school=school,
                name=dep.name,
                defaults={
                    'short_name': dep.short_name or '',
                    'code': dep.code or '',
                    'curriculum': curriculum
                }
            )
            if dept_created:
                depts_created += 1
            else:
                depts_existing += 1

        # 4. Verify what was created
        final_grade_count = GradeLevel.objects.filter(school=school).count()
        final_dept_count = Department.objects.filter(school=school).count()

        return Response({
            "success": True,
            "curriculum_id": curriculum.id,
            "curriculum_name": curriculum.name,
            "curriculum_action": "created" if created else "existing",
            "grades": {
                "created": grades_created,
                "existing": grades_existing,
                "total": final_grade_count
            },
            "departments": {
                "created": depts_created,
                "existing": depts_existing,
                "total": final_dept_count
            },
            "message": f"Successfully initialized {template.name} for {school.name}"
        }, status=201 if created else 200)


class GradeLevelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    # Dropdowns/forms need full list quickly; avoid pagination overhead
    pagination_class = None

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return GradeLevelCreateUpdateSerializer
        # Default list includes sections + student_count (Classes UI).
        # ?lite=1 for id/name-only dropdowns.
        if self.action == "list" and self.request.query_params.get("lite") == "1":
            return GradeLevelLiteSerializer
        return GradeLevelSerializer

    def get_queryset(self):
        queryset = GradeLevel.objects.all()
        curriculum_id = self.request.query_params.get('curriculum')
        is_template_only = self.request.query_params.get('school__isnull') == 'true'
        is_active = self.request.query_params.get('is_active')

        # Fix: If we want templates, ignore the school_id header
        if is_template_only:
            queryset = queryset.filter(school__isnull=True)
        else:
            queryset = queryset.filter(
                school_id__in=accessible_school_ids(self.request)
            )

        if curriculum_id:
            queryset = queryset.filter(curriculum_id=curriculum_id)
        if is_active is not None:
            # GradeLevel may not have is_active — ignore if field missing
            if hasattr(GradeLevel, "is_active"):
                queryset = queryset.filter(is_active=(str(is_active).lower() == "true"))

        # Classes UI needs sections + counts; lite=1 for minimal selects
        lite = self.request.query_params.get("lite") == "1"
        if self.action == "list" and lite:
            return queryset.order_by("order", "name").only(
                "id", "name", "short_name", "order", "code", "curriculum_id", "school_id"
            )

        from .models import Section
        from django.db.models import Prefetch
        from collections import defaultdict

        # Collapse legacy data where every stage was active on one grade.
        LEVEL_DEFAULT = {
            "PRE_PRIMARY": "Pre School",
            "PRE_SCHOOL": "Pre School",
            "LOWER_PRIMARY": "Lower Primary",
            "UPPER_PRIMARY": "Upper Primary",
            "JUNIOR_SECONDARY": "Junior School",
            "JUNIOR_SCHOOL": "Junior School",
            "SENIOR_SECONDARY": "Senior School",
            "SENIOR_SCHOOL": "Senior School",
        }
        grade_ids = list(queryset.values_list("id", flat=True)[:500])
        if grade_ids:
            by_grade = defaultdict(list)
            for sec in Section.objects.filter(
                grade_level_id__in=grade_ids, is_active=True
            ).only("id", "grade_level_id", "name"):
                by_grade[sec.grade_level_id].append(sec)
            level_map = {
                g.id: (g.education_level or "").upper()
                for g in queryset.model.objects.filter(id__in=grade_ids).only(
                    "id", "education_level"
                )
            }
            deactivate_ids = []
            for gid, secs in by_grade.items():
                if len(secs) <= 1:
                    continue
                preferred = LEVEL_DEFAULT.get(level_map.get(gid, ""), "")
                keep = next((s for s in secs if s.name == preferred), secs[0])
                deactivate_ids.extend(s.id for s in secs if s.id != keep.id)
            if deactivate_ids:
                Section.objects.filter(id__in=deactivate_ids).update(is_active=False)

        return queryset.select_related("curriculum", "school").prefetch_related(
            Prefetch(
                "sections",
                queryset=Section.objects.filter(is_active=True).select_related(
                    "class_teacher", "class_teacher__user"
                ),
            ),
            "streams",
        ).order_by("order", "name")

    def perform_create(self, serializer):
        serializer.save(school=selected_school(self.request))

    @action(detail=True, methods=["post"], url_path="set-educational-section")
    def set_educational_section(self, request, pk=None):
        """Assign exactly one educational section to this grade; deactivate others."""
        from django.db import transaction
        from .models import Section

        grade = self.get_object()
        name = (request.data.get("name") or request.data.get("section") or "").strip()
        if not name:
            return Response(
                {"name": ["Select an educational section."], "detail": "Select an educational section."},
                status=400,
            )

        try:
            with transaction.atomic():
                Section.objects.filter(grade_level=grade, is_active=True).exclude(
                    name=name
                ).update(is_active=False)
                sec = Section.objects.filter(grade_level=grade, name=name).first()
                if sec is None:
                    sec = Section.objects.create(
                        grade_level=grade,
                        name=name,
                        description="Educational stage",
                        is_active=True,
                    )
                else:
                    if not sec.is_active:
                        sec.is_active = True
                        sec.save(update_fields=["is_active"])
                # Ensure no other active remains
                Section.objects.filter(grade_level=grade, is_active=True).exclude(
                    pk=sec.pk
                ).update(is_active=False)
        except Exception as exc:
            return Response(
                {"detail": f"Could not set section: {exc}"},
                status=400,
            )

        from apps.academics.streams import ensure_default_stream
        ensure_default_stream(grade)

        return Response(
            {
                "id": sec.id,
                "name": sec.name,
                "grade_level": grade.id,
                "is_active": sec.is_active,
                "detail": f"{grade.name} set to {sec.name}",
            }
        )

    @action(detail=True, methods=["post"], url_path="ensure-default-stream")
    def ensure_default_stream_action(self, request, pk=None):
        """Ensure this grade has a Main (or existing) stream for class placement."""
        from apps.academics.streams import ensure_default_stream
        from apps.academics.serializers import StreamSerializer
        grade = self.get_object()
        stream = ensure_default_stream(grade)
        return Response(StreamSerializer(stream).data)

    @action(detail=True, methods=["post"], url_path="ensure-sections")
    def ensure_sections(self, request, pk=None):
        """
        Legacy endpoint: ensure educational section stage for the grade.
        Do not use this for A/B class groups — those are streams (use /streams/).
        """
        name = (
            request.data.get("name")
            or request.data.get("section")
            or ""
        )
        names = request.data.get("names")
        if not name and isinstance(names, list) and names:
            name = names[0]
        elif not name and isinstance(names, str):
            name = names
        if not str(name).strip():
            name = "Lower Primary"
        # Force name into body for set_educational_section
        if hasattr(request.data, "_mutable"):
            try:
                request.data._mutable = True
            except Exception:
                pass
        try:
            request.data["name"] = str(name).strip()
        except Exception:
            pass
        return self.set_educational_section(request, pk=pk)

    @action(detail=False, methods=['delete'], url_path='bulk-delete')
    @transaction.atomic
    def bulk_delete(self, request):
        ids = request.data.get('ids', [])
        school = selected_school(request)
        if not ids:
            return Response({"detail": "Missing IDs or X-School-ID"}, status=400)

        deleted = GradeLevel.objects.filter(
            id__in=ids,
            school_id=school.id,
        ).delete()
        return Response({"detail": f"Deleted {deleted[0]} grade levels"}, status=204)


class DepartmentViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return DepartmentCreateUpdateSerializer
        return DepartmentSerializer

    
    def get_queryset(self):
        queryset = Department.objects.all()
        is_template_only = self.request.query_params.get('school__isnull') == 'true'

        # 1. PRIORITY: If wizard is fetching global templates
        if is_template_only:
            return queryset.filter(school__isnull=True).order_by('name')

        # 2. CONTEXT: If managing a specific school
        return queryset.filter(
            school_id__in=accessible_school_ids(self.request)
        ).order_by('name')

    def perform_create(self, serializer):
        serializer.save(school=selected_school(self.request))

class PublicGradeLevelsView(APIView):
    """
    Public endpoint for public application forms.
    Finds grades owned by the school or linked to the school's active curricula.
    """
    permission_classes = [AllowAny]

    def get(self, request, school_id):
        try:
            # Handle lookup by UUID or Slug
            school = School.objects.filter(Q(id=school_id) | Q(slug=school_id)).first()
            if not school:
                return Response({"detail": "School not found"}, status=404)

            # Fetch grade levels owned by this school
            grades = GradeLevel.objects.filter(
                Q(school=school) | Q(curriculum__school=school)
            ).distinct().order_by('order', 'name')
            
            if grades.count() == 0:
                # Debug: Check what's in the database
                all_school_grades = GradeLevel.objects.filter(school=school)
                curricula = Curriculum.objects.filter(school=school)
                for c in curricula:
                    c_grades = GradeLevel.objects.filter(curriculum=c)
                    print(f"    - {c.name}: {c_grades.count()} grades")

            serializer = GradeLevelSerializer(grades, many=True)
            return Response(serializer.data)
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return Response({"detail": str(e)}, status=400)
        

class SchoolAcademicStatusView(APIView):
    """
    Debug endpoint to check school's academic setup status
    """
    permission_classes = [AllowAny]  # Change to IsAuthenticated in production
    
    def get(self, request, school_id):
        try:
            school = School.objects.filter(Q(id=school_id) | Q(slug=school_id)).first()
            if not school:
                return Response({"detail": "School not found"}, status=404)
            
            curricula = Curriculum.objects.filter(school=school)
            grades = GradeLevel.objects.filter(school=school)
            departments = Department.objects.filter(school=school)
            
            return Response({
                "school": {
                    "id": str(school.id),
                    "name": school.name,
                    "slug": school.slug,
                },
                "curricula": {
                    "count": curricula.count(),
                    "items": [{"id": c.id, "name": c.name} for c in curricula]
                },
                "grade_levels": {
                    "count": grades.count(),
                    "items": [
                        {
                            "id": g.id,
                            "name": g.name,
                            "curriculum_id": g.curriculum_id,
                            "school_id": str(g.school_id)
                        } for g in grades
                    ]
                },
                "departments": {
                    "count": departments.count(),
                    "items": [{"id": d.id, "name": d.name} for d in departments]
                }
            })
        except Exception as e:
            return Response({"detail": str(e)}, status=400)

# ---------------------------------------------------------------------------
# Academic Year / Term / Section / Stream / Subject
# ---------------------------------------------------------------------------
from rest_framework import status
from .serializers import (
    AcademicYearSerializer,
    AcademicYearCreateUpdateSerializer,
    TermSerializer,
    TermCreateUpdateSerializer,
    SectionSerializer,
    StreamSerializer,
    SubjectSerializer,
    SubjectCreateUpdateSerializer,
)
from .models import AcademicYear, Term, Section, Stream, Subject


class AcademicYearViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return AcademicYearCreateUpdateSerializer
        return AcademicYearSerializer

    def get_queryset(self):
        return AcademicYear.objects.filter(
            school_id__in=accessible_school_ids(self.request)
        ).prefetch_related("terms").order_by("-start_date")

    def perform_create(self, serializer):
        school = selected_school(self.request)
        instance = serializer.save(school=school)
        # Ensure only one active year per school when activating
        if instance.is_active:
            AcademicYear.objects.filter(school=school, is_active=True).exclude(pk=instance.pk).update(is_active=False)

    def perform_update(self, serializer):
        instance = serializer.save()
        if instance.is_active and instance.school_id:
            AcademicYear.objects.filter(
                school_id=instance.school_id, is_active=True
            ).exclude(pk=instance.pk).update(is_active=False)

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        year = self.get_object()
        AcademicYear.objects.filter(school=year.school, is_active=True).update(is_active=False)
        year.is_active = True
        year.save(update_fields=["is_active"])
        if request.data.get("seed_terms") is not False:
            from apps.academics.calendar import ensure_default_terms
            if not year.terms.exists():
                ensure_default_terms(year)
        return Response(AcademicYearSerializer(year).data)

    @action(detail=True, methods=["post"])
    def add_term(self, request, pk=None):
        year = self.get_object()
        ser = TermCreateUpdateSerializer(data={**request.data, "academic_year": year.pk})
        ser.is_valid(raise_exception=True)
        term = ser.save()
        if request.data.get("is_current") or ser.validated_data.get("is_current"):
            from apps.academics.calendar import set_current_term
            set_current_term(term)
        return Response(TermSerializer(term).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="seed-terms")
    def seed_terms(self, request, pk=None):
        year = self.get_object()
        from apps.academics.calendar import ensure_default_terms
        created = ensure_default_terms(year)
        return Response({
            "created": len(created),
            "terms": TermSerializer(year.terms.all(), many=True).data,
        })

    @action(detail=True, methods=["post"])
    def rollover(self, request, pk=None):
        """
        Create the next academic year from this one, seed Term 1–3,
        optionally activate it (default true) and deactivate this year.
        Body: { "name"?: "2027", "activate"?: true }
        """
        from datetime import timedelta
        from apps.academics.calendar import ensure_default_terms
        from apps.academics.models import AcademicYear

        year = self.get_object()
        school = year.school
        try:
            next_name = str(int(str(year.name).strip()[:4]) + 1)
        except Exception:
            next_name = request.data.get("name") or f"{year.name}-next"
        next_name = request.data.get("name") or next_name

        span = (year.end_date - year.start_date).days if year.start_date and year.end_date else 364
        if span < 30:
            span = 364
        start = year.end_date + timedelta(days=1) if year.end_date else year.start_date
        end = start + timedelta(days=span)

        new_year, created = AcademicYear.objects.get_or_create(
            school=school,
            name=str(next_name),
            defaults={
                "start_date": start,
                "end_date": end,
                "is_active": False,
            },
        )
        if not created and not new_year.terms.exists():
            ensure_default_terms(new_year)
        elif created:
            ensure_default_terms(new_year)

        activate = request.data.get("activate", True) is not False
        if activate:
            AcademicYear.objects.filter(school=school, is_active=True).update(is_active=False)
            new_year.is_active = True
            new_year.save(update_fields=["is_active"])
            # Prefer Term 1 as current
            from apps.academics.calendar import set_current_term
            t1 = new_year.terms.order_by("order").first()
            if t1:
                set_current_term(t1)

        return Response({
            "created": created,
            "previous_year": AcademicYearSerializer(year).data,
            "academic_year": AcademicYearSerializer(new_year).data,
        }, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class TermViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = TermSerializer

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return TermCreateUpdateSerializer
        return TermSerializer

    def get_queryset(self):
        qs = Term.objects.filter(
            academic_year__school_id__in=accessible_school_ids(self.request)
        ).select_related("academic_year")
        year_id = self.request.query_params.get("academic_year")
        if year_id:
            qs = qs.filter(academic_year_id=year_id)
        return qs.order_by("order")

    @action(detail=True, methods=["post"], url_path="set-current")
    def set_current(self, request, pk=None):
        term = self.get_object()
        from apps.academics.calendar import set_current_term
        set_current_term(term)
        return Response(TermSerializer(term).data)


class CurrentCalendarView(APIView):
    """Active academic year + current term for the selected school (source of truth)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        school = selected_school(request)
        from apps.academics.calendar import get_school_calendar
        cal = get_school_calendar(school)
        year = cal["academic_year"]
        term = cal["term"]
        return Response({
            "year_label": cal["year_label"],
            "term_label": cal["term_label"],
            "academic_year": AcademicYearSerializer(year).data if year else None,
            "current_term": TermSerializer(term).data if term else None,
            "terms": TermSerializer(cal["terms"], many=True).data,
        })


class SectionViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = SectionSerializer

    def get_queryset(self):
        qs = Section.objects.filter(
            grade_level__school_id__in=accessible_school_ids(self.request)
        ).select_related("grade_level", "class_teacher", "class_teacher__user")
        grade_id = self.request.query_params.get("grade_level")
        if grade_id:
            qs = qs.filter(grade_level_id=grade_id)
        return qs

    def perform_create(self, serializer):
        grade = serializer.validated_data["grade_level"]
        if grade.school_id not in set(accessible_school_ids(self.request)):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Invalid grade level for this school.")
        teacher = serializer.validated_data.get("class_teacher")
        if teacher and teacher.school_id not in set(accessible_school_ids(self.request)):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Class teacher must belong to this school.")
        Section.objects.filter(grade_level=grade, is_active=True).update(is_active=False)
        serializer.save(is_active=True)

    def perform_update(self, serializer):
        grade = serializer.validated_data.get("grade_level", serializer.instance.grade_level)
        teacher = serializer.validated_data.get("class_teacher")
        if teacher and teacher.school_id not in set(accessible_school_ids(self.request)):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Class teacher must belong to this school.")
        if serializer.validated_data.get("is_active") is True:
            Section.objects.filter(grade_level=grade, is_active=True).exclude(pk=serializer.instance.pk).update(is_active=False)
        serializer.save()


class StreamViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = StreamSerializer

    def get_queryset(self):
        qs = Stream.objects.filter(
            grade_level__school_id__in=accessible_school_ids(self.request)
        ).select_related("grade_level")
        grade_id = self.request.query_params.get("grade_level")
        if grade_id:
            qs = qs.filter(grade_level_id=grade_id)
        return qs

    def perform_create(self, serializer):
        grade = serializer.validated_data["grade_level"]
        if grade.school_id not in set(accessible_school_ids(self.request)):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Invalid grade level for this school.")
        serializer.save()

    def perform_update(self, serializer):
        grade = serializer.validated_data.get("grade_level", serializer.instance.grade_level)
        if grade.school_id not in set(accessible_school_ids(self.request)):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Invalid grade level for this school.")
        serializer.save()


class SubjectViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return SubjectCreateUpdateSerializer
        return SubjectSerializer

    def get_queryset(self):
        return Subject.objects.filter(
            school_id__in=accessible_school_ids(self.request)
        ).select_related("department")

    def perform_create(self, serializer):
        serializer.save(school=selected_school(self.request))



from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import GradeRequirement, GradeLevel
from .serializers import GradeRequirementSerializer


class GradeRequirementViewSet(viewsets.ModelViewSet):
    """CRUD for per-grade admission requirements (offer letter page 1)."""
    serializer_class = GradeRequirementSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = GradeRequirement.objects.select_related("grade_level", "school")
        school_id = self.request.headers.get("X-School-ID") or self.request.query_params.get("school")
        if school_id:
            qs = qs.filter(school_id=school_id)
        grade = self.request.query_params.get("grade_level")
        if grade:
            qs = qs.filter(grade_level_id=grade)
        active = self.request.query_params.get("is_active")
        if active in ("1", "true", "True"):
            qs = qs.filter(is_active=True)
        return qs.order_by("grade_level__order", "sort_order", "id")

    def perform_create(self, serializer):
        school_id = self.request.headers.get("X-School-ID") or self.request.data.get("school")
        serializer.save(school_id=school_id)

    @action(detail=False, methods=["post"], url_path="seed-cbc-defaults")
    def seed_cbc_defaults(self, request):
        """Create default CBC requirement lists for all school grades (skip existing)."""
        school_id = request.headers.get("X-School-ID") or request.data.get("school")
        if not school_id:
            return Response({"detail": "X-School-ID required"}, status=status.HTTP_400_BAD_REQUEST)

        defaults = _cbc_default_requirements()
        grades = GradeLevel.objects.filter(school_id=school_id).order_by("order")
        created = 0
        for grade in grades:
            key = _match_grade_key(grade.name)
            items = defaults.get(key) or defaults.get("PRIMARY_GENERAL") or []
            if GradeRequirement.objects.filter(school_id=school_id, grade_level=grade).exists():
                continue
            for i, text in enumerate(items):
                GradeRequirement.objects.create(
                    school_id=school_id,
                    grade_level=grade,
                    item_text=text,
                    sort_order=i,
                    is_active=True,
                )
                created += 1
        return Response({"created": created, "grades": grades.count()})


def _match_grade_key(name: str) -> str:
    n = (name or "").strip().lower().replace("-", " ")
    if "play" in n or n in ("pg", "baby"):
        return "PLAYGROUP"
    if "pp1" in n or "pre primary 1" in n or "preprimary 1" in n:
        return "PP1"
    if "pp2" in n or "pre primary 2" in n or "preprimary 2" in n:
        return "PP2"
    for g in range(1, 10):
        if f"grade {g}" in n or n == f"g{g}" or n == str(g):
            return f"GRADE_{g}"
    if "junior" in n:
        return "GRADE_7"
    return "PRIMARY_GENERAL"


def _cbc_default_requirements():
    """Sensible CBC Kenya starter lists — schools edit in Settings."""
    common_pre = [
        "Birth certificate (copy)",
        "2 passport-size photos",
        "School uniform (as per school colours)",
        "Sports wear / PE kit",
        "School bag",
        "Water bottle (labelled)",
        "Handkerchief / tissue pack",
    ]
    books_lower = [
        "Exercise books (as guided by class teacher)",
        "Drawing book",
        "Pencils, eraser, sharpener",
        "Crayons / coloured pencils",
        "Glue stick",
    ]
    books_mid = [
        "Mathematical set",
        "Ruler 30cm",
        "Blue and red pens",
        "Pencils, eraser, sharpener",
        "Exercise books (as guided by class teacher)",
        "English / Kiswahili dictionary (recommended)",
    ]
    books_junior = [
        "Mathematical set & graph book",
        "Scientific calculator (as advised)",
        "Blue, black and red pens",
        "Exercise books (as guided)",
        "Ream of ruled paper (optional contribution)",
    ]
    return {
        "PLAYGROUP": common_pre + [
            "Extra set of clothes",
            "Feeding bottle / snack container (if applicable)",
            "Rest mat / towel (if required by school)",
        ] + books_lower[:4],
        "PP1": common_pre + books_lower + ["Story book (age-appropriate)"],
        "PP2": common_pre + books_lower + ["Story book (age-appropriate)", "Number chart (home use)"],
        "GRADE_1": common_pre + books_lower + ["Homework diary", "Reading book"],
        "GRADE_2": common_pre + books_lower + ["Homework diary", "Reading book"],
        "GRADE_3": common_pre + books_mid + ["Homework diary"],
        "GRADE_4": common_pre + books_mid + ["Homework diary", "Atlas (recommended)"],
        "GRADE_5": common_pre + books_mid + ["Homework diary", "Atlas (recommended)"],
        "GRADE_6": common_pre + books_mid + ["Homework diary", "Atlas (recommended)"],
        "GRADE_7": common_pre + books_junior + ["Homework diary"],
        "GRADE_8": common_pre + books_junior + ["Homework diary"],
        "GRADE_9": common_pre + books_junior + ["Homework diary"],
        "PRIMARY_GENERAL": common_pre + books_mid,
    }


class ClassRegisterView(APIView):
    """Roster for a grade level (optional stream filter — class group)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        school = selected_school(request)
        if not school:
            return Response({"detail": "No school selected"}, status=400)
        grade_id = request.query_params.get("grade_level") or request.query_params.get("grade")
        stream_id = request.query_params.get("stream") or request.query_params.get("stream_id")
        # Legacy param still accepted but ignored for filtering if stream is present
        section_id = request.query_params.get("section")
        if not grade_id:
            return Response({"detail": "grade_level is required"}, status=400)

        from apps.academics.models import GradeLevel, Stream as StreamModel, Section as SecModel
        from apps.academics.streams import ensure_default_stream
        from apps.students.models import Student

        grade = GradeLevel.objects.filter(pk=grade_id, school=school).first()
        if not grade:
            grade = GradeLevel.objects.filter(pk=grade_id).first()
        if not grade:
            return Response({"detail": "Grade not found"}, status=404)

        stream = None
        if stream_id:
            stream = StreamModel.objects.filter(pk=stream_id, grade_level=grade).first()
        elif section_id:
            # Old clients sent section; map grade to its default stream for class roster
            stream = ensure_default_stream(grade)

        qs = (
            Student.objects.filter(school=school, current_class=grade)
            .exclude(status__in=["TRANSFERRED", "WITHDRAWN", "GRADUATED"])
            .select_related("current_class", "section", "stream")
            .order_by("last_name", "first_name")
        )
        if stream:
            qs = qs.filter(stream=stream)

        rows = []
        for s in qs[:500]:
            rows.append({
                "id": str(s.id),
                "admission_number": s.admission_number or "",
                "first_name": s.first_name or "",
                "middle_name": getattr(s, "middle_name", "") or "",
                "last_name": s.last_name or "",
                "full_name": f"{s.first_name or ''} {s.last_name or ''}".strip(),
                "gender": s.gender or "",
                "status": s.status or "",
                "section_id": str(s.section_id) if s.section_id else None,
                "section_name": s.section.name if s.section_id and s.section else None,
                "stream_id": str(s.stream_id) if s.stream_id else None,
                "stream_name": s.stream.name if s.stream_id and s.stream else None,
                "admission_date": str(s.admission_date) if getattr(s, "admission_date", None) else None,
            })

        return Response({
            "grade": {"id": grade.id, "name": grade.name},
            "stream": {
                "id": stream.id,
                "name": stream.name,
                "capacity": stream.capacity,
            } if stream else None,
            # legacy key for older UI
            "section": {
                "id": stream.id,
                "name": stream.name,
                "capacity": stream.capacity,
            } if stream else None,
            "count": len(rows),
            "students": rows,
        })


class GradeLevelSubjectViewSet(viewsets.ModelViewSet):
    """Map subjects onto grade levels (compulsory / optional)."""
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_serializer_class(self):
        from .serializers import (
            GradeLevelSubjectSerializer,
            GradeLevelSubjectCreateUpdateSerializer,
        )
        if self.action in ("create", "update", "partial_update"):
            return GradeLevelSubjectCreateUpdateSerializer
        return GradeLevelSubjectSerializer

    def get_queryset(self):
        from .models import GradeLevelSubject
        qs = GradeLevelSubject.objects.select_related(
            "grade_level", "subject"
        ).filter(
            grade_level__school_id__in=accessible_school_ids(self.request)
        )
        grade = self.request.query_params.get("grade_level")
        if grade:
            qs = qs.filter(grade_level_id=grade)
        return qs.order_by("order", "subject__name")

    def perform_create(self, serializer):
        serializer.save()

    @action(detail=False, methods=["post"], url_path="seed-defaults")
    def seed_defaults(self, request):
        """Create CBC-style subject catalog and map to all school grades."""
        school = selected_school(request)
        if not school:
            return Response({"detail": "No school selected"}, status=400)
        from apps.academics.subject_map import seed_school_subject_map
        replace = str(request.data.get("replace", "")).lower() in ("1", "true", "yes")
        result = seed_school_subject_map(school, replace=replace)
        return Response(result)

    @action(detail=False, methods=["post"], url_path="map-grade")
    def map_grade(self, request):
        """Map default subjects for one grade_level id."""
        school = selected_school(request)
        grade_id = request.data.get("grade_level")
        if not grade_id:
            return Response({"detail": "grade_level required"}, status=400)
        from .models import GradeLevel
        grade = GradeLevel.objects.filter(pk=grade_id, school=school).first()
        if not grade:
            return Response({"detail": "Grade not found"}, status=404)
        from apps.academics.subject_map import map_subjects_for_grade
        replace = str(request.data.get("replace", "")).lower() in ("1", "true", "yes")
        created = map_subjects_for_grade(grade, replace=replace)
        return Response({"created": created, "grade": grade.name})



class SubjectTeacherViewSet(viewsets.ModelViewSet):
    """Assign teachers to subject + grade for an academic year."""

    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_serializer_class(self):
        from .serializers import SubjectTeacherSerializer, SubjectTeacherCreateUpdateSerializer
        if self.action in ("create", "update", "partial_update"):
            return SubjectTeacherCreateUpdateSerializer
        return SubjectTeacherSerializer

    def get_queryset(self):
        from .models import SubjectTeacher
        qs = (
            SubjectTeacher.objects.filter(school_id__in=accessible_school_ids(self.request))
            .select_related(
                "subject",
                "grade_level",
                "stream",
                "teacher",
                "teacher__user",
                "academic_year",
            )
        )
        year = self.request.query_params.get("academic_year")
        grade = self.request.query_params.get("grade_level")
        subject = self.request.query_params.get("subject")
        teacher = self.request.query_params.get("teacher")
        active = self.request.query_params.get("is_active")
        if year:
            qs = qs.filter(academic_year_id=year)
        if grade:
            qs = qs.filter(grade_level_id=grade)
        if subject:
            qs = qs.filter(subject_id=subject)
        if teacher:
            qs = qs.filter(teacher_id=teacher)
        if active is not None and active != "":
            qs = qs.filter(is_active=str(active).lower() in ("1", "true", "yes"))
        return qs.order_by("grade_level__order", "subject__name")

    def perform_create(self, serializer):
        school = selected_school(self.request)
        serializer.save(school=school)

    def perform_update(self, serializer):
        school = selected_school(self.request)
        serializer.save(school=school)

    @action(detail=False, methods=["get"], url_path="coverage")
    def coverage(self, request):
        """
        Matrix for a grade + year: each mapped subject and assigned teacher(s).
        GET ?grade_level=&academic_year=
        """
        from .models import SubjectTeacher, GradeLevelSubject, GradeLevel, AcademicYear

        school = selected_school(request)
        grade_id = request.query_params.get("grade_level")
        year_id = request.query_params.get("academic_year")
        if not grade_id:
            return Response({"detail": "grade_level is required"}, status=400)

        grade = GradeLevel.objects.filter(pk=grade_id).first()
        if not grade:
            return Response({"detail": "Grade not found"}, status=404)

        year = None
        if year_id:
            year = AcademicYear.objects.filter(pk=year_id, school=school).first()
        if not year:
            year = AcademicYear.objects.filter(school=school, is_active=True).first()

        mapped = (
            GradeLevelSubject.objects.filter(grade_level=grade)
            .select_related("subject")
            .order_by("subject__name")
        )
        assign_qs = SubjectTeacher.objects.filter(
            school=school, grade_level=grade, is_active=True
        ).select_related("teacher", "teacher__user", "subject")
        if year:
            assign_qs = assign_qs.filter(academic_year=year)

        by_subject = {}
        for a in assign_qs:
            by_subject.setdefault(a.subject_id, []).append(a)

        from .serializers import SubjectTeacherSerializer

        rows = []
        assigned_count = 0
        for m in mapped:
            assigns = by_subject.get(m.subject_id, [])
            if assigns:
                assigned_count += 1
            rows.append({
                "subject_id": str(m.subject_id) if not isinstance(m.subject_id, int) else m.subject_id,
                "subject": m.subject_id,
                "subject_name": m.subject.name,
                "is_compulsory": m.is_compulsory,
                "assignments": SubjectTeacherSerializer(assigns, many=True).data,
                "assigned": bool(assigns),
            })

        unmapped_assigned = [
            a for sid, alist in by_subject.items()
            if sid not in {m.subject_id for m in mapped}
            for a in alist
        ]

        return Response({
            "grade": {"id": grade.id, "name": grade.name},
            "academic_year": (
                {"id": year.id, "name": year.name} if year else None
            ),
            "total_subjects": len(rows),
            "assigned_subjects": assigned_count,
            "unassigned_subjects": len(rows) - assigned_count,
            "rows": rows,
            "extra_assignments": SubjectTeacherSerializer(unmapped_assigned, many=True).data,
        })

    @action(detail=False, methods=["post"], url_path="assign-all-subjects")
    def assign_all_subjects(self, request):
        """Assign one teacher to every mapped subject for a grade + year (class-teacher shortcut)."""
        from .models import SubjectTeacher, GradeLevelSubject, GradeLevel, AcademicYear, Subject
        from apps.staff.models import Staff
        from apps.school.support import selected_school

        school = selected_school(request)
        if not school:
            return Response({"detail": "No school selected"}, status=400)

        grade_id = request.data.get("grade_level")
        year_id = request.data.get("academic_year")
        teacher_id = request.data.get("teacher")
        if not grade_id or not year_id or not teacher_id:
            return Response(
                {"detail": "grade_level, academic_year and teacher are required"},
                status=400,
            )

        try:
            grade = GradeLevel.objects.get(pk=grade_id, school=school)
        except GradeLevel.DoesNotExist:
            return Response({"detail": "Grade not found"}, status=404)
        try:
            year = AcademicYear.objects.get(pk=year_id, school=school)
        except AcademicYear.DoesNotExist:
            return Response({"detail": "Academic year not found"}, status=404)
        try:
            teacher = Staff.objects.get(pk=teacher_id, school=school)
        except Staff.DoesNotExist:
            return Response({"detail": "Teacher/staff not found for this school"}, status=404)

        mapped = GradeLevelSubject.objects.filter(grade_level=grade).select_related("subject")
        created = 0
        existing = 0
        for m in mapped:
            obj, was_created = SubjectTeacher.objects.get_or_create(
                school=school,
                subject=m.subject,
                grade_level=grade,
                teacher=teacher,
                academic_year=year,
                defaults={"is_active": True},
            )
            if was_created:
                created += 1
            else:
                if not obj.is_active:
                    obj.is_active = True
                    obj.save(update_fields=["is_active"])
                existing += 1

        return Response({
            "created": created,
            "existing": existing,
            "grade": grade.name,
            "teacher": str(teacher.id),
            "subjects": mapped.count(),
        })
