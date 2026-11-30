from rest_framework import serializers
from .models import AIModel, AIProvider, Agent, AgentExecution, AgentExecutionEvent, BrowserProfile, BudgetPolicy, BudgetReservation, Department, DevelopmentWorkItem, DevelopmentWorkItemEvent, Project, Task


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
        fields = ("id", "name", "slug", "client_name", "description", "repository_url", "status", "start_date", "target_date", "monthly_budget_usd", "created_by", "created_by_username", "task_count", "created_at", "updated_at")
        read_only_fields = ("id", "slug", "created_by", "created_by_username", "task_count", "created_at", "updated_at")

    def validate_monthly_budget_usd(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Project budget cannot be negative.")
        return value


class BudgetReservationSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    agent_name = serializers.CharField(source="execution.agent.name", read_only=True)
    execution_status = serializers.CharField(source="execution.status", read_only=True)

    class Meta:
        model = BudgetReservation
        fields = ("id", "project", "project_name", "execution", "execution_status", "agent_name",
                  "reserved_amount_usd", "estimated_usage_usd", "actual_cost_usd", "status",
                  "created_at", "settled_at")
        read_only_fields = fields


class BudgetReconciliationSerializer(serializers.Serializer):
    actual_cost_usd = serializers.DecimalField(max_digits=14, decimal_places=8, min_value=0)
    note = serializers.CharField(max_length=500, required=False, allow_blank=True)


class BudgetPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = BudgetPolicy
        fields = ("monthly_budget_usd", "execution_reserve_usd", "max_output_tokens", "block_unpriced_models", "enabled", "updated_at")
        read_only_fields = ("updated_at",)

    def validate(self, attrs):
        monthly = attrs.get("monthly_budget_usd", getattr(self.instance, "monthly_budget_usd", None))
        reserve = attrs.get("execution_reserve_usd", getattr(self.instance, "execution_reserve_usd", None))
        if monthly is not None and monthly < 0:
            raise serializers.ValidationError({"monthly_budget_usd": "Budget cannot be negative."})
        if reserve is not None and reserve < 0:
            raise serializers.ValidationError({"execution_reserve_usd": "Reserve cannot be negative."})
        if monthly is not None and reserve is not None and reserve > monthly:
            raise serializers.ValidationError({"execution_reserve_usd": "Reserve cannot exceed monthly budget."})
        tokens = attrs.get("max_output_tokens", getattr(self.instance, "max_output_tokens", 1000))
        if tokens < 1 or tokens > 16000:
            raise serializers.ValidationError({"max_output_tokens": "Must be between 1 and 16000."})
        return attrs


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
    tool_results = serializers.SerializerMethodField()

    def get_tool_results(self, obj):
        # Evidence files are available only through the authenticated evidence endpoint.
        # Never expose absolute filesystem paths in the execution API response.
        safe_results = []
        for result in obj.tool_results or []:
            if not isinstance(result, dict):
                continue
            safe_result = dict(result)
            evidence_path = safe_result.pop("evidence_path", None)
            if evidence_path:
                safe_result["has_evidence"] = True
            safe_results.append(safe_result)
        return safe_results
    task_title = serializers.CharField(source="task.title", read_only=True)
    requested_by_username = serializers.CharField(source="requested_by.get_username", read_only=True)
    approved_by_username = serializers.CharField(source="approved_by.get_username", read_only=True, allow_null=True)

    class Meta:
        model = AgentExecution
        fields = (
            "id", "task", "task_title", "agent", "agent_name", "requested_by",
            "requested_by_username", "approved_by", "approved_by_username", "status",
            "input_prompt", "output_text", "provider", "model", "routing_reason",
            "prompt_tokens", "completion_tokens", "total_tokens", "usage_reported",
            "estimated_cost_usd", "latency_ms", "error_message", "attempts", "execution_mode",
            "tool_plan", "tool_results", "started_at", "finished_at", "created_at", "updated_at",
        )
        read_only_fields = fields


class AgentExecutionEventSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(source="actor.get_username", read_only=True, allow_null=True)

    class Meta:
        model = AgentExecutionEvent
        fields = ("id", "event_type", "message", "details", "actor", "actor_username", "created_at")
        read_only_fields = fields


class AIProviderSerializer(serializers.ModelSerializer):
    api_key = serializers.CharField(write_only=True, required=False, allow_blank=True, trim_whitespace=False)
    key_configured = serializers.SerializerMethodField()
    masked_key = serializers.SerializerMethodField()
    model_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = AIProvider
        fields = (
            "id", "name", "slug", "base_url", "api_key", "key_configured", "masked_key",
            "is_active", "is_default", "model_count", "created_at", "updated_at",
        )
        read_only_fields = ("id", "slug", "key_configured", "masked_key", "model_count", "created_at", "updated_at")

    def get_key_configured(self, obj):
        return bool(obj.api_key_encrypted)

    def get_masked_key(self, obj):
        return f"••••••••{obj.key_last_four}" if obj.key_last_four else ""

    def create(self, validated_data):
        api_key = validated_data.pop("api_key", "").strip()
        if api_key:
            from .services.key_vault import AIKeyEncryptionError, encrypt_api_key
            try:
                validated_data["api_key_encrypted"] = encrypt_api_key(api_key)
            except AIKeyEncryptionError as exc:
                raise serializers.ValidationError({"api_key": str(exc)}) from exc
            validated_data["key_last_four"] = api_key[-4:]
        return AIProvider.objects.create(**validated_data)

    def update(self, instance, validated_data):
        api_key = validated_data.pop("api_key", None)
        if api_key is not None and api_key.strip():
            from .services.key_vault import AIKeyEncryptionError, encrypt_api_key
            try:
                instance.api_key_encrypted = encrypt_api_key(api_key.strip())
            except AIKeyEncryptionError as exc:
                raise serializers.ValidationError({"api_key": str(exc)}) from exc
            instance.key_last_four = api_key.strip()[-4:]
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance


class AIModelSerializer(serializers.ModelSerializer):
    provider_name = serializers.CharField(source="provider.name", read_only=True)
    provider_is_active = serializers.BooleanField(source="provider.is_active", read_only=True)

    class Meta:
        model = AIModel
        fields = (
            "id", "provider", "provider_name", "provider_is_active", "model_id", "display_name",
            "capabilities", "context_window", "input_cost_per_million", "output_cost_per_million",
            "pricing_status", "is_enabled", "is_default", "created_at", "updated_at",
        )
        read_only_fields = ("id", "provider_name", "provider_is_active", "created_at", "updated_at")

    def validate(self, attrs):
        provider = attrs.get("provider", getattr(self.instance, "provider", None))
        if provider and not provider.is_active:
            raise serializers.ValidationError({"provider": "Activate the provider before adding models."})
        return attrs


class BrowserProfileSerializer(serializers.ModelSerializer):
    storage_state = serializers.JSONField(write_only=True, required=False)
    has_session = serializers.SerializerMethodField()

    class Meta:
        model = BrowserProfile
        fields = (
            "id", "project", "project_name", "name", "base_url", "storage_state",
            "has_session", "is_active", "created_by", "created_at", "updated_at",
        )
        read_only_fields = ("id", "project_name", "has_session", "created_by", "created_at", "updated_at")

    project_name = serializers.CharField(source="project.name", read_only=True)

    def get_has_session(self, obj):
        return bool(obj.storage_state_encrypted)

    def validate_base_url(self, value):
        from .services.browser_tools import BrowserToolError, validate_navigation_url
        try:
            validate_navigation_url(value)
        except BrowserToolError as exc:
            raise serializers.ValidationError(str(exc)) from exc
        return value.rstrip("/")

    def validate_storage_state(self, value):
        import json
        from rest_framework.exceptions import ValidationError
        if not isinstance(value, dict):
            raise ValidationError("Browser storage state must be a JSON object.")
        if not isinstance(value.get("cookies", []), list) or not isinstance(value.get("origins", []), list):
            raise ValidationError("Storage state must contain cookies and origins arrays.")
        if len(json.dumps(value)) > 2_000_000:
            raise ValidationError("Browser storage state must be no larger than 2 MB.")
        return value

    def create(self, validated_data):
        import json
        from .services.key_vault import AIKeyEncryptionError, encrypt_api_key
        state = validated_data.pop("storage_state", None)
        if state is not None:
            try:
                validated_data["storage_state_encrypted"] = encrypt_api_key(json.dumps(state, separators=(",", ":")))
            except AIKeyEncryptionError as exc:
                raise serializers.ValidationError({"storage_state": str(exc)}) from exc
        return BrowserProfile.objects.create(**validated_data)

    def update(self, instance, validated_data):
        import json
        from .services.key_vault import AIKeyEncryptionError, encrypt_api_key
        state = validated_data.pop("storage_state", None)
        if state is not None:
            try:
                instance.storage_state_encrypted = encrypt_api_key(json.dumps(state, separators=(",", ":")))
            except AIKeyEncryptionError as exc:
                raise serializers.ValidationError({"storage_state": str(exc)}) from exc
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        return instance



class DevelopmentWorkItemEventSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(source="actor.get_username", read_only=True, allow_null=True)

    class Meta:
        model = DevelopmentWorkItemEvent
        fields = ("id", "event_type", "message", "details", "actor", "actor_username", "created_at")
        read_only_fields = fields


class DevelopmentWorkItemSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    repository_url = serializers.CharField(source="project.repository_url", read_only=True)
    requested_by_username = serializers.CharField(source="requested_by.get_username", read_only=True)
    approved_by_username = serializers.CharField(source="approved_by.get_username", read_only=True, allow_null=True)
    changed_paths = serializers.SerializerMethodField()

    class Meta:
        model = DevelopmentWorkItem
        fields = (
            "id", "project", "project_name", "repository_url", "parent_work_item", "repair_attempt",
            "requested_by", "requested_by_username", "approved_by", "approved_by_username",
            "task_description", "base_branch", "base_commit_sha", "commit_sha", "status",
            "requested_paths", "changed_paths", "summary", "rationale", "diff_text",
            "provider", "model", "error_message", "ci_status", "ci_run_id", "ci_run_url",
            "ci_conclusion", "ci_summary", "ci_checked_at", "validation_status", "validation_branch",
            "validation_commit_sha", "validation_run_id", "validation_run_url", "validation_summary",
            "validation_checked_at", "approved_at", "applied_at",
            "created_at", "updated_at",
        )
        read_only_fields = fields

    def get_changed_paths(self, obj):
        return [
            item.get("path")
            for item in (obj.patch_files or [])
            if isinstance(item, dict) and item.get("path")
        ]
