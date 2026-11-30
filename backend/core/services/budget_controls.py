from datetime import datetime, time
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from core.models import BudgetPolicy, BudgetReservation, Project


class BudgetLimitExceeded(Exception):
    pass


def _month_start():
    today = timezone.localdate()
    return timezone.make_aware(datetime.combine(today.replace(day=1), time.min))


def _totals(queryset):
    settled = queryset.filter(status=BudgetReservation.Status.SETTLED).aggregate(
        value=Sum("actual_cost_usd")
    )["value"] or Decimal("0")
    held = queryset.filter(status__in=[
        BudgetReservation.Status.ACTIVE, BudgetReservation.Status.UNKNOWN
    ]).aggregate(value=Sum("reserved_amount_usd"))["value"] or Decimal("0")
    return settled + held


def budget_snapshot(project=None):
    policy = BudgetPolicy.current()
    start = _month_start()
    reservations = BudgetReservation.objects.filter(created_at__gte=start).exclude(
        status=BudgetReservation.Status.RELEASED
    )
    global_used = _totals(reservations)
    project_used = _totals(reservations.filter(project=project)) if project else None
    project_limit = project.monthly_budget_usd if project and project.monthly_budget_usd is not None else None
    return {
        "enabled": policy.enabled,
        "monthly_budget_usd": str(policy.monthly_budget_usd),
        "execution_reserve_usd": str(policy.execution_reserve_usd),
        "max_output_tokens": policy.max_output_tokens,
        "block_unpriced_models": policy.block_unpriced_models,
        "month_to_date_usd": str(global_used),
        "reserved_and_unpriced_usd": str(
            _totals(reservations.filter(status__in=[
                BudgetReservation.Status.ACTIVE, BudgetReservation.Status.UNKNOWN
            ]))
        ),
        "available_usd": str(max(Decimal("0"), policy.monthly_budget_usd - global_used)),
        "project_monthly_budget_usd": str(project_limit) if project_limit is not None else None,
        "project_month_to_date_usd": str(project_used) if project_used is not None else None,
        "project_available_usd": (
            str(max(Decimal("0"), project_limit - project_used))
            if project_limit is not None and project_used is not None else None
        ),
    }


@transaction.atomic
def reserve_execution_budget(execution):
    policy = BudgetPolicy.objects.select_for_update().filter(pk=1).first()
    if policy is None:
        policy = BudgetPolicy.current()
        policy = BudgetPolicy.objects.select_for_update().get(pk=policy.pk)

    existing = BudgetReservation.objects.select_for_update().filter(execution=execution).first()
    if existing and existing.status in (BudgetReservation.Status.SETTLED, BudgetReservation.Status.UNKNOWN):
        return existing

    project = Project.objects.select_for_update().get(pk=execution.task.project_id)
    amount = policy.execution_reserve_usd if policy.enabled else Decimal("0")
    start = _month_start()
    reservations = BudgetReservation.objects.select_for_update().filter(created_at__gte=start).exclude(
        status=BudgetReservation.Status.RELEASED
    ).exclude(execution=execution)
    global_used = _totals(reservations)
    if policy.enabled and global_used + amount > policy.monthly_budget_usd:
        raise BudgetLimitExceeded(
            "Company AI monthly budget would be exceeded. Adjust the budget or wait for the next billing month."
        )

    if policy.enabled and project.monthly_budget_usd is not None:
        project_used = _totals(reservations.filter(project=project))
        if project_used + amount > project.monthly_budget_usd:
            raise BudgetLimitExceeded(
                f"The monthly AI budget for project '{project.name}' would be exceeded."
            )

    reservation, _ = BudgetReservation.objects.update_or_create(
        execution=execution,
        defaults={
            "project": project,
            "reserved_amount_usd": amount,
            "actual_cost_usd": None,
            "status": BudgetReservation.Status.ACTIVE,
            "settled_at": None,
        },
    )
    return reservation


@transaction.atomic
def authorize_model_request(execution, model_record, system_prompt, user_prompt):
    """Reserve a conservative per-call maximum before sending a provider request."""
    from math import ceil

    policy = BudgetPolicy.current()
    if not policy.enabled:
        return policy.max_output_tokens
    if execution is None:
        if model_record is not None and model_record.pricing_status == "free":
            return policy.max_output_tokens
        raise BudgetLimitExceeded("A budget-reserved execution is required for paid or unpriced model requests.")
    reservation = BudgetReservation.objects.select_for_update().filter(
        execution=execution, status=BudgetReservation.Status.ACTIVE
    ).first()
    if reservation is None:
        raise BudgetLimitExceeded("No active AI budget reservation exists for this execution.")
    if model_record is None:
        if policy.block_unpriced_models:
            raise BudgetLimitExceeded("This provider route has no verified model pricing. Register and price the model before using it.")
        estimated = reservation.reserved_amount_usd
    elif model_record.pricing_status == "free":
        estimated = Decimal("0")
    elif model_record.pricing_status == "paid":
        estimated_input_tokens = Decimal(ceil((len(system_prompt) + len(user_prompt)) / 3))
        estimated = (
            estimated_input_tokens * Decimal(model_record.input_cost_per_million) / Decimal(1_000_000)
            + Decimal(policy.max_output_tokens) * Decimal(model_record.output_cost_per_million) / Decimal(1_000_000)
        )
    elif policy.block_unpriced_models:
        raise BudgetLimitExceeded("The selected model has unknown pricing and is blocked by company policy.")
    else:
        estimated = reservation.reserved_amount_usd

    if reservation.estimated_usage_usd + estimated > reservation.reserved_amount_usd:
        raise BudgetLimitExceeded("This request would exceed the execution's reserved AI spend limit.")
    reservation.estimated_usage_usd += estimated
    reservation.save(update_fields=["estimated_usage_usd"])
    return policy.max_output_tokens


@transaction.atomic
def settle_execution_budget(execution, *, succeeded):
    reservation = BudgetReservation.objects.select_for_update().filter(execution=execution).first()
    if not reservation or reservation.status == BudgetReservation.Status.RELEASED:
        return reservation
    if not succeeded and reservation.estimated_usage_usd <= 0:
        reservation.status = BudgetReservation.Status.RELEASED
        reservation.actual_cost_usd = None
    elif execution.estimated_cost_usd is None:
        # Unknown provider pricing is held against the budget until reconciled.
        reservation.status = BudgetReservation.Status.UNKNOWN
        reservation.actual_cost_usd = None
    else:
        reservation.status = BudgetReservation.Status.SETTLED
        reservation.actual_cost_usd = execution.estimated_cost_usd
    reservation.settled_at = timezone.now()
    reservation.save(update_fields=["status", "actual_cost_usd", "settled_at"])
    return reservation


@transaction.atomic
def update_budget_policy(data):
    policy, _ = BudgetPolicy.objects.select_for_update().get_or_create(pk=1)
    for field in ("monthly_budget_usd", "execution_reserve_usd", "max_output_tokens", "block_unpriced_models", "enabled"):
        if field in data:
            setattr(policy, field, data[field])
    if policy.monthly_budget_usd < 0 or policy.execution_reserve_usd < 0:
        raise ValueError("Budget values cannot be negative.")
    if policy.max_output_tokens < 1 or policy.max_output_tokens > 16000:
        raise ValueError("Maximum output tokens must be between 1 and 16000.")
    if policy.execution_reserve_usd > policy.monthly_budget_usd:
        raise ValueError("Per-execution reserve cannot exceed the monthly budget.")
    policy.save()
    return policy
