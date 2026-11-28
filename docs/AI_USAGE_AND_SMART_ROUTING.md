# AI Usage Accounting and Smart Model Routing

## Free model APIs are supported

BC Labs AI does not require every model to be paid. A model can be classified as:
- **Free** — the provider confirms that model usage is $0.
- **Paid** — configure the provider's input and output token prices.
- **Unknown** — price has not been verified; cost is displayed as unknown, never assumed to be $0.

The first implementation supports providers exposing OpenAI-compatible `/models` and `/chat/completions` endpoints. Examples include:

| Provider | API base URL | Notes |
|---|---|---|
| OpenRouter | `https://openrouter.ai/api/v1` | Offers free model variants; free models are rate-limited |
| Groq | `https://api.groq.com/openai/v1` | OpenAI-compatible API; account/model rate limits apply |
| Other compatible hosts | Provider-supplied URL | Confirm the endpoint and terms with the provider |

For OpenRouter, use the exact free model ID shown in its model catalogue (commonly a model ID ending in `:free`). Its free plan currently documents a limit of 20 requests per minute and 50 requests per day for free variants. The daily limit can change based on account funding and provider policies. Verify current limits before planning production workloads.

Free access is not guaranteed uptime or unlimited throughput. A provider may impose request, token, concurrency, account, region, or acceptable-use restrictions. Do not bypass those restrictions. A free endpoint can be unavailable, rate-limited, discontinued, or changed by its provider.

## Configure a free provider

1. Obtain an API key from the provider's official developer console.
2. In **AI Models**, add the provider and its OpenAI-compatible base URL.
3. Save the key and run **Test connection**.
4. Add the desired model ID from the provider's current model catalogue.
5. Set **Pricing classification** to **Free** only after confirming that the exact model endpoint is $0 for your account.
6. Add accurate capability tags, for example `text, coding, reasoning`.
7. Leave unknown or changing prices classified as **Unknown** until verified.

Example OpenRouter configuration:
- Provider: `OpenRouter Free`
- Base URL: `https://openrouter.ai/api/v1`
- Model ID: copy the exact free model ID from OpenRouter's catalogue

Example Groq configuration:
- Provider: `Groq`
- Base URL: `https://api.groq.com/openai/v1`
- Model ID: copy an available model ID from Groq's model catalogue. Do not mark it free unless its current account pricing says it is free.

## Smart routing behavior

When an agent uses Smart routing, the router:
1. Reads the agent role, department, task title/details and execution prompt.
2. Derives broad requirements such as text, coding, reasoning and vision.
3. Prefers registered models whose capability tags match those requirements.
4. Prefers verified free models, then lower-cost paid models, then unknown-priced models.
5. Uses provider/model defaults to break otherwise equal choices.
6. If a provider call fails (including a rate limit), tries the next eligible registered model.
7. Records the model/provider actually used and whether fallback occurred.

For an agent configured with a Fixed model policy, the router tries that exact model ID across connected providers. It does not silently substitute a different model ID.

Capability tags are configuration metadata, not a benchmark. Set them truthfully. If the best free model is not suitable, disable it for the relevant work or configure an agent with a fixed model.

## Usage and cost accounting

For successful executions, BC Labs AI stores:
- Provider and model actually used
- Prompt, completion and total tokens reported by the provider
- Whether token usage was reported
- Response latency
- Routing explanation and fallback information
- Estimated USD cost

Cost calculation:
- Free pricing: estimated cost is zero.
- Paid pricing: `(input_tokens × input_price + output_tokens × output_price) / 1,000,000`.
- Unknown pricing: estimated cost remains null and appears as Unknown.

The usage dashboard is available at `/usage` and the authenticated API endpoint is `/api/usage/summary/`.

These figures are estimates based on configured prices and provider-reported usage. They are not provider invoices. Some providers may omit usage, report cached/reasoning tokens differently, or apply additional charges. This milestone does not yet include failed-attempt billing, image/audio billing, project budgets, monthly spend caps, or automatic quota discovery.

## Operational safety

- Never commit provider keys or the encryption key.
- Keep the same `AI_ENCRYPTION_KEY` available to Django and Celery.
- Use separate API keys per environment when possible.
- Do not send confidential client information to free endpoints unless the provider's data handling terms and the client agreement permit it.
- Treat free providers as best-effort. Production-critical work should have an approved paid or self-hosted fallback.
