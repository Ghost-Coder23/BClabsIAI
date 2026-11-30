from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import Agent, AgentExecution, AgentExecutionEvent, Department, Project, Task
from .services.browser_tools import BrowserToolError, parse_browser_plan, validate_navigation_url


class BrowserToolValidationTests(TestCase):
    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.com"], BROWSER_MAX_ACTIONS=5)
    def test_only_https_allowlisted_domains_are_navigable(self):
        self.assertEqual(validate_navigation_url("https://erp.example.com/web"), "https://erp.example.com/web")
        self.assertEqual(validate_navigation_url("https://tenant.erp.example.com"), "https://tenant.erp.example.com")
        for url in (
            "http://erp.example.com",
            "https://erp.example.com.evil.test",
            "https://127.0.0.1",
            "file:///etc/passwd",
            "https://user:password@erp.example.com",
        ):
            with self.subTest(url=url), self.assertRaises(BrowserToolError):
                validate_navigation_url(url)

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.com"], BROWSER_MAX_ACTIONS=5)
    def test_write_actions_are_marked_for_approval(self):
        plan = parse_browser_plan(
            '{"goal":"Create a purchase order","actions":['
            '{"tool":"browser.navigate","url":"https://erp.example.com/web"},'
            '{"tool":"browser.fill","label":"Vendor","value":"Acme"},'
            '{"tool":"browser.click","text":"Confirm"}]}',
            ["browser.navigate", "browser.fill", "browser.click"],
        )
        self.assertTrue(plan["requires_approval"])
        self.assertEqual(len(plan["actions"]), 3)

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.com"], BROWSER_MAX_ACTIONS=5)
    def test_unpermitted_tools_and_unknown_parameters_are_rejected(self):
        with self.assertRaises(BrowserToolError):
            parse_browser_plan(
                '{"actions":[{"tool":"browser.click","text":"Confirm"}]}',
                ["browser.navigate"],
            )
        with self.assertRaises(BrowserToolError):
            parse_browser_plan(
                '{"actions":[{"tool":"browser.navigate","url":"https://erp.example.com","javascript":"alert(1)"}]}',
                ["browser.navigate"],
            )

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.com"], BROWSER_MAX_ACTIONS=2)
    def test_plan_action_count_is_limited(self):
        with self.assertRaises(BrowserToolError):
            parse_browser_plan(
                '{"actions":[{"tool":"browser.wait"},{"tool":"browser.wait"},{"tool":"browser.wait"}]}',
                ["browser.wait"],
            )


class BrowserExecutionFlowTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="browser-chairman", email="browser@example.test", password="test-only-password"
        )
        self.api = APIClient()
        self.api.force_authenticate(user=self.admin)
        department = Department.objects.create(name="Browser Operations", slug="browser-operations")
        self.agent = Agent.objects.create(
            name="Browser Operator", slug="browser-operator", department=department,
            role="Browser Operator", status=Agent.Status.ACTIVE,
            allowed_tools=[
                "browser.navigate", "browser.click", "browser.fill", "browser.select",
                "browser.press", "browser.wait", "browser.extract_text", "browser.screenshot",
            ],
        )
        project = Project.objects.create(name="Browser Project", created_by=self.admin)
        self.task = Task.objects.create(
            project=project, title="Purchase order workflow", assigned_agent=self.agent,
            created_by=self.admin,
        )

    def create_browser_execution(self):
        return AgentExecution.objects.create(
            task=self.task, agent=self.agent, requested_by=self.admin,
            input_prompt="Create a purchase order.", execution_mode=AgentExecution.ExecutionMode.BROWSER,
        )

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.com"])
    @patch("core.tasks.execute_agent_task.delay")
    def test_browser_execution_api_checks_domain_and_agent_permissions(self, enqueue):
        response = self.api.post(
            "/api/executions/",
            {
                "task": self.task.id,
                "input_prompt": "Open the purchasing app and prepare an order.",
                "execution_mode": "browser",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["execution_mode"], "browser")
        enqueue.assert_called_once_with(response.data["id"])

    @override_settings(BROWSER_ALLOWED_DOMAINS=[])
    def test_browser_execution_is_disabled_without_explicit_domain_allowlist(self):
        response = self.api.post(
            "/api/executions/",
            {"task": self.task.id, "input_prompt": "Open the ERP.", "execution_mode": "browser"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("BROWSER_ALLOWED_DOMAINS", response.data["detail"])

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.com"])
    def test_browser_execution_requires_agent_tool_permissions(self):
        self.agent.allowed_tools = []
        self.agent.save(update_fields=["allowed_tools"])
        response = self.api.post(
            "/api/executions/",
            {"task": self.task.id, "input_prompt": "Open the ERP.", "execution_mode": "browser"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("browser.*", response.data["detail"])

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.com"])
    @patch("core.browser_agent.generate_agent_response")
    @patch("core.browser_agent.BrowserSession")
    def test_adaptive_workflow_observes_then_pauses_for_write_authorization(self, run_session, generate):
        from .tasks import execute_agent_task

        usage = {"prompt_tokens": 10, "completion_tokens": 12, "total_tokens": 22,
                 "usage_reported": True, "estimated_cost_usd": "0", "latency_ms": 20,
                 "routing_reason": "test"}
        generate.side_effect = [
            ('{"done":false,"goal":"Prepare purchase order","action":{"tool":"browser.navigate","url":"https://erp.example.com/web"}}',
             "test-model", "Test Provider", usage),
            ('{"done":false,"action":{"tool":"browser.click","text":"New"}}',
             "test-model", "Test Provider", usage),
            ('{"done":false,"action":{"tool":"browser.fill","label":"Vendor","value":"Acme Supplies"}}',
             "test-model", "Test Provider", usage),
            ('{"done":true,"outcome":"completed","message":"The purchase order form contains the requested vendor."}',
             "test-model", "Test Provider", usage),
        ]
        first_session = MagicMock()
        first_session.__enter__.return_value = first_session
        first_session.close_error = None
        first_session.execute.return_value = {
            "step": 1, "tool": "browser.navigate", "status": "completed",
            "current_url": "https://erp.example.com/web", "page_title": "ERP",
            "observation": "Purchasing dashboard. New button.",
        }
        second_session = MagicMock()
        second_session.__enter__.return_value = second_session
        second_session.close_error = None
        second_session.execute.side_effect = [
            {
                "step": 2, "tool": "browser.click", "status": "completed",
                "current_url": "https://erp.example.com/web", "page_title": "ERP",
                "observation": "New Purchase Order form.",
            },
            {
                "step": 3, "tool": "browser.fill", "status": "completed",
                "current_url": "https://erp.example.com/web", "page_title": "ERP",
                "observation": "Vendor Acme Supplies.",
            },
        ]
        run_session.side_effect = [first_session, second_session]
        execution = self.create_browser_execution()
        result = execute_agent_task.run(execution.id)
        execution.refresh_from_db()
        self.assertEqual(result, AgentExecution.Status.AWAITING_APPROVAL)
        self.assertEqual(execution.tool_plan["pending_action"]["tool"], "browser.click")
        self.assertEqual(execution.tool_plan["action_count"], 1)
        self.assertEqual(len(execution.tool_results), 1)
        self.assertEqual(execution.tool_results[0]["observation"], "Purchasing dashboard. New button.")
        self.assertEqual(run_session.call_count, 1)
        self.assertIn("Purchasing dashboard", generate.call_args_list[1].kwargs["user_prompt"])

        with patch("core.tasks.execute_agent_task.delay") as enqueue:
            approval = self.api.post(f"/api/executions/{execution.id}/approve/", {}, format="json")
        self.assertEqual(approval.status_code, 202)
        enqueue.assert_called_once_with(execution.id)

        result = execute_agent_task.run(execution.id)
        execution.refresh_from_db()
        self.assertEqual(result, AgentExecution.Status.SUCCEEDED)
        self.assertEqual(len(execution.tool_results), 3)
        self.assertTrue(execution.tool_plan["done"])
        self.assertTrue(execution.tool_plan["workflow_approved"])
        self.assertEqual(execution.events.filter(event_type=AgentExecutionEvent.EventType.APPROVED).count(), 1)
        self.assertEqual(execution.events.filter(event_type=AgentExecutionEvent.EventType.TOOL_COMPLETED).count(), 3)
        self.assertEqual(run_session.call_count, 2)
        self.assertEqual(second_session.execute.call_count, 2)

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.com"])
    def test_evidence_download_is_limited_to_files_for_that_execution(self):
        execution = self.create_browser_execution()
        with TemporaryDirectory() as directory:
            evidence_file = Path(directory) / "purchase-order.pdf"
            evidence_file.write_bytes(b"%PDF-test-evidence")
            with override_settings(BROWSER_EVIDENCE_DIR=directory):
                execution.tool_results = [
                    {"step": 3, "tool": "browser.print_pdf", "status": "completed",
                     "evidence_path": str(evidence_file)}
                ]
                execution.save(update_fields=["tool_results"])
                detail = self.api.get(f"/api/executions/{execution.id}/")
                self.assertEqual(detail.status_code, 200)
                self.assertTrue(detail.data["tool_results"][0]["has_evidence"])
                self.assertNotIn("evidence_path", detail.data["tool_results"][0])
                response = self.api.get(f"/api/executions/{execution.id}/evidence/?step=3")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"], "application/pdf")
                self.assertEqual(b"".join(response.streaming_content), b"%PDF-test-evidence")

                outside = Path(directory).parent / "outside-secret.txt"
                outside.write_text("not browser evidence")
                execution.tool_results = [
                    {"step": 4, "tool": "browser.screenshot", "status": "completed",
                     "evidence_path": str(outside)}
                ]
                execution.save(update_fields=["tool_results"])
                denied = self.api.get(f"/api/executions/{execution.id}/evidence/?step=4")
                self.assertEqual(denied.status_code, 404)

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.com"])
    @patch("core.browser_agent.generate_agent_response")
    @patch("core.browser_agent.BrowserSession")
    def test_read_only_adaptive_workflow_completes_without_write_approval(self, run_session, generate):
        from .tasks import execute_agent_task

        usage = {"prompt_tokens": 10, "completion_tokens": 12, "total_tokens": 22,
                 "usage_reported": True, "estimated_cost_usd": "0", "latency_ms": 20,
                 "routing_reason": "test"}
        generate.side_effect = [
            ('{"done":false,"goal":"Inspect purchasing","action":{"tool":"browser.navigate","url":"https://erp.example.com/web"}}',
             "test-model", "Test Provider", usage),
            ('{"done":true,"message":"Purchasing dashboard was inspected."}',
             "test-model", "Test Provider", usage),
        ]
        browser_session = MagicMock()
        browser_session.__enter__.return_value = browser_session
        browser_session.close_error = None
        browser_session.execute.return_value = {
            "step": 1, "tool": "browser.navigate", "status": "completed",
            "current_url": "https://erp.example.com/web", "observation": "Purchasing"
        }
        run_session.return_value = browser_session
        execution = self.create_browser_execution()
        result = execute_agent_task.run(execution.id)
        execution.refresh_from_db()
        self.assertEqual(result, AgentExecution.Status.SUCCEEDED)
        self.assertFalse(execution.tool_plan["requires_approval"])
        self.assertTrue(execution.tool_plan["done"])
        self.assertEqual(len(execution.tool_results), 1)
        self.assertEqual(execution.events.filter(event_type=AgentExecutionEvent.EventType.TOOL_COMPLETED).count(), 1)
        run_session.assert_called_once()

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.com"])
    @patch("core.browser_agent.generate_agent_response")
    @patch("core.browser_agent.BrowserSession")
    def test_adaptive_workflow_reports_missing_input_without_claiming_success(self, run_session, generate):
        from .tasks import execute_agent_task

        usage = {"prompt_tokens": 5, "completion_tokens": 6, "total_tokens": 11,
                 "usage_reported": True, "estimated_cost_usd": "0", "latency_ms": 10,
                 "routing_reason": "test"}
        generate.return_value = (
            '{"done":true,"outcome":"needs_input","message":"Please provide the vendor and item details."}',
            "test-model", "Test Provider", usage,
        )
        execution = self.create_browser_execution()
        result = execute_agent_task.run(execution.id)
        execution.refresh_from_db()
        self.assertEqual(result, AgentExecution.Status.FAILED)
        self.assertTrue(execution.tool_plan["needs_input"])
        self.assertIn("needs your input", execution.output_text)
        self.assertNotEqual(execution.status, AgentExecution.Status.SUCCEEDED)
        run_session.assert_not_called()

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.com"])
    @patch("core.browser_agent.generate_agent_response")
    @patch("core.browser_agent.BrowserSession")
    def test_interrupted_action_is_not_automatically_replayed(self, run_session, generate):
        from .tasks import execute_agent_task

        execution = self.create_browser_execution()
        execution.tool_plan = {
            "adaptive": True,
            "goal": "Create a purchase order",
            "current_url": "https://erp.example.com/web",
            "action_count": 1,
            "history": [],
            "in_progress_action": {"tool": "browser.click", "step": 2},
        }
        execution.save(update_fields=["tool_plan"])
        result = execute_agent_task.run(execution.id)
        execution.refresh_from_db()
        self.assertEqual(result, AgentExecution.Status.FAILED)
        self.assertIn("Automatic replay is blocked", execution.error_message)
        run_session.assert_not_called()
        generate.assert_not_called()
