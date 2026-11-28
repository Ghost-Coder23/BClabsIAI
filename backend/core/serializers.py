from rest_framework import serializers
from .models import Agent, Department


class DepartmentSerializer(serializers.ModelSerializer):
    agent_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Department
        fields = (
            "id", "name", "slug", "description", "is_active",
            "sort_order", "agent_count", "created_at", "updated_at",
        )
        read_only_fields = ("id", "slug", "created_at", "updated_at")


class AgentSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = Agent
        fields = (
            "id", "name", "slug", "department", "department_name", "role",
            "description", "responsibilities", "allowed_tools", "model_policy",
            "preferred_model", "autonomy_level", "status", "created_at", "updated_at",
        )
        read_only_fields = ("id", "slug", "created_at", "updated_at")
