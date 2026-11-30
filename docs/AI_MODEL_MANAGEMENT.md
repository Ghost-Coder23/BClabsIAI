# AI Model Management

The Chairman dashboard includes an AI Model Management page at /models. It configures OpenAI-compatible providers, stores API keys encrypted on the backend, tests provider connectivity and maintains the model registry.

## Configure encryption first

Provider API keys are encrypted using Fernet. Generate a dedicated key in the backend Python environment:

    python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

Store the generated value as AI_ENCRYPTION_KEY in the private backend environment. The same key must be available to Django and the Celery worker. Back it up securely. If it is lost or changed without re-encrypting stored credentials, saved provider keys cannot be decrypted. Never commit this key or any provider API key.

## Add a provider

1. Sign in as a Django staff user.
2. Open AI Models in the Chairman dashboard.
3. Enter a provider name, OpenAI-compatible API base URL and API key.
4. Choose whether it should be the default provider.
5. Save the provider.
6. Select Test connection.

The backend tests the provider using an authenticated GET /models request. The response contains discovered model IDs, not the API key.

### OpenRouter preset

The provider form includes **Use OpenRouter preset**, which fills:
- Provider name: OpenRouter
- Base URL: https://openrouter.ai/api/v1
- Default provider: enabled

The user must still paste an active API key and save the provider. The preset does not configure the provider automatically and does not contain a secret.

See [OpenRouter Setup and End-to-End Testing](OPENROUTER_SETUP_AND_TESTING.md) for step-by-step configuration, agent testing, troubleshooting and the production checklist.

## Credential storage and rotation

Provider keys are accepted by the backend serializer as write-only input. The backend encrypts the key using AI_ENCRYPTION_KEY and stores the ciphertext plus the final four characters for a masked indicator. API responses never return the full secret.

After saving, the browser only receives a masked indicator. Use the provider card's Rotate API key action to replace a key. Updating other provider fields without supplying a new key leaves the existing key unchanged.

## Register models

After a successful connection test, add discovered models to the registry. You can also add a model manually. Configure:
- Provider and exact provider model ID
- Display name
- Capabilities
- Context window (optional)
- Pricing classification: Free, Paid or Unknown
- Input and output price per million tokens (USD) when applicable

Only classify a model as Free after verifying the exact model's current price and account terms. Zero price fields alone do not establish that a model is free.

## Model selection and routing

- Agents can use Smart routing or Fixed model policy.
- Smart routing infers broad text, coding and reasoning requirements from agent/task context, ranks enabled models using capability matches, pricing classification, configured price and provider/model defaults, and attempts eligible candidates in order.
- Fixed model policy keeps the exact model ID and can try another registered provider endpoint for that same model ID.
- Provider errors, including rate limits, can trigger fallback to another eligible candidate.
- Actual provider/model and routing explanation are stored with the execution.

Capability tags and pricing classifications are configuration metadata. The application does not independently benchmark model capabilities or verify provider prices.

## Current boundaries

- Supports OpenAI-compatible /models and /chat/completions endpoints.
- Connection testing uses GET /models; it does not send a chat prompt.
- API keys are encrypted at rest and never returned to the browser.
- Model prices and capability tags are manually configured.
- Usage and estimated-cost tracking is implemented for successful agent executions when provider usage is reported.
- Usage dashboard: /usage. Authenticated API: GET /api/usage/summary/.
- Chairman-configurable company monthly AI budget, per-execution reservation, project monthly caps and output-token limits are implemented. Paid requests are preflighted against manually configured model prices; unknown-priced models are blocked by default. Unknown provider costs and failed calls with reserved estimated usage remain held against the budget until reconciled. Chairman-only reconciliation is available from the Usage & Costs page and records an execution audit event.
- Budget policy is available in Usage & Costs at `/usage`; authenticated staff API: `GET/PATCH /api/budget/policy/`. Project-level monthly caps are configured in project creation/editing.
- Invoice reconciliation, provider-side hidden-charge reconciliation, client-owned keys and managed self-hosted model lifecycle are not yet implemented.
- Only authenticated staff users can manage providers and models.
- Production SSRF protections for arbitrary custom provider URLs remain a required security task before opening provider configuration to less-trusted users.
