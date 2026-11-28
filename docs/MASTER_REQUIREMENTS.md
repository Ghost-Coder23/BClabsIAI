# BC Labs AI — Master Requirements

**Target:** Working MVP by 31 December 2026  
**Product owner:** BC Labs Chairman  
**Status:** Initial baseline; requirements will evolve through implementation.

## 1. Product vision

Build an integrated operating platform for BC Labs in which AI agents support the work of a software company: researching markets, managing leads, supporting clients, coordinating projects, developing software, testing applications and assisting operations.

This is not an unrestricted autonomous system. Agents operate under identity, role, project scope, budgets and explicit permissions. The Chairman retains authority over strategy and high-impact decisions.

## 2. Users and roles

- **Chairman:** full executive visibility; approves sensitive actions and production releases.
- **Administrator:** manages platform configuration and user access within delegated authority.
- **Department Manager:** oversees a department, its agents, tasks and reports.
- **Developer / Staff:** works on assigned projects and tasks.
- **Finance Officer:** manages financial records and payment verification.
- **AI Agent:** executes permitted tasks through scoped tools and records its activity.
- **Client:** accesses only their own organization, projects and support information.

Permissions must be enforced by the backend, not merely hidden in the UI.

## 3. Departments

1. Central Orchestration
2. Marketing
3. Sales
4. Client Support
5. Finance
6. Project Management
7. Software Development
8. QA and Browser Testing
9. DevOps and Infrastructure
10. Technical Operations
11. Management and Reporting

The MVP establishes the core agent, project, task and approval foundations. Department-specific automation will be delivered incrementally.

## 4. Confirmed operating decisions

- Model assignment: smart, based on task requirements, capability, cost and availability.
- Provider failure: automatic fallback to a compatible configured provider/model.
- API key ownership: support both company-owned and client-owned credentials.
- Configuration scope: global and project-specific.
- AI hosting: support hosted providers and self-hosted model endpoints.
- AI spending: balanced model spending with configurable budgets and limits.
- Git workflow: feature branches, review and pull requests; protected production branch.
- Production merge and deployment: require authorized human approval.
- Browser QA: Playwright.
- Bug workflow: developer fix followed by automated QA retest.
- Client communications: routine communication can be autonomous within approved policies; sensitive matters escalate.
- Reporting: dashboard plus configurable email/WhatsApp notifications.
- Multi-project management: coordinated projects with strict isolation.
- Client billing: hybrid billing arrangements.
- Support after subscription expiry: basic account assistance remains; contracted service restrictions follow the agreement.
- Grace period: default seven days, configurable per subscription; normal contracted service continues during grace.
- Sales handles prospects and new-product opportunities. Support handles existing-client issues. Finance owns payment verification and financial records.

## 5. MVP functional requirements

### 5.1 Identity and access
- Secure staff login and logout.
- Role-based access control.
- Server-side permission checks.
- Session and authentication security.
- Initial single-company workspace, designed so client/project isolation can be extended safely.

### 5.2 Chairman command centre
- Summary of active projects, tasks, agents and pending approvals.
- Agent health and current activity.
- Recent events, failures and audit entries.
- Usage/cost summary when provider usage data is available.
- Clear navigation to management workspaces.

### 5.3 Agent management
- Create, edit, enable and disable agent definitions.
- Assign department, role, responsibilities and permitted tools.
- Configure model policy at global or project scope.
- View task history, status, errors and usage.
- Agents must not receive tools or data beyond their authorization.

### 5.4 AI provider and model management
- Register provider configurations and model identifiers.
- Support company and client credential ownership.
- Encrypt credentials at rest; never return secret values to frontend clients.
- Test connectivity without exposing credentials.
- Smart routing with policy-based fallback.
- Configure budgets, usage limits and allowed models.
- Record model, provider, project, task, tokens and estimated cost where available.

### 5.5 Projects and tasks
- Create and manage projects.
- Assign agents and human contributors.
- Create tasks with status, priority, due date and project scope.
- Record task attempts, outputs, failures and timestamps.
- Prevent cross-project access.

### 5.6 Approvals and audit
- Approval queue for sensitive actions.
- Record requester, action, scope, reason, decision and timestamp.
- Support approve/reject with an optional comment.
- Audit security-sensitive changes and agent tool execution.
- An approval decision must be checked again at execution time.

### 5.7 GitHub integration foundation
- Connect authorized repositories.
- Read repository and branch metadata.
- Use feature branches and pull requests.
- Keep production branches protected.
- Require approval before production merge or deployment.
- Store integration credentials securely and use least-privilege permissions.

## 6. Security and reliability requirements

- No secrets in source control, logs, browser storage or API responses.
- Encrypt provider and integration credentials.
- Apply role and project checks to every relevant API operation.
- Validate tool calls against agent permissions and approval policies.
- Keep an immutable or append-only audit record for critical events.
- Rate-limit sensitive endpoints and protect authentication flows.
- Back up the database and document restoration.
- Isolate browser sessions and execution environments by project.
- Fail safely when authorization, budget or approval checks cannot be verified.

## 7. Explicitly out of the first MVP

The first release will not attempt fully autonomous operation of every department. Advanced marketing campaigns, complete CRM, client portal, WhatsApp automation, invoicing, production deployment automation and unrestricted coding agents will follow after the core platform is stable.

## 8. MVP acceptance criteria

The MVP is considered working when:

1. An authorized Chairman can log in.
2. The dashboard loads real data from the backend.
3. An administrator can create and manage agents.
4. A provider can be configured without exposing its secret.
5. A test AI task can be submitted, routed and recorded.
6. A project and task can be created and assigned.
7. An agent can only access its permitted project/tools.
8. A sensitive action appears in the approval queue and cannot execute without approval.
9. Agent activity and failures are visible in history.
10. The application can be started from documented local setup instructions.
