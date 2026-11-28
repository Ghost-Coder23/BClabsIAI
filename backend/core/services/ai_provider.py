import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .key_vault import AIKeyEncryptionError, decrypt_api_key


class AIProviderError(Exception):
    pass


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
        raise AIProviderError(f"Provider request failed with HTTP {exc.code}.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise AIProviderError(f"Could not reach the AI provider: {exc}") from exc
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


def generate_agent_response(*, system_prompt, user_prompt, model=None):
    from core.models import AIModel, AIProvider

    configured_model = None
    if model:
        configured_model = AIModel.objects.select_related("provider").filter(
            model_id=model, is_enabled=True, provider__is_active=True
        ).order_by("-provider__is_default", "-is_default").first()
    if configured_model is None:
        configured_model = AIModel.objects.select_related("provider").filter(
            is_default=True, is_enabled=True, provider__is_active=True, provider__is_default=True
        ).first()
    if configured_model is None:
        configured_model = AIModel.objects.select_related("provider").filter(
            is_enabled=True, provider__is_active=True, provider__is_default=True
        ).first()
    if configured_model:
        provider = configured_model.provider
        base_url, api_key = _provider_credentials(provider)
        selected_model = configured_model.model_id
        provider_label = provider.name
    else:
        base_url, api_key = _provider_credentials()
        selected_model = model or os.environ.get("AI_DEFAULT_MODEL", "gpt-4o-mini")
        provider_label = "environment"

    payload = {
        "model": selected_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
    }
    try:
        result = _request_json(f"{base_url}/chat/completions", api_key, method="POST", payload=payload, timeout=90)
        content = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AIProviderError("The AI provider response did not contain a message.") from exc
    except AIKeyEncryptionError as exc:
        raise AIProviderError(str(exc)) from exc
    if not isinstance(content, str) or not content.strip():
        raise AIProviderError("The AI provider returned an empty response.")
    return content.strip(), selected_model, provider_label
