from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.utils import timezone
from datetime import timedelta
from unittest.mock import patch
from decimal import Decimal
import os
from cryptography.fernet import Fernet
from rest_framework.test import APIClient

from .models import AIModel, AIProvider, Agent, AgentExecution, BudgetPolicy, BudgetReservation, ClientAccount, ClientMembership, ClientSubscription, CRMLead, Department, FinanceLedgerEntry, Invoice, InvoiceLine, MarketingCampaign, CampaignRecipient, Payment, Project, ProjectMilestone, ServicePlan, SupportTicket, Task, TicketMessage, TimeEntry
from .services.key_vault import decrypt_api_key, encrypt_api_key


class HealthEndpointTests(TestCase):
    def test_health_endpoint_returns_service_identity(self):
        response = self.client.get("/api/health/")
        self.assertIn(response.status_code, (200, 503))
        self.assertEqual(response.json()["service"], "bc-labs-ai-api")
        self.assertIn(response.json()["status"], ("ok", "degraded"))
        self.assertIn(response.json()["database"], ("ok", "unavailable"))


class WorkforceRegistryTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_superuser(
            username="chairman-test", email="chairman@example.test", password="test-only-password"
        )
        self.client = APIClient()

    def test_anonymous_users_cannot_read_agent_registry(self):
        response = self.client.get("/api/agents/")
        self.assertIn(response.status_code, (401, 403))

    def test_staff_can_create_department_and_agent(self):
        self.client.force_authenticate(user=self.admin)
        department_response = self.client.post(
            "/api/departments/",
            {"name": "Test Software Development", "description": "Build BC Labs products"},
            format="json",
        )
        self.assertEqual(department_response.status_code, 201)
        department_id = department_response.data["id"]

        agent_response = self.client.post(
            "/api/agents/",
            {
                "name": "AI Software Architect",
                "department": department_id,
                "role": "Software Architect",
                "description": "Designs secure and maintainable systems.",
                "responsibilities": ["Review requirements", "Propose architecture"],
                "allowed_tools": [],
                "model_policy": "smart",
                "autonomy_level": "restricted",
                "status": "draft",
            },
            format="json",
        )
        self.assertEqual(agent_response.status_code, 201)
        self.assertEqual(agent_response.data["department_name"], "Test Software Development")
        self.assertEqual(Agent.objects.count(), 1)

    def test_command_summary_uses_real_database_counts(self):
        self.client.force_authenticate(user=self.admin)
        department = Department.objects.create(name="Test Marketing", slug="test-marketing")
        agent = Agent.objects.create(
            name="Market Research Agent",
            slug="market-research-agent",
            department=department,
            role="Market Research",
            status=Agent.Status.ACTIVE,
        )
        project = Project.objects.create(name="Approval Summary Project", created_by=self.admin)
        task = Task.objects.create(
            project=project, title="Review campaign", assigned_agent=agent, created_by=self.admin,
        )
        AgentExecution.objects.create(
            task=task, agent=agent, requested_by=self.admin,
            input_prompt="Prepare the campaign plan.",
            status=AgentExecution.Status.AWAITING_APPROVAL,
        )
        response = self.client.get("/api/command-summary/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["agents"], 1)
        self.assertEqual(response.data["active_agents"], 1)
        self.assertEqual(response.data["pending_approvals"], 1)


class ChairmanSessionAuthTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.chairman = user_model.objects.create_user(
            username="chairman", password="strong-test-password", is_staff=True
        )
        self.client = Client(enforce_csrf_checks=True)

    def test_staff_can_login_and_read_session(self):
        self.client.get("/api/auth/csrf/")
        csrf_token = self.client.cookies["csrftoken"].value
        login_response = self.client.post(
            "/api/auth/login/",
            data='{"username":"chairman","password":"strong-test-password"}',
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(login_response.status_code, 200)
        self.assertTrue(login_response.json()["authenticated"])
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

    def test_active_client_member_can_login_and_read_scoped_session(self):
        user_model = get_user_model()
        client_user = user_model.objects.create_user(
            username="client-member", password="client-password"
        )
        account = ClientAccount.objects.create(name="Example Client", created_by=self.chairman)
        ClientMembership.objects.create(client=account, user=client_user, role=ClientMembership.Role.ADMIN)
        self.client.get("/api/auth/csrf/")
        csrf_token = self.client.cookies["csrftoken"].value
        response = self.client.post(
            "/api/auth/login/",
            data='{"username":"client-member","password":"client-password"}',
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["user"]["is_client"])
        self.assertFalse(response.json()["user"]["is_staff"])
        self.assertEqual(response.json()["user"]["client_accounts"][0]["id"], account.id)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)

    def test_non_staff_user_cannot_login(self):
        user_model = get_user_model()
        user_model.objects.create_user(username="client-user", password="client-password")
        self.client.get("/api/auth/csrf/")
        csrf_token = self.client.cookies["csrftoken"].value
        response = self.client.post(
            "/api/auth/login/",
            data='{"username":"client-user","password":"client-password"}',
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(response.status_code, 401)


class ChairmanAuthorizationTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff_user = user_model.objects.create_user(
            username="ordinary-staff", password="staff-test-password", is_staff=True
        )
        self.api = APIClient()

    def test_staff_user_cannot_read_or_change_chairman_budget_policy(self):
        self.api.force_authenticate(user=self.staff_user)
        response = self.api.get("/api/budget/policy/")
        self.assertEqual(response.status_code, 403)
        response = self.api.patch(
            "/api/budget/policy/", {"monthly_budget_usd": "5.00"}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_staff_user_cannot_approve_or_reject_agent_executions(self):
        self.api.force_authenticate(user=self.staff_user)
        for action in ("approve", "reject"):
            response = self.api.post(f"/api/executions/999999/{action}/", {}, format="json")
            self.assertEqual(response.status_code, 403)

    def test_staff_user_cannot_approve_or_reject_development_changes(self):
        self.api.force_authenticate(user=self.staff_user)
        for action in ("approve", "reject"):
            response = self.api.post(
                f"/api/development-work-items/999999/{action}/", {}, format="json"
            )
            self.assertEqual(response.status_code, 403)

    def test_chairman_group_grants_explicit_approval_authority(self):
        from django.contrib.auth.models import Group
        group, _ = Group.objects.get_or_create(name="Chairman")
        self.staff_user.groups.add(group)
        self.api.force_authenticate(user=self.staff_user)
        response = self.api.get("/api/budget/policy/")
        self.assertEqual(response.status_code, 200)


    def test_ordinary_staff_cannot_change_pricing_or_client_commitments(self):
        self.api.force_authenticate(user=self.staff_user)

        self.assertEqual(self.api.get("/api/service-plans/").status_code, 200)
        self.assertEqual(
            self.api.post("/api/service-plans/", {}, format="json").status_code, 403
        )
        self.assertEqual(
            self.api.post("/api/subscriptions/", {}, format="json").status_code, 403
        )
        self.assertEqual(
            self.api.post("/api/invoices/999999/issue/", {}, format="json").status_code, 403
        )
        self.assertEqual(
            self.api.post("/api/crm/leads/999999/convert/", {}, format="json").status_code, 403
        )

    def test_chairman_group_member_must_also_be_staff(self):
        from django.contrib.auth.models import Group
        user = get_user_model().objects.create_user(
            username="nonstaff-chairman-group", password="group-test-password"
        )
        group, _ = Group.objects.get_or_create(name="Chairman")
        user.groups.add(group)
        self.api.force_authenticate(user=user)
        self.assertEqual(self.api.get("/api/budget/policy/").status_code, 403)


    def test_financial_records_are_restricted_to_finance_officer_or_chairman(self):
        self.api.force_authenticate(user=self.staff_user)
        for endpoint in ("/api/invoices/", "/api/payments/", "/api/finance/ledger/"):
            self.assertEqual(self.api.get(endpoint).status_code, 403)

        from django.contrib.auth.models import Group
        finance_user = get_user_model().objects.create_user(
            username="finance-officer", password="finance-test-password", is_staff=True
        )
        finance_group, _ = Group.objects.get_or_create(name="Finance Officer")
        finance_user.groups.add(finance_group)
        self.api.force_authenticate(user=finance_user)
        for endpoint in ("/api/invoices/", "/api/payments/", "/api/finance/ledger/"):
            self.assertEqual(self.api.get(endpoint).status_code, 200)

        # Finance can prepare financial records, but issuing an invoice remains a Chairman decision.
        self.assertEqual(
            self.api.post("/api/invoices/999999/issue/", {}, format="json").status_code, 403
        )

    def test_nonstaff_finance_group_member_cannot_access_financial_records(self):
        from django.contrib.auth.models import Group
        user = get_user_model().objects.create_user(
            username="nonstaff-finance", password="finance-group-test-password"
        )
        group, _ = Group.objects.get_or_create(name="Finance Officer")
        user.groups.add(group)
        self.api.force_authenticate(user=user)
        self.assertEqual(self.api.get("/api/payments/").status_code, 403)


class ProjectAndTaskTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_superuser(
            username="project-chairman", email="projects@example.test", password="test-only-password"
        )
        self.api = APIClient()
        self.api.force_authenticate(user=self.admin)

    def test_staff_can_create_project_and_task(self):
        project_response = self.api.post(
            "/api/projects/",
            {
                "name": "School ERP Implementation",
                "client_name": "Demo School",
                "description": "Implement the school management platform.",
                "status": "planning",
            },
            format="json",
        )
        self.assertEqual(project_response.status_code, 201)
        project_id = project_response.data["id"]
        self.assertEqual(project_response.data["created_by_username"], "project-chairman")

        task_response = self.api.post(
            "/api/tasks/",
            {
                "project": project_id,
                "title": "Gather school requirements",
                "description": "Document academic and finance workflows.",
                "status": "todo",
                "priority": "high",
            },
            format="json",
        )
        self.assertEqual(task_response.status_code, 201)
        self.assertEqual(task_response.data["project_name"], "School ERP Implementation")
        self.assertEqual(Task.objects.count(), 1)

    def test_tasks_can_be_filtered_by_project(self):
        project_one = Project.objects.create(name="Project One", created_by=self.admin)
        project_two = Project.objects.create(name="Project Two", created_by=self.admin)
        Task.objects.create(project=project_one, title="Task One", created_by=self.admin)
        Task.objects.create(project=project_two, title="Task Two", created_by=self.admin)

        response = self.api.get(f"/api/tasks/?project={project_one.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title"], "Task One")

    def test_inactive_agent_cannot_be_assigned_to_task(self):
        department = Department.objects.create(name="Project Test Department", slug="project-test-department")
        agent = Agent.objects.create(
            name="Draft Agent",
            slug="draft-agent",
            department=department,
            role="Developer",
            status=Agent.Status.DRAFT,
        )
        project = Project.objects.create(name="Agent Assignment Project", created_by=self.admin)
        response = self.api.post(
            "/api/tasks/",
            {
                "project": project.id,
                "title": "Build login page",
                "assigned_agent": agent.id,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Only active agents", str(response.data))


class AgentExecutionApiTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_superuser(
            username="execution-chairman", email="execution@example.test", password="test-only-password"
        )
        self.api = APIClient()
        self.api.force_authenticate(user=self.admin)
        self.department = Department.objects.create(name="Execution Test", slug="execution-test")
        self.agent = Agent.objects.create(
            name="Execution Test Agent",
            slug="execution-test-agent",
            department=self.department,
            role="Analyst",
            status=Agent.Status.ACTIVE,
            autonomy_level=Agent.AutonomyLevel.STANDARD,
        )
        self.project = Project.objects.create(name="Execution Project", created_by=self.admin)
        self.task = Task.objects.create(
            project=self.project,
            title="Analyze requirements",
            assigned_agent=self.agent,
            created_by=self.admin,
        )

    @patch("core.tasks.execute_agent_task.delay")
    def test_active_agent_execution_is_queued(self, enqueue):
        response = self.api.post(
            "/api/executions/",
            {"task": self.task.id, "input_prompt": "Analyze the task and propose a plan."},
            format="json",
        )
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["status"], AgentExecution.Status.QUEUED)
        enqueue.assert_called_once()

    @patch("core.tasks.execute_agent_task.delay")
    def test_approval_required_agent_waits_until_chairman_approves(self, enqueue):
        self.agent.autonomy_level = Agent.AutonomyLevel.APPROVAL_REQUIRED
        self.agent.save(update_fields=["autonomy_level"])
        response = self.api.post(
            "/api/executions/",
            {"task": self.task.id, "input_prompt": "Prepare a deployment plan."},
            format="json",
        )
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data["status"], AgentExecution.Status.AWAITING_APPROVAL)
        enqueue.assert_not_called()

        approval = self.api.post(f"/api/executions/{response.data['id']}/approve/", {}, format="json")
        self.assertEqual(approval.status_code, 202)
        self.assertEqual(approval.data["status"], AgentExecution.Status.QUEUED)
        enqueue.assert_called_once()

    def test_chairman_can_reject_an_execution_waiting_for_approval(self):
        execution = AgentExecution.objects.create(
            task=self.task,
            agent=self.agent,
            requested_by=self.admin,
            input_prompt="Prepare a deployment plan.",
            status=AgentExecution.Status.AWAITING_APPROVAL,
        )
        response = self.api.post(f"/api/executions/{execution.id}/reject/", {}, format="json")
        execution.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], AgentExecution.Status.CANCELLED)
        self.assertEqual(execution.error_message, "Rejected by Chairman.")
        self.assertIsNotNone(execution.finished_at)

    def test_reject_is_not_allowed_after_an_execution_leaves_approval_queue(self):
        execution = AgentExecution.objects.create(
            task=self.task,
            agent=self.agent,
            requested_by=self.admin,
            input_prompt="Prepare a deployment plan.",
            status=AgentExecution.Status.QUEUED,
        )
        response = self.api.post(f"/api/executions/{execution.id}/reject/", {}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_unassigned_task_cannot_be_executed(self):
        self.task.assigned_agent = None
        self.task.save(update_fields=["assigned_agent"])
        response = self.api.post(
            "/api/executions/",
            {"task": self.task.id, "input_prompt": "Do the work."},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    @patch("core.tasks.generate_agent_response", return_value=("Requirements analysis complete.", "test-model", "Test Provider", {"prompt_tokens": 100, "completion_tokens": 40, "total_tokens": 140, "usage_reported": True, "estimated_cost_usd": "0.00010000", "latency_ms": 250, "routing_reason": "Test route"}))
    def test_worker_saves_agent_output_and_moves_task_to_review(self, generate):
        execution = AgentExecution.objects.create(
            task=self.task,
            agent=self.agent,
            requested_by=self.admin,
            input_prompt="Analyze the task.",
        )
        from .tasks import execute_agent_task
        result = execute_agent_task.run(execution.id)
        execution.refresh_from_db()
        self.task.refresh_from_db()
        self.assertEqual(result, AgentExecution.Status.SUCCEEDED)
        self.assertEqual(execution.output_text, "Requirements analysis complete.")
        self.assertEqual(execution.model, "test-model")
        self.assertEqual(execution.provider, "Test Provider")
        self.assertEqual(execution.prompt_tokens, 100)
        self.assertEqual(execution.completion_tokens, 40)
        self.assertEqual(execution.total_tokens, 140)
        self.assertTrue(execution.usage_reported)
        self.assertEqual(str(execution.estimated_cost_usd), "0.00010000")
        self.assertEqual(execution.latency_ms, 250)
        self.assertEqual(execution.routing_reason, "Test route")
        self.assertEqual(self.task.status, Task.Status.IN_REVIEW)
        generate.assert_called_once()


    @patch("core.tasks.generate_agent_response")
    def test_duplicate_delivery_does_not_restart_a_running_execution(self, generate):
        execution = AgentExecution.objects.create(
            task=self.task,
            agent=self.agent,
            requested_by=self.admin,
            input_prompt="Analyze the task.",
            status=AgentExecution.Status.RUNNING,
            attempts=1,
        )
        from .tasks import execute_agent_task
        result = execute_agent_task.run(execution.id)

        execution.refresh_from_db()
        self.assertEqual(result, AgentExecution.Status.RUNNING)
        self.assertEqual(execution.status, AgentExecution.Status.RUNNING)
        self.assertEqual(execution.attempts, 1)
        generate.assert_not_called()


class AIModelManagementTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="model-chairman", email="models@example.test", password="test-only-password"
        )
        self.api = APIClient()
        self.api.force_authenticate(user=self.admin)
        self.encryption_key = Fernet.generate_key().decode()
        self.key_patch = patch.dict(os.environ, {"AI_ENCRYPTION_KEY": self.encryption_key})
        self.key_patch.start()
        self.addCleanup(self.key_patch.stop)

    def test_provider_api_key_is_encrypted_and_never_returned(self):
        response = self.api.post(
            "/api/ai-providers/",
            {
                "name": "OpenAI",
                "base_url": "https://api.openai.com/v1",
                "api_key": "sk-test-secret-value",
                "is_active": True,
                "is_default": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("api_key", response.data)
        self.assertNotIn("sk-test-secret-value", str(response.data))
        provider = AIProvider.objects.get(pk=response.data["id"])
        self.assertNotEqual(provider.api_key_encrypted, "sk-test-secret-value")
        self.assertEqual(decrypt_api_key(provider.api_key_encrypted), "sk-test-secret-value")
        self.assertEqual(response.data["masked_key"], "••••••••alue")

    def test_staff_can_create_model_and_set_default(self):
        provider = AIProvider.objects.create(
            name="Test Provider", slug="test-provider", base_url="https://example.com/v1", is_active=True
        )
        response = self.api.post(
            "/api/ai-models/",
            {
                "provider": provider.id,
                "model_id": "test-chat-model",
                "display_name": "Test Chat Model",
                "capabilities": ["text", "reasoning"],
                "context_window": 32000,
                "input_cost_per_million": "0.150000",
                "output_cost_per_million": "0.600000",
                "is_enabled": True,
                "is_default": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(AIModel.objects.get(pk=response.data["id"]).is_default)

    @patch("core.services.ai_provider.test_provider_connection", return_value=[{"id": "model-a", "owned_by": "provider"}])
    def test_provider_connection_test_returns_discovered_models(self, test_connection):
        provider = AIProvider.objects.create(
            name="Test Provider", slug="test-provider-connect", base_url="https://example.com/v1",
            api_key_encrypted="encrypted-placeholder", is_active=True,
        )
        response = self.api.post(f"/api/ai-providers/{provider.id}/test/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["ok"])
        self.assertEqual(response.data["models"][0]["id"], "model-a")
        test_connection.assert_called_once_with(provider)

    def test_anonymous_users_cannot_manage_providers(self):
        self.api.force_authenticate(user=None)
        response = self.api.get("/api/ai-providers/")
        self.assertIn(response.status_code, (401, 403))


    @patch("core.services.ai_provider._request_json", return_value={"choices": [{"message": {"content": "Configured model response"}}]})
    def test_agent_execution_uses_default_database_provider_and_model(self, request_json):
        provider = AIProvider.objects.create(
            name="Configured Provider",
            slug="configured-provider",
            base_url="https://api.example.test/v1",
            api_key_encrypted=encrypt_api_key("configured-secret"),
            is_active=True,
            is_default=True,
        )
        AIModel.objects.create(
            provider=provider,
            model_id="configured-chat-model",
            display_name="Configured Chat",
            is_enabled=True,
            is_default=True,
        )
        from .services.ai_provider import generate_agent_response
        policy = BudgetPolicy.current()
        policy.enabled = False
        policy.save(update_fields=["enabled", "updated_at"])
        result = generate_agent_response(system_prompt="System", user_prompt="Hello")
        self.assertEqual(result[:3], ("Configured model response", "configured-chat-model", "Configured Provider"))
        self.assertIsNone(result[3]["estimated_cost_usd"])
        self.assertEqual(request_json.call_args.args[0], "https://api.example.test/v1/chat/completions")


class AIUsageAndRoutingTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username="usage-chairman", email="usage@example.test", password="test-only-password"
        )
        self.api = APIClient()
        self.api.force_authenticate(user=self.admin)
        self.encryption_key = Fernet.generate_key().decode()
        self.key_patch = patch.dict(os.environ, {"AI_ENCRYPTION_KEY": self.encryption_key})
        self.key_patch.start()
        self.addCleanup(self.key_patch.stop)
        self.department = Department.objects.create(name="Usage Software", slug="usage-software")
        self.agent = Agent.objects.create(
            name="Software Developer", slug="usage-software-developer",
            department=self.department, role="Software Developer",
            status=Agent.Status.ACTIVE, model_policy=Agent.ModelPolicy.SMART,
        )
        self.project = Project.objects.create(name="Usage Project", created_by=self.admin)
        self.task = Task.objects.create(
            project=self.project, title="Implement Django API endpoint",
            description="Write and test backend code.", assigned_agent=self.agent,
            created_by=self.admin,
        )

    def make_provider(self, name, slug, default=False):
        return AIProvider.objects.create(
            name=name, slug=slug, base_url=f"https://{slug}.example.test/v1",
            api_key_encrypted=encrypt_api_key(f"secret-{slug}"), is_active=True, is_default=default,
        )

    def make_reserved_execution(self):
        execution = AgentExecution.objects.create(
            task=self.task, agent=self.agent, requested_by=self.admin,
            input_prompt="Direct model routing test.",
        )
        from .services.budget_controls import reserve_execution_budget
        reserve_execution_budget(execution)
        return execution

    def test_smart_router_prefers_free_model_and_records_usage(self):
        paid_provider = self.make_provider("Paid Provider", "paid-provider", default=True)
        free_provider = self.make_provider("Free Provider", "free-provider")
        AIModel.objects.create(
            provider=paid_provider, model_id="paid-coder", display_name="Paid Coder",
            capabilities=["text", "coding", "reasoning"], pricing_status=AIModel.PricingStatus.PAID,
            input_cost_per_million="1.000000", output_cost_per_million="2.000000", is_default=True,
        )
        AIModel.objects.create(
            provider=free_provider, model_id="free-coder", display_name="Free Coder",
            capabilities=["text", "coding", "reasoning"], pricing_status=AIModel.PricingStatus.FREE,
        )
        response_payload = {
            "choices": [{"message": {"content": "Implemented the endpoint plan."}}],
            "usage": {"prompt_tokens": 120, "completion_tokens": 80, "total_tokens": 200},
        }
        with patch("core.services.ai_provider._request_json", return_value=response_payload) as request:
            from .services.ai_provider import generate_agent_response
            result = generate_agent_response(
                system_prompt="You are a developer.", user_prompt="Build this API.",
                agent=self.agent, task=self.task, execution=self.make_reserved_execution(),
            )
        self.assertEqual(result[1], "free-coder")
        self.assertEqual(result[2], "Free Provider")
        self.assertEqual(result[3]["total_tokens"], 200)
        self.assertEqual(result[3]["estimated_cost_usd"], 0)
        self.assertIn("coding", result[3]["routing_reason"])
        self.assertIn("free-provider.example.test", request.call_args.args[0])

    def test_smart_router_falls_back_after_provider_rate_limit(self):
        first = self.make_provider("First Free", "first-free", default=True)
        second = self.make_provider("Second Free", "second-free")
        AIModel.objects.create(
            provider=first, model_id="free-first", capabilities=["text", "coding"],
            pricing_status=AIModel.PricingStatus.FREE,
        )
        AIModel.objects.create(
            provider=second, model_id="free-second", capabilities=["text", "coding"],
            pricing_status=AIModel.PricingStatus.FREE,
        )
        from .services.ai_provider import AIProviderError, generate_agent_response
        payload = {
            "choices": [{"message": {"content": "Fallback worked."}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        }
        with patch("core.services.ai_provider._request_json", side_effect=[AIProviderError("Rate limited"), payload]) as request:
            result = generate_agent_response(
                system_prompt="System", user_prompt="Build code", agent=self.agent, task=self.task,
                execution=self.make_reserved_execution(),
            )
        self.assertEqual(result[1], "free-second")
        self.assertIn("Automatic fallback", result[3]["routing_reason"])
        self.assertEqual(request.call_count, 2)

    def test_real_provider_router_and_worker_complete_execution_end_to_end(self):
        provider = self.make_provider("Integrated Provider", "integrated-provider", default=True)
        AIModel.objects.create(
            provider=provider,
            model_id="integrated-free-model",
            capabilities=["text", "coding", "reasoning"],
            pricing_status=AIModel.PricingStatus.FREE,
        )
        execution = AgentExecution.objects.create(
            task=self.task,
            agent=self.agent,
            requested_by=self.admin,
            input_prompt="Implement and explain a small Django API endpoint.",
        )
        response_payload = {
            "choices": [{"message": {"content": "The endpoint implementation plan is ready."}}],
            "usage": {"prompt_tokens": 75, "completion_tokens": 45, "total_tokens": 120},
        }
        with patch("core.services.ai_provider._request_json", return_value=response_payload) as request:
            from .tasks import execute_agent_task
            result = execute_agent_task.run(execution.id)

        execution.refresh_from_db()
        self.task.refresh_from_db()
        self.assertEqual(result, AgentExecution.Status.SUCCEEDED)
        self.assertEqual(execution.output_text, "The endpoint implementation plan is ready.")
        self.assertEqual(execution.provider, "Integrated Provider")
        self.assertEqual(execution.model, "integrated-free-model")
        self.assertEqual(execution.total_tokens, 120)
        self.assertTrue(execution.usage_reported)
        self.assertEqual(execution.estimated_cost_usd, Decimal("0"))
        self.assertEqual(execution.attempts, 1)
        self.assertEqual(self.task.status, Task.Status.IN_REVIEW)
        self.assertEqual(request.call_count, 1)
        self.assertEqual(
            request.call_args.args[0],
            "https://integrated-provider.example.test/v1/chat/completions",
        )

    def test_worker_marks_execution_failed_when_all_provider_routes_fail(self):
        provider = self.make_provider("Unavailable Provider", "unavailable-provider", default=True)
        AIModel.objects.create(
            provider=provider,
            model_id="unavailable-model",
            capabilities=["text", "coding", "reasoning"],
            pricing_status=AIModel.PricingStatus.FREE,
        )
        execution = AgentExecution.objects.create(
            task=self.task,
            agent=self.agent,
            requested_by=self.admin,
            input_prompt="Implement the requested endpoint.",
        )
        from .services.ai_provider import AIProviderError
        with patch(
            "core.services.ai_provider._request_json",
            side_effect=AIProviderError("Provider temporarily unavailable"),
        ) as request:
            from .tasks import execute_agent_task
            result = execute_agent_task.run(execution.id)

        execution.refresh_from_db()
        self.task.refresh_from_db()
        self.assertEqual(result, AgentExecution.Status.FAILED)
        self.assertIn("All eligible AI model routes failed", execution.error_message)
        self.assertEqual(execution.attempts, 1)
        self.assertIsNotNone(execution.finished_at)
        self.assertEqual(self.task.status, Task.Status.BACKLOG)
        self.assertEqual(request.call_count, 1)

    def test_paid_model_cost_is_calculated_from_reported_tokens(self):
        provider = self.make_provider("Paid Metered Provider", "paid-metered-provider", default=True)
        model = AIModel.objects.create(
            provider=provider, model_id="metered-model", capabilities=["text", "coding"],
            pricing_status=AIModel.PricingStatus.PAID,
            input_cost_per_million="1.000000", output_cost_per_million="2.000000",
        )
        from .services.ai_provider import _usage_details
        details = _usage_details(
            {"usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}},
            model, 200, "test",
        )
        self.assertEqual(details["estimated_cost_usd"], Decimal("0.000200"))

    def test_unknown_pricing_is_not_reported_as_free(self):
        provider = self.make_provider("Unknown Provider", "unknown-provider", default=True)
        model = AIModel.objects.create(
            provider=provider, model_id="unknown-model", capabilities=["text", "coding"],
            pricing_status=AIModel.PricingStatus.UNKNOWN,
        )
        from .services.ai_provider import _usage_details
        details = _usage_details(
            {"usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}},
            model, 100, "test",
        )
        self.assertIsNone(details["estimated_cost_usd"])

    def test_usage_summary_reports_tokens_and_unknown_costs(self):
        execution = AgentExecution.objects.create(
            task=self.task, agent=self.agent, requested_by=self.admin,
            input_prompt="Test", status=AgentExecution.Status.SUCCEEDED,
            provider="Free Provider", model="free-coder",
            prompt_tokens=120, completion_tokens=80, total_tokens=200,
            usage_reported=True, estimated_cost_usd="0.00000000", latency_ms=250,
        )
        response = self.api.get("/api/usage/summary/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["totals"]["total_tokens"], 200)
        self.assertEqual(response.data["totals"]["executions"], 1)
        self.assertEqual(response.data["totals"]["estimated_cost_usd"], "0E-8")
        self.assertEqual(response.data["by_model"][0]["model"], "free-coder")


class AIBudgetControlTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin = user_model.objects.create_superuser(
            username="budget-chairman", email="budget@example.test", password="test-only-password"
        )
        self.department = Department.objects.create(name="Budget Department", slug="budget-department")
        self.agent = Agent.objects.create(
            name="Budget Agent", slug="budget-agent", department=self.department,
            role="Analyst", status=Agent.Status.ACTIVE,
        )
        self.project = Project.objects.create(name="Budget Project", created_by=self.admin)
        self.task = Task.objects.create(
            project=self.project, title="Budget test task", assigned_agent=self.agent,
            created_by=self.admin,
        )
        self.policy = BudgetPolicy.current()
        self.policy.monthly_budget_usd = Decimal("0.75")
        self.policy.execution_reserve_usd = Decimal("0.50")
        self.policy.enabled = True
        self.policy.save()

    def make_execution(self, title):
        task = Task.objects.create(
            project=self.project, title=title, assigned_agent=self.agent, created_by=self.admin,
        )
        return AgentExecution.objects.create(
            task=task, agent=self.agent, requested_by=self.admin, input_prompt="Run budget test.",
        )

    def test_reservation_blocks_execution_that_would_exceed_company_budget(self):
        from .services.budget_controls import BudgetLimitExceeded, reserve_execution_budget

        first = self.make_execution("First budget task")
        second = self.make_execution("Second budget task")
        reserve_execution_budget(first)
        with self.assertRaises(BudgetLimitExceeded):
            reserve_execution_budget(second)
        self.assertEqual(BudgetReservation.objects.filter(status=BudgetReservation.Status.ACTIVE).count(), 1)

    def test_project_budget_is_enforced(self):
        from .services.budget_controls import BudgetLimitExceeded, reserve_execution_budget

        self.project.monthly_budget_usd = Decimal("0.25")
        self.project.save(update_fields=["monthly_budget_usd"])
        with self.assertRaises(BudgetLimitExceeded):
            reserve_execution_budget(self.make_execution("Project capped task"))

    def test_unknown_provider_cost_remains_reserved_until_reconciled(self):
        from .services.budget_controls import BudgetLimitExceeded, reserve_execution_budget, settle_execution_budget

        execution = self.make_execution("Unknown cost task")
        reserve_execution_budget(execution)
        settle_execution_budget(execution, succeeded=True)
        reservation = BudgetReservation.objects.get(execution=execution)
        self.assertEqual(reservation.status, BudgetReservation.Status.UNKNOWN)
        with self.assertRaises(BudgetLimitExceeded):
            reserve_execution_budget(self.make_execution("Next task"))

    def test_known_cost_settlement_reconciles_reserved_amount(self):
        from .services.budget_controls import reserve_execution_budget, settle_execution_budget, budget_snapshot

        execution = self.make_execution("Known cost task")
        reserve_execution_budget(execution)
        execution.estimated_cost_usd = Decimal("0.12")
        settle_execution_budget(execution, succeeded=True)
        reservation = BudgetReservation.objects.get(execution=execution)
        self.assertEqual(reservation.status, BudgetReservation.Status.SETTLED)
        self.assertEqual(reservation.actual_cost_usd, Decimal("0.12"))
        snapshot = budget_snapshot()
        self.assertEqual(Decimal(snapshot["month_to_date_usd"]), Decimal("0.12"))

    def test_failed_execution_releases_reservation(self):
        from .services.budget_controls import reserve_execution_budget, settle_execution_budget, budget_snapshot

        execution = self.make_execution("Failed task")
        reserve_execution_budget(execution)
        settle_execution_budget(execution, succeeded=False)
        reservation = BudgetReservation.objects.get(execution=execution)
        self.assertEqual(reservation.status, BudgetReservation.Status.RELEASED)
        self.assertEqual(Decimal(budget_snapshot()["month_to_date_usd"]), Decimal("0"))

    def test_failed_execution_with_possible_provider_usage_keeps_cost_reserved(self):
        from .services.budget_controls import reserve_execution_budget, settle_execution_budget

        execution = self.make_execution("Provider failed after request")
        reserve_execution_budget(execution)
        reservation = BudgetReservation.objects.get(execution=execution)
        reservation.estimated_usage_usd = Decimal("0.10")
        reservation.save(update_fields=["estimated_usage_usd"])
        settle_execution_budget(execution, succeeded=False)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, BudgetReservation.Status.UNKNOWN)

    def test_chairman_can_read_and_update_budget_policy(self):
        api = APIClient()
        api.force_authenticate(user=self.admin)
        response = api.get("/api/budget/policy/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["policy"]["monthly_budget_usd"], "0.75")
        updated = api.patch("/api/budget/policy/", {"monthly_budget_usd": "2.00"}, format="json")
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["policy"]["monthly_budget_usd"], "2.00")

    def test_chairman_can_reconcile_unknown_provider_cost(self):
        from .services.budget_controls import reserve_execution_budget, settle_execution_budget

        execution = self.make_execution("Reconcile provider bill")
        reserve_execution_budget(execution)
        settle_execution_budget(execution, succeeded=True)
        reservation = BudgetReservation.objects.get(execution=execution)
        self.assertEqual(reservation.status, BudgetReservation.Status.UNKNOWN)

        api = APIClient()
        api.force_authenticate(user=self.admin)
        response = api.post(
            f"/api/budget/reservations/{reservation.id}/reconcile/",
            {"actual_cost_usd": "0.18", "note": "Provider invoice checked"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, BudgetReservation.Status.SETTLED)
        self.assertEqual(reservation.actual_cost_usd, Decimal("0.18"))
        self.assertTrue(execution.events.filter(event_type="budget_reconciled").exists())

    def test_budget_policy_rejects_reserve_above_monthly_cap(self):
        api = APIClient()
        api.force_authenticate(user=self.admin)
        response = api.patch(
            "/api/budget/policy/",
            {"monthly_budget_usd": "0.10", "execution_reserve_usd": "0.50"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)


    def test_paid_model_call_is_preflighted_against_execution_reserve(self):
        from types import SimpleNamespace
        from .services.budget_controls import BudgetLimitExceeded, authorize_model_request, reserve_execution_budget

        execution = self.make_execution("Priced model task")
        reserve_execution_budget(execution)
        model = SimpleNamespace(
            pricing_status="paid",
            input_cost_per_million=Decimal("1"),
            output_cost_per_million=Decimal("10"),
        )
        self.assertEqual(authorize_model_request(execution, model, "system " * 30, "prompt " * 30), 1000)
        expensive = SimpleNamespace(
            pricing_status="paid",
            input_cost_per_million=Decimal("1"),
            output_cost_per_million=Decimal("1000"),
        )
        with self.assertRaises(BudgetLimitExceeded):
            authorize_model_request(execution, expensive, "system " * 30, "prompt " * 30)

    def test_unknown_pricing_is_blocked_by_default(self):
        from types import SimpleNamespace
        from .services.budget_controls import BudgetLimitExceeded, authorize_model_request, reserve_execution_budget

        execution = self.make_execution("Unpriced model task")
        reserve_execution_budget(execution)
        model = SimpleNamespace(
            pricing_status="unknown",
            input_cost_per_million=Decimal("0"),
            output_cost_per_million=Decimal("0"),
        )
        with self.assertRaises(BudgetLimitExceeded):
            authorize_model_request(execution, model, "system", "prompt")

    def test_free_model_is_allowed_with_zero_estimated_cost(self):
        from types import SimpleNamespace
        from .services.budget_controls import authorize_model_request, reserve_execution_budget

        execution = self.make_execution("Free model task")
        reserve_execution_budget(execution)
        model = SimpleNamespace(
            pricing_status="free",
            input_cost_per_million=Decimal("0"),
            output_cost_per_million=Decimal("0"),
        )
        self.assertEqual(authorize_model_request(execution, model, "system", "prompt"), 1000)
        reservation = BudgetReservation.objects.get(execution=execution)
        self.assertEqual(reservation.estimated_usage_usd, Decimal("0"))


class ClientPortalIsolationTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff = user_model.objects.create_superuser(
            username="portal-staff", email="portal-staff@example.test", password="staff-test-password"
        )
        self.client_user = user_model.objects.create_user(
            username="portal-client", email="portal-client@example.test", password="client-test-password"
        )
        self.other_user = user_model.objects.create_user(
            username="other-client", email="other-client@example.test", password="other-test-password"
        )
        self.account = ClientAccount.objects.create(name="Portal Client", created_by=self.staff)
        self.other_account = ClientAccount.objects.create(name="Different Client", created_by=self.staff)
        ClientMembership.objects.create(client=self.account, user=self.client_user, role=ClientMembership.Role.ADMIN)
        ClientMembership.objects.create(client=self.other_account, user=self.other_user)
        self.project = Project.objects.create(
            name="Client Project", client_account=self.account, created_by=self.staff,
        )
        self.other_project = Project.objects.create(
            name="Other Client Project", client_account=self.other_account, created_by=self.staff,
        )
        self.ticket = SupportTicket.objects.create(
            client=self.account, project=self.project, subject="Portal login issue",
            description="Cannot sign in.", created_by=self.client_user,
        )
        self.other_ticket = SupportTicket.objects.create(
            client=self.other_account, project=self.other_project, subject="Other account issue",
            description="Separate account.", created_by=self.other_user,
        )
        self.api = APIClient()
        self.api.force_authenticate(user=self.client_user)

    def test_client_only_sees_projects_and_tickets_for_its_membership(self):
        projects = self.api.get("/api/portal/projects/")
        tickets = self.api.get("/api/portal/tickets/")
        self.assertEqual(projects.status_code, 200)
        self.assertEqual([row["id"] for row in projects.data], [self.project.id])
        self.assertEqual(tickets.status_code, 200)
        self.assertEqual([row["id"] for row in tickets.data], [self.ticket.id])

    def test_client_cannot_create_ticket_for_another_client(self):
        response = self.api.post(
            "/api/portal/tickets/",
            {
                "client": self.other_account.id,
                "project": self.other_project.id,
                "subject": "Cross-tenant attempt",
                "description": "This should be denied.",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_client_cannot_read_another_clients_ticket_messages(self):
        response = self.api.get(f"/api/portal/tickets/{self.other_ticket.id}/messages/")
        self.assertEqual(response.status_code, 404)

    def test_client_portal_hides_internal_notes_and_allows_public_replies(self):
        TicketMessage.objects.create(
            ticket=self.ticket, author=self.staff, body="Internal triage note.", is_internal=True,
        )
        TicketMessage.objects.create(
            ticket=self.ticket, author=self.staff, body="We are investigating.", is_internal=False,
        )
        response = self.api.get(f"/api/portal/tickets/{self.ticket.id}/messages/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["body"], "We are investigating.")
        reply = self.api.post(
            f"/api/portal/tickets/{self.ticket.id}/messages/",
            {"body": "Thank you for the update.", "is_internal": True},
            format="json",
        )
        self.assertEqual(reply.status_code, 201)
        self.assertFalse(reply.data["is_internal"])

    def test_client_cannot_access_staff_crm_project_or_support_apis(self):
        for endpoint in ("/api/clients/", "/api/client-memberships/", "/api/crm/leads/",
                         "/api/projects/", "/api/support/tickets/"):
            response = self.api.get(endpoint)
            self.assertIn(response.status_code, (401, 403), endpoint)

    def test_inactive_membership_cannot_access_portal(self):
        membership = ClientMembership.objects.get(client=self.account, user=self.client_user)
        membership.is_active = False
        membership.save(update_fields=["is_active"])
        response = self.api.get("/api/portal/me/")
        self.assertEqual(response.status_code, 403)


class CRMLeadWorkflowTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff = user_model.objects.create_superuser(
            username="crm-staff", email="crm@example.test", password="crm-test-password"
        )
        self.api = APIClient()
        self.api.force_authenticate(user=self.staff)

    def test_staff_can_create_and_convert_won_lead_to_client_account(self):
        response = self.api.post(
            "/api/crm/leads/",
            {
                "company_name": "New Client Company",
                "contact_name": "Jane Contact",
                "email": "jane@example.test",
                "stage": "won",
                "estimated_value_usd": "1200.00",
                "probability": 100,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        lead_id = response.data["id"]
        converted = self.api.post(f"/api/crm/leads/{lead_id}/convert/", {}, format="json")
        self.assertEqual(converted.status_code, 201)
        self.assertEqual(converted.data["client"]["name"], "New Client Company")
        self.assertEqual(CRMLead.objects.get(pk=lead_id).converted_client.name, "New Client Company")

    def test_non_won_lead_cannot_be_converted(self):
        response = self.api.post(
            "/api/crm/leads/",
            {"company_name": "Potential Client", "stage": "qualified"},
            format="json",
        )
        converted = self.api.post(f"/api/crm/leads/{response.data['id']}/convert/", {}, format="json")
        self.assertEqual(converted.status_code, 400)


class BillingAndSubscriptionTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff = user_model.objects.create_superuser(
            username="billing-staff", email="billing@example.test", password="billing-test-password"
        )
        self.client_user = user_model.objects.create_user(
            username="billing-client", password="billing-client-password"
        )
        self.client_account = ClientAccount.objects.create(name="Billing Client", created_by=self.staff)
        ClientMembership.objects.create(client=self.client_account, user=self.client_user)
        self.plan = ServicePlan.objects.create(
            name="Business Monthly", billing_interval=ServicePlan.Interval.MONTHLY,
            price_usd=Decimal("50.00"),
        )
        self.api = APIClient()
        self.api.force_authenticate(user=self.staff)

    def make_subscription(self, *, end_offset_days=20, grace=7, status=ClientSubscription.Status.ACTIVE):
        now = timezone.now()
        return ClientSubscription.objects.create(
            client=self.client_account, plan=self.plan, status=status,
            starts_at=now - timedelta(days=10),
            current_period_start=now - timedelta(days=10),
            current_period_end=now + timedelta(days=end_offset_days),
            grace_period_days=grace, created_by=self.staff,
        )

    def make_invoice(self, *, subscription=None, total=Decimal("50.00"), due_date=None):
        invoice = Invoice.objects.create(
            client=self.client_account, subscription=subscription,
            status=Invoice.Status.ISSUED, issue_date=timezone.localdate(),
            due_date=due_date or timezone.localdate() + timedelta(days=7),
            subtotal=total, total_amount=total, created_by=self.staff,
        )
        InvoiceLine.objects.create(
            invoice=invoice, description="Monthly service", quantity=1, unit_price=total,
        )
        return invoice

    def test_portal_entitlement_respects_subscription_grace_period(self):
        from .services.billing import client_portal_entitled
        subscription = self.make_subscription(end_offset_days=-3, grace=7)
        self.assertTrue(client_portal_entitled(self.client_account))
        subscription.current_period_end = timezone.now() - timedelta(days=9)
        subscription.save(update_fields=["current_period_end"])
        self.assertFalse(client_portal_entitled(self.client_account))

    def test_suspended_or_cancelled_subscription_does_not_grant_portal_access(self):
        from .services.billing import client_portal_entitled
        self.make_subscription(status=ClientSubscription.Status.SUSPENDED)
        self.assertFalse(client_portal_entitled(self.client_account))

    def test_billing_sync_marks_past_due_and_suspended_subscriptions(self):
        from .services.billing import refresh_subscription_statuses
        past_due = self.make_subscription(end_offset_days=-2, grace=7)
        suspended = ClientSubscription.objects.create(
            client=self.client_account, plan=self.plan, status=ClientSubscription.Status.ACTIVE,
            starts_at=timezone.now() - timedelta(days=30),
            current_period_start=timezone.now() - timedelta(days=30),
            current_period_end=timezone.now() - timedelta(days=9),
            grace_period_days=7, created_by=self.staff,
        )
        invoice = self.make_invoice(due_date=timezone.localdate() - timedelta(days=1))
        refresh_subscription_statuses()
        past_due.refresh_from_db()
        suspended.refresh_from_db()
        invoice.refresh_from_db()
        self.assertEqual(past_due.status, ClientSubscription.Status.PAST_DUE)
        self.assertEqual(suspended.status, ClientSubscription.Status.SUSPENDED)
        self.assertEqual(invoice.status, Invoice.Status.OVERDUE)

    def test_confirmed_payment_creates_income_ledger_and_renews_subscription(self):
        subscription = self.make_subscription(end_offset_days=10)
        invoice = self.make_invoice(subscription=subscription)
        payment = Payment.objects.create(
            invoice=invoice, amount=Decimal("50.00"), method=Payment.Method.BANK_TRANSFER,
            reference="BANK-001",
        )
        response = self.api.post(f"/api/payments/{payment.id}/confirm/", {}, format="json")
        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        invoice.refresh_from_db()
        subscription.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.CONFIRMED)
        self.assertEqual(invoice.status, Invoice.Status.PAID)
        self.assertEqual(FinanceLedgerEntry.objects.filter(payment=payment, entry_type="income").count(), 1)
        self.assertGreater(subscription.current_period_end, timezone.now() + timedelta(days=30))
        self.assertEqual(subscription.status, ClientSubscription.Status.ACTIVE)

    def test_payment_confirmation_is_idempotent(self):
        invoice = self.make_invoice()
        payment = Payment.objects.create(invoice=invoice, amount=Decimal("50.00"))
        self.api.post(f"/api/payments/{payment.id}/confirm/", {}, format="json")
        second = self.api.post(f"/api/payments/{payment.id}/confirm/", {}, format="json")
        self.assertEqual(second.status_code, 200)
        self.assertEqual(FinanceLedgerEntry.objects.filter(payment=payment).count(), 1)

    def test_invoice_api_calculates_line_totals_and_issues_invoice(self):
        response = self.api.post(
            "/api/invoices/",
            {
                "client": self.client_account.id,
                "issue_date": timezone.localdate().isoformat(),
                "due_date": (timezone.localdate() + timedelta(days=7)).isoformat(),
                "tax_amount": "2.50",
                "lines": [
                    {"description": "Implementation", "quantity": "2", "unit_price": "25.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["subtotal"], "50.00")
        self.assertEqual(response.data["total_amount"], "52.50")
        self.assertTrue(response.data["number"].startswith("BCL-"))
        issue = self.api.post(f"/api/invoices/{response.data['id']}/issue/", {}, format="json")
        self.assertEqual(issue.status_code, 200)
        self.assertEqual(issue.data["status"], Invoice.Status.ISSUED)

    def test_client_can_see_only_issued_or_paid_invoices_for_its_own_account(self):
        own = self.make_invoice()
        other = ClientAccount.objects.create(name="Other Billing Client", created_by=self.staff)
        other_invoice = Invoice.objects.create(
            client=other, status=Invoice.Status.ISSUED,
            issue_date=timezone.localdate(), due_date=timezone.localdate() + timedelta(days=7),
            subtotal=Decimal("25"), total_amount=Decimal("25"), created_by=self.staff,
        )
        draft = Invoice.objects.create(
            client=self.client_account, status=Invoice.Status.DRAFT,
            issue_date=timezone.localdate(), due_date=timezone.localdate() + timedelta(days=7),
            created_by=self.staff,
        )
        client_api = APIClient()
        client_api.force_authenticate(user=self.client_user)
        response = client_api.get("/api/portal/invoices/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.data], [own.id])
        self.assertNotIn(other_invoice.id, [row["id"] for row in response.data])
        self.assertNotIn(draft.id, [row["id"] for row in response.data])

    def test_suspended_subscription_keeps_billing_access_but_pauses_delivery_portal(self):
        self.make_subscription(status=ClientSubscription.Status.SUSPENDED)
        invoice = self.make_invoice()
        client_api = APIClient()
        response = client_api.post("/api/auth/login/", {"username": "billing-client", "password": "billing-client-password"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["user"]["client_accounts"][0]["has_access"])
        client_api.force_authenticate(user=self.client_user)
        billing = client_api.get("/api/portal/invoices/")
        projects = client_api.get("/api/portal/projects/")
        tickets = client_api.get("/api/portal/tickets/")
        self.assertEqual(billing.status_code, 200)
        self.assertEqual([row["id"] for row in billing.data], [invoice.id])
        self.assertEqual(projects.status_code, 403)
        self.assertEqual(tickets.status_code, 403)


class MarketingCampaignTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff = user_model.objects.create_superuser(
            username="marketing-staff", email="marketing@example.test", password="marketing-test-password"
        )
        self.client_user = user_model.objects.create_user(username="marketing-client", password="marketing-client-password")
        self.account = ClientAccount.objects.create(name="Marketing Client", created_by=self.staff)
        ClientMembership.objects.create(client=self.account, user=self.client_user)
        self.lead = CRMLead.objects.create(
            company_name="Marketing Prospect", email="prospect@example.test", owner=self.staff
        )
        self.api = APIClient()
        self.api.force_authenticate(user=self.staff)

    def test_staff_can_create_campaign_and_select_lead_and_client_recipients(self):
        campaign_response = self.api.post(
            "/api/marketing/campaigns/",
            {
                "name": "Q4 School ERP Outreach",
                "channel": "email",
                "objective": "Book product demonstrations",
                "subject": "Improve school administration",
                "message_body": "A campaign draft, not a sent message.",
                "planned_budget_usd": "100.00",
            },
            format="json",
        )
        self.assertEqual(campaign_response.status_code, 201)
        campaign_id = campaign_response.data["id"]
        lead_recipient = self.api.post(
            "/api/marketing/recipients/",
            {"campaign": campaign_id, "lead": self.lead.id, "status": "selected"},
            format="json",
        )
        client_recipient = self.api.post(
            "/api/marketing/recipients/",
            {"campaign": campaign_id, "client": self.account.id, "status": "selected"},
            format="json",
        )
        self.assertEqual(lead_recipient.status_code, 201)
        self.assertEqual(client_recipient.status_code, 201)
        campaign = self.api.get("/api/marketing/campaigns/")
        self.assertEqual(campaign.data[0]["recipient_count"], 2)

    def test_campaign_recipient_must_reference_exactly_one_target(self):
        campaign = MarketingCampaign.objects.create(name="Audience validation", owner=self.staff)
        no_target = self.api.post(
            "/api/marketing/recipients/", {"campaign": campaign.id}, format="json"
        )
        both_targets = self.api.post(
            "/api/marketing/recipients/",
            {"campaign": campaign.id, "lead": self.lead.id, "client": self.account.id},
            format="json",
        )
        self.assertEqual(no_target.status_code, 400)
        self.assertEqual(both_targets.status_code, 400)

    def test_client_user_cannot_access_campaign_or_recipient_management(self):
        client_api = APIClient()
        client_api.force_authenticate(user=self.client_user)
        self.assertEqual(client_api.get("/api/marketing/campaigns/").status_code, 403)
        self.assertEqual(client_api.get("/api/marketing/recipients/").status_code, 403)


class ProjectManagementTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.staff = user_model.objects.create_superuser(
            username="project-manager", email="pm@example.test", password="pm-test-password"
        )
        self.project = Project.objects.create(name="Delivery Project", created_by=self.staff)
        self.task = Task.objects.create(project=self.project, title="Implement onboarding", created_by=self.staff)
        self.api = APIClient()
        self.api.force_authenticate(user=self.staff)

    def test_milestone_completion_is_timestamped(self):
        response = self.api.post(
            "/api/milestones/",
            {"project": self.project.id, "title": "UAT completed", "status": "completed"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        milestone = ProjectMilestone.objects.get(pk=response.data["id"])
        self.assertIsNotNone(milestone.completed_at)
        reopened = self.api.patch(
            f"/api/milestones/{milestone.id}/", {"status": "in_progress"}, format="json"
        )
        self.assertEqual(reopened.status_code, 200)
        milestone.refresh_from_db()
        self.assertIsNone(milestone.completed_at)

    def test_time_entry_rejects_more_than_24_hours(self):
        response = self.api.post(
            "/api/time-entries/",
            {"task": self.task.id, "entry_date": timezone.localdate().isoformat(), "hours": "25", "description": "Impossible day"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_time_entry_is_attributed_to_authenticated_user(self):
        response = self.api.post(
            "/api/time-entries/",
            {"task": self.task.id, "entry_date": timezone.localdate().isoformat(), "hours": "2.5", "description": "Feature work"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        entry = TimeEntry.objects.get(pk=response.data["id"])
        self.assertEqual(entry.user, self.staff)
        self.assertEqual(entry.task.project, self.project)
