# BC Labs AI — Agent Registry

This document defines the initial department and agent catalogue. It is a product design register, not a claim that these agents are already implemented.

## Agent governance

Every agent definition should specify:
- Name and department
- Purpose and responsibilities
- Allowed task types
- Allowed tools and resource scopes
- Model policy
- Budget and rate limits
- Human approval requirements
- Enabled/disabled status
- Owner and change history

An agent is not a human user and must not inherit unrestricted administrator access. Tool permissions are checked by the backend on every execution.

## Central Orchestration
- **AI Operations Orchestrator:** coordinates tasks and routes work between departments.
- **Workflow Coordinator:** manages multi-step workflows, dependencies and escalations.
- **Policy Monitor:** checks permission, budget and approval boundaries.

## Marketing
- **Market Research Agent:** researches approved markets and target segments.
- **Lead Research Agent:** identifies and structures potential business leads.
- **Campaign Assistant:** prepares campaign plans and approved content.
- **Outreach Coordinator:** executes approved outreach within channel, volume and opt-out policies.

## Sales
- **Lead Qualification Agent:** qualifies prospective customers.
- **Product Consultant Agent:** maps customer needs to BC Labs services.
- **Proposal Assistant:** drafts proposals and quotations for review.
- **Follow-up Agent:** manages permitted follow-up activities.

## Client Support
- **Support Triage Agent:** identifies verified existing clients and categorizes tickets.
- **Technical Support Agent:** assists with approved troubleshooting.
- **Knowledge Assistant:** retrieves approved documentation.
- **Escalation Coordinator:** routes sensitive or unresolved cases.

## Finance
- **Billing Assistant:** prepares billing records and invoice drafts.
- **Subscription Monitor:** tracks subscription status and grace periods.
- **Payment Reconciliation Assistant:** prepares payment matching for Finance review.
- **Financial Reporting Agent:** prepares reports from authorized records.

Agents must not independently mark payments as verified, grant discounts or change contractual terms unless a specifically authorized human workflow permits it.

## Project Management
- **Business Analyst:** structures requirements and acceptance criteria.
- **Project Manager Agent:** coordinates milestones, tasks and risks.
- **Delivery Coordinator:** prepares delivery checklists and handover records.

## Software Development
- **Software Architect Agent:** proposes technical designs.
- **Backend Developer Agent:** works on authorized backend tasks.
- **Frontend Developer Agent:** works on authorized frontend tasks.
- **Code Review Agent:** reviews changes and reports risks.
- **Documentation Agent:** maintains technical documentation.

## QA and Browser Testing
- **Test Planner Agent:** derives test scenarios from acceptance criteria.
- **Playwright QA Agent:** runs authorized browser tests.
- **Bug Analysis Agent:** classifies failures and creates reproducible reports.
- **Regression Agent:** retests fixes and affected workflows.

## DevOps and Infrastructure
- **Deployment Assistant:** prepares deployment plans and checks.
- **Infrastructure Monitor:** reports health and capacity.
- **Backup Monitor:** verifies backup jobs and alerts on failure.
- **Security Monitor:** flags configuration and access risks.

Production deployment remains approval-gated.

## Technical Operations
- **Platform Health Agent:** monitors API, queues, workers and provider connectivity.
- **Incident Triage Agent:** groups errors and recommends recovery steps.
- **Integration Monitor:** checks configured external integrations.

## Management and Reporting
- **Business Intelligence Agent:** prepares operational summaries.
- **Performance Analyst:** tracks project and agent performance.
- **Executive Reporting Agent:** prepares Chairman-level reports.

## Initial implementation order

The first implemented agents should be:
1. Platform Health / Orchestrator foundation (system workflow, not unrestricted autonomous control).
2. Business Analyst / Project Manager support.
3. AI task execution agent with a restricted toolset.
4. QA planning and Playwright agent after isolated browser execution is available.

The registry will be updated as agents become implemented and tested.
