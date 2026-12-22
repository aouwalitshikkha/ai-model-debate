import json
from django.test import TestCase
from django.urls import reverse
from opencode.models import AvailableModel
from .models import Debate, DebateParticipant, ModelResponse
from .structured_models import DebateClaim


class PhaseFiveDashboardTests(TestCase):
    def setUp(self):
        self.model_a = AvailableModel.objects.create(model_id="provider/model-a", display_name="Model A")
        self.model_b = AvailableModel.objects.create(model_id="provider/model-b", display_name="Model B")
        self.debate = Debate.objects.create(question="Should this test pass?", status="completed")
        self.participant_a = DebateParticipant.objects.create(debate=self.debate, model=self.model_a, status="completed", latency_ms=120, usage={"input_tokens": 10, "output_tokens": 20})
        self.participant_b = DebateParticipant.objects.create(debate=self.debate, model=self.model_b, status="failed", error_message="Provider timeout")

    def test_history_search_and_status_filter(self):
        response = self.client.get(reverse("debates:history"), {"q": "test", "status": "completed"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Should this test pass?")
        response = self.client.get(reverse("debates:history"), {"q": "missing"})
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Should this test pass?")

    def test_dashboard_uses_real_counts(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_debates"], 1)
        self.assertEqual(response.context["participant_runs"], 2)

    def test_progress_endpoint_reports_partial_participant_state(self):
        response = self.client.get(reverse("debates:progress", args=[self.debate.pk]))
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["debate_status"], "completed")
        self.assertEqual(len(payload["participants"]), 2)
        self.assertEqual({item["status"] for item in payload["participants"]}, {"completed", "failed"})

    def test_json_export_contains_partial_failure_and_limitations(self):
        ModelResponse.objects.create(participant=self.participant_a, content="A reasoned answer.")
        response = self.client.get(reverse("debates:export_json", args=[self.debate.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment;", response["Content-Disposition"])
        payload = json.loads(response.content)
        self.assertEqual(payload["debate"]["status"], "completed")
        self.assertEqual(payload["participants"][1]["error"], "Provider timeout")
        self.assertTrue(payload["limitations"])

    def test_markdown_export_includes_question_and_status(self):
        response = self.client.get(reverse("debates:export_markdown", args=[self.debate.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("# DebateCore", response.content.decode())
        self.assertIn("Should this test pass?", response.content.decode())
        self.assertIn("Export limitations", response.content.decode())

    def test_evidence_explorer_filters_unverified_claims(self):
        response_obj = ModelResponse.objects.create(participant=self.participant_a, content="The earth orbits the sun.")
        DebateClaim.objects.create(response=response_obj, claim_key="C1", text="The earth orbits the sun.")
        response = self.client.get(reverse("debates:evidence"), {"status": "unverified"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The earth orbits the sun.")

    def test_analytics_and_judge_room_render(self):
        analytics = self.client.get(reverse("debates:analytics"))
        judge_room = self.client.get(reverse("debates:judge_room"))
        self.assertEqual(analytics.status_code, 200)
        self.assertEqual(analytics.context["total_debates"], 1)
        self.assertEqual(judge_room.status_code, 200)
