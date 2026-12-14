from django.urls import path

from apps.academics import views

app_name = "academics"

urlpatterns = [
    path("years/", views.academic_year_list, name="year_list"),
    path("years/create/", views.academic_year_create, name="year_create"),
    path("years/<int:pk>/edit/", views.academic_year_edit, name="year_edit"),
    path("years/<int:pk>/set-current/", views.academic_year_set_current, name="year_set_current"),
    path("semesters/", views.semester_list, name="semester_list"),
    path("semesters/create/", views.semester_create, name="semester_create"),
    path("semesters/<int:pk>/edit/", views.semester_edit, name="semester_edit"),
    path("semesters/<int:pk>/delete/", views.semester_delete, name="semester_delete"),
]
