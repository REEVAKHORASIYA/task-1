from django import forms
from django.contrib.auth.models import User
from .models import Task, TaskComment

class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ["title", "description", "assigned_to", "priority", "status", "deadline", "attachment"]
        widgets = {
            "deadline": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_to"].queryset = User.objects.filter(profile__role="EMPLOYEE").order_by("first_name")
        if self.instance.pk:
            allowed_statuses = {self.instance.status, *Task.STATUS_TRANSITIONS.get(self.instance.status, ())}
            self.fields["status"].choices = [
                (status, label) for status, label in Task.STATUSES if status in allowed_statuses
            ]
        else:
            self.fields["status"].initial = "TODO"
            self.fields["status"].disabled = True
            self.fields["status"].help_text = "New tasks start in To Do."

class CommentForm(forms.ModelForm):
    class Meta:
        model = TaskComment
        fields = ["comment"]
        widgets = {"comment": forms.Textarea(attrs={"rows": 2, "placeholder": "Write a comment..."})}
