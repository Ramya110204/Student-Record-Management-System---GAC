from django.urls import path

from apps.faculty import views

app_name = "faculty"

urlpatterns = [
    path("", views.faculty_list, name="list"),
    path("create/", views.faculty_create, name="create"),
    path("<int:pk>/", views.faculty_detail, name="detail"),
    path("<int:pk>/edit/", views.faculty_edit, name="edit"),
    path("<int:pk>/delete/", views.faculty_delete, name="delete"),
    path("assignments/create/", views.assignment_create, name="assignment_create"),
    path("assignments/<int:pk>/delete/", views.assignment_delete, name="assignment_delete"),
]
