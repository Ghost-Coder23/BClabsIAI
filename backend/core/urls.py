from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import AIModelViewSet, AIProviderViewSet, AgentExecutionViewSet, AgentViewSet, DepartmentViewSet, ProjectViewSet, TaskViewSet, command_summary, health

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="department")
router.register("agents", AgentViewSet, basename="agent")
router.register("projects", ProjectViewSet, basename="project")
router.register("tasks", TaskViewSet, basename="task")
router.register("executions", AgentExecutionViewSet, basename="execution")
router.register("ai-providers", AIProviderViewSet, basename="ai-provider")
router.register("ai-models", AIModelViewSet, basename="ai-model")

urlpatterns = [
    path("health/", health, name="api-health"),
    path("command-summary/", command_summary, name="command-summary"),
    path("", include(router.urls)),
]
