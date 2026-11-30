from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .github_views import GitHubRepositoryInspectionView
from .views import (
    AIModelViewSet,
    AIProviderViewSet,
    AgentExecutionViewSet,
    AgentViewSet,
    BrowserProfileViewSet,
    ClientAccountViewSet,
    ClientMembershipViewSet,
    ClientPortalViewSet,
    ClientSubscriptionViewSet,
    FinanceLedgerEntryViewSet,
    MarketingCampaignViewSet,
    ProjectMilestoneViewSet,
    TimeEntryViewSet,
    CampaignRecipientViewSet,
    InvoiceViewSet,
    PaymentViewSet,
    ServicePlanViewSet,
    CRMLeadViewSet,
    BudgetReservationViewSet,
    DepartmentViewSet,
    DevelopmentWorkItemViewSet,
    ProjectViewSet,
    SupportTicketViewSet,
    TaskViewSet,
    budget_policy,
    command_summary,
    health,
    usage_summary,
)

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="department")
router.register("agents", AgentViewSet, basename="agent")
router.register("projects", ProjectViewSet, basename="project")
router.register("clients", ClientAccountViewSet, basename="client")
router.register("client-memberships", ClientMembershipViewSet, basename="client-membership")
router.register("crm/leads", CRMLeadViewSet, basename="crm-lead")
router.register("support/tickets", SupportTicketViewSet, basename="support-ticket")
router.register("portal", ClientPortalViewSet, basename="client-portal")
router.register("service-plans", ServicePlanViewSet, basename="service-plan")
router.register("subscriptions", ClientSubscriptionViewSet, basename="client-subscription")
router.register("invoices", InvoiceViewSet, basename="invoice")
router.register("payments", PaymentViewSet, basename="payment")
router.register("finance/ledger", FinanceLedgerEntryViewSet, basename="finance-ledger")
router.register("marketing/campaigns", MarketingCampaignViewSet, basename="marketing-campaign")
router.register("marketing/recipients", CampaignRecipientViewSet, basename="campaign-recipient")
router.register("milestones", ProjectMilestoneViewSet, basename="project-milestone")
router.register("time-entries", TimeEntryViewSet, basename="time-entry")
router.register("browser-profiles", BrowserProfileViewSet, basename="browser-profile")
router.register("budget/reservations", BudgetReservationViewSet, basename="budget-reservation")
router.register("tasks", TaskViewSet, basename="task")
router.register("executions", AgentExecutionViewSet, basename="execution")
router.register("development-work-items", DevelopmentWorkItemViewSet, basename="development-work-item")
router.register("ai-providers", AIProviderViewSet, basename="ai-provider")
router.register("ai-models", AIModelViewSet, basename="ai-model")

urlpatterns = [
    path("health/", health, name="api-health"),
    path("command-summary/", command_summary, name="command-summary"),
    path("usage/summary/", usage_summary, name="usage-summary"),
    path("budget/policy/", budget_policy, name="budget-policy"),
    path("github/repository/", GitHubRepositoryInspectionView.as_view(), name="github-repository-inspection"),
    path("", include(router.urls)),
]
