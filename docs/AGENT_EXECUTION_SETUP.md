# Agent execution setup

The first execution engine supports text-only work through an OpenAI-compatible chat-completions API. It does not yet grant agents shell, GitHub, browser, deployment, email, or messaging tools.

## Configure a provider

1. Copy `.env.example` to `.env` in the repository root.
2. Generate a Fernet key with `python -c "import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"` and set it as `AI_ENCRYPTION_KEY` in `.env`.
3. Keep a secure backup of `AI_ENCRYPTION_KEY`; losing it makes saved provider credentials unreadable.
4. Start the stack, sign in as staff, and open **AI Models**.
5. Add your provider URL and API key in the Provider connections form, test the connection, and register a default model.
6. Never commit `.env`, paste a real key into source code, or expose the key to the frontend.

The AI Model Management page encrypts provider keys before database storage. The legacy `AI_PROVIDER_API_KEY` environment variable remains available as a fallback, but the recommended setup is through the management page.

## Start the platform

From the repository root:

```bash
docker compose up --build
```

The backend migrates the database automatically. Docker Compose starts PostgreSQL, Redis, the Django API, the Celery worker, and the Next.js frontend.

Create a Django staff/superuser account in another terminal:

```bash
docker compose exec backend python manage.py createsuperuser
```

Open `http://localhost:3000`, sign in, create a project, create an agent, activate it, assign it to a task, and select **Run assigned agent** from the project board.

## Execution behavior

- Only staff users can create, view, and approve executions.
- The task must have an assigned, active agent.
- Draft, paused, and disabled agents cannot execute.
- Agents with **Approval required** autonomy remain in `awaiting_approval` until a staff user approves.
- Other active agents are queued to Celery.
- A successful text response is saved to the execution history and moves the task to **In review**.
- Provider errors are saved against the execution; they do not silently mark a task complete.
- Agents are explicitly instructed that they have no external tools and must not claim to have changed code, contacted anyone, or deployed anything.

## API endpoints

- `POST /api/executions/` with `{"task": 123, "input_prompt": "Analyze this task and produce a plan."}`
- `GET /api/executions/` lists execution history.
- `GET /api/executions/{id}/` reads one execution.
- `POST /api/executions/{id}/approve/` approves a pending execution.

## Current limitations

This is the first execution milestone, not the complete orchestration system. It currently supports one OpenAI-compatible provider configuration from environment variables, one model per default configuration (or an agent's fixed preferred model), text-only responses, and basic staff approval. Smart multi-provider routing, encrypted company/client key management, budget enforcement, granular tool permissions, cancellation/retries, streaming output, richer audit events, and real tools are not implemented yet.
