from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from rest_framework.request import Request
from rest_framework.test import APIClient, APIRequestFactory

from apps.school.models import School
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
    def test_platform_seed_command_verifies_required_curricula(self):
        output = StringIO()

        call_command("ensure_platform_seed", stdout=output)

        required_templates = Curriculum.objects.filter(
            is_template=True,
            is_active=True,
            short_code__in={"KE-CBC", "KE-844"},
        )
        self.assertEqual(
            set(required_templates.values_list("short_code", flat=True)),
            {"KE-CBC", "KE-844"},
        )
        self.assertIn("curriculum", output.getvalue())

    def test_curriculum_list_repairs_missing_built_in_templates(self):
        Curriculum.objects.filter(short_code__in={"KE-CBC", "KE-844"}).delete()
        Curriculum.objects.create(
            name="Existing custom curriculum",
            short_code="CUSTOM",
            is_template=True,
        )

        response = APIClient().get("/api/academics/curriculum-templates/")

        self.assertEqual(response.status_code, 200)
        codes = {template["short_code"] for template in response.data}
        self.assertIn("KE-CBC", codes)
        self.assertIn("KE-844", codes)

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


class CopyCurriculumTemplateTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            email="setup-owner@example.test",
            password="test-password",
        )
        self.school = School.objects.create(
            name="Setup Test School",
            owner=self.user,
        )
        self.template = Curriculum.objects.create(
            name="Copy Test Curriculum",
            short_code="COPY-TEST",
            is_template=True,
        )
        self.selected_grade = GradeLevel.objects.create(
            curriculum=self.template,
            name="Grade One",
        )
        self.other_grade = GradeLevel.objects.create(
            curriculum=self.template,
            name="Grade Two",
        )
        self.department = Department.objects.create(
            curriculum=self.template,
            name="Mathematics",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def _copy(self, grade_level_ids, department_ids):
        return self.client.post(
            "/api/academics/copy-template/",
            {
                "template_id": self.template.pk,
                "grade_level_ids": grade_level_ids,
                "department_ids": department_ids,
            },
            format="json",
            HTTP_X_SCHOOL_ID=str(self.school.pk),
        )

    def test_copy_is_retryable_and_only_copies_selected_structure(self):
        first_response = self._copy(
            [self.selected_grade.pk],
            [self.department.pk],
        )
        retry_response = self._copy(
            [self.selected_grade.pk],
            [self.department.pk],
        )

        self.assertEqual(first_response.status_code, 201)
        self.assertEqual(retry_response.status_code, 200)
        self.assertTrue(retry_response.data["success"])
        self.assertEqual(
            list(
                GradeLevel.objects.filter(school=self.school).values_list(
                    "name", flat=True
                )
            ),
            ["Grade One"],
        )
        self.assertEqual(Department.objects.filter(school=self.school).count(), 1)

    def test_empty_selection_copies_no_grade_levels_or_departments(self):
        response = self._copy([], [])

        self.assertEqual(response.status_code, 201)
        self.assertEqual(GradeLevel.objects.filter(school=self.school).count(), 0)
        self.assertEqual(Department.objects.filter(school=self.school).count(), 0)

    def test_copy_rejects_grade_level_from_a_different_template(self):
        other_template = Curriculum.objects.create(
            name="Other Test Curriculum",
            short_code="OTHER-TEST",
            is_template=True,
        )
        other_grade = GradeLevel.objects.create(
            curriculum=other_template,
            name="Other Grade",
        )

        response = self._copy([other_grade.pk], [])

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Curriculum.objects.filter(school=self.school).exists())
