from django.urls import path

from apps.attendance import views

app_name = "attendance"

urlpatterns = [
    path("", views.attendance_list, name="list"),
    path("mark/", views.mark_attendance, name="mark"),
    path("<int:pk>/edit/", views.attendance_edit, name="edit"),
]
