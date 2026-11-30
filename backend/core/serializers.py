from decimal import Decimal
from rest_framework import serializers
from .models import AIModel, AIProvider, Agent, AgentExecution, AgentExecutionEvent, BrowserProfile, BudgetPolicy, BudgetReservation, ClientAccount, ClientMembership, ClientSubscription, CampaignRecipient, CRMLead, Department, DevelopmentWorkItem, DevelopmentWorkItemEvent, FinanceLedgerEntry, Invoice, InvoiceLine, MarketingCampaign, Payment, Project, ProjectMilestone, ServicePlan, SupportTicket, Task, TicketMessage, TimeEntry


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
    client_account_name = serializers.CharField(source="client_account.name", read_only=True, allow_null=True)
    task_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Project
        fields = ("id", "name", "slug", "client_name", "description", "repository_url", "status", "start_date", "target_date", "monthly_budget_usd", "client_account", "client_account_name", "created_by", "created_by_username", "task_count", "created_at", "updated_at")
        read_only_fields = ("id", "slug", "created_by", "created_by_username", "task_count", "created_at", "updated_at")

    def validate_monthly_budget_usd(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Project budget cannot be negative.")
        return value


class ProjectMilestoneSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    owner_username = serializers.CharField(source="owner.get_username", read_only=True, allow_null=True)

    class Meta:
        model = ProjectMilestone
        fields = ("id", "project", "project_name", "title", "description", "status",
                  "start_date", "due_date", "completed_at", "owner", "owner_username",
                  "sort_order", "created_by", "created_at", "updated_at")
        read_only_fields = ("id", "project_name", "completed_at", "owner_username",
                            "created_by", "created_at", "updated_at")

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        due = attrs.get("due_date", getattr(self.instance, "due_date", None))
        if start and due and due < start:
            raise serializers.ValidationError({"due_date": "Milestone due date cannot be before its start date."})
        return attrs


class TimeEntrySerializer(serializers.ModelSerializer):
    task_title = serializers.CharField(source="task.title", read_only=True)
    project_name = serializers.CharField(source="task.project.name", read_only=True)
    user_username = serializers.CharField(source="user.get_username", read_only=True)

    class Meta:
        model = TimeEntry
        fields = ("id", "task", "task_title", "project_name", "user", "user_username",
                  "entry_date", "hours", "description", "billable", "created_at")
        read_only_fields = ("id", "user", "user_username", "created_at")

    def validate_hours(self, value):
        if value <= 0 or value > 24:
            raise serializers.ValidationError("Hours must be greater than zero and no more than 24 per entry.")
        return value


class MarketingCampaignSerializer(serializers.ModelSerializer):
    owner_username = serializers.CharField(source="owner.get_username", read_only=True)
    recipient_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = MarketingCampaign
        fields = ("id", "name", "channel", "objective", "audience_criteria", "subject", "message_body",
                  "status", "planned_budget_usd", "actual_spend_usd", "starts_at", "ends_at",
                  "owner", "owner_username", "recipient_count", "created_at", "updated_at")
        read_only_fields = ("id", "owner", "owner_username", "recipient_count", "created_at", "updated_at")

    def validate(self, attrs):
        planned = attrs.get("planned_budget_usd", getattr(self.instance, "planned_budget_usd", 0))
        actual = attrs.get("actual_spend_usd", getattr(self.instance, "actual_spend_usd", 0))
        if planned < 0 or actual < 0:
            raise serializers.ValidationError("Campaign budget values cannot be negative.")
        starts = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        ends = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if starts and ends and ends <= starts:
            raise serializers.ValidationError({"ends_at": "Campaign end must be after its start."})
        return attrs


class CampaignRecipientSerializer(serializers.ModelSerializer):
    lead_name = serializers.CharField(source="lead.company_name", read_only=True, allow_null=True)
    client_name = serializers.CharField(source="client.name", read_only=True, allow_null=True)

    class Meta:
        model = CampaignRecipient
        fields = ("id", "campaign", "lead", "lead_name", "client", "client_name",
                  "status", "external_reference", "last_activity_at", "created_at")
        read_only_fields = ("id", "lead_name", "client_name", "status", "external_reference", "last_activity_at", "created_at")

    def validate(self, attrs):
        lead = attrs.get("lead", getattr(self.instance, "lead", None))
        client = attrs.get("client", getattr(self.instance, "client", None))
        if bool(lead) == bool(client):
            raise serializers.ValidationError("Select exactly one recipient: a CRM lead or a client account.")
        return attrs


class ClientAccountSerializer(serializers.ModelSerializer):
    membership_count = serializers.IntegerField(read_only=True)
    project_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ClientAccount
        fields = ("id", "name", "slug", "legal_name", "billing_email", "phone", "status",
                  "notes", "membership_count", "project_count", "created_by", "created_at", "updated_at")
        read_only_fields = ("id", "slug", "created_by", "membership_count", "project_count", "created_at", "updated_at")


class ClientMembershipSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.name", read_only=True)
    username = serializers.CharField(source="user.get_username", read_only=True)

    class Meta:
        model = ClientMembership
        fields = ("id", "client", "client_name", "user", "username", "role", "is_active", "created_at")
        read_only_fields = ("id", "client_name", "username", "created_at")


class CRMLeadSerializer(serializers.ModelSerializer):
    owner_username = serializers.CharField(source="owner.get_username", read_only=True)
    converted_client_name = serializers.CharField(source="converted_client.name", read_only=True, allow_null=True)

    class Meta:
        model = CRMLead
        fields = ("id", "company_name", "contact_name", "email", "phone", "source", "stage",
                  "estimated_value_usd", "probability", "next_follow_up", "notes", "owner",
                  "owner_username", "converted_client", "converted_client_name", "created_at", "updated_at")
        read_only_fields = ("id", "owner", "owner_username", "converted_client", "converted_client_name", "created_at", "updated_at")

    def validate_probability(self, value):
        if value > 100:
            raise serializers.ValidationError("Probability must be between 0 and 100.")
        return value

    def validate_estimated_value_usd(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Estimated value cannot be negative.")
        return value


class TicketMessageSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source="author.get_username", read_only=True, allow_null=True)

    class Meta:
        model = TicketMessage
        fields = ("id", "ticket", "author", "author_username", "body", "is_internal", "created_at")
        read_only_fields = ("id", "ticket", "author", "author_username", "created_at")


class SupportTicketSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.name", read_only=True)
    project_name = serializers.CharField(source="project.name", read_only=True, allow_null=True)
    created_by_username = serializers.CharField(source="created_by.get_username", read_only=True)
    assigned_to_username = serializers.CharField(source="assigned_to.get_username", read_only=True, allow_null=True)
    message_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = SupportTicket
        fields = ("id", "client", "client_name", "project", "project_name", "subject", "description",
                  "category", "status", "priority", "created_by", "created_by_username", "assigned_to",
                  "assigned_to_username", "message_count", "created_at", "updated_at", "last_response_at")
        read_only_fields = ("id", "client_name", "project_name", "created_by", "created_by_username",
                            "assigned_to_username", "message_count", "created_at", "updated_at", "last_response_at")


class ClientTicketCreateSerializer(serializers.Serializer):
    client = serializers.IntegerField()
    project = serializers.IntegerField(required=False, allow_null=True)
    subject = serializers.CharField(max_length=220)
    description = serializers.CharField()
    category = serializers.CharField(max_length=80, required=False, allow_blank=True)


class TicketReplySerializer(serializers.Serializer):
    body = serializers.CharField()
    is_internal = serializers.BooleanField(required=False, default=False)


class ServicePlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServicePlan
        fields = ("id", "name", "description", "billing_interval", "price_usd", "features", "is_active", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_price_usd(self, value):
        if value < 0:
            raise serializers.ValidationError("Plan price cannot be negative.")
        return value


class ClientSubscriptionSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.name", read_only=True)
    plan_name = serializers.CharField(source="plan.name", read_only=True)

    class Meta:
        model = ClientSubscription
        fields = ("id", "client", "client_name", "plan", "plan_name", "status", "starts_at",
                  "current_period_start", "current_period_end", "grace_period_days",
                  "cancel_at_period_end", "notes", "created_by", "created_at", "updated_at")
        read_only_fields = ("id", "client_name", "plan_name", "created_by", "created_at", "updated_at")

    def validate_grace_period_days(self, value):
        if value > 30:
            raise serializers.ValidationError("Grace period cannot exceed 30 days.")
        return value

    def validate(self, attrs):
        start = attrs.get("current_period_start", getattr(self.instance, "current_period_start", None))
        end = attrs.get("current_period_end", getattr(self.instance, "current_period_end", None))
        if start and end and end <= start:
            raise serializers.ValidationError({"current_period_end": "Period end must be after period start."})
        return attrs


class InvoiceLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = ("id", "description", "quantity", "unit_price", "line_total")
        read_only_fields = ("id", "line_total")

    def validate(self, attrs):
        if attrs.get("quantity", 1) <= 0:
            raise serializers.ValidationError({"quantity": "Quantity must be greater than zero."})
        if attrs.get("unit_price", 0) < 0:
            raise serializers.ValidationError({"unit_price": "Unit price cannot be negative."})
        return attrs


class InvoiceSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.name", read_only=True)
    subscription_name = serializers.CharField(source="subscription.plan.name", read_only=True, allow_null=True)
    lines = InvoiceLineSerializer(many=True, required=True)
    amount_paid = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = ("id", "number", "client", "client_name", "subscription", "subscription_name",
                  "status", "currency", "issue_date", "due_date", "subtotal", "tax_amount",
                  "total_amount", "amount_paid", "notes", "lines", "created_by", "created_at", "updated_at")
        read_only_fields = ("id", "number", "status", "subtotal", "total_amount", "amount_paid",
                            "client_name", "subscription_name", "created_by", "created_at", "updated_at")

    def get_amount_paid(self, obj):
        return sum((payment.amount for payment in obj.payments.filter(status="confirmed")), Decimal("0"))

    def validate(self, attrs):
        lines = attrs.get("lines", [])
        if not lines:
            raise serializers.ValidationError({"lines": "At least one invoice line is required."})
        if attrs.get("tax_amount", 0) < 0:
            raise serializers.ValidationError({"tax_amount": "Tax cannot be negative."})
        issue_date = attrs.get("issue_date", getattr(self.instance, "issue_date", None))
        due_date = attrs.get("due_date", getattr(self.instance, "due_date", None))
        if issue_date and due_date and due_date < issue_date:
            raise serializers.ValidationError({"due_date": "Due date cannot be earlier than issue date."})
        subscription = attrs.get("subscription")
        client = attrs.get("client")
        if subscription and client and subscription.client_id != client.id:
            raise serializers.ValidationError({"subscription": "Subscription must belong to the selected client."})
        return attrs

    def create(self, validated_data):
        lines = validated_data.pop("lines")
        invoice = Invoice.objects.create(**validated_data)
        subtotal = 0
        for line in lines:
            row = InvoiceLine.objects.create(invoice=invoice, **line)
            subtotal += row.line_total
        invoice.subtotal = subtotal
        invoice.total_amount = subtotal + (invoice.tax_amount or 0)
        invoice.save(update_fields=["subtotal", "total_amount", "updated_at"])
        return invoice

    def update(self, instance, validated_data):
        lines = validated_data.pop("lines", None)
        if instance.status != Invoice.Status.DRAFT:
            allowed = {"due_date", "notes"}
            if lines is not None or set(validated_data) - allowed:
                raise serializers.ValidationError("Only the due date and notes can be changed after an invoice is issued.")
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if lines is not None:
            instance.lines.all().delete()
            subtotal = Decimal("0")
            for line in lines:
                row = InvoiceLine.objects.create(invoice=instance, **line)
                subtotal += row.line_total
            instance.subtotal = subtotal
        instance.total_amount = instance.subtotal + (instance.tax_amount or 0)
        instance.save()
        return instance


class PaymentSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.number", read_only=True)
    client_name = serializers.CharField(source="invoice.client.name", read_only=True)

    class Meta:
        model = Payment
        fields = ("id", "invoice", "invoice_number", "client_name", "amount", "method", "reference",
                  "status", "received_at", "received_by", "created_at")
        read_only_fields = ("id", "invoice_number", "client_name", "status", "received_at", "received_by", "created_at")

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Payment amount must be greater than zero.")
        return value

    def validate(self, attrs):
        invoice = attrs.get("invoice")
        amount = attrs.get("amount", Decimal("0"))
        if invoice and invoice.status in (Invoice.Status.DRAFT, Invoice.Status.VOID):
            raise serializers.ValidationError({"invoice": "Payments can only be recorded against issued invoices."})
        if invoice:
            paid = sum((item.amount for item in invoice.payments.filter(status=Payment.Status.CONFIRMED)), Decimal("0"))
            pending = sum((item.amount for item in invoice.payments.filter(status=Payment.Status.PENDING)), Decimal("0"))
            if paid + pending + amount > invoice.total_amount:
                raise serializers.ValidationError({"amount": "Payment exceeds the remaining invoice balance."})
        return attrs


class FinanceLedgerEntrySerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.name", read_only=True, allow_null=True)
    invoice_number = serializers.CharField(source="invoice.number", read_only=True, allow_null=True)
    created_by_username = serializers.CharField(source="created_by.get_username", read_only=True)

    class Meta:
        model = FinanceLedgerEntry
        fields = ("id", "entry_type", "category", "description", "amount", "currency", "entry_date",
                  "client", "client_name", "invoice", "invoice_number", "payment",
                  "created_by", "created_by_username", "created_at")
        read_only_fields = ("id", "payment", "created_by", "created_by_username", "created_at")

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Ledger amount must be greater than zero.")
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
