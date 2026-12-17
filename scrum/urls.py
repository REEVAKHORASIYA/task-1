from django.urls import path
from .views import board, qa_approve, qa_dashboard, qa_request_changes, sprint_create, sprint_list, sprint_update

urlpatterns = [
    path("board/", board, name="scrum_board"),
    path("qa-dashboard/", qa_dashboard, name="qa_dashboard"),
    path("qa-dashboard/<int:task_id>/request-changes/", qa_request_changes, name="qa_request_changes"),
    path("qa-dashboard/<int:task_id>/approve/", qa_approve, name="qa_approve"),
    path("sprints/", sprint_list, name="sprint_list"),
    path("sprints/create/", sprint_create, name="sprint_create"),
    path("sprints/<int:sprint_id>/edit/", sprint_update, name="sprint_update"),
]
