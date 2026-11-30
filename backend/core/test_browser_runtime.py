from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from .services.browser_tools import run_browser_plan


class FakeFrame:
    def __init__(self, page):
        self.page = page


class FakeRequest:
    def __init__(self, page, url):
        self.url = url
        self._frame = FakeFrame(page)

    def is_navigation_request(self):
        return True

    @property
    def frame(self):
        return self._frame


class FakeRoute:
    def __init__(self, page, url):
        self.request = FakeRequest(page, url)
        self.continued = False
        self.aborted = False

    def continue_(self):
        self.continued = True

    def abort(self):
        self.aborted = True


class FakePage:
    def __init__(self):
        self.url = "about:blank"
        self.main_frame = FakeFrame(self)
        self.route_handler = None

    def set_default_timeout(self, timeout):
        self.timeout = timeout

    def goto(self, url, **kwargs):
        route = FakeRoute(self, url)
        self.route_handler(route)
        if route.aborted:
            return None
        self.url = url
        return SimpleNamespace(status=200)

    def title(self):
        return "Test ERP"

    def locator(self, selector):
        return SimpleNamespace(inner_text=lambda: "Purchasing dashboard")


class FakeContext:
    def __init__(self):
        self.page = FakePage()

    def new_page(self):
        return self.page

    def route(self, pattern, handler):
        self.page.route_handler = handler

    def close(self):
        pass


class FakeBrowser:
    def __init__(self):
        self.context = FakeContext()

    def new_context(self, **kwargs):
        return self.context

    def close(self):
        pass


class FakePlaywrightManager:
    def __init__(self):
        self.browser = FakeBrowser()
        self.chromium = SimpleNamespace(launch=lambda **kwargs: self.browser)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


class BrowserRuntimeGuardTests(SimpleTestCase):
    @override_settings(
        BROWSER_ALLOWED_DOMAINS=["erp.example.com"],
        BROWSER_EVIDENCE_DIR="/tmp/bclabs-browser-runtime-test",
        BROWSER_ACTION_TIMEOUT_MS=1000,
        BROWSER_MAX_TEXT_CHARS=1000,
        BROWSER_STORAGE_STATE_PATH="",
    )
    @patch("playwright.sync_api.sync_playwright")
    def test_allowlisted_navigation_runs_without_guard_errors(self, sync_playwright):
        manager = FakePlaywrightManager()
        sync_playwright.return_value = manager

        results = run_browser_plan(
            {"actions": [{"tool": "browser.navigate", "url": "https://erp.example.com/web"}]},
            execution_id=701,
        )

        self.assertEqual(results[0]["status"], "completed")
        self.assertEqual(results[0]["url"], "https://erp.example.com/web")
        self.assertEqual(results[0]["title"], "Test ERP")
        self.assertEqual(results[0]["current_url"], "https://erp.example.com/web")
        self.assertEqual(results[0]["observation"], "Purchasing dashboard")

    @override_settings(
        BROWSER_ALLOWED_DOMAINS=["erp.example.com"],
        BROWSER_EVIDENCE_DIR="/tmp/bclabs-browser-runtime-test",
        BROWSER_ACTION_TIMEOUT_MS=1000,
        BROWSER_MAX_TEXT_CHARS=1000,
        BROWSER_STORAGE_STATE_PATH="",
    )
    @patch("playwright.sync_api.sync_playwright")
    def test_disallowed_navigation_is_aborted_and_recorded_as_failed(self, sync_playwright):
        manager = FakePlaywrightManager()
        sync_playwright.return_value = manager

        results = run_browser_plan(
            {"actions": [{"tool": "browser.navigate", "url": "https://evil.example.net/"}]},
            execution_id=702,
        )

        self.assertEqual(results[0]["status"], "failed")
        self.assertTrue(results[0]["error"])
        self.assertEqual(manager.browser.context.page.url, "about:blank")

    @override_settings(
        BROWSER_ALLOWED_DOMAINS=["erp.example.com"],
        BROWSER_EVIDENCE_DIR="/tmp/bclabs-browser-runtime-test",
        BROWSER_ACTION_TIMEOUT_MS=1000,
        BROWSER_MAX_TEXT_CHARS=1000,
    )
    @patch("playwright.sync_api.sync_playwright")
    def test_adaptive_resume_observes_current_page_and_preserves_global_step_number(self, sync_playwright):
        manager = FakePlaywrightManager()
        sync_playwright.return_value = manager

        results = run_browser_plan(
            {"actions": [{"tool": "browser.extract_text"}]},
            execution_id=703,
            start_url="https://erp.example.com/web",
            step_offset=4,
        )

        self.assertEqual(results[0]["status"], "completed")
        self.assertEqual(results[0]["step"], 5)
        self.assertEqual(results[0]["current_url"], "https://erp.example.com/web")
        self.assertEqual(results[0]["observation"], "Purchasing dashboard")
