import json
import os
import time
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.db.models import Q

from .key_vault import AIKeyEncryptionError, decrypt_api_key


class AIProviderError(Exception):
    def __init__(self, message, *, retryable=False):
        super().__init__(message)
        self.retryable = retryable


def _provider_credentials(provider=None):
    if provider is not None:
        try:
            key = decrypt_api_key(provider.api_key_encrypted)
        except AIKeyEncryptionError as exc:
            raise AIProviderError(str(exc)) from exc
        if not key:
            raise AIProviderError("This provider has no API key configured.")
        return provider.base_url.rstrip("/"), key
    key = os.environ.get("AI_PROVIDER_API_KEY", "").strip()
    if not key:
        raise AIProviderError("No AI provider is configured. Add one in AI Model Management.")
    return os.environ.get("AI_PROVIDER_BASE_URL", "https://api.openai.com/v1").rstrip("/"), key


def _request_json(url, api_key, method="GET", payload=None, timeout=30):
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise AIProviderError("The provider rejected this API key. Check the key and provider permissions.") from exc
        if exc.code in (408, 425, 429) or 500 <= exc.code <= 599:
            raise AIProviderError(
                f"Provider temporarily unavailable (HTTP {exc.code}).", retryable=True
            ) from exc
        raise AIProviderError(f"Provider request failed with HTTP {exc.code}.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise AIProviderError(f"Could not reach the AI provider: {exc}", retryable=True) from exc
    except (ValueError, UnicodeDecodeError) as exc:
        raise AIProviderError("The AI provider returned an invalid response.") from exc


def test_provider_connection(provider):
    base_url, api_key = _provider_credentials(provider)
    result = _request_json(f"{base_url}/models", api_key)
    models = result.get("data", []) if isinstance(result, dict) else []
    return [
        {"id": item.get("id"), "owned_by": item.get("owned_by", "")}
        for item in models
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    ]


def _required_capabilities(agent, task, prompt):
    text = " ".join([
        agent.role or "",
        agent.name or "",
        agent.department.name if agent.department_id else "",
        task.title or "",
        task.description or "",
        prompt or "",
    ]).lower()
    required = {"text"}
    if any(word in text for word in ("code", "developer", "program", "debug", "software", "repository", "api", "django", "react", "frontend", "backend")):
        required.add("coding")
    if any(word in text for word in ("reason", "architecture", "strategy", "complex", "analyse", "analyze", "research", "plan")):
        required.add("reasoning")
    return required


def _route_candidates(agent, task, prompt, fixed_model=None):
    from core.models import AIModel

    candidates = list(
        AIModel.objects.select_related("provider").filter(
            is_enabled=True,
            provider__is_active=True,
            provider__api_key_encrypted__gt="",
        )
    )
    if fixed_model:
        candidates = [item for item in candidates if item.model_id == fixed_model]
        if not candidates:
            raise AIProviderError(f"The fixed model '{fixed_model}' is not registered, enabled, and connected.")
        return candidates, f"Fixed model requested by {agent.name}; provider fallback may use another registered endpoint for the same model."

    required = _required_capabilities(agent, task, prompt)

    def score(item):
        available = {str(value).lower() for value in (item.capabilities or [])}
        if "code" in available or "programming" in available:
            available.add("coding")
        if "thinking" in available:
            available.add("reasoning")
        capability_match = len(required.intersection(available))
        capability_missing = len(required - available)
        pricing_rank = {
            "free": 0,
            "paid": 1,
            "unknown": 2,
        }.get(item.pricing_status, 2)
        price = Decimal(item.input_cost_per_million or 0) + Decimal(item.output_cost_per_million or 0)
        return (
            capability_missing,
            -capability_match,
            pricing_rank,
            price,
            not item.provider.is_default,
            not item.is_default,
        )

    candidates.sort(key=score)
    if not candidates:
        return [], "No registered provider models with configured credentials; using environment fallback if available."
    first = candidates[0]
    return candidates, (
        f"Smart routing matched {', '.join(sorted(required))}; selected "
        f"{first.display_name or first.model_id} using {first.pricing_status} pricing preference."
    )


def _usage_details(result, model_record, latency_ms, routing_reason):
    usage = result.get("usage") if isinstance(result, dict) else None
    usage = usage if isinstance(usage, dict) else {}
    prompt_tokens = int(usage.get("prompt_tokens", usage.get("input_tokens", 0)) or 0)
    completion_tokens = int(usage.get("completion_tokens", usage.get("output_tokens", 0)) or 0)
    total_tokens = int(usage.get("total_tokens", prompt_tokens + completion_tokens) or 0)
    if model_record.pricing_status == "free":
        estimated_cost = Decimal("0")
    elif model_record.pricing_status == "paid" and usage:
        estimated_cost = (
            Decimal(prompt_tokens) * Decimal(model_record.input_cost_per_million) / Decimal(1_000_000)
            + Decimal(completion_tokens) * Decimal(model_record.output_cost_per_million) / Decimal(1_000_000)
        )
    else:
        estimated_cost = None
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "usage_reported": bool(usage),
        "estimated_cost_usd": estimated_cost,
        "latency_ms": latency_ms,
        "routing_reason": routing_reason,
    }


def generate_agent_response(*, system_prompt, user_prompt, model=None, agent=None, task=None, execution=None):
    from core.models import AIModel

    from core.services.budget_controls import BudgetLimitExceeded, authorize_model_request

    def authorize(candidate):
        try:
            return authorize_model_request(execution, candidate, system_prompt, user_prompt)
        except BudgetLimitExceeded as exc:
            raise AIProviderError(str(exc)) from exc

    fixed_model = model or None
    candidates = []
    routing_reason = "Legacy environment provider configuration."
    if agent is not None and task is not None:
        candidates, routing_reason = _route_candidates(agent, task, user_prompt, fixed_model=fixed_model)
    elif fixed_model:
        candidates = list(AIModel.objects.select_related("provider").filter(
            model_id=fixed_model, is_enabled=True, provider__is_active=True,
            provider__api_key_encrypted__gt="",
        ).order_by("-provider__is_default", "-is_default"))
        if not candidates:
            raise AIProviderError(f"The fixed model '{fixed_model}' is not registered and connected.")
    else:
        routing_reason = "Default provider configuration; using its default enabled model."
        candidates = list(AIModel.objects.select_related("provider").filter(
            is_enabled=True, provider__is_active=True, provider__is_default=True,
            provider__api_key_encrypted__gt="",
        ).order_by("-is_default"))

    if not candidates:
        max_output_tokens = authorize(None)
        base_url, api_key = _provider_credentials()
        selected_model = fixed_model or os.environ.get("AI_DEFAULT_MODEL", "gpt-4o-mini")
        payload = {
            "model": selected_model,
            "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
            "temperature": 0.2,
            "max_tokens": max_output_tokens,
        }
        started = time.monotonic()
        result = _request_json(f"{base_url}/chat/completions", api_key, method="POST", payload=payload, timeout=90)
        latency = int((time.monotonic() - started) * 1000)
        try:
            content = result["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise AIProviderError("The AI provider response did not contain a message.") from exc
        if not isinstance(content, str) or not content.strip():
            raise AIProviderError("The AI provider returned an empty response.")
        usage = result.get("usage") if isinstance(result.get("usage"), dict) else {}
        return content.strip(), selected_model, "environment", {
            "prompt_tokens": int(usage.get("prompt_tokens", usage.get("input_tokens", 0)) or 0),
            "completion_tokens": int(usage.get("completion_tokens", usage.get("output_tokens", 0)) or 0),
            "total_tokens": int(usage.get("total_tokens", 0) or 0),
            "usage_reported": bool(usage),
            "estimated_cost_usd": None,
            "latency_ms": latency,
            "routing_reason": routing_reason,
        }

    errors = []
    retryable_failure = False
    for candidate in candidates:
        try:
            max_output_tokens = authorize(candidate)
            base_url, api_key = _provider_credentials(candidate.provider)
            payload = {
                "model": candidate.model_id,
                "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
                "temperature": 0.2,
                "max_tokens": max_output_tokens,
            }
            started = time.monotonic()
            result = _request_json(f"{base_url}/chat/completions", api_key, method="POST", payload=payload, timeout=90)
            latency = int((time.monotonic() - started) * 1000)
            try:
                content = result["choices"][0]["message"]["content"]
            except (KeyError, IndexError, TypeError) as exc:
                raise AIProviderError("The AI provider response did not contain a message.") from exc
            if not isinstance(content, str) or not content.strip():
                raise AIProviderError("The AI provider returned an empty response.")
            route_detail = routing_reason
            if errors:
                route_detail += f" Automatic fallback used after {len(errors)} provider failure(s)."
            usage = _usage_details(result, candidate, latency, route_detail)
            return content.strip(), candidate.model_id, candidate.provider.name, usage
        except AIProviderError as exc:
            retryable_failure = retryable_failure or exc.retryable
            errors.append(f"{candidate.provider.name}/{candidate.model_id}: {exc}")
            continue
    summary = "; ".join(errors[:3])
    raise AIProviderError(
        f"All eligible AI model routes failed. {summary}",
        retryable=retryable_failure,
    )
