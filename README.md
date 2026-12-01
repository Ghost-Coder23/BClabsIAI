# BC Labs AI

**Technology that works for business.**

BC Labs AI is the operating platform for an AI-enabled software company. It coordinates people, AI agents, projects, client operations and software delivery through one controlled workspace.

The Chairman remains in control of strategy, budgets, sensitive commitments and production releases. AI agents may execute approved routine work within explicit permissions, budgets and project boundaries.

## Project goal

Deliver a usable first MVP by **31 December 2026**.

## MVP capabilities

- Chairman login and executive dashboard
- Department and AI agent registry
- AI provider/model configuration with secure credential handling
- Smart model routing and compatible provider fallback
- Projects, tasks and agent task assignment
- Approval queue and audit trail
- Controlled Playwright browser automation with per-agent tool permissions and Chairman approval for state-changing actions
- Usage and cost tracking foundations
- GitHub repository explorer and Chairman-approved AI code proposals/commits to main
- Automated backend/frontend CI workflow
- Background job processing and operational health

## Proposed technology

| Layer | Starting choice |
|---|---|
| Backend API | Django + Django REST Framework |
| Frontend | Next.js |
| Database | PostgreSQL |
| Background jobs | Redis + Celery |
| Browser automation / QA | Playwright (controlled tool registry) |
| Deployment | Docker Compose |

This is a modular-monolith starting point. Services will only be split out when real scale or isolation requirements justify it.

## Repository structure

- `backend/` — Django API and domain apps
- `frontend/` — Next.js Chairman dashboard
- `docs/` — requirements, architecture and delivery plan
- `infra/` — local and deployment infrastructure
- `scripts/` — developer and operational scripts

## Development principles

1. Security and tenant/project isolation from the beginning.
2. No secrets, API keys or passwords committed to Git.
3. Human approval for sensitive financial, contractual and production actions.
4. Every agent action must be attributable, permission-checked and auditable.
5. Build a working vertical slice before adding more departments.
6. Keep client data and project resources isolated.

## Current status

The project includes the Chairman dashboard foundation, department/agent registry, projects and tasks, provider/model management, encrypted provider-key storage, smart model routing, provider fallback, and usage/cost reporting foundations. OpenRouter has been manually verified from Windows PowerShell, but it has **not yet been configured in the deployed BC Labs AI application**. Follow the [OpenRouter setup and end-to-end testing guide](docs/OPENROUTER_SETUP_AND_TESTING.md) before treating the integration as complete.

## Getting started

See [Local Development Setup](docs/LOCAL_DEVELOPMENT.md) for Docker-based instructions to run the current scaffold. For the browser execution safety model, configuration, and current limitations, read [Controlled Browser Automation](docs/CONTROLLED_BROWSER_AUTOMATION.md). For repository inspection, code proposal review and approved GitHub commits, read [GitHub Development Agent](docs/GITHUB_DEVELOPMENT_AGENT.md).


### Isolated pre-approval validation

The Development Agent now tests each proposed patch on a temporary `bclabs-ai/validate/...` Git ref before enabling Chairman approval. The full backend and frontend CI workflow runs against that exact patch. `main` remains unchanged during validation, and temporary refs are deleted after a terminal result. Failed, unavailable, or pending validation blocks approval; the Chairman can still reject the proposal.


### AI budget controls

BC Labs AI includes Chairman-managed company monthly spending limits, per-execution reservations, optional project monthly caps, per-request model-price preflight, maximum output-token limits, and a default block on models without verified pricing. Unknown costs and failed calls that may have incurred usage remain reserved rather than being silently treated as free. Configure these controls in **Usage & Costs** (/usage).


### CRM, client accounts and support

The internal Sales CRM tracks leads and converts Won opportunities into client accounts. Staff can create client memberships, link delivery projects to client organizations, and manage support tickets. Registered client users authenticate separately and receive a tenant-scoped portal for their own projects and support conversations; internal ticket notes and staff APIs are not exposed. See docs/CLIENT_OPERATIONS.md for onboarding and current limitations.


### Finance and subscriptions

Staff can define service plans, manage client subscriptions with configurable grace periods, issue invoices, record and confirm payments, and track an income/expense ledger. Confirmed payments are posted atomically to the ledger; suspended clients retain billing access while project and support access is paused. Payment gateway integration, automated recurring collections, invoice PDFs and full double-entry accounting remain future work. See docs/BILLING_FINANCE.md.


### Marketing campaign studio

Staff can draft email, WhatsApp, social and website campaigns, prepare message content, select CRM leads or client accounts as recipients, and track campaign records. Outbound delivery is intentionally disabled until real channel connectors, consent controls and delivery receipts are integrated. See docs/MARKETING_OPERATIONS.md.


### Project delivery management

Project workspaces include task boards, AI agent execution, milestone planning with completion timestamps, and task-level time tracking. Client users receive safe milestone summaries only; internal task execution and time logs remain staff-only. See docs/PROJECT_DELIVERY.md.


### Production deployment baseline

A separate `docker-compose.production.yml` stack is provided for deployment: Gunicorn, WhiteNoise, standalone Next.js, private PostgreSQL/Redis services, health checks and host-Nginx TLS termination. The original `docker-compose.yml` remains development-only. Start with `docs/PRODUCTION_DEPLOYMENT.md` and `.env.production.example`; do not expose the development stack publicly. A successful CI run does not mean the application has been deployed or security-certified.
