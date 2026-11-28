from unittest.mock import patch
from urllib.error import HTTPError

from celery.exceptions import Retry
from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Agent, AgentExecution, Department, Project, Task
from .services.ai_provider import AIProviderError, _request_json


class ProviderRetryClassificationTests(TestCase):
    def test_rate_limit_is_retryable(self):
        error = HTTPError("https://provider.example.test/v1/chat/completions", 429, "Rate limited", {}, None)
        with patch("core.services.ai_provider.urlopen", side_effect=error):
            with self.assertRaises(AIProviderError) as caught:
                _request_json("https://provider.example.test/v1/chat/completions", "test-key", method="POST", payload={})
        self.assertTrue(caught.exception.retryable)

    def test_server_error_is_retryable(self):
        error = HTTPError("https://provider.example.test/v1/chat/completions", 503, "Unavailable", {}, None)
        with patch("core.services.ai_provider.urlopen", side_effect=error):
            with self.assertRaises(AIProviderError) as caught:
                _request_json("https://provider.example.test/v1/chat/completions", "test-key", method="POST", payload={})
        self.assertTrue(caught.exception.retryable)

    def test_invalid_api_key_is_not_retryable(self):
        error = HTTPError("https://provider.example.test/v1/chat/completions", 401, "Unauthorized", {}, None)
        with patch("core.services.ai_provider.urlopen", side_effect=error):
            with self.assertRaises(AIProviderError) as caught:
                _request_json("https://provider.example.test/v1/chat/completions", "bad-key")
        self.assertFalse(caught.exception.retryable)


class AgentExecutionRetryTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="retry-chairman", email="retry@example.test", password="test-only-password"
        )
        department = Department.objects.create(name="Retry Software", slug="retry-software")
        self.agent = Agent.objects.create(
            name="Retry Developer", slug="retry-developer", department=department,
            role="Software Developer", status=Agent.Status.ACTIVE,
        )
        project = Project.objects.create(name="Retry Project", created_by=self.admin)
        self.task = Task.objects.create(
            project=project, title="Retry provider task", assigned_agent=self.agent,
            created_by=self.admin,
        )

    def make_execution(self):
        return AgentExecution.objects.create(
            task=self.task, agent=self.agent, requested_by=self.admin,
            input_prompt="Complete the task.",
        )

    @patch("core.tasks.generate_agent_response", side_effect=AIProviderError("Provider timed out", retryable=True))
    def test_transient_provider_failure_requeues_execution(self, generate):
        execution = self.make_execution()
        from .tasks import execute_agent_task

        with patch.object(execute_agent_task, "retry", side_effect=Retry()) as retry:
            with self.assertRaises(Retry):
                execute_agent_task.run(execution.id)

        execution.refresh_from_db()
        self.assertEqual(execution.status, AgentExecution.Status.QUEUED)
        self.assertEqual(execution.attempts, 1)
        self.assertIsNone(execution.finished_at)
        self.assertIn("timed out", execution.error_message)
        retry.assert_called_once()
        generate.assert_called_once()

    @patch("core.tasks.generate_agent_response", side_effect=AIProviderError("Invalid API key"))
    def test_permanent_provider_failure_fails_without_retry(self, generate):
        execution = self.make_execution()
        from .tasks import execute_agent_task

        with patch.object(execute_agent_task, "retry") as retry:
            result = execute_agent_task.run(execution.id)

        execution.refresh_from_db()
        self.assertEqual(result, AgentExecution.Status.FAILED)
        self.assertEqual(execution.status, AgentExecution.Status.FAILED)
        self.assertEqual(execution.attempts, 1)
        self.assertIsNotNone(execution.finished_at)
        retry.assert_not_called()
        generate.assert_called_once()
