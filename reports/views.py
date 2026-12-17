import csv
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.db.models import Count
from tasks.models import Task

@login_required
def reports_home(request):
    tasks = Task.objects.all()
    stats = {
        "total": tasks.count(),
        "completed": tasks.filter(status="DONE").count(),
        "pending": tasks.exclude(status="DONE").count(),
        "overdue": sum(1 for t in tasks if t.is_overdue),
    }
    employees = tasks.values("assigned_to__username").annotate(total=Count("id")).order_by("-total")
    return render(request, "reports/home.html", {"stats": stats, "employees": employees})

@login_required
def task_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="task_report.csv"'
    writer = csv.writer(response)
    writer.writerow(["Title", "Assigned To", "Priority", "Status", "Deadline", "Created"])
    for task in Task.objects.select_related("assigned_to").all():
        writer.writerow([
            task.title,
            task.assigned_to.username,
            task.get_priority_display(),
            task.get_status_display(),
            task.deadline.strftime("%Y-%m-%d %H:%M") if task.deadline else "",
            task.created_at.strftime("%Y-%m-%d %H:%M"),
        ])
    return response
