# Finance, Invoices and Subscription Operations

## Service plans and subscriptions

Staff manage plans at /api/service-plans/ and subscriptions at /api/subscriptions/. Plans support monthly, annual and one-time intervals. A subscription stores its current billing period and configurable grace period (default 7 days, maximum 30 days).

Celery Beat runs core.tasks.sync_billing_statuses hourly:
- A recurring subscription past its period end becomes Past due during its grace period.
- It becomes Suspended after the grace period.
- A subscription configured to cancel at period end becomes Cancelled.
- Issued invoices past their due date become Overdue.
- One-time plans do not expire through the recurring subscription task.

Clients without any subscription can access the portal while onboarding. When a subscription is suspended or cancelled, project and support access is paused, but the client can still sign in to view invoices and subscription information so billing can be resolved.

## Invoice lifecycle

1. Staff create a draft invoice with one or more line items.
2. The backend calculates line totals, subtotal and total, and assigns a BCL-YYYY-NNNNNN number.
3. Staff explicitly issue the invoice.
4. Issued invoices cannot have line items or tax changed.
5. Draft and void invoices cannot receive confirmed payments.

## Payments and ledger

Staff record a pending payment against an issued or overdue invoice. After verifying the transfer or payment provider record, staff explicitly confirm it. Confirmation is atomic and idempotent:
- Prevents total confirmed payments from exceeding the invoice total.
- Marks the payment confirmed and records the receiver/time.
- Creates exactly one income ledger entry.
- Marks the invoice Paid when the full amount has been received.
- If the invoice belongs to a subscription, successful full payment restores the subscription and advances its period.

The ledger API allows staff to record operating expenses. Income is generated from confirmed client payments to avoid duplicate manual income entries.

## APIs

- /api/service-plans/
- /api/subscriptions/
- /api/invoices/ and /api/invoices/{id}/issue/
- /api/payments/ and /api/payments/{id}/confirm/
- /api/finance/ledger/
- Client portal: /api/portal/invoices/ and /api/portal/subscriptions/

## Limitations

- Payment confirmation is manual. No bank, mobile-money or card gateway is connected.
- No automatic recurring invoice generation or automatic payment collection.
- No tax engine, jurisdiction-specific tax rules, credit notes, refunds workflow, multi-currency FX accounting, or export to an external accounting package.
- Invoice PDFs, email delivery and payment reminders are not implemented.
- The ledger is an operational cash/income-expense register, not a complete double-entry general ledger.
- Verify tax, legal and accounting requirements with a qualified professional before using these records as statutory accounts.
