from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.reports import api, views

app_name = "reports"

router = DefaultRouter()
router.register("departments", api.DepartmentViewSet, basename="api-departments")
router.register("programmes", api.ProgrammeViewSet, basename="api-programmes")
router.register("subjects", api.SubjectViewSet, basename="api-subjects")
router.register("students", api.StudentViewSet, basename="api-students")

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("search/", views.global_search, name="search"),
    path("reports/", views.reports_view, name="reports"),
    path("api/v1/dashboard/stats/", api.dashboard_stats_api, name="api_dashboard_stats"),
    path("api/v1/", include(router.urls)),
]
