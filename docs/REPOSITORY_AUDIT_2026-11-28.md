# BC Labs AI — Repository Audit

**Audit date:** 28 November 2026  
**Repository:** `Ghost-Coder23/BClabsIAI`  
**Branch reviewed:** `main`  
**Audit type:** Source-code and configuration review. This document does not claim a live deployment test or a successful test-suite run.

## Executive assessment

**Current maturity: early functional foundation / development prototype. Not production-ready as a company operating system.**

The repository contains a real Django + DRF backend, a Next.js Chairman dashboard, PostgreSQL and Redis/Celery configuration, project/task records, an agent registry, queued text-generation executions, approval gating for selected executions, AI provider credential encryption, model selection/fallback, and basic usage reporting.

The central limitation is that an agent execution currently produces a written AI response. The worker's system prompt explicitly tells the model not to claim it changed files, contacted people, deployed software, or used tools. Agent tool permissions are stored as data but are not connected to an executable tool framework. This is not yet an autonomous workforce.

## 1. Verified implementation

| Area | What is present in source |
|---|---|
| Backend | Django 5.2 range, Django REST Framework, PostgreSQL configuration |
| Frontend | Next.js 16 / React 19 Chairman dashboard |
| Background work | Redis + Celery worker configuration |
| Authentication | Django staff session login/logout, CSRF handling, staff-only access |
| Workforce | Department and Agent models and management endpoints |
| Projects | Project model, create/list/detail UI and API |
| Tasks | Task model, project filtering, assignment and status updates |
| Agent execution | Execution records, Celery queueing, status/result capture |
| Approval gate | Executions configured as approval-required wait for explicit staff approval |
| AI provider management | Provider CRUD, encrypted API keys, connection test against `/models` |
| Model registry | Model ID, capabilities, context window, pricing metadata and enabled/default flags |
| Routing | Smart candidate ranking and fixed-model selection; provider fallback |
| Usage | Successful execution token counts, latency and estimated cost summary |
| Documentation | Local development and OpenRouter setup/testing guides |

## 2. Important boundaries and gaps

### A. Agents do not yet perform real-world work

- The execution worker only asks the model for a written result.
- There is no implemented tool execution framework for agents.
- `allowed_tools` is stored on Agent records but is not enforced by a tool runner.
- No verified ability to read/write project files, operate GitHub issues/commits, send email/WhatsApp, update CRM records, issue invoices or deploy applications from an agent task.
- Agent execution is not equivalent to a department workflow.

### B. Company departments and business operations are missing

The current core data models are Department, Agent, Project, Task, AgentExecution, AIProvider and AIModel. The reviewed model set does not include operational modules for:

- CRM, leads, contacts, opportunities and sales pipeline
- Quotes, contracts, subscriptions, invoices, receipts and payment reconciliation
- Client onboarding, client portal and support ticketing
- Marketing campaigns and outreach tracking
- HR, recruitment, staff records and payroll
- Finance ledger, budgets, approvals and financial reporting
- Knowledge base and customer communications
- WhatsApp, email and website-chat integration workflows

### C. Governance, security and isolation need strengthening

- There is no dedicated audit-event model recording who performed each sensitive action, what changed and when.
- There are no spend budgets, hard usage caps or project-level cost controls.
- Project and task querysets are not tenant-scoped. The current staff-only access model is an internal prototype, not a safe multi-client portal.
- Approval is currently an execution-level gate. It is not yet a general approval workflow for purchases, financial actions, contracts, client communications or deployments.
- Provider base URLs are configurable and requests use Python's URL opener without a production-grade outbound destination/SSRF policy. This needs hardening before accepting untrusted provider configuration.
- Production security settings, secret rotation, HTTPS, secure cookies, database backups, monitoring and restore procedures still need a deployment review.

### D. Browser QA and software delivery are not implemented

- No Playwright dependency or browser test runner was found in the reviewed frontend package manifest.
- No browser session recording/replay workflow was found.
- No automated bug-to-developer-to-retest loop is present.
- No controlled build/test/deploy pipeline is exposed as an agent tool.
- GitHub integration is listed as a foundation in the README, but an end-to-end autonomous repository workflow was not verified in this audit.

### E. Deployment is development-oriented

The checked-in Docker Compose configuration starts Django with `runserver` and Next.js with `npm run dev`. The environment example contains development defaults. These are suitable for local development, not a hardened production deployment.

The OpenRouter guide also correctly states that OpenRouter has only been manually tested outside the app; an OpenRouter provider saved in the application, provider connection test from the deployment and agent execution through that deployment remain unverified.

## 3. Existing automated tests

The inspected `backend/core/tests.py` contains **23 test methods** covering:

- Health endpoint
- Anonymous/staff access and session authentication
- Department/agent registry
- Project and task creation/filtering/assignment
- Execution queueing and approval-required behaviour
- Worker result persistence and task review status
- API-key encryption and write-only secret handling
- Provider connectivity response handling
- Default provider/model selection
- Smart routing, free-model preference and fallback
- Paid/unknown cost calculation and usage summary

**Important:** this audit counted and inspected the tests but did not execute them. The combined commit-status query for the audit's documentation commit returned no status checks. Do not interpret that as a passing CI run.

There is no browser-level test coverage verified in this review. Frontend build/lint status has not been established.

## 4. Priority completion roadmap

Work in the following order. Do not build every department in parallel before the platform foundation is safe.

### P0 — Stabilise and prove the current vertical slice

1. Run backend tests and fix failures.
2. Run frontend lint, TypeScript checks and production build.
3. Add CI workflows that run backend tests and frontend checks on every push to main.
4. Add integration tests for provider encryption, real mocked chat completion, task execution, failure handling and Celery queue behaviour.
5. Complete OpenRouter setup from the application UI using a newly rotated API key; verify provider test and a real agent response from a controlled test project.
6. Add visible execution history and a usable approvals inbox; remove or clearly label placeholder navigation.
7. Add structured error handling, retry policy and idempotency protections for background jobs.

**Exit criteria:** A user can log in, configure a provider, register a model, create a project/task, assign an agent, execute a prompt, approve a gated execution, see the result and inspect usage. The full flow passes automated tests.

### P1 — Security and operating controls

1. Add an append-only audit trail for authentication, configuration changes, approvals, agent executions and sensitive actions.
2. Add role-based permissions rather than treating all staff users as equivalent administrators.
3. Add project/client ownership and enforce object-level access on every API queryset and mutation.
4. Add model/provider allowlists, outbound URL/SSRF protections, request timeouts and safe error redaction.
5. Add usage budgets, configurable hard limits, alerts and a safe stop switch.
6. Add production deployment configuration, secret management, TLS, secure cookies, backups, monitoring and restore tests.

**Exit criteria:** No cross-client data access; privileged actions are attributable; spend can be bounded; secrets and production infrastructure are protected.

### P2 — Real agent tools and controlled software delivery

1. Define a typed tool registry with schemas, permissions, execution timeouts and audit events.
2. Implement safe read-only tools first: project context, approved documentation, GitHub repository inspection and test-result retrieval.
3. Add human-approved write tools: issue creation, branch/commit operations and pull-request creation.
4. Add sandboxed code execution and test runners.
5. Add Playwright browser tests, screenshots/video artifacts and reproducible run reports.
6. Add a developer-fix → automated retest → human review workflow.
7. Keep production merge/deployment behind explicit Chairman approval.

**Exit criteria:** Agents can complete bounded software tasks through real tools, with reproducible evidence and no unrestricted production access.

### P3 — Run BC Labs business operations

1. CRM: leads, contacts, companies, opportunities, pipeline and activity history.
2. Sales: proposals, quotations, contracts and follow-up automation.
3. Client operations: onboarding, client portal, support tickets and service history.
4. Finance: subscriptions, invoices, receipts, expenses, budgets and reconciliation.
5. Marketing: campaigns, consent-aware contact management, outreach and attribution.
6. Project delivery: milestones, timesheets, client updates and acceptance.
7. Integrations: email, WhatsApp and website chat, with message logs and permissions.
8. Management reporting: revenue, pipeline, delivery performance, agent costs and profitability.

**Exit criteria:** Routine internal company workflows can be operated through the platform with clear human oversight and reconciled records.

## 5. Immediate next development sprint

The first sprint should focus only on P0:

1. Establish a reproducible local test environment.
2. Run and record backend test results.
3. Run frontend lint and production build.
4. Add/repair CI.
5. Fix any failures before expanding features.
6. Complete one end-to-end OpenRouter agent execution.
7. Add a proper execution/approval experience and test it.

No real client financial records, confidential client files or production credentials should be entrusted to the platform until P1 security and governance exit criteria are met.

## 6. Audit conclusion

BC Labs AI is a meaningful technical foundation, not a finished company operating system. Continue development on `main` with small, verifiable changes. Every milestone should include code, automated tests, observable evidence and updated documentation. Feature labels or mock UI must never be treated as proof that an operation is implemented.
