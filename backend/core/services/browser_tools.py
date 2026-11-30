import ipaddress
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from ..models import BrowserProfile
from .key_vault import AIKeyEncryptionError, decrypt_api_key, encrypt_api_key

from django.conf import settings
from django.utils import timezone


READ_ONLY_TOOLS = {
    "browser.navigate",
    "browser.wait",
    "browser.extract_text",
    "browser.screenshot",
    "browser.print_pdf",
}
WRITE_TOOLS = {
    "browser.click",
    "browser.fill",
    "browser.select",
    "browser.press",
}
TOOL_NAMES = READ_ONLY_TOOLS | WRITE_TOOLS


class BrowserToolError(Exception):
    pass


def _allowed_host(hostname):
    if not hostname:
        return False
    host = hostname.rstrip(".").lower()
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return any(host == domain or host.endswith("." + domain) for domain in settings.BROWSER_ALLOWED_DOMAINS)


def validate_navigation_url(value):
    if not isinstance(value, str) or len(value) > 2048:
        raise BrowserToolError("Browser navigation requires a valid URL.")
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.username or parsed.password or not _allowed_host(parsed.hostname):
        raise BrowserToolError("Navigation is blocked. Use HTTPS on a domain explicitly allowed by the Chairman.")
    return value


def _validate_action(action, allowed_tools):
    if not isinstance(action, dict):
        raise BrowserToolError("Every browser action must be an object.")
    tool = action.get("tool")
    if tool not in TOOL_NAMES:
        raise BrowserToolError(f"Unsupported browser tool: {tool!r}.")
    if tool not in allowed_tools:
        raise BrowserToolError(f"The assigned agent is not permitted to use {tool}.")
    allowed_keys = {
        "browser.navigate": {"tool", "url"},
        "browser.click": {"tool", "text", "role", "name"},
        "browser.fill": {"tool", "label", "placeholder", "value"},
        "browser.select": {"tool", "label", "value"},
        "browser.press": {"tool", "key"},
        "browser.wait": {"tool", "milliseconds"},
        "browser.extract_text": {"tool"},
        "browser.screenshot": {"tool"},
        "browser.print_pdf": {"tool"},
    }[tool]
    if set(action) - allowed_keys:
        raise BrowserToolError(f"Unexpected parameters supplied to {tool}.")
    if tool == "browser.navigate":
        validate_navigation_url(action.get("url"))
    elif tool == "browser.click":
        if not action.get("text") and not (action.get("role") and action.get("name")):
            raise BrowserToolError("browser.click requires text or a role and name.")
    elif tool == "browser.fill":
        if not (action.get("label") or action.get("placeholder")) or not isinstance(action.get("value"), str):
            raise BrowserToolError("browser.fill requires a label or placeholder and a string value.")
    elif tool == "browser.select":
        if not action.get("label") or not isinstance(action.get("value"), str):
            raise BrowserToolError("browser.select requires a label and a string value.")
    elif tool == "browser.press":
        if action.get("key") not in {"Enter", "Tab", "Escape", "ArrowDown", "ArrowUp"}:
            raise BrowserToolError("That keyboard key is not enabled.")
    elif tool == "browser.wait":
        milliseconds = action.get("milliseconds", 500)
        if not isinstance(milliseconds, int) or not 0 <= milliseconds <= 5000:
            raise BrowserToolError("Wait duration must be between 0 and 5000 milliseconds.")
    return action


def validate_browser_plan(plan, allowed_tools):
    if not isinstance(plan, dict) or not isinstance(plan.get("actions"), list):
        raise BrowserToolError("The AI did not return a valid browser action plan.")
    actions = plan["actions"]
    if not actions or len(actions) > settings.BROWSER_MAX_ACTIONS:
        raise BrowserToolError(f"A browser plan must contain between 1 and {settings.BROWSER_MAX_ACTIONS} actions.")
    validated = [_validate_action(action, set(allowed_tools or [])) for action in actions]
    return {
        "goal": str(plan.get("goal", "Browser task"))[:300],
        "actions": validated,
        "requires_approval": any(action["tool"] in WRITE_TOOLS for action in validated),
    }


def parse_browser_plan(response, allowed_tools):
    text = response.strip()
    if text.startswith("```"):
        text = re.sub(r"^\`\`\`(?:json)?\s*|\s*\`\`\`$", "", text, flags=re.IGNORECASE)
    try:
        plan = json.loads(text)
    except json.JSONDecodeError as exc:
        raise BrowserToolError("The AI returned invalid JSON instead of a browser action plan.") from exc
    return validate_browser_plan(plan, allowed_tools)


def run_browser_plan(plan, execution_id, project_id=None, start_url=None, step_offset=0):
    from playwright.sync_api import sync_playwright

    profile = None
    storage_state = None
    target = next((action.get("url") for action in plan.get("actions", []) if action.get("tool") == "browser.navigate"), None) or start_url
    if project_id and target:
        target_host = (urlparse(target).hostname or "").lower().rstrip(".")
        profile = next(
            (
                candidate for candidate in BrowserProfile.objects.filter(
                    project_id=project_id, is_active=True
                ).order_by("-updated_at")
                if (urlparse(candidate.base_url).hostname or "").lower().rstrip(".") == target_host
            ),
            None,
        )
        if profile and profile.storage_state_encrypted:
            try:
                storage_state = json.loads(decrypt_api_key(profile.storage_state_encrypted))
            except (AIKeyEncryptionError, json.JSONDecodeError) as exc:
                raise BrowserToolError("The selected browser profile session cannot be decrypted. Check the server encryption key.") from exc

    evidence_dir = Path(settings.BROWSER_EVIDENCE_DIR)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    results = []
    blocked_navigations = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, args=["--no-sandbox"])
        context_options = {}
        if storage_state is not None:
            context_options["storage_state"] = storage_state
        context = browser.new_context(**context_options)
        page = context.new_page()
        page.set_default_timeout(settings.BROWSER_ACTION_TIMEOUT_MS)

        def guard_navigation(route):
            request = route.request
            try:
                validate_navigation_url(request.url)
            except BrowserToolError:
                if request.is_navigation_request():
                    frame = request.frame
                    if frame == frame.page.main_frame:
                        blocked_navigations.append(request.url)
                route.abort()
                return
            route.continue_()

        context.route("**/*", guard_navigation)
        try:
            if start_url:
                validate_navigation_url(start_url)
                blocked_before_resume = len(blocked_navigations)
                response = page.goto(start_url, wait_until="domcontentloaded", timeout=30000)
                if response and response.status >= 400:
                    raise BrowserToolError(f"Resume navigation returned HTTP {response.status}.")
                if len(blocked_navigations) > blocked_before_resume:
                    raise BrowserToolError("A navigation to a domain outside the allowlist was blocked while resuming.")
                validate_navigation_url(page.url)
            for index, action in enumerate(plan["actions"], start=1):
                step_number = index + step_offset
                tool = action["tool"]
                detail = {"step": step_number, "tool": tool, "status": "completed"}
                try:
                    blocked_before = len(blocked_navigations)
                    if tool == "browser.navigate":
                        response = page.goto(action["url"], wait_until="domcontentloaded", timeout=30000)
                        if response and response.status >= 400:
                            raise BrowserToolError(f"Navigation returned HTTP {response.status}.")
                        validate_navigation_url(page.url)
                        detail["url"] = page.url
                        detail["title"] = page.title()[:200]
                    elif tool == "browser.click":
                        locator = page.get_by_text(action["text"], exact=True) if action.get("text") else page.get_by_role(action["role"], name=action["name"])
                        matches = locator.count()
                        if matches != 1:
                            raise BrowserToolError(f"Click target must match exactly one element; found {matches}.")
                        locator.click()
                    elif tool == "browser.fill":
                        locator = page.get_by_label(action["label"]) if action.get("label") else page.get_by_placeholder(action["placeholder"])
                        matches = locator.count()
                        if matches != 1:
                            raise BrowserToolError(f"Fill target must match exactly one field; found {matches}.")
                        locator.fill(action["value"])
                    elif tool == "browser.select":
                        locator = page.get_by_label(action["label"])
                        matches = locator.count()
                        if matches != 1:
                            raise BrowserToolError(f"Select target must match exactly one field; found {matches}.")
                        locator.select_option(label=action["value"])
                    elif tool == "browser.press":
                        page.keyboard.press(action["key"])
                    elif tool == "browser.wait":
                        page.wait_for_timeout(action.get("milliseconds", 500))
                    elif tool == "browser.extract_text":
                        detail["text"] = page.locator("body").inner_text()[:settings.BROWSER_MAX_TEXT_CHARS]
                        detail["url"] = page.url
                    elif tool == "browser.screenshot":
                        image_path = evidence_dir / f"execution-{execution_id}-step-{step_number}.png"
                        page.screenshot(path=str(image_path), full_page=True)
                        detail["evidence_path"] = str(image_path)
                    elif tool == "browser.print_pdf":
                        pdf_path = evidence_dir / f"execution-{execution_id}-step-{step_number}.pdf"
                        page.pdf(path=str(pdf_path), format="A4", print_background=True)
                        detail["evidence_path"] = str(pdf_path)
                    if len(blocked_navigations) > blocked_before:
                        raise BrowserToolError("A navigation to a domain outside the allowlist was blocked.")
                    detail["current_url"] = page.url
                    detail["page_title"] = page.title()[:200]
                    detail["observation"] = page.locator("body").inner_text()[:settings.BROWSER_MAX_TEXT_CHARS]
                    results.append(detail)
                except Exception as exc:
                    detail["status"] = "failed"
                    detail["error"] = str(exc)[:500]
                    results.append(detail)
                    break
        finally:
            if profile:
                try:
                    latest_state = context.storage_state()
                    profile.storage_state_encrypted = encrypt_api_key(json.dumps(latest_state, separators=(",", ":")))
                    profile.save(update_fields=["storage_state_encrypted", "updated_at"])
                except AIKeyEncryptionError as exc:
                    results.append({
                        "step": len(results) + 1,
                        "tool": "browser.profile_persist",
                        "status": "failed",
                        "error": str(exc)[:500],
                    })
            context.close()
            browser.close()
    return results
