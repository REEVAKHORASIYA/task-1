from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from .forms import AttendanceForm, LeaveForm
from .models import Attendance, LeaveBalance, LeaveRequest

@login_required
def leave_home(request):
    balance, _ = LeaveBalance.objects.get_or_create(user=request.user)
    if request.method == "POST":
        form = LeaveForm(request.POST)
        if form.is_valid():
            leave = form.save(commit=False)
            leave.user = request.user
            leave.save()
            messages.success(request, "Leave request submitted.")
            return redirect("leave")
    else:
        form = LeaveForm()
    leaves = LeaveRequest.objects.filter(user=request.user).order_by("-created_at")
    return render(request, "leave/home.html", {"balance": balance, "form": form, "leaves": leaves})

@login_required
def attendance_home(request):
    if getattr(request.user.profile, "role", "") in ("ADMIN", "MANAGER"):
        records = Attendance.objects.select_related("user").order_by("-date")
    else:
        records = Attendance.objects.filter(user=request.user).order_by("-date")
    form = AttendanceForm()
    if request.method == "POST" and getattr(request.user.profile, "role", "") in ("ADMIN", "MANAGER"):
        form = AttendanceForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("attendance")
    return render(request, "leave/attendance.html", {"records": records, "form": form})

@login_required
def leave_approvals(request):
    if getattr(request.user.profile, "role", "") not in ("ADMIN", "MANAGER"):
        return redirect("leave")
    leaves = LeaveRequest.objects.select_related("user").filter(status="PENDING").order_by("-created_at")
    return render(request, "leave/approvals.html", {"leaves": leaves})

@login_required
def leave_decide(request, pk, decision):
    if getattr(request.user.profile, "role", "") not in ("ADMIN", "MANAGER"):
        return redirect("leave")
    leave = get_object_or_404(LeaveRequest, pk=pk)
    if decision in ("approve", "reject"):
        leave.status = "APPROVED" if decision == "approve" else "REJECTED"
        leave.reviewed_by = request.user
        leave.save()
    return redirect("leave_approvals")
