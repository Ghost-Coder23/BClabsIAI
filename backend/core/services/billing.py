import calendar
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from core.models import (
    ClientSubscription, FinanceLedgerEntry, Invoice, Payment,
)


class BillingError(Exception):
    pass


def client_portal_entitled(client, now=None):
    now = now or timezone.now()
    subscriptions = list(client.subscriptions.all())
    if not subscriptions:
        # Newly onboarded clients can access the portal before their first paid plan is assigned.
        return True
    for subscription in subscriptions:
        if subscription.plan.billing_interval == "one_time" and subscription.status in (
            ClientSubscription.Status.TRIAL, ClientSubscription.Status.ACTIVE
        ):
            return True
        grace_end = subscription.current_period_end + timedelta(days=subscription.grace_period_days)
        if now <= grace_end and subscription.status in (
            ClientSubscription.Status.TRIAL,
            ClientSubscription.Status.ACTIVE,
            ClientSubscription.Status.PAST_DUE,
        ):
            return True
    return False


def _advance_period(value, interval):
    if interval == "annual":
        year = value.year + 1
        day = min(value.day, calendar.monthrange(year, value.month)[1])
        return value.replace(year=year, day=day)
    if interval == "monthly":
        month = value.month + 1
        year = value.year
        if month == 13:
            month = 1
            year += 1
        day = min(value.day, calendar.monthrange(year, month)[1])
        return value.replace(year=year, month=month, day=day)
    return value + timedelta(days=1)


@transaction.atomic
def confirm_payment(payment_id, actor):
    payment = Payment.objects.select_for_update(of=("self",)).select_related(
        "invoice", "invoice__client", "invoice__subscription", "invoice__subscription__plan"
    ).get(pk=payment_id)
    if payment.status == Payment.Status.CONFIRMED:
        return payment
    if payment.status != Payment.Status.PENDING:
        raise BillingError("Only pending payments can be confirmed.")
    invoice = Invoice.objects.select_for_update().get(pk=payment.invoice_id)
    if invoice.status in (Invoice.Status.DRAFT, Invoice.Status.VOID):
        raise BillingError("A draft or void invoice cannot accept a confirmed payment.")
    paid_before = Payment.objects.filter(
        invoice=invoice, status=Payment.Status.CONFIRMED
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0")
    if paid_before + payment.amount > invoice.total_amount:
        raise BillingError("This payment would exceed the invoice's outstanding balance.")

    payment.status = Payment.Status.CONFIRMED
    payment.received_at = timezone.now()
    payment.received_by = actor
    payment.save(update_fields=["status", "received_at", "received_by"])

    FinanceLedgerEntry.objects.create(
        entry_type=FinanceLedgerEntry.EntryType.INCOME,
        category="Client payment",
        description=f"Payment for invoice {invoice.number}",
        amount=payment.amount,
        currency=invoice.currency,
        entry_date=timezone.localdate(),
        client=invoice.client,
        invoice=invoice,
        payment=payment,
        created_by=actor,
    )
    total_paid = paid_before + payment.amount
    if total_paid >= invoice.total_amount:
        invoice.status = Invoice.Status.PAID
        invoice.save(update_fields=["status", "updated_at"])
        if invoice.subscription_id:
            subscription = ClientSubscription.objects.select_for_update().select_related("plan").get(
                pk=invoice.subscription_id
            )
            now = timezone.now()
            anchor = max(now, subscription.current_period_end)
            subscription.current_period_start = now
            subscription.current_period_end = _advance_period(anchor, subscription.plan.billing_interval)
            subscription.status = ClientSubscription.Status.ACTIVE
            subscription.cancel_at_period_end = False
            subscription.save(update_fields=[
                "current_period_start", "current_period_end", "status",
                "cancel_at_period_end", "updated_at",
            ])
    return payment


@transaction.atomic
def refresh_subscription_statuses():
    now = timezone.now()
    changed = []
    subscriptions = ClientSubscription.objects.select_for_update().filter(
        status__in=[
            ClientSubscription.Status.TRIAL,
            ClientSubscription.Status.ACTIVE,
            ClientSubscription.Status.PAST_DUE,
        ],
        current_period_end__lt=now,
    ).exclude(plan__billing_interval="one_time")
    for subscription in subscriptions:
        grace_end = subscription.current_period_end + timedelta(days=subscription.grace_period_days)
        if subscription.cancel_at_period_end:
            subscription.status = ClientSubscription.Status.CANCELLED
        elif now <= grace_end:
            subscription.status = ClientSubscription.Status.PAST_DUE
        else:
            subscription.status = ClientSubscription.Status.SUSPENDED
        subscription.save(update_fields=["status", "updated_at"])
        changed.append(subscription.pk)

    Invoice.objects.filter(
        status=Invoice.Status.ISSUED, due_date__lt=timezone.localdate()
    ).update(status=Invoice.Status.OVERDUE, updated_at=now)
    return changed
