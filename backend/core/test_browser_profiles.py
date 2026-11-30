import json
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import BrowserProfile, Project
from .services.key_vault import decrypt_api_key


class BrowserProfileAPITests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(
            username="browser-chairman", email="browser@example.test", password="test-only-password"
        )
        self.project = Project.objects.create(name="ERP Sandbox", created_by=self.user)
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.encryption_key = Fernet.generate_key().decode("ascii")
        self.key_patch = patch.dict("os.environ", {"AI_ENCRYPTION_KEY": self.encryption_key})
        self.key_patch.start()
        self.addCleanup(self.key_patch.stop)

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.test"])
    def test_profile_session_is_encrypted_and_never_returned(self):
        state = {
            "cookies": [{"name": "session_id", "value": "secret-cookie-value", "domain": "erp.example.test", "path": "/"}],
            "origins": [],
        }
        response = self.client.post(
            "/api/browser-profiles/",
            {
                "project": self.project.pk,
                "name": "ERP sandbox login",
                "base_url": "https://erp.example.test",
                "storage_state": state,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(response.data["has_session"])
        self.assertNotIn("storage_state", response.data)
        self.assertNotIn("secret-cookie-value", json.dumps(response.data))
        profile = BrowserProfile.objects.get(pk=response.data["id"])
        self.assertNotIn("secret-cookie-value", profile.storage_state_encrypted)
        self.assertEqual(json.loads(decrypt_api_key(profile.storage_state_encrypted)), state)

        list_response = self.client.get("/api/browser-profiles/")
        self.assertEqual(list_response.status_code, 200)
        self.assertNotIn("storage_state", list_response.data[0])

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.test"])
    def test_profile_rejects_unallowlisted_or_non_https_base_url(self):
        for url in ("http://erp.example.test", "https://evil.example.test"):
            response = self.client.post(
                "/api/browser-profiles/",
                {"project": self.project.pk, "name": f"profile-{url.split(':')[0]}",
                 "base_url": url},
                format="json",
            )
            self.assertEqual(response.status_code, 400)

    @override_settings(BROWSER_ALLOWED_DOMAINS=["erp.example.test"])
    def test_profile_list_can_be_filtered_by_project(self):
        other = Project.objects.create(name="Other ERP", created_by=self.user)
        BrowserProfile.objects.create(
            project=self.project, name="One", base_url="https://erp.example.test",
            created_by=self.user,
        )
        BrowserProfile.objects.create(
            project=other, name="Two", base_url="https://erp.example.test",
            created_by=self.user,
        )
        response = self.client.get(f"/api/browser-profiles/?project={self.project.pk}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["project"], self.project.pk)
