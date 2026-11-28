from rest_framework import serializers
from .models import Agent, AgentExecution, Department, Project, Task


class DepartmentSerializer(serializers.ModelSerializer):
    agent_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Department
        fields = ("id", "name", "slug", "description", "is_active", "sort_order", "agent_count", "created_at", "updated_at")
        read_only_fields = ("id", "slug", "created_at", "updated_at")


class AgentSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)

    class Meta:
        model = Agent
        fields = ("id", "name", "slug", "department", "department_name", "role", "description", "responsibilities", "allowed_tools", "model_policy", "preferred_model", "autonomy_level", "status", "created_at", "updated_at")
        read_only_fields = ("id", "slug", "created_at", "updated_at")


class ProjectSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(source="created_by.get_username", read_only=True)
    task_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Project
        fields = ("id", "name", "slug", "client_name", "description", "repository_url", "status", "start_date", "target_date", "created_by", "created_by_username", "task_count", "created_at", "updated_at")
        read_only_fields = ("id", "slug", "created_by", "created_by_username", "task_count", "created_at", "updated_at")


class TaskSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    assigned_agent_name = serializers.CharField(source="assigned_agent.name", read_only=True, allow_null=True)
    created_by_username = serializers.CharField(source="created_by.get_username", read_only=True)

    class Meta:
        model = Task
        fields = ("id", "project", "project_name", "title", "description", "status", "priority", "assigned_agent", "assigned_agent_name", "due_date", "created_by", "created_by_username", "started_at", "completed_at", "created_at", "updated_at")
        read_only_fields = ("id", "created_by", "created_by_username", "started_at", "completed_at", "created_at", "updated_at")

    def validate(self, attrs):
        agent = attrs.get("assigned_agent", getattr(self.instance, "assigned_agent", None))
        if agent and agent.status != Agent.Status.ACTIVE:
            raise serializers.ValidationError({"assigned_agent": "Only active agents can be assigned to tasks."})
        return attrs


class AgentExecutionSerializer(serializers.ModelSerializer):
    agent_name = serializers.CharField(source="agent.name", read_only=True)
    task_title = serializers.CharField(source="task.title", read_only=True)
    requested_by_username = serializers.CharField(source="requested_by.get_username", read_only=True)
    approved_by_username = serializers.CharField(source="approved_by.get_username", read_only=True, allow_null=True)

    class Meta:
        model = AgentExecution
        fields = (
            "id", "task", "task_title", "agent", "agent_name", "requested_by",
            "requested_by_username", "approved_by", "approved_by_username", "status",
            "input_prompt", "output_text", "provider", "model", "error_message",
            "attempts", "started_at", "finished_at", "created_at", "updated_at",
        )
        read_only_fields = fields
