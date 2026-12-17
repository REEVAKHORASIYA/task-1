from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from .forms import SprintForm
from .models import Sprint
from notifications.models import Notification
from tasks.models import Task, TaskHistory

@login_required
def board(request):
    role = getattr(getattr(request.user, "profile", None), "role", "")
    tasks = Task.objects.filter(assigned_to=request.user) if role == "EMPLOYEE" else Task.objects.all()
    columns = [(code, label, tasks.filter(status=code)) for code, label in Task.STATUSES]
    return render(request, "scrum/board.html", {"columns": columns})

def _can_review_tasks(user):
    role = getattr(getattr(user, "profile", None), "role", "")
    return role in ("ADMIN", "MANAGER")

@login_required
def qa_dashboard(request):
    if not _can_review_tasks(request.user):
        return redirect("scrum_board")
    tasks = Task.objects.filter(status="QA_TESTING").select_related("assigned_to")
    return render(request, "scrum/QA.html", {"tasks": tasks})

@login_required
def qa_request_changes(request, task_id):
    if not _can_review_tasks(request.user):
        return redirect("scrum_board")
    if request.method != "POST":
        return redirect("qa_dashboard")

    task = get_object_or_404(Task, pk=task_id)
    if not task.can_transition_to("IN_PROGRESS"):
        messages.error(request, "Only QA Testing tasks can be returned for changes.")
        return redirect("qa_dashboard")

    comment = request.POST.get("qa_comment", "").strip()
    if not comment:
        messages.error(request, "Enter the QA issues before requesting changes.")
        return redirect("qa_dashboard")

    task.qa_comment = comment
    task.status = "IN_PROGRESS"
    task.save(update_fields=["qa_comment", "status", "updated_at"])
    TaskHistory.objects.create(
        task=task,
        user=request.user,
        action=f"QA requested changes: {comment}",
    )
    Notification.objects.create(
        user=task.assigned_to,
        title="QA changes requested",
        message=f"Changes required for {task.title}: {comment}",
        link=reverse("task_detail", args=[task.pk]),
    )
    messages.success(request, "Task returned to In Progress.")
    return redirect("qa_dashboard")

@login_required
def qa_approve(request, task_id):
    if not _can_review_tasks(request.user):
        return redirect("scrum_board")
    if request.method != "POST":
        return redirect("qa_dashboard")

    task = get_object_or_404(Task, pk=task_id)
    if not task.can_transition_to("DONE"):
        messages.error(request, "Only QA Testing tasks can be approved.")
        return redirect("qa_dashboard")

    task.status = "DONE"
    task.save(update_fields=["status", "updated_at"])
    TaskHistory.objects.create(
        task=task,
        user=request.user,
        action="QA approved the task; moved to Done",
    )
    Notification.objects.create(
        user=task.assigned_to,
        title="Task passed QA",
        message=f"{task.title} passed QA Testing and is Done.",
        link=reverse("task_detail", args=[task.pk]),
    )
    messages.success(request, "Task approved and moved to Done.")
    return redirect("qa_dashboard")

@login_required
def sprint_list(request):
    sprints = Sprint.objects.prefetch_related("tasks").order_by("-start_date")
    return render(request, "scrum/sprints.html", {"sprints": sprints})

@login_required
def sprint_create(request):
    if getattr(request.user.profile, "role", "") not in ("ADMIN", "MANAGER"):
        return redirect("sprint_list")
    if request.method == "POST":
        form = SprintForm(request.POST)
        if form.is_valid():
            sprint = form.save(commit=False)
            sprint.created_by = request.user
            sprint.save()
            form.save_m2m()
            messages.success(request, "Sprint created.")
            return redirect("sprint_list")
    else:
        form = SprintForm()
    return render(request, "scrum/sprint_form.html", {
        "form": form,
        "page_title": "Create Sprint",
        "submit_label": "Create Sprint",
    })

@login_required
def sprint_update(request, sprint_id):
    if getattr(request.user.profile, "role", "") not in ("ADMIN", "MANAGER"):
        return redirect("sprint_list")

    sprint = get_object_or_404(Sprint, pk=sprint_id)
    if request.method == "POST":
        form = SprintForm(request.POST, instance=sprint)
        if form.is_valid():
            form.save()
            messages.success(request, "Sprint updated.")
            return redirect("sprint_list")
    else:
        form = SprintForm(instance=sprint)
    return render(request, "scrum/sprint_form.html", {
        "form": form,
        "page_title": "Update Sprint",
        "submit_label": "Save Changes",
    })
