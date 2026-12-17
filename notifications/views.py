from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from .models import Notification

@login_required
def notification_list(request):
    notifications = Notification.objects.filter(user=request.user)
    return render(request, "notifications/list.html", {"notifications": notifications})

@login_required
def mark_read(request, pk):
    n = Notification.objects.filter(pk=pk, user=request.user).first()
    if n:
        n.is_read = True
        n.save(update_fields=["is_read"])
    return redirect("notifications")
