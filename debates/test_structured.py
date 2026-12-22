from unittest.mock import patch
from django.test import TestCase
from debates.models import Debate, DebateParticipant, StructuredDebateRun, DebateRound, DebateTurn
from opencode.models import AvailableModel
from debates.structured_services import _context_for, STAGES

class StructuredDebateModelTests(TestCase):
    def setUp(self):
        self.model = AvailableModel.objects.create(model_id="test-model", display_name="Test Model")
        self.debate = Debate.objects.create(question="Should cities restrict cars?", status="completed")
        self.participant = DebateParticipant.objects.create(debate=self.debate, model=self.model, status="completed")
        self.run = StructuredDebateRun.objects.create(debate=self.debate)
    def test_run_is_one_per_independent_debate(self):
        with self.assertRaises(Exception):
            StructuredDebateRun.objects.create(debate=self.debate)
    def test_round_number_is_unique_per_run(self):
        DebateRound.objects.create(run=self.run, number=1, stage="critique")
        with self.assertRaises(Exception):
            DebateRound.objects.create(run=self.run, number=1, stage="rebuttal")
    def test_opening_response_is_added_to_first_round_context(self):
        from debates.models import ModelResponse
        ModelResponse.objects.create(participant=self.participant, content="Opening position")
        round_obj = DebateRound.objects.create(run=self.run, number=1, stage="critique")
        self.assertIn("Opening position", _context_for(round_obj))
    def test_stage_order_is_critique_rebuttal_final(self):
        self.assertEqual([item[0] for item in STAGES], ["critique", "rebuttal", "final"])

class StructuredDebateViewTests(TestCase):
    def setUp(self):
        model_a = AvailableModel.objects.create(model_id="a", display_name="A")
        model_b = AvailableModel.objects.create(model_id="b", display_name="B")
        self.debate = Debate.objects.create(question="Q", status="completed")
        DebateParticipant.objects.create(debate=self.debate, model=model_a, status="completed")
        DebateParticipant.objects.create(debate=self.debate, model=model_b, status="completed")
    @patch("debates.structured_views.start_structured_run", return_value=True)
    def test_start_creates_one_structured_run(self, mocked_start):
        response = self.client.post(f"/debates/{self.debate.pk}/structured/start/")
        self.assertEqual(response.status_code, 302)
        run = StructuredDebateRun.objects.get(debate=self.debate)
        mocked_start.assert_called_once_with(run.pk)
    def test_start_requires_two_successful_participants(self):
        self.debate.participants.filter().first().status = "failed"
        self.debate.participants.filter().first().save()
        self.client.post(f"/debates/{self.debate.pk}/structured/start/")
        self.assertFalse(StructuredDebateRun.objects.filter(debate=self.debate).exists())
