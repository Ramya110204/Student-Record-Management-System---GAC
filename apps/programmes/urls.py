from django.urls import path

from apps.programmes import views

app_name = "programmes"

urlpatterns = [
    path("", views.programme_list, name="list"),
    path("create/", views.programme_create, name="create"),
    path("<int:pk>/", views.programme_detail, name="detail"),
    path("<int:pk>/edit/", views.programme_edit, name="edit"),
    path("<int:pk>/delete/", views.programme_delete, name="delete"),
    path("<int:pk>/restore/", views.programme_restore, name="restore"),
]
