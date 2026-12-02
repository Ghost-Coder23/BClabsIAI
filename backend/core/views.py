import mimetypes
from pathlib import Path

from django.conf import settings
from django.http import FileResponse
from django.db import connection, transaction
from django.db.models import Count, Sum, Avg
from django.utils import timezone
from django.http import JsonResponse
from rest_framework import permissions, serializers, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied

from .models import AIModel, AIProvider, Agent, AgentExecution, AgentExecutionEvent, BrowserProfile, BudgetPolicy, BudgetReservation, ClientAccount, ClientMembership, ClientSubscription, CampaignRecipient, CRMLead, Department, DevelopmentWorkItem, FinanceLedgerEntry, Invoice, MarketingCampaign, Payment, Project, ProjectMilestone, ServicePlan, SupportTicket, Task, TicketMessage, TimeEntry
from .serializers import AIModelSerializer, AIProviderSerializer, AgentExecutionEventSerializer, AgentExecutionSerializer, AgentSerializer, BrowserProfileSerializer, BudgetPolicySerializer, BudgetReconciliationSerializer, BudgetReservationSerializer, ClientAccountSerializer, ClientMembershipSerializer, ClientTicketCreateSerializer, ClientSubscriptionSerializer, CRMLeadSerializer, FinanceLedgerEntrySerializer, InvoiceSerializer, MarketingCampaignSerializer, CampaignRecipientSerializer, PaymentSerializer, ProjectMilestoneSerializer, TimeEntrySerializer, ServicePlanSerializer, SupportTicketSerializer, TicketMessageSerializer, TicketReplySerializer, DepartmentSerializer, DevelopmentWorkItemEventSerializer, DevelopmentWorkItemSerializer, ProjectSerializer, TaskSerializer
from .audit import record_execution_event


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
    return JsonResponse({"status": overall_status, "service": "bc-labs-ai-api", "database": database_status, "timestamp": timezone.now().isoformat()}, status=200 if overall_status == "ok" else 503)


class AdminWritePermission(permissions.IsAdminUser):
    """Only trusted staff users can configure internal operations."""


class ChairmanOnlyPermission(permissions.BasePermission):
    """Require superuser authority or explicit membership in the Chairman group."""

    message = "Chairman approval authority is required for this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and user.is_staff and (
                user.is_superuser or user.groups.filter(name="Chairman").exists()
            )
        )


class FinanceOfficerPermission(permissions.BasePermission):
    """Allow finance staff and the Chairman to access financial records."""

    message = "Finance Officer or Chairman access is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and user.is_staff and (
                user.is_superuser
                or user.groups.filter(name__in=("Chairman", "Finance Officer")).exists()
            )
        )


@api_view(["GET", "PATCH"])
@permission_classes([ChairmanOnlyPermission])
def budget_policy(request):
    from .services.budget_controls import budget_snapshot

    policy = BudgetPolicy.current()
    if request.method == "GET":
        return Response({
            "policy": BudgetPolicySerializer(policy).data,
            "usage": budget_snapshot(),
        })
    serializer = BudgetPolicySerializer(policy, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    serializer.save()
    return Response({
        "policy": BudgetPolicySerializer(serializer.instance).data,
        "usage": budget_snapshot(),
    })


class BudgetReservationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = BudgetReservation.objects.select_related("project", "execution", "execution__agent").all()
    serializer_class = BudgetReservationSerializer
    permission_classes = (AdminWritePermission,)
    http_method_names = ["get", "post", "head", "options"]

    def get_permissions(self):
        if getattr(self, "action", None) == "reconcile":
            return [ChairmanOnlyPermission()]
        return super().get_permissions()

    def get_queryset(self):
        queryset = super().get_queryset()
        status = self.request.query_params.get("status")
        project_id = self.request.query_params.get("project")
        if status in BudgetReservation.Status.values:
            queryset = queryset.filter(status=status)
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        return queryset

    @action(detail=True, methods=["post"])
    def reconcile(self, request, pk=None):
        serializer = BudgetReconciliationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            reservation = BudgetReservation.objects.select_for_update().select_related(
                "execution", "project"
            ).get(pk=pk)
            if reservation.status != BudgetReservation.Status.UNKNOWN:
                return Response({"detail": "Only unknown-cost reservations can be reconciled."}, status=409)
            actual_cost = serializer.validated_data["actual_cost_usd"]
            reservation.actual_cost_usd = actual_cost
            reservation.status = BudgetReservation.Status.SETTLED
            reservation.settled_at = timezone.now()
            reservation.save(update_fields=["actual_cost_usd", "status", "settled_at"])
            record_execution_event(
                reservation.execution,
                AgentExecutionEvent.EventType.BUDGET_RECONCILED,
                "Chairman reconciled the execution cost against provider billing.",
                actor=request.user,
                details={
                    "actual_cost_usd": str(actual_cost),
                    "reserved_amount_usd": str(reservation.reserved_amount_usd),
                    "note": serializer.validated_data.get("note", ""),
                },
            )
        return Response(BudgetReservationSerializer(reservation).data)


class ClientAccountViewSet(viewsets.ModelViewSet):
    queryset = ClientAccount.objects.annotate(
        membership_count=Count("memberships"), project_count=Count("projects")
    ).all()
    serializer_class = ClientAccountSerializer
    permission_classes = (AdminWritePermission,)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class ClientMembershipViewSet(viewsets.ModelViewSet):
    queryset = ClientMembership.objects.select_related("client", "user").all()
    serializer_class = ClientMembershipSerializer
    permission_classes = (AdminWritePermission,)


class CRMLeadViewSet(viewsets.ModelViewSet):
    queryset = CRMLead.objects.select_related("owner", "converted_client").all()
    serializer_class = CRMLeadSerializer
    permission_classes = (AdminWritePermission,)

    def get_permissions(self):
        if getattr(self, "action", None) == "convert":
            return [ChairmanOnlyPermission()]
        return super().get_permissions()

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    @action(detail=True, methods=["post"])
    def convert(self, request, pk=None):
        lead = self.get_object()
        if lead.converted_client_id:
            return Response({"detail": "This lead has already been converted."}, status=409)
        if lead.stage != CRMLead.Stage.WON:
            return Response({"detail": "Only a Won lead can be converted into a client account."}, status=400)
        with transaction.atomic():
            client = ClientAccount.objects.create(
                name=lead.company_name,
                billing_email=lead.email,
                phone=lead.phone,
                created_by=request.user,
            )
            lead.converted_client = client
            lead.save(update_fields=["converted_client", "updated_at"])
        return Response({
            "lead": CRMLeadSerializer(lead).data,
            "client": ClientAccountSerializer(client).data,
        }, status=201)


class SupportTicketViewSet(viewsets.ModelViewSet):
    queryset = SupportTicket.objects.select_related(
        "client", "project", "created_by", "assigned_to"
    ).annotate(message_count=Count("messages")).all()
    serializer_class = SupportTicketSerializer
    permission_classes = (AdminWritePermission,)

    def get_queryset(self):
        queryset = super().get_queryset()
        status = self.request.query_params.get("status")
        client_id = self.request.query_params.get("client")
        if status in SupportTicket.Status.values:
            queryset = queryset.filter(status=status)
        if client_id:
            queryset = queryset.filter(client_id=client_id)
        return queryset

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=["get", "post"])
    def messages(self, request, pk=None):
        ticket = self.get_object()
        if request.method == "GET":
            messages = ticket.messages.select_related("author").all()
            return Response(TicketMessageSerializer(messages, many=True).data)
        serializer = TicketReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = TicketMessage.objects.create(
            ticket=ticket,
            author=request.user,
            body=serializer.validated_data["body"],
            is_internal=serializer.validated_data.get("is_internal", False),
        )
        ticket.last_response_at = timezone.now()
        ticket.updated_at = timezone.now()
        if not message.is_internal and ticket.status == SupportTicket.Status.OPEN:
            ticket.status = SupportTicket.Status.IN_PROGRESS
        ticket.save(update_fields=["last_response_at", "updated_at", "status"])
        return Response(TicketMessageSerializer(message).data, status=201)


class ClientPortalViewSet(viewsets.ViewSet):
    permission_classes = (permissions.IsAuthenticated,)

    def _memberships(self, user, require_entitlement=True):
        from .services.billing import client_portal_entitled
        memberships = list(ClientMembership.objects.select_related("client").filter(
            user=user, is_active=True, client__status=ClientAccount.Status.ACTIVE
        ))
        eligible = [
            item.pk for item in memberships
            if not require_entitlement or client_portal_entitled(item.client)
        ]
        if not eligible:
            raise PermissionDenied("An active client membership and the required subscription access are needed.")
        return ClientMembership.objects.filter(pk__in=eligible).select_related("client")

    def _ticket(self, user, ticket_id):
        memberships = self._memberships(user)
        try:
            return SupportTicket.objects.select_related("client", "project", "created_by", "assigned_to").get(
                pk=ticket_id, client_id__in=memberships.values("client_id")
            )
        except SupportTicket.DoesNotExist:
            from rest_framework.exceptions import NotFound
            raise NotFound("Support ticket not found.")

    @action(detail=False, methods=["get"])
    def me(self, request):
        memberships = self._memberships(request.user, require_entitlement=False)
        from .services.billing import client_portal_entitled
        return Response({
            "username": request.user.get_username(),
            "clients": [
                {"id": item.client_id, "name": item.client.name, "slug": item.client.slug, "role": item.role, "has_access": client_portal_entitled(item.client)}
                for item in memberships
            ],
        })

    @action(detail=False, methods=["get"])
    def projects(self, request):
        memberships = self._memberships(request.user)
        projects = Project.objects.filter(
            client_account_id__in=memberships.values("client_id")
        ).order_by("-updated_at")
        return Response([{
            "id": item.id, "name": item.name, "description": item.description,
            "client_account_id": item.client_account_id, "status": item.status, "target_date": item.target_date,
            "updated_at": item.updated_at,
            "milestones": [{
                "id": milestone.id, "title": milestone.title, "status": milestone.status,
                "due_date": milestone.due_date,
            } for milestone in item.milestones.all()],
        } for item in projects.prefetch_related("milestones")])


    @action(detail=False, methods=["get"])
    def invoices(self, request):
        memberships = self._memberships(request.user, require_entitlement=False)
        invoices = Invoice.objects.filter(
            client_id__in=memberships.values("client_id")
        ).exclude(status=Invoice.Status.DRAFT).exclude(status=Invoice.Status.VOID).select_related(
            "client", "subscription"
        ).prefetch_related("lines", "payments")
        return Response(InvoiceSerializer(invoices, many=True).data)

    @action(detail=False, methods=["get"])
    def subscriptions(self, request):
        memberships = self._memberships(request.user, require_entitlement=False)
        subscriptions = ClientSubscription.objects.filter(
            client_id__in=memberships.values("client_id")
        ).select_related("client", "plan")
        return Response(ClientSubscriptionSerializer(subscriptions, many=True).data)

    @action(detail=False, methods=["get", "post"])
    def tickets(self, request):
        memberships = self._memberships(request.user)
        if request.method == "GET":
            tickets = SupportTicket.objects.filter(
                client_id__in=memberships.values("client_id")
            ).select_related("client", "project", "created_by", "assigned_to").annotate(
                message_count=Count("messages")
            )
            return Response(SupportTicketSerializer(tickets, many=True).data)

        serializer = ClientTicketCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        if not memberships.filter(client_id=values["client"]).exists():
            raise PermissionDenied("You do not have access to this client account.")
        project = None
        if values.get("project"):
            project = Project.objects.filter(
                pk=values["project"], client_account_id=values["client"]
            ).first()
            if project is None:
                raise PermissionDenied("The selected project does not belong to this client account.")
        ticket = SupportTicket.objects.create(
            client_id=values["client"],
            project=project,
            subject=values["subject"],
            description=values["description"],
            category=values.get("category", ""),
            created_by=request.user,
        )
        return Response(SupportTicketSerializer(ticket).data, status=201)

    @action(detail=False, methods=["get", "post"], url_path=r"tickets/(?P<ticket_id>[^/.]+)/messages")
    def messages(self, request, ticket_id=None):
        ticket = self._ticket(request.user, ticket_id)
        if request.method == "GET":
            messages = ticket.messages.filter(is_internal=False).select_related("author")
            return Response(TicketMessageSerializer(messages, many=True).data)
        serializer = TicketReplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        message = TicketMessage.objects.create(
            ticket=ticket, author=request.user, body=serializer.validated_data["body"], is_internal=False
        )
        ticket.last_response_at = timezone.now()
        ticket.updated_at = timezone.now()
        if ticket.status == SupportTicket.Status.WAITING_CLIENT:
            ticket.status = SupportTicket.Status.IN_PROGRESS
        ticket.save(update_fields=["last_response_at", "updated_at", "status"])
        return Response(TicketMessageSerializer(message).data, status=201)


class ServicePlanViewSet(viewsets.ModelViewSet):
    queryset = ServicePlan.objects.all()
    serializer_class = ServicePlanSerializer
    permission_classes = (AdminWritePermission,)

    def get_permissions(self):
        if self.request.method not in permissions.SAFE_METHODS:
            return [ChairmanOnlyPermission()]
        return super().get_permissions()


class ClientSubscriptionViewSet(viewsets.ModelViewSet):
    queryset = ClientSubscription.objects.select_related("client", "plan", "created_by").all()
    serializer_class = ClientSubscriptionSerializer
    permission_classes = (FinanceOfficerPermission,)
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if getattr(self, "action", None) in {"create", "update", "partial_update"}:
            return [ChairmanOnlyPermission()]
        return super().get_permissions()

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class InvoiceViewSet(viewsets.ModelViewSet):
    queryset = Invoice.objects.select_related("client", "subscription", "created_by").prefetch_related("lines", "payments").all()
    serializer_class = InvoiceSerializer
    permission_classes = (FinanceOfficerPermission,)
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if getattr(self, "action", None) == "issue":
            return [ChairmanOnlyPermission()]
        return super().get_permissions()

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=["post"])
    def issue(self, request, pk=None):
        invoice = self.get_object()
        if invoice.status != Invoice.Status.DRAFT:
            return Response({"detail": "Only draft invoices can be issued."}, status=409)
        if invoice.total_amount <= 0:
            return Response({"detail": "An invoice must have a positive total before it can be issued."}, status=400)
        invoice.status = Invoice.Status.ISSUED
        invoice.save(update_fields=["status", "updated_at"])
        return Response(InvoiceSerializer(invoice).data)


class PaymentViewSet(viewsets.ModelViewSet):
    queryset = Payment.objects.select_related("invoice", "invoice__client", "received_by").all()
    serializer_class = PaymentSerializer
    permission_classes = (FinanceOfficerPermission,)
    http_method_names = ["get", "post", "head", "options"]

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        from .services.billing import BillingError, confirm_payment
        try:
            payment = confirm_payment(pk, request.user)
        except BillingError as exc:
            return Response({"detail": str(exc)}, status=409)
        payment.refresh_from_db()
        return Response(PaymentSerializer(payment).data)


class FinanceLedgerEntryViewSet(viewsets.ModelViewSet):
    queryset = FinanceLedgerEntry.objects.select_related("client", "invoice", "payment", "created_by").all()
    serializer_class = FinanceLedgerEntrySerializer
    permission_classes = (FinanceOfficerPermission,)
    http_method_names = ["get", "post", "head", "options"]

    def perform_create(self, serializer):
        if serializer.validated_data.get("entry_type") != FinanceLedgerEntry.EntryType.EXPENSE:
            raise serializers.ValidationError({"entry_type": "Income entries are created by confirmed client payments."})
        serializer.save(created_by=self.request.user)


class MarketingCampaignViewSet(viewsets.ModelViewSet):
    queryset = MarketingCampaign.objects.select_related("owner").annotate(
        recipient_count=Count("recipients")
    ).all()
    serializer_class = MarketingCampaignSerializer
    permission_classes = (AdminWritePermission,)
    http_method_names = ["get", "post", "patch", "head", "options"]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class CampaignRecipientViewSet(viewsets.ModelViewSet):
    queryset = CampaignRecipient.objects.select_related("campaign", "lead", "client").all()
    serializer_class = CampaignRecipientSerializer
    permission_classes = (AdminWritePermission,)
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        queryset = super().get_queryset()
        campaign_id = self.request.query_params.get("campaign")
        if campaign_id:
            queryset = queryset.filter(campaign_id=campaign_id)
        return queryset



class ProjectMilestoneViewSet(viewsets.ModelViewSet):
    queryset = ProjectMilestone.objects.select_related("project", "owner", "created_by").all()
    serializer_class = ProjectMilestoneSerializer
    permission_classes = (AdminWritePermission,)
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        queryset = super().get_queryset()
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        return queryset

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class TimeEntryViewSet(viewsets.ModelViewSet):
    queryset = TimeEntry.objects.select_related("task", "task__project", "user").all()
    serializer_class = TimeEntrySerializer
    permission_classes = (AdminWritePermission,)
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        queryset = super().get_queryset()
        task_id = self.request.query_params.get("task")
        project_id = self.request.query_params.get("project")
        if task_id:
            queryset = queryset.filter(task_id=task_id)
        if project_id:
            queryset = queryset.filter(task__project_id=project_id)
        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)




class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.annotate(agent_count=Count("agents"))
    serializer_class = DepartmentSerializer
    permission_classes = (AdminWritePermission,)


class AgentViewSet(viewsets.ModelViewSet):
    queryset = Agent.objects.select_related("department").all()
    serializer_class = AgentSerializer
    permission_classes = (AdminWritePermission,)


class ProjectViewSet(viewsets.ModelViewSet):
    queryset = Project.objects.select_related("created_by").annotate(task_count=Count("tasks"))
    serializer_class = ProjectSerializer
    permission_classes = (AdminWritePermission,)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class TaskViewSet(viewsets.ModelViewSet):
    queryset = Task.objects.select_related("project", "assigned_agent", "created_by").all()
    serializer_class = TaskSerializer
    permission_classes = (AdminWritePermission,)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def get_queryset(self):
        queryset = super().get_queryset()
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        return queryset


@api_view(["GET"])
@permission_classes([AdminWritePermission])
def command_summary(request):
    return Response({
        "departments": Department.objects.filter(is_active=True).count(),
        "agents": Agent.objects.count(),
        "active_agents": Agent.objects.filter(status=Agent.Status.ACTIVE).count(),
        "paused_agents": Agent.objects.filter(status=Agent.Status.PAUSED).count(),
        "draft_agents": Agent.objects.filter(status=Agent.Status.DRAFT).count(),
        "projects": Project.objects.exclude(status=Project.Status.ARCHIVED).count(),
        "active_projects": Project.objects.filter(status=Project.Status.ACTIVE).count(),
        "open_tasks": Task.objects.exclude(status__in=[Task.Status.DONE, Task.Status.CANCELLED]).count(),
        "tasks_in_progress": Task.objects.filter(status=Task.Status.IN_PROGRESS).count(),
        "pending_approvals": AgentExecution.objects.filter(status=AgentExecution.Status.AWAITING_APPROVAL).count(),
    })


class BrowserProfileViewSet(viewsets.ModelViewSet):
    queryset = BrowserProfile.objects.select_related("project", "created_by").all()
    serializer_class = BrowserProfileSerializer
    permission_classes = (AdminWritePermission,)

    def get_queryset(self):
        queryset = super().get_queryset()
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        return queryset

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class AgentExecutionViewSet(viewsets.ModelViewSet):
    http_method_names = ["get", "post", "head", "options"]
    queryset = AgentExecution.objects.select_related(
        "task", "agent", "requested_by", "approved_by"
    ).all()
    serializer_class = AgentExecutionSerializer
    permission_classes = (AdminWritePermission,)

    def get_permissions(self):
        if getattr(self, "action", None) in {"approve", "reject"}:
            return [ChairmanOnlyPermission()]
        return super().get_permissions()

    def create(self, request, *args, **kwargs):
        task_id = request.data.get("task")
        prompt = str(request.data.get("input_prompt", "")).strip()
        execution_mode = request.data.get("execution_mode", AgentExecution.ExecutionMode.TEXT)
        if execution_mode not in AgentExecution.ExecutionMode.values:
            return Response({"detail": "execution_mode must be text or browser."}, status=400)
        if not task_id or not prompt:
            return Response({"detail": "Both task and input_prompt are required."}, status=400)
        try:
            task = Task.objects.select_related("assigned_agent", "assigned_agent__department").get(pk=task_id)
        except (Task.DoesNotExist, ValueError, TypeError):
            return Response({"detail": "Task not found."}, status=404)
        agent = task.assigned_agent
        if not agent:
            return Response({"detail": "Assign an agent to this task before requesting execution."}, status=400)
        if agent.status != Agent.Status.ACTIVE:
            return Response({"detail": "Only active agents can execute tasks."}, status=400)
        if task.status in (Task.Status.DONE, Task.Status.CANCELLED):
            return Response({"detail": "Completed or cancelled tasks cannot be executed."}, status=400)

        if execution_mode == AgentExecution.ExecutionMode.BROWSER:
            if not settings.BROWSER_ALLOWED_DOMAINS:
                return Response({"detail": "Browser automation is disabled until BROWSER_ALLOWED_DOMAINS is configured."}, status=400)
            browser_tools = [
                tool for tool in (agent.allowed_tools or [])
                if isinstance(tool, str) and tool.startswith("browser.")
            ]
            if not browser_tools:
                return Response({"detail": "Enable specific browser.* tools for this agent before requesting browser automation."}, status=400)

        approval_required = (
            execution_mode == AgentExecution.ExecutionMode.TEXT
            and agent.autonomy_level == Agent.AutonomyLevel.APPROVAL_REQUIRED
        )
        execution = AgentExecution.objects.create(
            task=task,
            agent=agent,
            requested_by=request.user,
            input_prompt=prompt,
            execution_mode=execution_mode,
            status=AgentExecution.Status.AWAITING_APPROVAL if approval_required else AgentExecution.Status.QUEUED,
        )
        if not approval_required:
            from .services.budget_controls import BudgetLimitExceeded, reserve_execution_budget
            try:
                reserve_execution_budget(execution)
            except BudgetLimitExceeded as exc:
                execution.delete()
                return Response({"detail": str(exc)}, status=402)

        record_execution_event(
            execution,
            AgentExecutionEvent.EventType.AWAITING_APPROVAL if approval_required else AgentExecutionEvent.EventType.QUEUED,
            "Execution request submitted for Chairman approval." if approval_required else "Execution request queued.",
            actor=request.user,
        )
        if not approval_required:
            from .tasks import execute_agent_task
            try:
                execute_agent_task.delay(execution.pk)
            except Exception:
                from .services.budget_controls import settle_execution_budget
                settle_execution_budget(execution, succeeded=False)
                execution.status = AgentExecution.Status.FAILED
                execution.error_message = "The background worker is unavailable. Start the Celery worker and try again."
                execution.finished_at = timezone.now()
                execution.save(update_fields=["status", "error_message", "finished_at", "updated_at"])
                record_execution_event(
                    execution, AgentExecutionEvent.EventType.FAILED,
                    "Execution could not be queued because the background worker was unavailable.",
                    actor=request.user,
                )
                return Response(AgentExecutionSerializer(execution).data, status=503)
        return Response(AgentExecutionSerializer(execution).data, status=202)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        execution = self.get_object()
        if execution.status != AgentExecution.Status.AWAITING_APPROVAL:
            return Response({"detail": "This execution is not waiting for approval."}, status=400)
        from .services.budget_controls import settle_execution_budget
        settle_execution_budget(execution, succeeded=False)
        execution.status = AgentExecution.Status.CANCELLED
        execution.error_message = "Rejected by Chairman."
        execution.finished_at = timezone.now()
        execution.save(update_fields=["status", "error_message", "finished_at", "updated_at"])
        record_execution_event(
            execution, AgentExecutionEvent.EventType.REJECTED, "Chairman rejected the execution request.",
            actor=request.user,
        )
        return Response(AgentExecutionSerializer(execution).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        execution = self.get_object()
        if execution.status != AgentExecution.Status.AWAITING_APPROVAL:
            return Response({"detail": "This execution is not waiting for approval."}, status=400)
        from .services.budget_controls import BudgetLimitExceeded, reserve_execution_budget
        try:
            reserve_execution_budget(execution)
        except BudgetLimitExceeded as exc:
            return Response({"detail": str(exc)}, status=402)
        execution.approved_by = request.user
        execution.status = AgentExecution.Status.QUEUED
        execution.save(update_fields=["approved_by", "status", "updated_at"])
        record_execution_event(
            execution, AgentExecutionEvent.EventType.APPROVED, "Chairman approved the execution request.",
            actor=request.user,
        )
        record_execution_event(
            execution, AgentExecutionEvent.EventType.QUEUED, "Approved execution added to the worker queue.",
            actor=request.user,
        )
        from .tasks import execute_agent_task
        try:
            execute_agent_task.delay(execution.pk)
        except Exception:
            from .services.budget_controls import settle_execution_budget
            settle_execution_budget(execution, succeeded=False)
            execution.status = AgentExecution.Status.FAILED
            execution.error_message = "The background worker is unavailable. Start the Celery worker and try again."
            execution.finished_at = timezone.now()
            execution.save(update_fields=["status", "error_message", "finished_at", "updated_at"])
            record_execution_event(
                execution, AgentExecutionEvent.EventType.FAILED,
                "Approved execution could not be queued because the background worker was unavailable.",
                actor=request.user,
            )
            return Response(AgentExecutionSerializer(execution).data, status=503)
        return Response(AgentExecutionSerializer(execution).data, status=202)

    @action(detail=True, methods=["get"])
    def events(self, request, pk=None):
        execution = self.get_object()
        events = execution.events.select_related("actor").all()
        return Response(AgentExecutionEventSerializer(events, many=True).data)

    @action(detail=True, methods=["get"])
    def evidence(self, request, pk=None):
        execution = self.get_object()
        try:
            step = int(request.query_params.get("step", ""))
        except (TypeError, ValueError):
            return Response({"detail": "A valid evidence step is required."}, status=400)
        evidence = next(
            (item for item in execution.tool_results if item.get("step") == step and item.get("evidence_path")),
            None,
        )
        if not evidence:
            return Response({"detail": "Evidence not found."}, status=404)
        root = Path(settings.BROWSER_EVIDENCE_DIR).resolve()
        path = Path(evidence["evidence_path"]).resolve()
        if root not in path.parents or not path.is_file():
            return Response({"detail": "Evidence not found."}, status=404)
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return FileResponse(path.open("rb"), content_type=content_type, as_attachment=True, filename=path.name)


class AIProviderViewSet(viewsets.ModelViewSet):
    queryset = AIProvider.objects.annotate(model_count=Count("models")).all()
    serializer_class = AIProviderSerializer
    permission_classes = (AdminWritePermission,)

    def perform_create(self, serializer):
        provider = serializer.save()
        if provider.is_default:
            AIProvider.objects.exclude(pk=provider.pk).update(is_default=False)

    def perform_update(self, serializer):
        provider = serializer.save()
        if provider.is_default:
            AIProvider.objects.exclude(pk=provider.pk).update(is_default=False)

    @action(detail=True, methods=["post"])
    def test(self, request, pk=None):
        provider = self.get_object()
        from .services.ai_provider import AIProviderError, test_provider_connection
        try:
            available = test_provider_connection(provider)
        except Exception as exc:
            message = str(exc)
            if "AI_ENCRYPTION_KEY" in message:
                return Response({"ok": False, "detail": message}, status=503)
            return Response({"ok": False, "detail": message}, status=400)
        return Response({"ok": True, "detail": "Provider connection successful.", "models": available})


class AIModelViewSet(viewsets.ModelViewSet):
    queryset = AIModel.objects.select_related("provider").all()
    serializer_class = AIModelSerializer
    permission_classes = (AdminWritePermission,)

    def perform_create(self, serializer):
        model = serializer.save()
        if model.is_default:
            AIModel.objects.exclude(pk=model.pk).update(is_default=False)

    def perform_update(self, serializer):
        model = serializer.save()
        if model.is_default:
            AIModel.objects.exclude(pk=model.pk).update(is_default=False)



@api_view(["GET"])
@permission_classes([AdminWritePermission])
def usage_summary(request):
    executions = AgentExecution.objects.filter(status=AgentExecution.Status.SUCCEEDED)
    totals = executions.aggregate(
        executions=Count("id"),
        prompt_tokens=Sum("prompt_tokens"),
        completion_tokens=Sum("completion_tokens"),
        total_tokens=Sum("total_tokens"),
        estimated_cost_usd=Sum("estimated_cost_usd"),
        average_latency_ms=Avg("latency_ms"),
    )
    cost_unavailable = executions.filter(estimated_cost_usd__isnull=True).count()
    usage_unreported = executions.filter(usage_reported=False).count()
    by_model = list(
        executions.values("provider", "model")
        .annotate(
            executions=Count("id"),
            total_tokens=Sum("total_tokens"),
            estimated_cost_usd=Sum("estimated_cost_usd"),
        )
        .order_by("-executions")[:20]
    )
    by_agent = list(
        executions.values("agent__name", "agent__department__name")
        .annotate(
            executions=Count("id"),
            total_tokens=Sum("total_tokens"),
            estimated_cost_usd=Sum("estimated_cost_usd"),
        )
        .order_by("-executions")[:20]
    )
    return Response({
        "totals": {
            "executions": totals["executions"] or 0,
            "prompt_tokens": totals["prompt_tokens"] or 0,
            "completion_tokens": totals["completion_tokens"] or 0,
            "total_tokens": totals["total_tokens"] or 0,
            "estimated_cost_usd": str(totals["estimated_cost_usd"]) if totals["estimated_cost_usd"] is not None else None,
            "average_latency_ms": round(totals["average_latency_ms"] or 0),
            "cost_unavailable_executions": cost_unavailable,
            "usage_unreported_executions": usage_unreported,
        },
        "by_model": by_model,
        "by_agent": by_agent,
    })



class DevelopmentWorkItemViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DevelopmentWorkItem.objects.select_related(
        "project", "requested_by", "approved_by"
    ).all()
    serializer_class = DevelopmentWorkItemSerializer
    permission_classes = (AdminWritePermission,)
    http_method_names = ["get", "post", "head", "options"]

    def get_permissions(self):
        if getattr(self, "action", None) in {"approve", "reject"}:
            return [ChairmanOnlyPermission()]
        return super().get_permissions()

    def get_queryset(self):
        queryset = super().get_queryset()
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        return queryset

    def create(self, request, *args, **kwargs):
        project_id = request.data.get("project")
        description = str(request.data.get("task_description", "")).strip()
        paths = request.data.get("requested_paths", [])
        if not project_id or len(description) < 12 or len(description) > 5000:
            return Response({"detail": "A project and a task description of 12–5000 characters are required."}, status=400)
        if not isinstance(paths, list) or len(paths) > 6 or any(not isinstance(path, str) or len(path) > 300 for path in paths):
            return Response({"detail": "requested_paths must be a list of up to six repository paths."}, status=400)
        try:
            project = Project.objects.get(pk=project_id)
        except (Project.DoesNotExist, ValueError, TypeError):
            return Response({"detail": "Project not found."}, status=404)
        if not project.repository_url:
            return Response({"detail": "Configure a GitHub repository URL before requesting code changes."}, status=400)
        item = DevelopmentWorkItem.objects.create(
            project=project,
            requested_by=request.user,
            task_description=description,
            requested_paths=paths,
            status=DevelopmentWorkItem.Status.QUEUED,
        )
        from .audit import record_development_event
        record_development_event(item, "queued", "Chairman submitted a development task for AI analysis.", actor=request.user)
        from .tasks import generate_development_proposal
        try:
            generate_development_proposal.delay(item.pk)
        except Exception:
            item.status = DevelopmentWorkItem.Status.FAILED
            item.error_message = "The background worker is unavailable. Start Celery and try again."
            item.save(update_fields=["status", "error_message", "updated_at"])
            record_development_event(item, "failed", item.error_message, actor=request.user)
            return Response(DevelopmentWorkItemSerializer(item).data, status=503)
        return Response(DevelopmentWorkItemSerializer(item).data, status=202)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        item = self.get_object()
        if item.status != DevelopmentWorkItem.Status.PROPOSED:
            return Response({"detail": "Only a proposed change set can be approved."}, status=400)
        if item.validation_status != "success":
            return Response({"detail": "This proposal cannot be approved until isolated validation has passed. Current validation status: %s." % item.validation_status}, status=409)
        item.approved_by = request.user
        item.approved_at = timezone.now()
        item.status = DevelopmentWorkItem.Status.APPROVED
        item.save(update_fields=["approved_by", "approved_at", "status", "updated_at"])
        from .audit import record_development_event
        record_development_event(item, "approved", "Chairman approved this exact proposed diff for commit to main.", actor=request.user,
                                 details={"base_commit_sha": item.base_commit_sha, "changed_paths": [entry.get("path") for entry in item.patch_files]})
        from .tasks import apply_development_proposal
        try:
            apply_development_proposal.delay(item.pk)
        except Exception:
            item.status = DevelopmentWorkItem.Status.FAILED
            item.error_message = "The worker is unavailable; approved changes were not committed."
            item.save(update_fields=["status", "error_message", "updated_at"])
            record_development_event(item, "failed", item.error_message, actor=request.user)
            return Response(DevelopmentWorkItemSerializer(item).data, status=503)
        return Response(DevelopmentWorkItemSerializer(item).data, status=202)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        item = self.get_object()
        if item.status != DevelopmentWorkItem.Status.PROPOSED:
            return Response({"detail": "Only a proposed change set can be rejected."}, status=400)
        from .services.github_development import cleanup_isolated_validation_ref
        validation_ref_deleted = cleanup_isolated_validation_ref(item)
        item.status = DevelopmentWorkItem.Status.REJECTED
        item.save(update_fields=["status", "updated_at"])
        from .audit import record_development_event
        record_development_event(
            item, "rejected", "Chairman rejected the proposed source changes.",
            actor=request.user,
            details={"validation_branch": item.validation_branch, "validation_ref_deleted": validation_ref_deleted},
        )
        return Response(DevelopmentWorkItemSerializer(item).data)

    @action(detail=True, methods=["get"])
    def events(self, request, pk=None):
        item = self.get_object()
        events = item.events.select_related("actor").all()
        return Response(DevelopmentWorkItemEventSerializer(events, many=True).data)
