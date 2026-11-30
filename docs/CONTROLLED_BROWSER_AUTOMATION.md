# Controlled browser automation

BC Labs AI now has a first browser-tool execution path built on Playwright. The AI selects one next browser action from live page observations; the backend validates every action; the worker executes only registered tools that the agent is explicitly allowed to use.

## Safety model

- Browser automation is opt-in per execution (\`execution_mode: "browser"\`).
- Browser automation is disabled unless \`BROWSER_ALLOWED_DOMAINS\` is configured.
- Only HTTPS navigation and network requests to an exact allowlisted domain or one of its subdomains are accepted. IP-literal URLs, HTTP, file URLs, credentials in URLs, and arbitrary JavaScript are rejected. Add any required ERP authentication or asset/CDN hostnames to the allowlist; unlisted subresources are blocked too.
- Each agent must have explicit \`allowed_tools\` entries such as \`browser.navigate\` and \`browser.extract_text\`.
- The browser tool registry has a fixed schema. It does not expose shell, arbitrary JavaScript, arbitrary CSS selectors, file uploads, or downloads.
- Navigation, waiting, text extraction and screenshots are read-only. Click, fill, select and keyboard actions are treated as potentially state-changing. The first such action pauses the workflow for Chairman approval; approval is scoped to that workflow.
- Every plan and result is attached to the existing AgentExecution record and its audit timeline.
- Browser screenshots are stored in the configured evidence directory, not committed to Git.

The domain allowlist is a security boundary, not a substitute for reviewing the target website. Do not allowlist broad domains that you do not control.

## Configuration

Add these settings to the backend `.env` file (use your own ERP host; do not copy the example domain):

```dotenv
BROWSER_ALLOWED_DOMAINS=erp.your-company.example
BROWSER_ACTION_TIMEOUT_MS=10000
BROWSER_MAX_ACTIONS=15
BROWSER_MAX_EXECUTION_SECONDS=180
BROWSER_MAX_TEXT_CHARS=6000
BROWSER_EVIDENCE_DIR=/app/browser_evidence
```

Docker Compose mounts persistent volumes for browser session state and evidence. The Playwright Chromium browser is installed in the backend image used by the Celery worker.

After setting the variables in `.env`, rebuild and restart the backend and worker so the Chromium-enabled image and settings are loaded:

```bash
docker compose build backend worker
docker compose up -d backend worker
```

The worker must be running for queued browser jobs to execute. The backend and worker share the evidence volume; the worker also mounts the private browser profile volume.

### Authenticated ERP sessions

Use the Chairman UI at `/browser` → **Project browser profiles**:
- Select the project, give the profile a name, and enter the exact HTTPS ERP base URL.
- Optionally import a Playwright storage-state JSON object with `cookies` and `origins` arrays.
- The profile API accepts the session state only on create/update. It encrypts the JSON with the same `AI_ENCRYPTION_KEY` used for provider keys; GET responses return only `has_session`, never cookies or tokens.
- Browser execution selects an active profile only when both the project and target hostname match. Session state is saved back encrypted after execution, allowing an authorized login flow to establish a session.
- Keep the encryption key stable and back it up securely. If it is lost, saved provider keys and browser sessions cannot be decrypted.
- Treat imported storage-state JSON as a password. Never paste it into chat, task prompts, Git, or ordinary project fields. Use a dedicated low-privilege ERP sandbox account and rotate sessions if exposed.

The old worker-wide `BROWSER_STORAGE_STATE_PATH` setting is no longer used. Browser sessions are project-scoped in the database.
## Enable an agent

In the agent configuration, add only the tools that agent needs to its `allowed_tools` JSON list. Example:

```json
[
  "browser.navigate",
  "browser.click",
  "browser.fill",
  "browser.select",
  "browser.press",
  "browser.wait",
  "browser.extract_text",
  "browser.screenshot",
  "browser.print_pdf"
]
```

## API usage

Submit a normal execution request with browser mode:

```http
POST /api/executions/
Content-Type: application/json

{
  "task": 12,
  "input_prompt": "Open https://erp.your-company.example/web, inspect the purchasing menu, and prepare a purchase order for the details in the task.",
  "execution_mode": "browser"
}
```

The adaptive browser operator asks the model for exactly one next action at a time. After each action it observes the current page URL/title/text in the same live Playwright context, stores a bounded history, and asks the model what to do next. The context remains open during the workflow so unsaved ERP form values are retained. It does not execute a precomputed multi-action script. Read-only actions can run automatically when the agent's autonomy setting permits it. The workflow pauses before its first click, fill, select or press action. The Chairman reviews the pending action and approves state-changing actions for this workflow only; that grant does not apply to other tasks or projects. Subsequent adaptive actions continue in the same Playwright context. Review the pending action and goal in `tool_plan` before approving. The loop is bounded by `BROWSER_MAX_ACTIONS` and `BROWSER_MAX_EXECUTION_SECONDS`. If the model reports that it needs information, the execution stops with a clear needs-input message rather than claiming success.

The read-only event endpoint remains available at:

```http
GET /api/executions/{id}/events/
GET /api/executions/{id}/evidence/?step=3
```

The evidence endpoint only serves a screenshot or PDF already recorded against that execution, checks that the file remains inside the configured evidence directory, and requires Chairman authentication. The execution detail includes `tool_plan` and `tool_results`.

## Current limitations

This is the first controlled vertical slice, not a production-ready autonomous ERP operator:
- Browser profiles are project-scoped and encrypted, but they are not yet user/tenant-scoped; the current product remains staff-only.
- The profile UI supports creation/import and session status, but does not yet provide explicit rotation, deletion, or a live session-health check.
- The browser runs headlessly in the worker; it does not attach to a user's already-open desktop browser.
- The tool registry supports a small set of semantic actions. Complex widgets, file upload/download, multi-tab workflows and application-specific ERP APIs are not implemented.
- A website may change its layout and cause a locator to fail. The adaptive loop observes after each action and can choose a different next step, but it still stops on a failed locator rather than attempting unsafe blind retries.
- Ambiguous click/fill/select targets must match exactly one element; otherwise the action fails safely.
- The AI may still misunderstand a page or make a poor next-step choice. Treat its observation as assistance, not proof of business correctness; review each state-changing action.
- The system has not yet been tested against a live ERP instance. Use a sandbox/test company and test records first.
- Before each action, the worker records an in-progress marker and consumes any approval. If a worker is interrupted before the result is persisted, automatic replay is blocked and the execution fails with an instruction to inspect the ERP manually. This avoids blind duplicate clicks, but cannot determine whether the external action took effect; human reconciliation is still required.

## Next implementation steps

1. Add a review screen that displays exact pending action parameters and recent page observations before approval.
2. Add browser-profile rotation/deletion, session-health checks, and profile-specific audit events.
3. Add a sandbox ERP test fixture and an end-to-end Playwright test covering create, confirm and print.
4. Add idempotency/duplicate-action protections for ERP operations before enabling production workflows.
5. Strengthen outbound network controls against DNS rebinding and private-address resolution.
