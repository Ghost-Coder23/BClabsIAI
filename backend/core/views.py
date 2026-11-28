from django.db import connection
from django.db.models import Count
from django.utils import timezone
from django.http import JsonResponse
from rest_framework import permissions, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from .models import Agent, Department
from .serializers import AgentSerializer, DepartmentSerializer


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
    return JsonResponse(
        {
            "status": overall_status,
            "service": "bc-labs-ai-api",
            "database": database_status,
            "timestamp": timezone.now().isoformat(),
        },
        status=200 if overall_status == "ok" else 503,
    )


class AdminWritePermission(permissions.IsAdminUser):
    """Only trusted staff users can configure the AI workforce."""


class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.annotate(agent_count=Count("agents"))
    serializer_class = DepartmentSerializer
    permission_classes = (AdminWritePermission,)


class AgentViewSet(viewsets.ModelViewSet):
    queryset = Agent.objects.select_related("department").all()
    serializer_class = AgentSerializer
    permission_classes = (AdminWritePermission,)


@api_view(["GET"])
@permission_classes([AdminWritePermission])
def command_summary(request):
    return Response({
        "departments": Department.objects.filter(is_active=True).count(),
        "agents": Agent.objects.count(),
        "active_agents": Agent.objects.filter(status=Agent.Status.ACTIVE).count(),
        "paused_agents": Agent.objects.filter(status=Agent.Status.PAUSED).count(),
        "draft_agents": Agent.objects.filter(status=Agent.Status.DRAFT).count(),
    })
