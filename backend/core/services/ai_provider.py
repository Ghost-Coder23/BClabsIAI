import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class AIProviderError(Exception):
    pass


def generate_agent_response(*, system_prompt, user_prompt, model=None):
    """Call an OpenAI-compatible chat-completions endpoint using server-side credentials."""
    api_key = os.environ.get("AI_PROVIDER_API_KEY", "").strip()
    if not api_key:
        raise AIProviderError("No AI provider key is configured. Set AI_PROVIDER_API_KEY on the backend.")
    base_url = os.environ.get("AI_PROVIDER_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    selected_model = model or os.environ.get("AI_DEFAULT_MODEL", "gpt-4o-mini")
    payload = {
        "model": selected_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
    }
    request = Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=90) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:1000]
        raise AIProviderError(f"AI provider returned HTTP {exc.code}: {detail}") from exc
    except (URLError, TimeoutError) as exc:
        raise AIProviderError(f"Could not reach the AI provider: {exc}") from exc
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise AIProviderError("The AI provider returned an invalid response.") from exc

    try:
        content = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AIProviderError("The AI provider response did not contain a message.") from exc
    if not isinstance(content, str) or not content.strip():
        raise AIProviderError("The AI provider returned an empty response.")
    return content.strip(), selected_model
