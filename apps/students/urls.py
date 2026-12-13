from django.urls import path

from apps.students import views

app_name = "students"

urlpatterns = [
    path("", views.student_list, name="list"),
    path("me/", views.my_profile, name="my_profile"),
    path("create/", views.student_create, name="create"),
    path("<int:pk>/", views.student_detail, name="detail"),
    path("<int:pk>/edit/", views.student_edit, name="edit"),
    path("<int:pk>/delete/", views.student_delete, name="delete"),
    path("<int:pk>/promote/", views.student_promote, name="promote"),
    path("enrollments/", views.enrollment_list, name="enrollment_list"),
    path("enrollments/create/", views.enrollment_create, name="enrollment_create"),
]
