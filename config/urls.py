"""Root URL configuration for Student Record Management System (SRMS)."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health_check(request):
    """Lightweight health-check endpoint verifying DB connectivity."""
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok", "database": "connected"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health_check, name="health_check"),
    path("accounts/", include("apps.accounts.urls")),
    path("departments/", include("apps.departments.urls")),
    path("programmes/", include("apps.programmes.urls")),
    path("academics/", include("apps.academics.urls")),
    path("curriculum/", include("apps.curriculum.urls")),
    path("students/", include("apps.students.urls")),
    path("faculty/", include("apps.faculty.urls")),
    path("attendance/", include("apps.attendance.urls")),
    path("examinations/", include("apps.examinations.urls")),
    path("audit/", include("apps.audit.urls")),
    path("", include("apps.reports.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
