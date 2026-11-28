from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import (
    Agent, AgentExecution, AgentExecutionEvent, Department, Project, Task,
)


class ExecutionAuditTrailTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="audit-chairman", email="audit@example.test",
            password="test-only-password",
        )
        self.api = APIClient()
        self.api.force_authenticate(user=self.admin)
        department = Department.objects.create(name="Audit Operations", slug="audit-operations")
        self.agent = Agent.objects.create(
            name="Audit Agent", slug="audit-agent", department=department,
            role="Operations Agent", status=Agent.Status.ACTIVE,
        )
        project = Project.objects.create(name="Audit Project", created_by=self.admin)
        self.task = Task.objects.create(
            project=project, title="Audited task", assigned_agent=self.agent,
            created_by=self.admin,
        )

    def make_execution(self, status=AgentExecution.Status.QUEUED):
        return AgentExecution.objects.create(
            task=self.task, agent=self.agent, requested_by=self.admin,
            input_prompt="Carry out an auditable task.", status=status,
        )

    @patch("core.tasks.execute_agent_task.delay")
    def test_submission_records_queue_event_and_timeline_is_read_only(self, enqueue):
        response = self.api.post(
            "/api/executions/",
            {"task": self.task.id, "input_prompt": "Prepare a plan."},
            format="json",
        )
        self.assertEqual(response.status_code, 202)
        execution_id = response.data["id"]
        event = AgentExecutionEvent.objects.get(execution_id=execution_id)
        self.assertEqual(event.event_type, AgentExecutionEvent.EventType.QUEUED)
        self.assertEqual(event.actor, self.admin)

        timeline = self.api.get(f"/api/executions/{execution_id}/events/")
        self.assertEqual(timeline.status_code, 200)
        self.assertEqual(len(timeline.data), 1)
        self.assertEqual(timeline.data[0]["event_type"], "queued")
        self.assertEqual(timeline.data[0]["actor_username"], "audit-chairman")

        write_attempt = self.api.post(
            f"/api/executions/{execution_id}/events/", {"message": "tamper"}, format="json"
        )
        self.assertEqual(write_attempt.status_code, 405)
        enqueue.assert_called_once()

    @patch("core.tasks.execute_agent_task.delay")
    def test_approval_and_rejection_are_attributed_to_chairman(self, enqueue):
        self.agent.autonomy_level = Agent.AutonomyLevel.APPROVAL_REQUIRED
        self.agent.save(update_fields=["autonomy_level"])
        approval_request = self.api.post(
            "/api/executions/",
            {"task": self.task.id, "input_prompt": "Prepare deployment steps."},
            format="json",
        )
        approved_id = approval_request.data["id"]
        self.assertEqual(
            AgentExecutionEvent.objects.filter(
                execution_id=approved_id,
                event_type=AgentExecutionEvent.EventType.AWAITING_APPROVAL,
            ).count(),
            1,
        )
        approved = self.api.post(f"/api/executions/{approved_id}/approve/", {}, format="json")
        self.assertEqual(approved.status_code, 202)
        approval_event = AgentExecutionEvent.objects.get(
            execution_id=approved_id, event_type=AgentExecutionEvent.EventType.APPROVED
        )
        self.assertEqual(approval_event.actor, self.admin)

        rejected_execution = self.make_execution(AgentExecution.Status.AWAITING_APPROVAL)
        rejected = self.api.post(f"/api/executions/{rejected_execution.id}/reject/", {}, format="json")
        self.assertEqual(rejected.status_code, 200)
        rejection_event = AgentExecutionEvent.objects.get(
            execution=rejected_execution, event_type=AgentExecutionEvent.EventType.REJECTED
        )
        self.assertEqual(rejection_event.actor, self.admin)
        enqueue.assert_called_once_with(approved_id)

    @patch(
        "core.tasks.generate_agent_response",
        return_value=("Work completed.", "audit-model", "Audit Provider", {
            "prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20,
            "usage_reported": True, "estimated_cost_usd": "0",
            "latency_ms": 100, "routing_reason": "Test route",
        }),
    )
    def test_worker_records_started_and_succeeded_events_without_prompt_payloads(self, generate):
        execution = self.make_execution()
        from .tasks import execute_agent_task

        self.assertEqual(execute_agent_task.run(execution.id), AgentExecution.Status.SUCCEEDED)
        events = list(execution.events.order_by("created_at", "id"))
        self.assertEqual(
            [event.event_type for event in events],
            [AgentExecutionEvent.EventType.STARTED, AgentExecutionEvent.EventType.SUCCEEDED],
        )
        self.assertEqual(events[0].details["attempt"], 1)
        self.assertEqual(events[1].details["provider"], "Audit Provider")
        self.assertNotIn("input_prompt", str(events))

    @patch("core.tasks.generate_agent_response")
    def test_retryable_provider_failure_records_failure_and_retry_events(self, generate):
        from celery.exceptions import Retry
        from .services.ai_provider import AIProviderError
        from .tasks import execute_agent_task

        generate.side_effect = AIProviderError("Temporary provider outage", retryable=True)
        execution = self.make_execution()
        with patch.object(execute_agent_task, "retry", side_effect=Retry()):
            with self.assertRaises(Retry):
                execute_agent_task.run(execution.id)

        event_types = list(execution.events.order_by("created_at", "id").values_list("event_type", flat=True))
        self.assertEqual(
            event_types,
            [
                AgentExecutionEvent.EventType.STARTED,
                AgentExecutionEvent.EventType.PROVIDER_ATTEMPT_FAILED,
                AgentExecutionEvent.EventType.RETRY_SCHEDULED,
            ],
        )

    @patch("core.tasks.execute_agent_task.delay")
    def test_stale_recovery_adds_recovery_event(self, dispatch):
        execution = self.make_execution(AgentExecution.Status.RUNNING)
        execution.started_at = timezone.now() - timedelta(minutes=20)
        execution.save(update_fields=["started_at"])
        from .tasks import recover_stale_agent_executions

        with self.captureOnCommitCallbacks(execute=True):
            result = recover_stale_agent_executions.run()

        self.assertEqual(result["recovered"], 1)
        event = AgentExecutionEvent.objects.get(execution=execution)
        self.assertEqual(event.event_type, AgentExecutionEvent.EventType.RECOVERED)
        self.assertEqual(event.details["recovery_count"], 1)
        dispatch.assert_called_once_with(execution.id)
