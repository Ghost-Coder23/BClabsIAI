from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import Agent, AgentExecution, Department, Project, Task


@override_settings(AI_EXECUTION_STALE_AFTER_SECONDS=600)
class StaleExecutionRecoveryTests(TestCase):
    def setUp(self):
        admin = get_user_model().objects.create_superuser(
            username="recovery-chairman", email="recovery@example.test",
            password="test-only-password",
        )
        department = Department.objects.create(name="Recovery Operations", slug="recovery-operations")
        self.agent = Agent.objects.create(
            name="Recovery Agent", slug="recovery-agent", department=department,
            role="Operations Agent", status=Agent.Status.ACTIVE,
        )
        project = Project.objects.create(name="Recovery Project", created_by=admin)
        self.task = Task.objects.create(
            project=project, title="Recover interrupted work", assigned_agent=self.agent,
            created_by=admin,
        )

    def make_running_execution(self, started_at):
        return AgentExecution.objects.create(
            task=self.task, agent=self.agent, requested_by=self.task.created_by,
            input_prompt="Continue the assigned work.",
            status=AgentExecution.Status.RUNNING,
            attempts=1,
            started_at=started_at,
        )

    def test_stale_execution_is_requeued_and_dispatched(self):
        stale = self.make_running_execution(timezone.now() - timedelta(minutes=15))
        fresh = self.make_running_execution(timezone.now() - timedelta(minutes=2))

        from .tasks import execute_agent_task, recover_stale_agent_executions

        with patch.object(execute_agent_task, "delay") as dispatch:
            with self.captureOnCommitCallbacks(execute=True):
                result = recover_stale_agent_executions.run()

        stale.refresh_from_db()
        fresh.refresh_from_db()
        self.assertEqual(result["recovered"], 1)
        self.assertEqual(result["execution_ids"], [stale.id])
        self.assertEqual(stale.status, AgentExecution.Status.QUEUED)
        self.assertIsNone(stale.started_at)
        self.assertIsNone(stale.finished_at)
        self.assertEqual(stale.recovery_count, 1)
        self.assertEqual(stale.attempts, 1)
        self.assertIn("Worker lease expired", stale.error_message)
        self.assertEqual(fresh.status, AgentExecution.Status.RUNNING)
        self.assertEqual(fresh.recovery_count, 0)
        dispatch.assert_called_once_with(stale.id)

    def test_recovery_ignores_non_running_executions(self):
        execution = self.make_running_execution(timezone.now() - timedelta(minutes=20))
        execution.status = AgentExecution.Status.SUCCEEDED
        execution.save(update_fields=["status"])

        from .tasks import execute_agent_task, recover_stale_agent_executions

        with patch.object(execute_agent_task, "delay") as dispatch:
            result = recover_stale_agent_executions.run()

        execution.refresh_from_db()
        self.assertEqual(result["recovered"], 0)
        self.assertEqual(execution.status, AgentExecution.Status.SUCCEEDED)
        self.assertEqual(execution.recovery_count, 0)
        dispatch.assert_not_called()

    def test_recovery_batch_is_limited_to_one_hundred(self):
        old = timezone.now() - timedelta(minutes=20)
        executions = [self.make_running_execution(old) for _ in range(101)]

        from .tasks import recover_stale_agent_executions

        with patch("core.tasks.execute_agent_task.delay"):
            with self.captureOnCommitCallbacks(execute=True):
                result = recover_stale_agent_executions.run()

        self.assertEqual(result["recovered"], 100)
        recovered_count = AgentExecution.objects.filter(
            id__in=[item.id for item in executions],
            status=AgentExecution.Status.QUEUED,
        ).count()
        self.assertEqual(recovered_count, 100)
