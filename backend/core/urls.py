from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import AgentViewSet, DepartmentViewSet, command_summary, health

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="department")
router.register("agents", AgentViewSet, basename="agent")

urlpatterns = [
    path("health/", health, name="api-health"),
    path("command-summary/", command_summary, name="command-summary"),
    path("", include(router.urls)),
]
