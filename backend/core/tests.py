from django.test import TestCase
from django.urls import reverse


class HealthEndpointTests(TestCase):
    def test_health_endpoint_returns_service_identity(self):
        response = self.client.get(reverse("api-health"))

        self.assertIn(response.status_code, (200, 503))
        self.assertEqual(response.json()["service"], "bc-labs-ai-api")
        self.assertIn(response.json()["status"], ("ok", "degraded"))
        self.assertIn(response.json()["database"], ("ok", "unavailable"))
