# OpenRouter Setup and End-to-End Testing

**Status: Not yet configured in the BC Labs AI application.** OpenRouter was manually tested from Windows PowerShell: the models endpoint returned 440 entries at the time, and a chat completion through openrouter/free returned the expected test text. This proves the credential worked at that time; it does not prove that a provider has been saved in the BC Labs AI database or that an agent execution works through the application.

This guide contains no API credentials. Never commit provider keys, encryption keys, passwords or environment files.

## 1. Prerequisites

- A running BC Labs AI deployment with Django, database, Redis/Celery worker and Next.js frontend.
- A Django staff/superuser account. Provider management requires staff access.
- A dedicated Fernet encryption key configured as AI_ENCRYPTION_KEY for both the Django backend and Celery worker.
- An active OpenRouter API key.

Generate the encryption key in the backend Python environment:

    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

Store the generated value in the private server-side environment, not in Git. The same key must remain available to Django and Celery. Back it up securely. If it is lost or changed without a planned re-encryption process, existing provider credentials cannot be decrypted. The encryption key is not the OpenRouter API key.

## 2. Add OpenRouter

1. Sign in to the BC Labs AI Chairman dashboard as staff.
2. Open AI Models at /models.
3. In Connect a provider, click **Use OpenRouter preset**.
4. Confirm Provider name is OpenRouter and API base URL is https://openrouter.ai/api/v1.
5. Paste an active OpenRouter API key into the password field.
6. Click Save provider.

The preset only fills provider name, base URL and default-provider selection. It does not configure a provider or include a secret. The key must be entered and saved by the user.

The backend encrypts the API key using AI_ENCRYPTION_KEY. The API stores ciphertext and the final four characters for a masked indicator; it never returns the full key. The browser clears the key field after saving. The full key cannot be retrieved from the dashboard.

**Security:** The test key previously shared in chat has been exposed. Revoke it and create a replacement before storing it for ongoing use. Never put API keys in source code, documentation, GitHub issues, screenshots or chat messages.

## 3. Test the provider

On the OpenRouter provider card, click **Test connection**. The backend makes an authenticated GET request to the provider's /models endpoint and displays discovered model IDs.

This verifies that the backend can decrypt the saved key and reach OpenRouter's model catalogue. It does not send a chat prompt, prove that every listed model can be used, or guarantee remaining free quota.

If the request fails, check the error and use the troubleshooting section below.

## 4. Register a model

After the provider test succeeds, find the desired model in Models discovered and click Add. Use the exact current model ID returned by OpenRouter.

The earlier PowerShell chat test used openrouter/free. That is a router which can select different underlying models; availability and terms may change. For repeatable tests, prefer a specific currently listed model ID when possible.

Configure capabilities conservatively. Start with text unless coding or reasoning capability has been verified for the chosen model. Set pricing to **Free** only after verifying the exact model and account terms are $0. Otherwise leave it as **Unknown**. Do not infer free pricing from zero price fields or a model's name.

## 5. Run a BC Labs AI agent test

Only do this after a provider and model have been saved.

1. Create or select a non-production test project.
2. Create a task named Confirm OpenRouter agent connectivity.
3. Assign an active test agent.
4. Choose Fixed model with the exact registered model ID for a predictable provider/model test. Smart routing can be tested separately.
5. Submit a harmless prompt: Reply with exactly: BC Labs AI agent execution successful.
6. If the agent requires approval, approve the execution.
7. Confirm the Celery worker processes the queued job.
8. Inspect the execution record.

Expected success criteria:
- Execution status is succeeded.
- Output contains the expected response.
- Provider and model show the actual route used.
- Prompt/completion/total token counts and usage_reported reflect the provider response.
- Latency and routing reason are recorded.
- Estimated cost is zero only for a model explicitly classified as verified Free. Unknown pricing must remain null.

A provider test alone is not an end-to-end agent test. The execution flow depends on Redis and a running Celery worker.

## 6. Smart routing and fallback test plan

| Test | Setup | Expected result |
|---|---|---|
| Fixed model | Fixed policy and registered model ID | Uses that model ID; fallback may use another provider with the same model ID |
| Smart routing | Smart policy and multiple enabled models | Ranks models by inferred capabilities, pricing classification, price and defaults |
| Free preference | Eligible model explicitly marked Free | Free model is preferred when capability ranking is otherwise comparable |
| Rate-limit fallback | Mock first candidate returning HTTP 429 and provide a healthy second candidate | Attempts the next eligible candidate |
| Unknown pricing | Model marked Unknown | Estimated cost remains null |
| Usage accounting | Provider returns token usage | Token counts and usage-reported flag are stored |

Do not deliberately exhaust a real account's quota to test rate limiting. Use mocked provider responses in automated tests.

## 7. Usage and cost reporting

The usage dashboard is at /usage. The authenticated summary API is GET /api/usage/summary/.

Successful executions record provider, model, routing reason, prompt/completion/total tokens, whether usage was reported, latency and estimated USD cost.

- Free: cost is zero only when the model is explicitly classified as verified free.
- Paid: estimated cost uses configured input/output prices per million tokens and provider-reported usage.
- Unknown: estimated cost remains null.

These figures are estimates, not provider invoices. Model prices and capability tags are manually configured. Budgets, spend caps, quota discovery, invoice reconciliation and complete failed-attempt billing are not implemented.

## 8. Troubleshooting

| Symptom | Checks |
|---|---|
| AI_ENCRYPTION_KEY is not configured | Configure the Fernet key in backend and worker environments, then restart both. |
| Key cannot be decrypted | Ensure backend and worker use the original same Fernet key. Do not overwrite it with a new one. |
| HTTP 401 or 403 | Check whether the OpenRouter key is active and has access. Replace revoked or exposed keys. |
| HTTP 429 | The account, model or endpoint may be rate-limited or out of quota. Check current account limits and retry later. |
| Provider test succeeds but chat fails | The model may be unavailable, restricted or out of quota. Check the exact model ID and provider response. |
| Execution stays queued | Check Redis and Celery worker health and logs. |
| Model does not appear | Retest the provider and add a discovered model, or enter its exact current ID manually. |
| Cost is Unknown | Verify current model pricing and configure the model's pricing classification and rates. |

## 9. Security and production checklist

- [ ] Revoke API keys exposed in chat, screenshots, terminal history or tickets.
- [ ] Use separate keys for development, staging and production where practical.
- [ ] Keep provider keys and AI_ENCRYPTION_KEY out of Git.
- [ ] Back up AI_ENCRYPTION_KEY securely and restrict access.
- [ ] Confirm backend and Celery use the same encryption key.
- [ ] Restrict provider/model administration to trusted staff.
- [ ] Review provider data-handling terms before sending confidential client information.
- [ ] Keep unverified model pricing classified as Unknown.
- [ ] Test fallback and usage accounting before enabling autonomous production workloads.
- [ ] Implement monitoring, budgets and spend controls before enabling paid models in production.

## 10. Implementation boundaries

Implemented in the repository:
- OpenAI-compatible provider configuration and encrypted API-key storage.
- Provider connectivity test against /models.
- Model registry with capability and pricing metadata.
- Smart model candidate ranking and provider/model fallback.
- Execution records for actual provider/model, routing reason, usage, latency and estimated cost.
- Usage summary API and dashboard.
- OpenRouter provider preset in the AI Models form.

Not yet verified:
- An OpenRouter provider saved in the deployed BC Labs AI database.
- A successful provider connection test from that deployment.
- A successful BC Labs AI agent execution through OpenRouter.

Additional production work remains: SSRF protection for custom provider URLs, budgets/spend caps, quota discovery, invoice reconciliation and validation of current provider pricing. Do not mark the integration complete until both the dashboard provider test and a real test-agent execution pass.
