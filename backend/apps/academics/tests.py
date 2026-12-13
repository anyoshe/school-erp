from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase, TestCase
from rest_framework.request import Request
from rest_framework.test import APIClient, APIRequestFactory

from .models import (
    AcademicYear,
    Curriculum,
    Department,
    GradeLevel,
    GradeLevelSubject,
    SubjectTeacher,
)
from .views import SubjectTeacherViewSet


class SubjectTeacherCoverageTests(SimpleTestCase):
    def test_coverage_returns_grade_subjects_without_active_filter(self):
        grade = SimpleNamespace(id=225, name="Grade 4")
        mapped_subject = SimpleNamespace(
            subject_id=12,
            subject=SimpleNamespace(name="Mathematics"),
            is_compulsory=True,
        )
        mapped_queryset = Mock()
        mapped_queryset.select_related.return_value.order_by.return_value = [mapped_subject]
        assignments_queryset = Mock()
        assignments_queryset.select_related.return_value = []
        request = Request(
            APIRequestFactory().get(
                "/api/academics/subject-teachers/coverage/",
                {"grade_level": "225", "academic_year": "1"},
            )
        )

        with (
            patch("apps.academics.views.selected_school", return_value=SimpleNamespace(id=1)),
            patch.object(GradeLevel.objects, "filter") as grade_filter,
            patch.object(AcademicYear.objects, "filter") as year_filter,
            patch.object(GradeLevelSubject.objects, "filter", return_value=mapped_queryset) as mapped_filter,
            patch.object(SubjectTeacher.objects, "filter", return_value=assignments_queryset),
        ):
            grade_filter.return_value.first.return_value = grade
            year_filter.return_value.first.return_value = None

            response = SubjectTeacherViewSet().coverage(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total_subjects"], 1)
        self.assertEqual(response.data["rows"][0]["subject_name"], "Mathematics")
        mapped_filter.assert_called_once_with(grade_level=grade)


class PublicSetupTemplatesTests(TestCase):
    def test_public_setup_endpoint_repairs_levels_and_departments_for_all_curricula(self):
        from apps.core.platform_seed import ensure_curriculum_templates

        ensure_curriculum_templates()
        expected_codes = {
            "KE-CBC",
            "KE-844",
            "K12",
            "CAMBRIDGE",
            "IB",
            "TZ-NAT",
            "UG-NAT",
            "RW-CBC",
        }
        curricula = list(
            Curriculum.objects.filter(
                is_template=True,
                is_active=True,
                short_code__in=expected_codes,
            )
        )
        self.assertEqual({curriculum.short_code for curriculum in curricula}, expected_codes)
        GradeLevel.objects.filter(
            curriculum__in=curricula,
            school__isnull=True,
        ).delete()
        Department.objects.filter(school__isnull=True).delete()

        client = APIClient()
        department_names = set()
        for curriculum in curricula:
            response = client.get(
                "/api/academics/public/setup-templates/",
                {"curriculum": curriculum.pk},
            )
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.data["grade_levels"], curriculum.short_code)
            department_names.update(
                department["name"] for department in response.data["departments"]
            )

        self.assertIn("Languages", department_names)
        self.assertIn("Mathematics", department_names)

        tanzania = next(
            curriculum for curriculum in curricula if curriculum.short_code == "TZ-NAT"
        )
        tanzania_response = client.get(
            "/api/academics/public/setup-templates/",
            {"curriculum": tanzania.pk},
        )
        tanzania_grade_names = {
            grade["name"] for grade in tanzania_response.data["grade_levels"]
        }
        self.assertIn("Standard 1", tanzania_grade_names)
        self.assertIn("Form 6", tanzania_grade_names)
        self.assertEqual(
            len(tanzania_response.data["departments"]),
            len(department_names),
        )
