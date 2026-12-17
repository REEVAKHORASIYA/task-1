from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import Profile
from notifications.models import Notification
from .forms import TaskForm
from .models import Task, TaskHistory


class TaskWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="employee", password="test-pass")
        Profile.objects.create(user=self.user, role="EMPLOYEE")
        self.reviewer = User.objects.create_user(username="manager", password="test-pass")
        Profile.objects.create(user=self.reviewer, role="MANAGER")
        self.task = Task.objects.create(
            title="Workflow task",
            assigned_to=self.user,
            created_by=self.user,
        )
        self.client.force_login(self.user)

    def move(self, old_status, new_status):
        Task.objects.filter(pk=self.task.pk).update(status=old_status)
        return self.client.post(
            reverse("kanban_update"),
            {"task_id": self.task.pk, "status": new_status},
        )

    def test_board_lists_the_five_workflow_stages(self):
        response = self.client.get(reverse("scrum_board"))

        self.assertEqual(
            [code for code, _, _ in response.context["columns"]],
            ["TODO", "IN_PROGRESS", "CODE_REVIEW", "QA_TESTING", "DONE"],
        )

    def test_board_drag_drop_can_move_code_review_task_to_qa_testing(self):
        Task.objects.filter(pk=self.task.pk).update(status="CODE_REVIEW")
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)

        board_response = client.get(reverse("scrum_board"))
        csrf_token = board_response.cookies["csrftoken"].value
        response = client.post(
            reverse("kanban_update"),
            {"task_id": self.task.pk, "status": "QA_TESTING"},
            HTTP_X_CSRFTOKEN=csrf_token,
        )

        self.assertEqual(response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "QA_TESTING")

    def test_forward_and_failure_return_transitions_are_allowed(self):
        transitions = [
            ("TODO", "IN_PROGRESS"),
            ("IN_PROGRESS", "CODE_REVIEW"),
            ("CODE_REVIEW", "QA_TESTING"),
            ("CODE_REVIEW", "IN_PROGRESS"),
            ("QA_TESTING", "DONE"),
            ("QA_TESTING", "IN_PROGRESS"),
        ]

        for old_status, new_status in transitions:
            with self.subTest(old_status=old_status, new_status=new_status):
                response = self.move(old_status, new_status)
                self.assertEqual(response.status_code, 200)
                self.task.refresh_from_db()
                self.assertEqual(self.task.status, new_status)

    def test_workflow_does_not_allow_skipping_stages(self):
        response = self.move("TODO", "DONE")

        self.assertEqual(response.status_code, 400)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "TODO")

    def test_task_form_exposes_only_current_and_next_statuses(self):
        self.task.status = "CODE_REVIEW"
        form = TaskForm(instance=self.task)

        self.assertEqual(
            [value for value, _ in form.fields["status"].choices],
            ["IN_PROGRESS", "CODE_REVIEW", "QA_TESTING"],
        )

    def test_new_tasks_start_in_to_do(self):
        form = TaskForm()

        self.assertTrue(form.fields["status"].disabled)
        self.assertEqual(form.fields["status"].initial, "TODO")

    def test_transition_records_status_history(self):
        self.move("QA_TESTING", "IN_PROGRESS")

        history = TaskHistory.objects.get(task=self.task)
        self.assertEqual(history.action, "Moved task from QA Testing to In Progress")

    def test_qa_dashboard_shows_tasks_waiting_for_qa(self):
        Task.objects.filter(pk=self.task.pk).update(status="QA_TESTING")
        self.client.force_login(self.reviewer)

        response = self.client.get(reverse("qa_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.task.title)

    def test_task_ledger_renders_task_history(self):
        TaskHistory.objects.create(
            task=self.task,
            user=self.user,
            action="Task created and assigned",
        )

        response = self.client.get(reverse("task_ledger", args=[self.task.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Task Activity Ledger")
        self.assertContains(response, "Task created and assigned")

    def test_admin_does_not_see_task_edit_button(self):
        admin = User.objects.create_user(username="admin", password="test-pass")
        Profile.objects.create(user=admin, role="ADMIN")
        self.client.force_login(admin)

        response = self.client.get(reverse("task_detail", args=[self.task.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, f'href="{reverse("task_update", args=[self.task.pk])}"')

    def test_admin_task_list_hides_open_action(self):
        admin = User.objects.create_user(username="admin", password="test-pass")
        Profile.objects.create(user=admin, role="ADMIN")
        self.client.force_login(admin)

        response = self.client.get(reverse("task_list"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, f'href="{reverse("task_detail", args=[self.task.pk])}"')

    def test_task_list_renders_deadline_template_expression(self):
        response = self.client.get(reverse("task_list"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "{{ task.deadline")
        self.assertContains(response, ">-</td>")

    def test_qa_changes_return_task_to_in_progress_and_notify_assignee(self):
        Task.objects.filter(pk=self.task.pk).update(status="QA_TESTING")
        self.client.force_login(self.reviewer)

        response = self.client.post(
            reverse("qa_request_changes", args=[self.task.pk]),
            {"qa_comment": "Fix the failing case."},
        )

        self.assertRedirects(response, reverse("qa_dashboard"))
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "IN_PROGRESS")
        self.assertEqual(self.task.qa_comment, "Fix the failing case.")
        self.assertTrue(Notification.objects.filter(
            user=self.user,
            title="QA changes requested",
        ).exists())

    def test_qa_approval_moves_task_to_done(self):
        Task.objects.filter(pk=self.task.pk).update(status="QA_TESTING")
        self.client.force_login(self.reviewer)

        response = self.client.post(
            reverse("qa_approve", args=[self.task.pk]),
        )

        self.assertRedirects(response, reverse("qa_dashboard"))
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "DONE")
        self.assertTrue(Notification.objects.filter(
            user=self.user,
            title="Task passed QA",
        ).exists())
