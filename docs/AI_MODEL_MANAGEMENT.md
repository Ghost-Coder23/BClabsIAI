# AI Model Management

The Chairman dashboard includes an AI Model Management page at `/models`.

## Configure encryption first

Provider API keys are encrypted in the backend database using Fernet. Generate a dedicated key:

```bash
python -c "import base64,secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Put the generated value in the root `.env` file:

```env
AI_ENCRYPTION_KEY=PASTE_GENERATED_FERNET_KEY_HERE
```

Keep this key private and back it up in a secure password manager or secrets vault. The same key must be available to both the Django backend and Celery worker. If it is lost, saved provider keys cannot be decrypted. Do not rotate it without a planned re-encryption migration.

Restart the stack after changing environment variables:

```bash
docker compose up -d --build
```

## Add a provider

1. Sign in as a Django staff user.
2. Open **AI Models** from the Chairman command centre.
3. Enter a provider name, OpenAI-compatible API base URL, and API key.
4. Choose whether it should be the default provider.
5. Save the provider.
6. Select **Test connection**. The backend makes an authenticated request to the provider's `/models` endpoint and returns model IDs, not the API key.

Provider keys are accepted only by the backend. The API response contains a masked last-four indicator and never returns the secret. Use **Rotate API key** on a provider card to replace a key; the old key is never shown again. Updating a provider without entering a new key leaves its existing key unchanged.

## Register models

After a successful connection test, add discovered models to the registry. You can also add a model manually. For each model, configure:
- Provider and exact provider model ID
- Display name
- Capabilities (comma-separated in the UI)
- Context window (optional)
- Input and output price per million tokens (USD, optional)

Set one model as the default. Current agent execution uses an explicitly selected fixed model when it is registered and enabled; otherwise it uses the enabled default model attached to the default active provider, or the first enabled model on that provider if no default model has been marked. If no database model is configured, the legacy `AI_PROVIDER_API_KEY`, `AI_PROVIDER_BASE_URL`, and `AI_DEFAULT_MODEL` environment settings remain as a fallback.

## Current boundaries

- This first version supports OpenAI-compatible `/models` and `/chat/completions` APIs.
- Connection testing uses `GET /models`; it does not send a billable chat prompt.
- API keys are encrypted at rest; they are not readable in the UI after saving.
- The model price fields are manually configured metadata, not verified live prices.
- Token usage, actual cost accounting, budgets, automatic smart routing by task capability, provider fallback, client-owned keys, and self-hosted model lifecycle are future milestones.
- Only authenticated staff users can manage providers and models.
- Do not configure an untrusted base URL. Provider requests originate from the backend.


## Free model APIs

Free models are supported when the provider exposes the OpenAI-compatible endpoints used by this first version. See [AI Usage and Smart Routing](AI_USAGE_AND_SMART_ROUTING.md) for OpenRouter and Groq setup, free-tier limits, pricing classification, fallback behavior and data-handling precautions. Never mark a model free merely because its price fields are zero; explicitly choose the **Free** pricing classification only after verifying the provider's current terms.
