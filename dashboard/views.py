from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Count
from django.shortcuts import redirect, render
from tasks.models import Task
from notifications.models import Notification
from scrum.models import Sprint

@login_required
def dashboard(request):
    profile = getattr(request.user, "profile", None)
    if not profile:
        from accounts.models import Profile
        profile, _ = Profile.objects.get_or_create(user=request.user)
    if profile.role == "EMPLOYEE":
        tasks = Task.objects.filter(assigned_to=request.user)
        context = {
            "role": profile.role,
            "my_tasks": tasks,
            "total_tasks": tasks.count(),
            "pending": tasks.exclude(status="DONE").count(),
            "completed": tasks.filter(status="DONE").count(),
            "overdue": sum(1 for t in tasks if t.is_overdue),
            "notifications": Notification.objects.filter(user=request.user, is_read=False)[:5],
        }
        return render(request, "dashboard/employee.html", context)

    tasks = Task.objects.all()
    context = {
        "role": profile.role,
        "employees": User.objects.filter(profile__role="EMPLOYEE").count(),
        "total_tasks": tasks.count(),
        "pending": tasks.exclude(status="DONE").count(),
        "completed": tasks.filter(status="DONE").count(),
        "overdue": sum(1 for t in tasks if t.is_overdue),
        "sprints": Sprint.objects.filter(closed=False).count(),
        "team_stats": tasks.values("assigned_to__username").annotate(total=Count("id")).order_by("-total")[:8],
    }
    return render(request, "dashboard/manager.html", context)
