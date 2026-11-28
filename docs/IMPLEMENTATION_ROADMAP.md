# BC Labs AI — MVP Implementation Roadmap

**Deadline:** 31 December 2026  
**Planning baseline:** 28 November 2026  
**Delivery principle:** prioritize a reliable, demonstrable vertical slice over a wide set of unfinished departments.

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
- Test each feature before moving on.
- Keep the main branch stable.
- Use feature branches for significant changes.
- Record decisions and blockers in the repository.
- Do not claim a feature is complete until its acceptance criteria pass.
