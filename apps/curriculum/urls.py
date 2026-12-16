from django.urls import path

from apps.curriculum import views

app_name = "curriculum"

urlpatterns = [
    path("subjects/", views.subject_list, name="subject_list"),
    path("subjects/create/", views.subject_create, name="subject_create"),
    path("subjects/<int:pk>/", views.subject_detail, name="subject_detail"),
    path("subjects/<int:pk>/edit/", views.subject_edit, name="subject_edit"),
    path("subjects/<int:pk>/delete/", views.subject_delete, name="subject_delete"),
    path("subjects/<int:pk>/restore/", views.subject_restore, name="subject_restore"),
    path("", views.curriculum_list, name="curriculum_list"),
    path("create/", views.curriculum_create, name="curriculum_create"),
    path("<int:pk>/edit/", views.curriculum_edit, name="curriculum_edit"),
    path("<int:pk>/delete/", views.curriculum_delete, name="curriculum_delete"),
]
