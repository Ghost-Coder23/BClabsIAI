# Agent Registry API

The first workforce module introduces departments and agent definitions. It does not yet execute agents or call AI providers.

## Authentication

Registry and command-summary endpoints require an authenticated Django staff user. For this foundation, create the first Chairman account as a Django superuser. The dedicated Chairman login experience and finer-grained roles will be implemented in the identity milestone.

## Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health/` | Public service/database health check |
| GET | `/api/command-summary/` | Staff-only real workforce counts |
| GET/POST | `/api/departments/` | List/create departments |
| GET/PATCH/PUT/DELETE | `/api/departments/{id}/` | Manage a department |
| GET/POST | `/api/agents/` | List/create agent definitions |
| GET/PATCH/PUT/DELETE | `/api/agents/{id}/` | Manage an agent |

## Agent policy fields

- `model_policy`: `smart` or `fixed`
- `preferred_model`: optional model identifier for fixed routing
- `allowed_tools`: JSON list of tool identifiers; empty means no tools assigned
- `autonomy_level`: `restricted`, `standard`, or `approval_required`
- `status`: `draft`, `active`, `paused`, or `disabled`

An agent definition is configuration only. No agent should execute until the task runner, permission checks, budget enforcement and audit trail are implemented.
