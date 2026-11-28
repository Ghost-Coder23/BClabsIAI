from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from rest_framework.test import APIClient

from .models import Agent, Department, Project, Task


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
