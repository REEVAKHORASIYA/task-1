from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from .forms import CommentForm, TaskForm
from .models import Task, TaskHistory

def role(request):
    return getattr(getattr(request.user, "profile", None), "role", "EMPLOYEE")

@login_required
def task_list(request):
    r = role(request)
    if r in ("ADMIN", "MANAGER"):
        tasks = Task.objects.select_related("assigned_to", "created_by").all().order_by("-created_at")
    else:
        tasks = Task.objects.filter(assigned_to=request.user).select_related("assigned_to", "created_by").order_by("deadline")
    return render(request, "tasks/list.html", {"tasks": tasks})

@login_required
def task_create(request):
    if role(request) not in ("ADMIN", "MANAGER"):
        return redirect("task_list")
    if request.method == "POST":
        form = TaskForm(request.POST, request.FILES)
        if form.is_valid():
            task = form.save(commit=False)
            task.created_by = request.user
            task.save()
            TaskHistory.objects.create(task=task, user=request.user, action=f"Task created and assigned to {task.assigned_to.username}")
            messages.success(request, "Task created successfully.")
            return redirect("task_list")
    else:
        form = TaskForm()
    return render(request, "tasks/form.html", {"form": form, "title": "Create Task"})

@login_required
def task_detail(request, pk):
    task = get_object_or_404(Task.objects.select_related("assigned_to", "created_by"), pk=pk)
    if role(request) == "EMPLOYEE" and task.assigned_to != request.user:
        return redirect("task_list")
    form = CommentForm()
    return render(request, "tasks/detail.html", {"task": task, "form": form})

@login_required
def task_update(request, pk):
    task = get_object_or_404(Task, pk=pk)
    if role(request) == "EMPLOYEE" and task.assigned_to != request.user:
        return redirect("task_list")
    old_status = task.status
    if request.method == "POST":
        form = TaskForm(request.POST, request.FILES, instance=task)
        if form.is_valid():
            task = form.save()
            if old_status != task.status:
                TaskHistory.objects.create(task=task, user=request.user, action=f"Status changed from {old_status} to {task.status}")
            else:
                TaskHistory.objects.create(task=task, user=request.user, action="Task updated")
            messages.success(request, "Task updated.")
            return redirect("task_detail", pk=task.pk)
    else:
        form = TaskForm(instance=task)
    return render(request, "tasks/form.html", {"form": form, "title": "Update Task"})

@login_required
def add_comment(request, pk):
    task = get_object_or_404(Task, pk=pk)
    if request.method == "POST":
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.task = task
            comment.user = request.user
            comment.save()
            TaskHistory.objects.create(task=task, user=request.user, action="Added a comment")
    return redirect("task_detail", pk=pk)

@login_required
def kanban_update(request):
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "Use POST to move a task."}, status=400)

    task = get_object_or_404(Task, pk=request.POST.get("task_id"))
    new_status = request.POST.get("status")
    if new_status not in dict(Task.STATUSES):
        return JsonResponse({"ok": False, "error": "Choose a valid workflow column."}, status=400)
    if not task.can_transition_to(new_status):
        return JsonResponse({
            "ok": False,
            "error": "Move tasks through the workflow. Failed Code Review or QA Testing returns to In Progress.",
        }, status=400)

    old_label = task.get_status_display()
    task.status = new_status
    task.save(update_fields=["status", "updated_at"])
    TaskHistory.objects.create(
        task=task,
        user=request.user,
        action=f"Moved task from {old_label} to {task.get_status_display()}",
    )
    return JsonResponse({"ok": True, "status": new_status, "label": task.get_status_display()})

@login_required
def task_ledger(request, task_id):
    task = get_object_or_404(Task, pk=task_id)
    if role(request) == "EMPLOYEE" and task.assigned_to != request.user:
        return redirect("task_list")

    history = TaskHistory.objects.filter(task=task).select_related("user").order_by("-created_at")
    return render(request, "tasks/task_ledg.html", {
        "task": task,
        "history": history,
    })