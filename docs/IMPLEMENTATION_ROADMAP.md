# BC Labs AI — MVP Implementation Roadmap

**Deadline:** 31 December 2026  
**Planning baseline:** 28 November 2026  
**Delivery principle:** prioritize a reliable, demonstrable vertical slice over a wide set of unfinished departments.

**Current status update:** 1 December 2026

## Current delivery status

The original phase dates above are the planning baseline, not a claim that every milestone has been completed. The repository now contains substantially more than the initial foundation:

### Implemented in the repository
- Django/DRF backend, Next.js dashboard, PostgreSQL, Redis and Celery architecture.
- Staff session authentication, client memberships and a client portal with account-scoped project/ticket/invoice/subscription views.
- Department and agent registry, projects, tasks, agent execution, approvals and audit events.
- Encrypted AI provider credentials, model management, routing/fallback, usage tracking and budget reservations.
- Browser automation with Playwright, browser profiles, execution audit and recovery controls.
- CRM leads, client accounts, support tickets, subscriptions, invoices, payment confirmation and finance ledger.
- Marketing campaign drafting and recipient selection. Outbound delivery connectors are not connected.
- Project milestones, completion timestamps and task-level time entries.
- GitHub Development Agent with scoped repository inspection, proposed diffs, Chairman approval, non-force commits and CI monitoring/approval-gated repair proposals.
- Production Docker Compose, Gunicorn, WhiteNoise, standalone Next.js image, host Nginx example, environment template and PostgreSQL backup script.

### Verified
- GitHub Actions has passed Django checks/tests, migration checks, frontend lint, TypeScript and Next.js build on recent commits.
- The production Compose file parses successfully in CI.
- The Playwright-enabled backend image builds and headless Chromium smoke testing passes.
- A full production-stack smoke test passed on commit `aa41a13` (container builds, database migrations, backend health, frontend route and Celery worker response). The allowed-host health check and PostgreSQL backup archive verification also passed in CI on commit `8f0c0ae`. A subsequent hardening change moved backend/worker/Beat to a non-root UID; its CI validation is pending.

### Not yet production-ready / still required
1. Complete authorization review across every API and object relationship; client-facing access must remain limited to the dedicated portal until this is signed off.
2. Complete the production Compose end-to-end smoke test and resolve any failures.
3. Configure real domain, TLS, server secrets, AI provider, GitHub token, backups and monitoring on the target VPS.
4. Perform a real database backup and restore rehearsal, and verify host-loss recovery.
5. Connect and test real email/WhatsApp providers, consent/unsubscribe controls and confirmed delivery receipts before enabling outbound campaigns or support notifications.
6. Integrate a real payment provider or documented manual reconciliation workflow; payment confirmation is currently a staff action, not a bank/payment-gateway webhook.
7. Test full customer journeys with separate staff and client accounts, including subscription expiry and the configured grace period.
8. Complete cost controls, operational alerting and security review before enabling autonomous production actions.

**Release status:** development and CI are active; no live production deployment or customer acceptance test has been performed. A green CI run is not a production certification.

## Phase 1 — Foundation (28 Nov–4 Dec)

- Establish repository structure and development conventions.
- Scaffold Django API and Next.js frontend.
- Configure PostgreSQL and Redis/Celery locally.
- Implement authentication and initial roles.
- Establish a premium dashboard shell and navigation.
- Add health endpoint, environment configuration and setup documentation.

**Exit criteria:** a developer can start the stack locally, log in and see a dashboard backed by the API.

## Phase 2 — Core operating model (5–11 Dec)

- Implement departments and agent registry.
- Implement projects and project membership.
- Implement task creation, assignment and lifecycle.
- Add task history and audit events.
- Add role and project-scope permission tests.

**Exit criteria:** Chairman can create a project, define an agent and assign/view tasks without cross-project access.

## Phase 3 — AI gateway (12–18 Dec)

- Implement provider configuration and encrypted credential storage.
- Add one hosted AI provider adapter first.
- Implement model catalogue/configuration and smart routing policy.
- Add compatible fallback behavior.
- Add test connection and task execution.
- Record model/provider usage and cost estimates.
- Enforce budgets and project-specific configuration.

**Exit criteria:** a permitted agent task can run through the gateway, record its result and usage, and fail safely when provider access is unavailable.

## Phase 4 — Approvals and GitHub foundations (19–24 Dec)

- Implement approval queue and decision history.
- Gate sensitive actions on approval.
- Connect an authorized GitHub repository.
- Read repository and branch information.
- Prepare feature-branch and pull-request workflow.
- Add operational event and failure views.

**Exit criteria:** sensitive actions cannot proceed without a valid approval; GitHub integration can inspect an authorized repository safely.

## Phase 5 — Stabilization and demo (25–31 Dec)

- Fix critical defects.
- Add end-to-end tests for login, projects, agents, tasks and approvals.
- Improve dashboard responsiveness and empty/loading/error states.
- Add deployment configuration and backup instructions.
- Verify permissions, secret redaction and audit coverage.
- Prepare a working demonstration and known-limitations document.

**Exit criteria:** repeatable local or hosted deployment, working Chairman workflow, AI task execution, approvals, and clear operational status.

## Scope protection

If time becomes constrained, prioritize in this order:
1. Secure login and dashboard.
2. Projects, agents and task lifecycle.
3. One working AI provider integration.
4. Approval workflow and audit trail.
5. GitHub read/integration foundation.
6. Advanced automation and additional departments.

Playwright execution, WhatsApp automation, full CRM/finance workflows, client portal and production auto-deployment are not deadline-critical unless the core platform is ahead of schedule.

## Working cadence

- Deliver small working increments.
- Test each feature before moving on; do not mark it complete until the relevant GitHub Actions checks pass.
- Keep the main branch stable.
- Work directly on `main` as requested; do not create branches or pull requests unless the Chairman changes this instruction.
- Record decisions and blockers in the repository.
- Do not claim a feature is complete until its acceptance criteria pass.
