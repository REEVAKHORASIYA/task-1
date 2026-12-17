from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from accounts.models import Profile
from tasks.models import Task
from .models import Sprint


class SprintUpdateTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="manager", password="test-pass")
        Profile.objects.create(user=self.manager, role="MANAGER")
        self.employee = User.objects.create_user(username="employee", password="test-pass")
        Profile.objects.create(user=self.employee, role="EMPLOYEE")
        self.task = Task.objects.create(
            title="Sprint task",
            assigned_to=self.employee,
            created_by=self.manager,
        )
        self.sprint = Sprint.objects.create(
            name="Old sprint",
            goal="Old goal",
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 14),
            created_by=self.manager,
        )
        self.sprint.tasks.add(self.task)

    def test_manager_can_update_sprint_details_and_tasks(self):
        self.client.force_login(self.manager)
        url = reverse("sprint_update", args=[self.sprint.pk])

        response = self.client.post(url, {
            "name": "Updated sprint",
            "goal": "Updated goal",
            "start_date": "2026-02-01",
            "end_date": "2026-02-14",
            "tasks": [self.task.pk],
        })

        self.assertRedirects(response, reverse("sprint_list"))
        self.sprint.refresh_from_db()
        self.assertEqual(self.sprint.name, "Updated sprint")
        self.assertEqual(self.sprint.goal, "Updated goal")
        self.assertEqual(self.sprint.start_date, date(2026, 2, 1))
        self.assertEqual(self.sprint.end_date, date(2026, 2, 14))
        self.assertTrue(self.sprint.tasks.filter(pk=self.task.pk).exists())

    def test_employee_cannot_update_sprint(self):
        self.client.force_login(self.employee)

        response = self.client.post(reverse("sprint_update", args=[self.sprint.pk]), {
            "name": "Unauthorized change",
        })

        self.assertRedirects(response, reverse("sprint_list"))
        self.sprint.refresh_from_db()
        self.assertEqual(self.sprint.name, "Old sprint")
