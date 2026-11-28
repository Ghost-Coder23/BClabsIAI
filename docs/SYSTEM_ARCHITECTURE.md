# BC Labs AI — System Architecture

**Status:** Proposed baseline for the December 2026 MVP.

## 1. Architecture approach

Start as a **modular monolith** with clear domain boundaries. This is faster to build, test and operate than a distributed microservice system on the initial infrastructure. Background workers handle long-running AI and integration tasks. Components can be separated later when justified.

## 2. Proposed stack

- Frontend: Next.js, TypeScript
- Backend: Django, Django REST Framework
- Primary database: PostgreSQL
- Queue and cache: Redis
- Background execution: Celery
- Browser automation: Playwright, introduced after the core task engine
- Local/deployment packaging: Docker Compose

## 3. Logical components

### Frontend
Chairman dashboard and management workspaces. The browser communicates with the backend API and never receives provider secrets or privileged integration tokens.

### Backend API
Owns authentication, authorization, business rules, validation and data access. Suggested Django apps:

- accounts — users, roles and access policies
- organizations — company/client workspaces and membership
- projects — projects, environments and project membership
- agents — agent definitions, departments, tools and status
- tasks — task lifecycle, attempts and results
- ai_gateway — providers, models, routing and usage
- approvals — approval requests and decisions
- audit — security and operational events
- integrations — GitHub and later communication channels
- operations — health checks and system settings

### AI gateway
A provider-neutral interface that:
1. Receives a task and its constraints.
2. Resolves allowed project/global model policy.
3. Selects a capable model using smart routing.
4. Enforces budget and credential ownership.
5. Calls the provider.
6. Falls back only to a compatible, permitted model.
7. records usage, cost estimates and provider errors.

Provider credentials are decrypted only within trusted backend execution paths and are never returned to the frontend or ordinary agent prompts.

### Task and worker system
Celery workers process AI calls, integration jobs and other long-running operations. Each job carries a task identity, actor/agent identity, project scope, correlation ID and authorization context. Workers re-check permissions before sensitive actions.

### Database
PostgreSQL stores users, roles, projects, agent definitions, tasks, provider metadata, encrypted credentials, approvals, audit events and usage records.

### Redis
Used for Celery queues and short-lived cache/coordination data. It is not the source of truth for business records.

## 4. Core execution flow

1. User or approved workflow creates a task.
2. Backend validates the user, project and requested action.
3. Task is stored with an auditable identity and scope.
4. Worker loads the agent policy and permitted tools.
5. AI gateway selects a compatible model and credential.
6. Worker executes the permitted operation.
7. Result, usage and events are recorded.
8. Sensitive actions pause for approval.
9. Authorized approval is checked before execution resumes.
10. Dashboard reflects task and agent status.

## 5. Multi-project isolation

Every project-owned record must carry a project or organization relationship where appropriate. API querysets must be scoped by membership and role. Agent execution contexts must contain only the current project's authorized files, secrets, tools and integration access.

Never rely on a project ID supplied by the client as proof of access. Verify membership server-side. Cross-project access tests are required before client workspaces are enabled.

## 6. Approval boundaries

Human approval is required for at least:
- Production deployment and production merge.
- Pricing exceptions, contractual commitments and material scope changes.
- Budget increases beyond delegated limits.
- Sensitive client or financial commitments.
- High-risk destructive operations.

Agents may prepare the action and supporting evidence, but cannot bypass the approval service. Approval records are bound to the exact action and scope.

## 7. GitHub and browser automation

GitHub access will use least-privilege authorization. Development work should use feature branches and pull requests. Production branches remain protected.

Playwright runs must use isolated browser contexts and project-specific credentials. Capture screenshots, console/network failures and test outcomes without leaking secrets or unrelated client data.

## 8. Deployment topology

Initial deployment target: one Docker Compose environment containing:
- Next.js frontend
- Django API
- Celery worker
- Celery beat only if scheduled jobs are needed
- PostgreSQL
- Redis
- Reverse proxy

The initial VPS may host the control plane and light workloads. Browser execution and self-hosted AI inference can be moved to separate workers or machines when capacity requires it. Do not assume a small VPS can safely run heavy browser or model workloads.

## 9. Observability

Every task and integration execution should include:
- Unique task/run ID
- Agent and project identity
- Start/end timestamps
- Status and retry count
- Provider/model where applicable
- Token usage and cost estimate where available
- Structured error category
- Audit event for sensitive operations

Logs must redact secrets and sensitive client data.

## 10. Architecture decisions still open

- Exact authentication approach and session/token strategy.
- Whether the initial frontend uses a component library or a custom design system.
- Specific AI provider adapters for the first integration.
- Hosting location and production domain.
- Whether a separate browser-worker host is needed for the first Playwright release.

These choices will be made when implementation reaches the relevant feature.
