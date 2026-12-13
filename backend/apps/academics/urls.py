# apps/academics/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import timetable_views
from .views import (
    SubjectTeacherViewSet,
    CurriculumViewSet,
    GradeLevelViewSet,
    DepartmentViewSet,
    CurriculumTemplateViewSet,
    CopyCurriculumTemplateAPIView,
    PublicSetupTemplatesView,
    PublicGradeLevelsView,
    SchoolAcademicStatusView,
    AcademicYearViewSet,
    TermViewSet,
    SectionViewSet,
    StreamViewSet,
    SubjectViewSet,
    GradeLevelSubjectViewSet,
    GradeRequirementViewSet,
    CurrentCalendarView,
    ClassRegisterView,
)

router = DefaultRouter()
router.register(r'subject-teachers', SubjectTeacherViewSet, basename='subject-teacher')
router.register(r'curricula', CurriculumViewSet, basename='curricula')
router.register(r'grade-levels', GradeLevelViewSet, basename='grade-level')
router.register(r'departments', DepartmentViewSet, basename='department')
router.register(r'curriculum-templates', CurriculumTemplateViewSet, basename='curriculum-template')
router.register(r'academic-years', AcademicYearViewSet, basename='academic-year')
router.register(r'terms', TermViewSet, basename='term')
router.register(r'sections', SectionViewSet, basename='section')
router.register(r'streams', StreamViewSet, basename='stream')
router.register(r'subjects', SubjectViewSet, basename='subject')
router.register(r'grade-subjects', GradeLevelSubjectViewSet, basename='grade-subject')
router.register(r'grade-requirements', GradeRequirementViewSet, basename='grade-requirement')

urlpatterns = [
    path('class-register/', ClassRegisterView.as_view(), name='class-register'),
    path('timetable/periods/', timetable_views.PeriodListCreateView.as_view(), name='timetable-periods'),
    path('timetable/periods/seed-defaults/', timetable_views.PeriodSeedDefaultsView.as_view(), name='timetable-periods-seed'),
    path('timetable/periods/<int:pk>/', timetable_views.PeriodDetailView.as_view(), name='timetable-period-detail'),
    path('timetable/grid/', timetable_views.TimetableGridView.as_view(), name='timetable-grid'),
    path('timetable/sections/', timetable_views.TimetableSectionsView.as_view(), name='timetable-sections'),
    path('timetable/clear-section/', timetable_views.TimetableClearSectionView.as_view(), name='timetable-clear-section'),
    path('current-calendar/', CurrentCalendarView.as_view(), name='current-calendar'),
    path('copy-template/', CopyCurriculumTemplateAPIView.as_view(), name='copy-curriculum-template'),
    path('public/setup-templates/', PublicSetupTemplatesView.as_view(), name='public-setup-templates'),
    path('public/schools/<str:school_id>/grade-levels/', PublicGradeLevelsView.as_view(), name='public-grade-levels'),
    path('public/schools/<str:school_id>/status/', SchoolAcademicStatusView.as_view(), name='school-academic-status'),
    path('', include(router.urls)),
]
