from django.test import TestCase
from django.urls import reverse


class DashboardTests(TestCase):
    def test_home_page_loads(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "DebateCore")
        self.assertContains(response, "OpenCode AI")

    def test_health_endpoint(self):
        response = self.client.get(reverse("dashboard:health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
