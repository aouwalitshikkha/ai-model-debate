from concurrent.futures import Future
from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from opencode.models import AvailableModel
from integrations.opencode.exceptions import OpenCodeRequestError
from .models import Debate, DebateParticipant, ModelResponse
from .services import _execute_debate, _run_participant

class DebateCreationTests(TestCase):
    def setUp(self):
        self.models = [AvailableModel.objects.create(model_id=f"model-{i}", display_name=f"Model {i}") for i in range(3)]
    def test_requires_at_least_two_models(self):
        response = self.client.post(reverse("debates:create"), {"question":"Compare", "models":[self.models[0].pk]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Debate.objects.count(), 0)
    def test_malformed_model_ids_are_rejected_without_server_error(self):
        response = self.client.post(
            reverse("debates:create"),
            {"question": "Compare", "models": ["not-a-number", "also-bad"], "max_concurrency": "2"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "One or more selected models are no longer available.")
        self.assertEqual(Debate.objects.count(), 0)
    @patch("debates.views.start_debate", return_value=True)
    def test_creates_three_participants_with_configurable_concurrency(self, mocked_start):
        response = self.client.post(reverse("debates:create"), {"question":"Compare models", "models":[m.pk for m in self.models], "max_concurrency":"2"})
        self.assertEqual(response.status_code, 302)
        debate = Debate.objects.get()
        self.assertEqual(debate.participants.count(), 3)
        self.assertEqual(debate.max_concurrency, 2)
        mocked_start.assert_called_once_with(debate.pk)
    def test_detail_escapes_model_html(self):
        debate = Debate.objects.create(question="Q", status="completed")
        participant = DebateParticipant.objects.create(debate=debate, model=self.models[0], status="completed")
        ModelResponse.objects.create(participant=participant, content="<script>alert(1)</script>")
        response = self.client.get(reverse("debates:detail", args=[debate.pk]))
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<script>alert(1)</script>")

class ParticipantExecutionTests(TestCase):
    @patch("debates.services.OpenCodeClient")
    def test_persists_response_usage_and_latency(self, mocked_client):
        model = AvailableModel.objects.create(model_id="model-a", display_name="Model A")
        debate = Debate.objects.create(question="Same independent prompt", status="running")
        participant = DebateParticipant.objects.create(debate=debate, model=model)
        mocked_client.return_value.create_chat_completion.return_value = {"content":"Answer A", "usage":{"total_tokens":12}}
        _run_participant(participant.pk, debate.question, debate.pk)
        participant.refresh_from_db()
        self.assertEqual(participant.status, "completed")
        self.assertEqual(participant.usage["total_tokens"], 12)
        self.assertEqual(participant.response.content, "Answer A")
        self.assertGreaterEqual(participant.latency_ms, 0)
        self.assertEqual(mocked_client.return_value.create_chat_completion.call_args.args[1], "Same independent prompt")
    @patch("debates.services.OpenCodeClient")
    def test_failure_is_recorded_without_losing_another_success(self, mocked_client):
        models = [AvailableModel.objects.create(model_id=f"m-{i}", display_name=f"M{i}") for i in range(2)]
        debate = Debate.objects.create(question="Q", status="running")
        participants = [DebateParticipant.objects.create(debate=debate, model=m) for m in models]
        def respond(model_id, prompt):
            if model_id == "m-0":
                raise OpenCodeRequestError("provider error")
            return {"content":"Surviving answer", "usage":{}}
        mocked_client.return_value.create_chat_completion.side_effect = respond
        for p in participants:
            _run_participant(p.pk, debate.question, debate.pk)
        self.assertEqual(DebateParticipant.objects.get(pk=participants[0].pk).status, "failed")
        self.assertEqual(DebateParticipant.objects.get(pk=participants[1].pk).response.content, "Surviving answer")
    @patch("debates.services.OpenCodeClient")
    def test_cancelled_debate_does_not_start_queued_participant(self, mocked_client):
        model = AvailableModel.objects.create(model_id="model-a", display_name="Model A")
        debate = Debate.objects.create(question="Q", status="cancelled")
        participant = DebateParticipant.objects.create(debate=debate, model=model)
        _run_participant(participant.pk, debate.question, debate.pk)
        participant.refresh_from_db()
        self.assertEqual(participant.status, "cancelled")
        mocked_client.assert_not_called()
    @patch("debates.services.OpenCodeClient")
    @patch("debates.services.ThreadPoolExecutor")
    def test_executor_uses_configured_concurrency_limit(self, mocked_executor_cls, mocked_client):
        models = [AvailableModel.objects.create(model_id=f"m-{i}", display_name=f"M{i}") for i in range(3)]
        debate = Debate.objects.create(question="Q", status="queued", max_concurrency=2)
        for model in models:
            DebateParticipant.objects.create(debate=debate, model=model)
        mocked_client.return_value.create_chat_completion.return_value = {"content": "ok", "usage": {}}
        created = {}
        class FakePool:
            def __init__(self, max_workers, thread_name_prefix=None):
                created["max_workers"] = max_workers
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def submit(self, fn, *args, **kwargs):
                future = Future()
                future.set_result(fn(*args, **kwargs))
                return future
        mocked_executor_cls.side_effect = FakePool
        _execute_debate(debate.pk)
        self.assertEqual(created["max_workers"], 2)
        debate.refresh_from_db()
        self.assertEqual(debate.status, "completed")
        self.assertEqual(debate.participants.filter(status="completed").count(), 3)
