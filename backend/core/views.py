from django.db import connection
from django.db.models import Count
from django.utils import timezone
from django.http import JsonResponse
from rest_framework import permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from .models import Agent, Department, Project, Task
from .serializers import AgentSerializer, DepartmentSerializer, ProjectSerializer, TaskSerializer


@api_view(["GET"])
@permission_classes([permissions.AllowAny])
def health(request):
    database_status = "ok"
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        database_status = "unavailable"
    overall_status = "ok" if database_status == "ok" else "degraded"
    return JsonResponse({"status": overall_status, "service": "bc-labs-ai-api", "database": database_status, "timestamp": timezone.now().isoformat()}, status=200 if overall_status == "ok" else 503)


class AdminWritePermission(permissions.IsAdminUser):
    """Only trusted staff users can configure internal operations."""


class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.annotate(agent_count=Count("agents"))
    serializer_class = DepartmentSerializer
    permission_classes = (AdminWritePermission,)


class AgentViewSet(viewsets.ModelViewSet):
    queryset = Agent.objects.select_related("department").all()
    serializer_class = AgentSerializer
    permission_classes = (AdminWritePermission,)


class ProjectViewSet(viewsets.ModelViewSet):
    queryset = Project.objects.select_related("created_by").annotate(task_count=Count("tasks"))
    serializer_class = ProjectSerializer
    permission_classes = (AdminWritePermission,)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class TaskViewSet(viewsets.ModelViewSet):
    queryset = Task.objects.select_related("project", "assigned_agent", "created_by").all()
    serializer_class = TaskSerializer
    permission_classes = (AdminWritePermission,)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def get_queryset(self):
        queryset = super().get_queryset()
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        return queryset


@api_view(["GET"])
@permission_classes([AdminWritePermission])
def command_summary(request):
    return Response({
        "departments": Department.objects.filter(is_active=True).count(),
        "agents": Agent.objects.count(),
        "active_agents": Agent.objects.filter(status=Agent.Status.ACTIVE).count(),
        "paused_agents": Agent.objects.filter(status=Agent.Status.PAUSED).count(),
        "draft_agents": Agent.objects.filter(status=Agent.Status.DRAFT).count(),
        "projects": Project.objects.exclude(status=Project.Status.ARCHIVED).count(),
        "active_projects": Project.objects.filter(status=Project.Status.ACTIVE).count(),
        "open_tasks": Task.objects.exclude(status__in=[Task.Status.DONE, Task.Status.CANCELLED]).count(),
        "tasks_in_progress": Task.objects.filter(status=Task.Status.IN_PROGRESS).count(),
    })
