from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("sort_order", "name")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Agent(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        DISABLED = "disabled", "Disabled"

    class ModelPolicy(models.TextChoices):
        SMART = "smart", "Smart routing"
        FIXED = "fixed", "Fixed model"

    class AutonomyLevel(models.TextChoices):
        RESTRICTED = "restricted", "Restricted"
        STANDARD = "standard", "Standard"
        APPROVAL_REQUIRED = "approval_required", "Approval required"

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="agents")
    role = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    responsibilities = models.JSONField(default=list, blank=True)
    allowed_tools = models.JSONField(default=list, blank=True)
    model_policy = models.CharField(max_length=12, choices=ModelPolicy.choices, default=ModelPolicy.SMART)
    preferred_model = models.CharField(max_length=120, blank=True)
    autonomy_level = models.CharField(max_length=20, choices=AutonomyLevel.choices, default=AutonomyLevel.RESTRICTED)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("department__sort_order", "name")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.department.name})"


class Project(models.Model):
    class Status(models.TextChoices):
        PLANNING = "planning", "Planning"
        ACTIVE = "active", "Active"
        ON_HOLD = "on_hold", "On hold"
        COMPLETED = "completed", "Completed"
        ARCHIVED = "archived", "Archived"

    name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True)
    client_name = models.CharField(max_length=160, blank=True)
    description = models.TextField(blank=True)
    repository_url = models.URLField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PLANNING)
    start_date = models.DateField(null=True, blank=True)
    target_date = models.DateField(null=True, blank=True)
    monthly_budget_usd = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    client_account = models.ForeignKey("ClientAccount", null=True, blank=True, on_delete=models.SET_NULL, related_name="projects")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_projects")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at", "name")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name



class ClientAccount(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True)
    legal_name = models.CharField(max_length=220, blank=True)
    billing_email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_client_accounts")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "client"
            candidate = base
            suffix = 2
            while ClientAccount.objects.exclude(pk=self.pk).filter(slug=candidate).exists():
                candidate = f"{base}-{suffix}"
                suffix += 1
            self.slug = candidate
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ClientMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        ADMIN = "admin", "Administrator"
        MEMBER = "member", "Member"

    client = models.ForeignKey(ClientAccount, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="client_memberships")
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.MEMBER)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("client__name", "user__username")
        constraints = [
            models.UniqueConstraint(fields=("client", "user"), name="unique_client_user_membership"),
        ]

    def __str__(self):
        return f"{self.user.get_username()} @ {self.client.name}"


class CRMLead(models.Model):
    class Stage(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        QUALIFIED = "qualified", "Qualified"
        PROPOSAL = "proposal", "Proposal"
        NEGOTIATION = "negotiation", "Negotiation"
        WON = "won", "Won"
        LOST = "lost", "Lost"

    company_name = models.CharField(max_length=180)
    contact_name = models.CharField(max_length=160, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    source = models.CharField(max_length=80, blank=True)
    stage = models.CharField(max_length=16, choices=Stage.choices, default=Stage.NEW)
    estimated_value_usd = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    probability = models.PositiveSmallIntegerField(default=10)
    next_follow_up = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_crm_leads")
    converted_client = models.OneToOneField(ClientAccount, null=True, blank=True, on_delete=models.SET_NULL, related_name="converted_from_lead")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at", "-created_at")
        indexes = [models.Index(fields=("stage", "next_follow_up"), name="crm_lead_stage_follow_idx")]

    def __str__(self):
        return f"{self.company_name} — {self.get_stage_display()}"




class ProjectMilestone(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Planned"
        IN_PROGRESS = "in_progress", "In progress"
        BLOCKED = "blocked", "Blocked"
        COMPLETED = "completed", "Completed"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="milestones")
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PLANNED)
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="owned_project_milestones")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_project_milestones")
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("sort_order", "due_date", "id")

    def save(self, *args, **kwargs):
        if self.status == self.Status.COMPLETED and self.completed_at is None:
            self.completed_at = timezone.now()
        elif self.status != self.Status.COMPLETED:
            self.completed_at = None
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.project.name}: {self.title}"


class TimeEntry(models.Model):
    task = models.ForeignKey("Task", on_delete=models.CASCADE, related_name="time_entries")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="time_entries")
    entry_date = models.DateField()
    hours = models.DecimalField(max_digits=6, decimal_places=2)
    description = models.CharField(max_length=220, blank=True)
    billable = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-entry_date", "-created_at")
        indexes = [models.Index(fields=("task", "entry_date"), name="time_entry_task_date_idx")]

    def __str__(self):
        return f"{self.task.title}: {self.hours}h by {self.user.get_username()}"




class MarketingCampaign(models.Model):
    class Channel(models.TextChoices):
        EMAIL = "email", "Email"
        WHATSAPP = "whatsapp", "WhatsApp"
        LINKEDIN = "linkedin", "LinkedIn"
        FACEBOOK = "facebook", "Facebook"
        WEBSITE = "website", "Website"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SCHEDULED = "scheduled", "Scheduled"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        COMPLETED = "completed", "Completed"
        ARCHIVED = "archived", "Archived"

    name = models.CharField(max_length=180)
    channel = models.CharField(max_length=16, choices=Channel.choices, default=Channel.EMAIL)
    objective = models.CharField(max_length=180, blank=True)
    audience_criteria = models.JSONField(default=dict, blank=True)
    subject = models.CharField(max_length=220, blank=True)
    message_body = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    planned_budget_usd = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    actual_spend_usd = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_marketing_campaigns")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at", "-created_at")

    def __str__(self):
        return self.name


class CampaignRecipient(models.Model):
    class Status(models.TextChoices):
        SELECTED = "selected", "Selected"
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        DELIVERED = "delivered", "Delivered"
        OPENED = "opened", "Opened"
        CLICKED = "clicked", "Clicked"
        REPLIED = "replied", "Replied"
        BOUNCED = "bounced", "Bounced"
        FAILED = "failed", "Failed"

    campaign = models.ForeignKey(MarketingCampaign, on_delete=models.CASCADE, related_name="recipients")
    lead = models.ForeignKey(CRMLead, null=True, blank=True, on_delete=models.CASCADE, related_name="campaign_recipients")
    client = models.ForeignKey(ClientAccount, null=True, blank=True, on_delete=models.CASCADE, related_name="campaign_recipients")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SELECTED)
    external_reference = models.CharField(max_length=180, blank=True)
    last_activity_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        target = self.lead.company_name if self.lead_id else self.client.name if self.client_id else "Unknown"
        return f"{self.campaign.name} → {target}"




class SupportTicket(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In progress"
        WAITING_CLIENT = "waiting_client", "Waiting for client"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    client = models.ForeignKey(ClientAccount, on_delete=models.PROTECT, related_name="support_tickets")
    project = models.ForeignKey(Project, null=True, blank=True, on_delete=models.SET_NULL, related_name="support_tickets")
    subject = models.CharField(max_length=220)
    description = models.TextField()
    category = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    priority = models.CharField(max_length=12, choices=Priority.choices, default=Priority.NORMAL)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_support_tickets")
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_support_tickets")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_response_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-updated_at",)
        indexes = [models.Index(fields=("client", "status", "updated_at"), name="support_client_status_idx")]

    def __str__(self):
        return f"Ticket #{self.pk}: {self.subject}"


class TicketMessage(models.Model):
    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="support_ticket_messages")
    body = models.TextField()
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")

    def __str__(self):
        return f"Ticket #{self.ticket_id} message"





class ServicePlan(models.Model):
    class Interval(models.TextChoices):
        MONTHLY = "monthly", "Monthly"
        ANNUAL = "annual", "Annual"
        ONE_TIME = "one_time", "One time"

    name = models.CharField(max_length=140, unique=True)
    description = models.TextField(blank=True)
    billing_interval = models.CharField(max_length=12, choices=Interval.choices, default=Interval.MONTHLY)
    price_usd = models.DecimalField(max_digits=12, decimal_places=2)
    features = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("price_usd", "name")

    def __str__(self):
        return f"{self.name} (${self.price_usd}/{self.billing_interval})"


class ClientSubscription(models.Model):
    class Status(models.TextChoices):
        TRIAL = "trial", "Trial"
        ACTIVE = "active", "Active"
        PAST_DUE = "past_due", "Past due"
        SUSPENDED = "suspended", "Suspended"
        CANCELLED = "cancelled", "Cancelled"

    client = models.ForeignKey(ClientAccount, on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(ServicePlan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.TRIAL)
    starts_at = models.DateTimeField()
    current_period_start = models.DateTimeField()
    current_period_end = models.DateTimeField()
    grace_period_days = models.PositiveSmallIntegerField(default=7)
    cancel_at_period_end = models.BooleanField(default=False)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_client_subscriptions")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("status", "current_period_end"), name="subscription_status_end_idx")]

    def __str__(self):
        return f"{self.client.name}: {self.plan.name} ({self.status})"


class Invoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ISSUED = "issued", "Issued"
        PAID = "paid", "Paid"
        OVERDUE = "overdue", "Overdue"
        VOID = "void", "Void"

    client = models.ForeignKey(ClientAccount, on_delete=models.PROTECT, related_name="invoices")
    subscription = models.ForeignKey(ClientSubscription, null=True, blank=True, on_delete=models.SET_NULL, related_name="invoices")
    number = models.CharField(max_length=40, unique=True, null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    currency = models.CharField(max_length=3, default="USD")
    issue_date = models.DateField()
    due_date = models.DateField()
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_invoices")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-issue_date", "-id")

    def save(self, *args, **kwargs):
        if not self.number:
            super().save(*args, **kwargs)
            self.number = f"BCL-{self.issue_date.year}-{self.pk:06d}"
            super().save(update_fields=["number", "updated_at"])
            return
        super().save(*args, **kwargs)

    def __str__(self):
        return self.number or f"Invoice #{self.pk}"


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    description = models.CharField(max_length=220)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    line_total = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta:
        ordering = ("id",)

    def save(self, *args, **kwargs):
        self.line_total = self.quantity * self.unit_price
        super().save(*args, **kwargs)

    def __str__(self):
        return self.description


class Payment(models.Model):
    class Method(models.TextChoices):
        BANK_TRANSFER = "bank_transfer", "Bank transfer"
        MOBILE_MONEY = "mobile_money", "Mobile money"
        CASH = "cash", "Cash"
        CARD = "card", "Card"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    method = models.CharField(max_length=16, choices=Method.choices, default=Method.BANK_TRANSFER)
    reference = models.CharField(max_length=140, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    received_at = models.DateTimeField(null=True, blank=True)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="recorded_client_payments")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.invoice.number}: {self.amount} {self.invoice.currency}"


class FinanceLedgerEntry(models.Model):
    class EntryType(models.TextChoices):
        INCOME = "income", "Income"
        EXPENSE = "expense", "Expense"

    entry_type = models.CharField(max_length=8, choices=EntryType.choices)
    category = models.CharField(max_length=80)
    description = models.CharField(max_length=220)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default="USD")
    entry_date = models.DateField()
    client = models.ForeignKey(ClientAccount, null=True, blank=True, on_delete=models.SET_NULL, related_name="ledger_entries")
    invoice = models.ForeignKey(Invoice, null=True, blank=True, on_delete=models.SET_NULL, related_name="ledger_entries")
    payment = models.OneToOneField(Payment, null=True, blank=True, on_delete=models.SET_NULL, related_name="ledger_entry")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_finance_entries")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-entry_date", "-id")
        indexes = [models.Index(fields=("entry_date", "entry_type"), name="ledger_date_type_idx")]

    def __str__(self):
        return f"{self.get_entry_type_display()}: {self.description} ({self.amount} {self.currency})"



class BudgetPolicy(models.Model):
    """Company-wide AI spend guardrails, configured by the Chairman."""

    monthly_budget_usd = models.DecimalField(max_digits=12, decimal_places=2, default=10)
    execution_reserve_usd = models.DecimalField(max_digits=12, decimal_places=4, default=0.50)
    max_output_tokens = models.PositiveIntegerField(default=1000)
    block_unpriced_models = models.BooleanField(default=True)
    enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        policy, _ = cls.objects.get_or_create(pk=1)
        return policy

    def __str__(self):
        return "Company AI budget policy"


class BudgetReservation(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Reserved"
        SETTLED = "settled", "Settled"
        UNKNOWN = "unknown", "Cost unavailable"
        RELEASED = "released", "Released"

    execution = models.OneToOneField("AgentExecution", on_delete=models.CASCADE, related_name="budget_reservation")
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="budget_reservations")
    reserved_amount_usd = models.DecimalField(max_digits=12, decimal_places=4)
    actual_cost_usd = models.DecimalField(max_digits=14, decimal_places=8, null=True, blank=True)
    estimated_usage_usd = models.DecimalField(max_digits=14, decimal_places=8, default=0)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    settled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("project", "status", "created_at"), name="budget_res_project_status_idx")]

    def __str__(self):
        return f"Budget reservation for execution #{self.execution_id}"


class BrowserProfile(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="browser_profiles")
    name = models.CharField(max_length=120)
    base_url = models.URLField(max_length=500)
    storage_state_encrypted = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_browser_profiles")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("project__name", "name")
        constraints = [
            models.UniqueConstraint(fields=("project", "name"), name="unique_project_browser_profile"),
        ]

    def __str__(self):
        return f"{self.project.name}: {self.name}"


class Task(models.Model):
    class Status(models.TextChoices):
        BACKLOG = "backlog", "Backlog"
        TODO = "todo", "To do"
        IN_PROGRESS = "in_progress", "In progress"
        BLOCKED = "blocked", "Blocked"
        IN_REVIEW = "in_review", "In review"
        DONE = "done", "Done"
        CANCELLED = "cancelled", "Cancelled"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"
        URGENT = "urgent", "Urgent"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.BACKLOG)
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.NORMAL)
    assigned_agent = models.ForeignKey(Agent, null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks")
    due_date = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_tasks")
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("project", "status", "-priority", "due_date", "-created_at")

    def __str__(self):
        return f"{self.project.name}: {self.title}"


class AgentExecution(models.Model):
    class Status(models.TextChoices):
        AWAITING_APPROVAL = "awaiting_approval", "Awaiting approval"
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="executions")
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT, related_name="executions")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="agent_executions")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="approved_agent_executions")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.QUEUED)
    input_prompt = models.TextField()
    output_text = models.TextField(blank=True)
    provider = models.CharField(max_length=40, blank=True)
    model = models.CharField(max_length=120, blank=True)
    routing_reason = models.CharField(max_length=240, blank=True)
    prompt_tokens = models.PositiveIntegerField(default=0)
    completion_tokens = models.PositiveIntegerField(default=0)
    total_tokens = models.PositiveIntegerField(default=0)
    usage_reported = models.BooleanField(default=False)
    estimated_cost_usd = models.DecimalField(max_digits=14, decimal_places=8, null=True, blank=True)
    latency_ms = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    recovery_count = models.PositiveSmallIntegerField(default=0)
    class ExecutionMode(models.TextChoices):
        TEXT = "text", "Text response"
        BROWSER = "browser", "Browser automation"

    execution_mode = models.CharField(max_length=12, choices=ExecutionMode.choices, default=ExecutionMode.TEXT)
    tool_plan = models.JSONField(default=dict, blank=True)
    tool_results = models.JSONField(default=list, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"Execution #{self.pk} — {self.agent.name} — {self.status}"


class AgentExecutionEvent(models.Model):
    class EventType(models.TextChoices):
        QUEUED = "queued", "Queued"
        AWAITING_APPROVAL = "awaiting_approval", "Awaiting approval"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        STARTED = "started", "Started"
        TOOL_COMPLETED = "tool_completed", "Browser tool completed"
        TOOL_FAILED = "tool_failed", "Browser tool failed"
        PROVIDER_ATTEMPT_FAILED = "provider_attempt_failed", "Provider attempt failed"
        RETRY_SCHEDULED = "retry_scheduled", "Retry scheduled"
        RECOVERED = "recovered", "Recovered"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        BUDGET_RECONCILED = "budget_reconciled", "Budget reconciled"

    execution = models.ForeignKey(AgentExecution, on_delete=models.CASCADE, related_name="events")
    event_type = models.CharField(max_length=40, choices=EventType.choices)
    message = models.TextField(blank=True)
    details = models.JSONField(default=dict, blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="agent_execution_events",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        indexes = [
            models.Index(fields=("execution", "created_at"), name="exec_event_timeline_idx"),
        ]

    def __str__(self):
        return f"Execution #{self.execution_id}: {self.get_event_type_display()}"


class AIProvider(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, unique=True)
    base_url = models.URLField(max_length=500)
    api_key_encrypted = models.TextField(blank=True)
    key_last_four = models.CharField(max_length=4, blank=True)
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class AIModel(models.Model):
    provider = models.ForeignKey(AIProvider, on_delete=models.CASCADE, related_name="models")
    model_id = models.CharField(max_length=160)
    display_name = models.CharField(max_length=160, blank=True)
    capabilities = models.JSONField(default=list, blank=True)
    context_window = models.PositiveIntegerField(default=0)
    input_cost_per_million = models.DecimalField(max_digits=12, decimal_places=6, default=0)
    output_cost_per_million = models.DecimalField(max_digits=12, decimal_places=6, default=0)
    class PricingStatus(models.TextChoices):
        FREE = "free", "Free"
        PAID = "paid", "Paid"
        UNKNOWN = "unknown", "Unknown"

    pricing_status = models.CharField(max_length=10, choices=PricingStatus.choices, default=PricingStatus.UNKNOWN)
    is_enabled = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("provider__name", "display_name", "model_id")
        constraints = [
            models.UniqueConstraint(fields=("provider", "model_id"), name="unique_provider_model_id"),
        ]

    def __str__(self):
        return f"{self.provider.name}: {self.display_name or self.model_id}"


class DevelopmentWorkItem(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        GENERATING = "generating", "Generating proposal"
        PROPOSED = "proposed", "Awaiting Chairman review"
        APPROVED = "approved", "Approved"
        APPLYING = "applying", "Applying changes"
        APPLIED = "applied", "Committed"
        REJECTED = "rejected", "Rejected"
        STALE = "stale", "Repository changed"
        FAILED = "failed", "Failed"

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="development_work_items")
    parent_work_item = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="repair_work_items")
    repair_attempt = models.PositiveSmallIntegerField(default=0)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="development_work_items")
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
        related_name="approved_development_work_items",
    )
    task_description = models.TextField()
    base_branch = models.CharField(max_length=120, default="main")
    base_commit_sha = models.CharField(max_length=40, blank=True)
    commit_sha = models.CharField(max_length=40, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.QUEUED)
    requested_paths = models.JSONField(default=list, blank=True)
    patch_files = models.JSONField(default=list, blank=True)
    summary = models.TextField(blank=True)
    rationale = models.TextField(blank=True)
    diff_text = models.TextField(blank=True)
    provider = models.CharField(max_length=80, blank=True)
    model = models.CharField(max_length=160, blank=True)
    error_message = models.TextField(blank=True)
    ci_status = models.CharField(max_length=20, default="not_started")
    ci_run_id = models.PositiveBigIntegerField(null=True, blank=True)
    ci_run_url = models.URLField(blank=True)
    ci_conclusion = models.CharField(max_length=32, blank=True)
    ci_summary = models.TextField(blank=True)
    ci_checked_at = models.DateTimeField(null=True, blank=True)
    validation_status = models.CharField(max_length=20, default="not_started")
    validation_branch = models.CharField(max_length=180, blank=True)
    validation_commit_sha = models.CharField(max_length=40, blank=True)
    validation_run_id = models.PositiveBigIntegerField(null=True, blank=True)
    validation_run_url = models.URLField(blank=True)
    validation_summary = models.TextField(blank=True)
    validation_checked_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    applied_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"Development request #{self.pk} — {self.project.name} — {self.status}"


class DevelopmentWorkItemEvent(models.Model):
    work_item = models.ForeignKey(DevelopmentWorkItem, on_delete=models.CASCADE, related_name="events")
    event_type = models.CharField(max_length=40)
    message = models.TextField(blank=True)
    details = models.JSONField(default=dict, blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="development_work_item_events",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")
        indexes = [
            models.Index(fields=("work_item", "created_at"), name="dev_work_event_timeline_idx"),
        ]

    def __str__(self):
        return f"Development request #{self.work_item_id}: {self.event_type}"
