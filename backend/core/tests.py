from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from rest_framework.test import APIClient

from .models import Agent, Department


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
        Agent.objects.create(
            name="Market Research Agent",
            slug="market-research-agent",
            department=department,
            role="Market Research",
            status=Agent.Status.ACTIVE,
        )
        response = self.client.get("/api/command-summary/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["agents"], 1)
        self.assertEqual(response.data["active_agents"], 1)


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
