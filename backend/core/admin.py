from django.contrib import admin
from .models import AIModel, AIProvider, Agent, AgentExecution, BudgetPolicy, BudgetReservation, ClientAccount, ClientMembership, ClientSubscription, CRMLead, Department, FinanceLedgerEntry, Invoice, InvoiceLine, MarketingCampaign, CampaignRecipient, Payment, Project, ProjectMilestone, ServicePlan, TimeEntry, SupportTicket, Task, TicketMessage


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "sort_order", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Agent)
class AgentAdmin(admin.ModelAdmin):
    list_display = ("name", "department", "role", "status", "model_policy", "autonomy_level")
    list_filter = ("department", "status", "model_policy", "autonomy_level")
    search_fields = ("name", "role", "description")
    prepopulated_fields = {"slug": ("name",)}


class TaskInline(admin.TabularInline):
    model = Task
    extra = 0
    fields = ("title", "status", "priority", "assigned_agent", "due_date")


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("name", "client_name", "status", "target_date", "created_by", "updated_at")
    list_filter = ("status",)
    search_fields = ("name", "client_name", "description")
    inlines = (TaskInline,)


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "status", "priority", "assigned_agent", "due_date")
    list_filter = ("status", "priority", "project")
    search_fields = ("title", "description", "project__name")


@admin.register(AgentExecution)
class AgentExecutionAdmin(admin.ModelAdmin):
    list_display = ("id", "agent", "task", "status", "provider", "model", "total_tokens", "estimated_cost_usd", "attempts", "created_at", "finished_at")
    list_filter = ("status", "provider", "created_at")
    search_fields = ("agent__name", "task__title", "error_message")
    readonly_fields = ("created_at", "updated_at", "started_at", "finished_at", "output_text", "error_message", "prompt_tokens", "completion_tokens", "total_tokens", "estimated_cost_usd", "routing_reason")


@admin.register(AIProvider)
class AIProviderAdmin(admin.ModelAdmin):
    list_display = ("name", "base_url", "is_active", "is_default", "key_last_four", "updated_at")
    list_filter = ("is_active", "is_default")
    search_fields = ("name", "slug", "base_url")
    readonly_fields = ("api_key_encrypted", "key_last_four", "created_at", "updated_at")


@admin.register(AIModel)
class AIModelAdmin(admin.ModelAdmin):
    list_display = ("model_id", "display_name", "provider", "is_enabled", "is_default", "input_cost_per_million", "output_cost_per_million", "pricing_status")
    list_filter = ("provider", "pricing_status", "is_enabled", "is_default")
    search_fields = ("model_id", "display_name", "provider__name")


@admin.register(BudgetPolicy)
class BudgetPolicyAdmin(admin.ModelAdmin):
    list_display = ("monthly_budget_usd", "execution_reserve_usd", "max_output_tokens", "block_unpriced_models", "enabled", "updated_at")

    def has_add_permission(self, request):
        return not BudgetPolicy.objects.exists()


@admin.register(BudgetReservation)
class BudgetReservationAdmin(admin.ModelAdmin):
    list_display = ("execution", "project", "reserved_amount_usd", "actual_cost_usd", "status", "created_at", "settled_at")
    list_filter = ("status", "created_at")
    search_fields = ("project__name", "execution__agent__name")
    readonly_fields = ("execution", "project", "reserved_amount_usd", "actual_cost_usd", "status", "created_at", "settled_at")


@admin.register(ClientAccount)
class ClientAccountAdmin(admin.ModelAdmin):
    list_display = ("name", "billing_email", "phone", "status", "created_by", "updated_at")
    list_filter = ("status",)
    search_fields = ("name", "legal_name", "billing_email", "phone")
    readonly_fields = ("slug", "created_at", "updated_at")


@admin.register(ClientMembership)
class ClientMembershipAdmin(admin.ModelAdmin):
    list_display = ("client", "user", "role", "is_active", "created_at")
    list_filter = ("role", "is_active", "client")
    search_fields = ("client__name", "user__username", "user__email")


@admin.register(CRMLead)
class CRMLeadAdmin(admin.ModelAdmin):
    list_display = ("company_name", "contact_name", "stage", "estimated_value_usd", "probability", "owner", "next_follow_up")
    list_filter = ("stage", "source")
    search_fields = ("company_name", "contact_name", "email", "phone")
    readonly_fields = ("created_at", "updated_at")


class TicketMessageInline(admin.TabularInline):
    model = TicketMessage
    extra = 0
    readonly_fields = ("author", "body", "is_internal", "created_at")


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ("id", "subject", "client", "status", "priority", "assigned_to", "updated_at")
    list_filter = ("status", "priority", "client")
    search_fields = ("subject", "description", "client__name")
    inlines = (TicketMessageInline,)
    readonly_fields = ("created_at", "updated_at", "last_response_at")


@admin.register(ServicePlan)
class ServicePlanAdmin(admin.ModelAdmin):
    list_display = ("name", "billing_interval", "price_usd", "is_active")
    list_filter = ("billing_interval", "is_active")
    search_fields = ("name", "description")


@admin.register(ClientSubscription)
class ClientSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("client", "plan", "status", "current_period_end", "grace_period_days", "cancel_at_period_end")
    list_filter = ("status", "plan")
    search_fields = ("client__name", "plan__name")
    readonly_fields = ("created_at", "updated_at")


class InvoiceLineInline(admin.TabularInline):
    model = InvoiceLine
    extra = 0


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("number", "client", "status", "issue_date", "due_date", "total_amount", "currency")
    list_filter = ("status", "currency", "issue_date")
    search_fields = ("number", "client__name")
    inlines = (InvoiceLineInline,)
    readonly_fields = ("number", "subtotal", "total_amount", "created_at", "updated_at")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("invoice", "amount", "method", "status", "reference", "received_at", "received_by")
    list_filter = ("status", "method", "received_at")
    search_fields = ("invoice__number", "reference", "invoice__client__name")
    readonly_fields = ("received_at", "received_by", "created_at")


@admin.register(FinanceLedgerEntry)
class FinanceLedgerEntryAdmin(admin.ModelAdmin):
    list_display = ("entry_date", "entry_type", "category", "description", "amount", "currency", "client")
    list_filter = ("entry_type", "category", "currency", "entry_date")
    search_fields = ("description", "client__name", "invoice__number")
    readonly_fields = ("created_by", "created_at", "payment")


@admin.register(MarketingCampaign)
class MarketingCampaignAdmin(admin.ModelAdmin):
    list_display = ("name", "channel", "status", "planned_budget_usd", "actual_spend_usd", "owner", "starts_at")
    list_filter = ("channel", "status")
    search_fields = ("name", "objective", "subject", "message_body")
    readonly_fields = ("created_at", "updated_at")


@admin.register(CampaignRecipient)
class CampaignRecipientAdmin(admin.ModelAdmin):
    list_display = ("campaign", "lead", "client", "status", "last_activity_at")
    list_filter = ("status", "campaign")
    search_fields = ("campaign__name", "lead__company_name", "client__name")
    readonly_fields = ("created_at",)


@admin.register(ProjectMilestone)
class ProjectMilestoneAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "status", "start_date", "due_date", "owner", "sort_order")
    list_filter = ("status", "project")
    search_fields = ("title", "project__name", "description")


@admin.register(TimeEntry)
class TimeEntryAdmin(admin.ModelAdmin):
    list_display = ("task", "user", "entry_date", "hours", "billable")
    list_filter = ("entry_date", "billable", "user")
    search_fields = ("task__title", "task__project__name", "description")
    readonly_fields = ("created_at",)
