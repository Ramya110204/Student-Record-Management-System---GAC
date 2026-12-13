from django.urls import path

from apps.examinations import views

app_name = "examinations"

urlpatterns = [
    path("", views.examination_list, name="list"),
    path("create/", views.examination_create, name="create"),
    path("<int:pk>/edit/", views.examination_edit, name="edit"),
    path("<int:exam_pk>/marks/", views.enter_marks, name="enter_marks"),
    path("<int:exam_pk>/publish/", views.publish_results, name="publish"),
    path("results/", views.result_list, name="result_list"),
    path("results/<int:pk>/", views.result_detail, name="result_detail"),
    path("grading-rules/", views.grading_rule_list, name="grading_rules"),
    path("grading-rules/<int:pk>/delete/", views.grading_rule_delete, name="grading_rule_delete"),
]
