from django.urls import path
from .views import reports_home, task_csv

urlpatterns = [
    path("", reports_home, name="reports"),
    path("tasks.csv", task_csv, name="task_csv"),
]
