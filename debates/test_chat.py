import json
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from integrations.opencode.exceptions import OpenCodeRequestError
from opencode.models import AvailableModel
from .models import Debate, DebateParticipant
from .chat_models import ChatEvidence, ChatMessage
from .chat_services import _collect_model_evidence, _execute_chat, _verify_model_evidence
from .judge_models import FinalDecision, JudgeEvaluation, JudgeScore
from .judge_services import DEFAULT_RUBRIC


class ChatCreationTests(TestCase):
    def setUp(self):
        self.models = [AvailableModel.objects.create(model_id=f"chat-{i}", display_name=f"Chat Model {i}") for i in range(3)]

    @patch("debates.chat_views.start_chat_debate", return_value=True)
    def test_creates_chat_debate_with_selected_models_and_rounds(self, mocked_start):
        response = self.client.post(reverse("debates:chat_create"), {
            "question": "Which database should we use?",
            "models": [str(self.models[0].pk), str(self.models[2].pk)],
            "chat_rounds": "2",
        })
        debate = Debate.objects.get()
        self.assertRedirects(response, reverse("debates:chat_detail", args=[debate.pk]))
        self.assertEqual(debate.kind, "chat")
        self.assertEqual(debate.chat_rounds, 2)
        self.assertEqual(list(debate.participants.values_list("model_id", flat=True)), [self.models[0].pk, self.models[2].pk])
        mocked_start.assert_called_once_with(debate.pk)

    def test_rejects_single_model_and_bad_rounds(self):
        response = self.client.post(reverse("debates:chat_create"), {"question": "Q", "models": [str(self.models[0].pk)], "chat_rounds": "1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Debate.objects.count(), 0)
        response = self.client.post(reverse("debates:chat_create"), {"question": "Q", "models": [str(self.models[0].pk), str(self.models[1].pk)], "chat_rounds": "9"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Debate.objects.count(), 0)

    def test_rejects_malformed_model_ids_without_server_error(self):
        response = self.client.post(reverse("debates:chat_create"), {"question": "Q", "models": ["bad", "also-bad"], "chat_rounds": "1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Debate.objects.count(), 0)


class ChatExecutionTests(TestCase):
    def setUp(self):
        self.model_a = AvailableModel.objects.create(model_id="chat-a", display_name="Model A")
        self.model_b = AvailableModel.objects.create(model_id="chat-b", display_name="Model B")
        self.debate = Debate.objects.create(question="Should we ship now?", kind="chat", status="queued", chat_rounds=1)
        self.participant_a = DebateParticipant.objects.create(debate=self.debate, model=self.model_a)
        self.participant_b = DebateParticipant.objects.create(debate=self.debate, model=self.model_b)

    @patch("debates.chat_services.OpenCodeClient")
    def test_models_speak_in_turn_and_see_earlier_messages(self, mocked_client):
        mocked_client.return_value.create_chat_completion.side_effect = [
            {"content": "Opening from A", "usage": {"total_tokens": 10}},
            {"content": "Opening from B", "usage": {"total_tokens": 11}},
            {"content": "Reply from B", "usage": {"total_tokens": 12}},
            {"content": "Reply from A", "usage": {"total_tokens": 13}},
        ]
        _execute_chat(self.debate.pk)
        self.debate.refresh_from_db()
        self.assertEqual(self.debate.status, "completed")
        messages = list(ChatMessage.objects.filter(debate=self.debate).order_by("sequence"))
        self.assertEqual([m.sequence for m in messages], [1, 2, 3, 4])
        self.assertEqual([m.participant_id for m in messages], [self.participant_a.pk, self.participant_b.pk, self.participant_b.pk, self.participant_a.pk])
        self.assertEqual([m.round_number for m in messages], [0, 0, 1, 1])
        self.assertEqual([m.content for m in messages], ["Opening from A", "Opening from B", "Reply from B", "Reply from A"])
        calls = mocked_client.return_value.create_chat_completion.call_args_list
        self.assertNotIn("Opening from A", calls[0].args[1])
        self.assertIn("Opening from A", calls[1].args[1])
        self.assertIn("Opening from A", calls[2].args[1])
        self.assertIn("Opening from B", calls[2].args[1])
        self.assertIn("Reply from B", calls[3].args[1])
        self.assertTrue(all(c.kwargs.get("session_id") for c in calls))
        self.assertEqual(set(self.debate.participants.values_list("status", flat=True)), {"completed"})

    def _judge_payload(self, labels=("Model A", "Model B")):
        return {
            "overall_explanation": "Both sides made reasonable points.",
            "scores": [
                {"position": label, "dimension": dimension, "score": 8, "explanation": "Reasoned from transcript.", "transcript_refs": ["message:1"]}
                for label in labels for dimension in DEFAULT_RUBRIC
            ],
            "outcome": "qualified_consensus",
            "executive_answer": "Final decision text",
            "best_supported_position": "Conditional hybrid approach",
            "supporting_arguments": ["Strong argument one"],
            "strongest_objections": ["Strong objection one"],
            "limitations": ["No external verification performed"],
            "unresolved_questions": ["Which team structure fits best?"],
            "uncertainty": "Some uncertainty remains.",
            "minority_report": "Minority note",
            "evidence": [
                {"title": "Model source", "url": "https://example.com/source", "excerpt": "Excerpt text", "note": "Why it matters"},
                {"title": "Unsafe model url", "url": "javascript:alert(1)", "excerpt": "x", "note": "y"},
            ],
        }

    @patch("debates.chat_services._verify_model_evidence", return_value=None)
    @patch("debates.chat_services._collect_model_evidence", return_value=None)
    @patch("debates.chat_services.OpenCodeClient")
    def test_adds_final_decision_from_independent_judge(self, mocked_client, mocked_collect, mocked_verify):
        judge = AvailableModel.objects.create(model_id="chat-judge", display_name="Chat Judge")
        mocked_client.return_value.create_chat_completion.side_effect = [
            {"content": "Opening from A", "usage": {}},
            {"content": "Opening from B", "usage": {}},
            {"content": "Reply from B", "usage": {}},
            {"content": "Reply from A", "usage": {}},
            {"content": json.dumps(self._judge_payload()), "usage": {"total_tokens": 50}},
        ]
        _execute_chat(self.debate.pk)
        self.debate.refresh_from_db()
        self.assertEqual(self.debate.status, "completed")
        decision = ChatMessage.objects.get(debate=self.debate, message_type="decision")
        self.assertEqual(decision.sequence, 5)
        self.assertIsNone(decision.participant)
        self.assertEqual(decision.judge_model, judge)
        self.assertEqual(decision.content, "Final decision text")
        evaluation = JudgeEvaluation.objects.get(debate=self.debate)
        self.assertEqual(evaluation.status, "completed")
        self.assertEqual(evaluation.scores.count(), len(DEFAULT_RUBRIC) * 2)
        self.assertEqual(evaluation.position_totals, {"Model A": 8.0, "Model B": 8.0})
        final_decision = FinalDecision.objects.get(evaluation=evaluation)
        self.assertEqual(final_decision.outcome, "qualified_consensus")
        self.assertEqual(final_decision.supporting_arguments, ["Strong argument one"])
        self.assertFalse(ChatEvidence.objects.filter(debate=self.debate).exists())
        mocked_collect.assert_called_once()
        mocked_verify.assert_called_once()
        calls = mocked_client.return_value.create_chat_completion.call_args_list
        self.assertEqual(calls[4].args[0], judge.model_id)
        self.assertIn("Opening from A", calls[4].args[1])
        self.assertIn("Reply from A", calls[4].args[1])

    @patch("debates.chat_services.McpSession")
    @patch("debates.chat_services.OpenCodeClient")
    def test_collects_and_cross_verifies_model_evidence_with_another_model(self, mocked_client, mocked_session):
        mocked_session.return_value.openai_tools = []
        evidence_payload_a = {"evidence": [
            {"title": "Study A", "url": "https://example.com/a", "excerpt": "Study excerpt", "note": "Supports A"},
            {"title": "Unsafe URL source", "url": "javascript:alert(1)", "excerpt": "Bad", "note": "Bad link"},
        ]}
        evidence_payload_b = {"evidence": [
            {"title": "Study B", "url": "", "excerpt": "Report excerpt", "note": "Supports B"},
        ]}
        mocked_client.return_value.create_chat_completion.side_effect = [
            {"content": json.dumps(evidence_payload_a), "usage": {}},
            {"content": json.dumps(evidence_payload_b), "usage": {}},
        ]
        ChatMessage.objects.create(debate=self.debate, participant=self.participant_a, sequence=1, message_type="debate", content="My argument A", status="completed")
        participants = list(self.debate.participants.select_related("model").order_by("id"))
        _collect_model_evidence(self.debate.pk, participants)
        evidence_items = list(ChatEvidence.objects.filter(debate=self.debate).order_by("id"))
        self.assertEqual(len(evidence_items), 3)
        self.assertEqual(evidence_items[0].provided_by, self.model_a)
        self.assertEqual(evidence_items[2].provided_by, self.model_b)
        self.assertEqual(evidence_items[1].source_url, "")
        self.assertTrue(all(item.verification_status == "unverified" and item.provenance == "model_provided" for item in evidence_items))

        mocked_client.return_value.create_chat_completion.side_effect = [
            {"content": json.dumps({"verdict": "supports", "explanation": "Plausible from general knowledge."}), "usage": {}},
            {"content": json.dumps({"verdict": "insufficient", "explanation": "Unsafe and unsupported link."}), "usage": {}},
            {"content": json.dumps({"verdict": "contradicts", "explanation": "Undermines the argument."}), "usage": {}},
        ]
        _verify_model_evidence(self.debate.pk, participants)
        evidence_items = list(ChatEvidence.objects.filter(debate=self.debate).order_by("id"))
        self.assertEqual(evidence_items[0].verification_status, "supports")
        self.assertEqual(evidence_items[0].verified_by, self.model_b)
        self.assertIn("Plausible", evidence_items[0].verification_note)
        self.assertEqual(evidence_items[1].verification_status, "insufficient")
        self.assertEqual(evidence_items[2].verification_status, "contradicts")
        self.assertEqual(evidence_items[2].verified_by, self.model_a)
        prompts = [call.args[1] for call in mocked_client.return_value.create_chat_completion.call_args_list[-3:]]
        self.assertTrue(all("do NOT have web access" in prompt for prompt in prompts))
        self.assertTrue(all("Study A" in prompt or "Unsafe URL" in prompt or "Study B" in prompt for prompt in prompts))

    @patch("debates.chat_services.OpenCodeClient")
    def test_failed_message_is_preserved_and_debate_is_partial(self, mocked_client):
        mocked_client.return_value.create_chat_completion.side_effect = [
            {"content": "Opening from A", "usage": {}},
            OpenCodeRequestError("Provider unavailable"),
            {"content": "Reply from B", "usage": {}},
            {"content": "Reply from A", "usage": {}},
        ]
        _execute_chat(self.debate.pk)
        self.debate.refresh_from_db()
        self.assertEqual(self.debate.status, "partial")
        self.assertEqual(ChatMessage.objects.filter(debate=self.debate, status="completed").count(), 3)
        failed = ChatMessage.objects.get(debate=self.debate, status="failed")
        self.assertEqual(failed.participant_id, self.participant_b.pk)
        self.assertIn("Provider unavailable", failed.error_message)


class ChatViewTests(TestCase):
    def setUp(self):
        self.model = AvailableModel.objects.create(model_id="chat-view", display_name="View Model")
        self.other = AvailableModel.objects.create(model_id="chat-view-2", display_name="Other Model")
        self.debate = Debate.objects.create(question="View this chat", kind="chat", status="running", chat_rounds=1)
        self.participant = DebateParticipant.objects.create(debate=self.debate, model=self.model)
        DebateParticipant.objects.create(debate=self.debate, model=self.other)
        ChatMessage.objects.create(debate=self.debate, participant=self.participant, sequence=1, round_number=0, content="Hello <script>alert(1)</script>", status="completed", latency_ms=10)

    def test_chat_detail_renders_escaped_messages_and_polling_script(self):
        response = self.client.get(reverse("debates:chat_detail", args=[self.debate.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Hello &lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "debate-chat.js")

    def test_chat_detail_renders_final_decision_card(self):
        judge = AvailableModel.objects.create(model_id="chat-judge-view", display_name="View Judge")
        ChatMessage.objects.create(debate=self.debate, judge_model=judge, message_type="decision", sequence=2, content="Final decision: remote work wins with caveats.", status="completed")
        response = self.client.get(reverse("debates:chat_detail", args=[self.debate.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "FINAL DECISION")
        self.assertContains(response, "Final decision: remote work wins with caveats.")
        self.assertContains(response, "View Judge")

    def test_chat_detail_renders_full_judgement_and_evidence_in_chat(self):
        self.debate.status = "completed"
        self.debate.save(update_fields=["status"])
        judge = AvailableModel.objects.create(model_id="chat-judge-rich", display_name="Rich Judge")
        evaluation = JudgeEvaluation.objects.create(
            debate=self.debate, evaluator_model=judge, status="completed", blind=False,
            rubric=dict(DEFAULT_RUBRIC), position_totals={"View Model": 7.5},
            overall_explanation="Overall judgement explanation.",
        )
        JudgeScore.objects.create(evaluation=evaluation, position_label="View Model", dimension="factual_accuracy", weight=25, score=7.5, explanation="Clear reasoning.", transcript_refs=["message:1"])
        FinalDecision.objects.create(
            debate=self.debate, evaluation=evaluation, outcome="qualified_consensus",
            executive_answer="Executive answer text.", best_supported_position="Position A",
            supporting_arguments=["Argument for A"], strongest_objections=["Objection from B"],
            limitations=["No external verification"], unresolved_questions=["Open question"],
            uncertainty="Some uncertainty", minority_report="Minority view",
        )
        ChatEvidence.objects.create(debate=self.debate, title="Model suggested source", source_url="https://example.com", excerpt="Evidence excerpt", provenance="model_provided", verification_status="unverified")
        ChatEvidence.objects.create(debate=self.debate, title="User checked source", source_url="https://example.org", excerpt="Checked excerpt", provenance="manually_checked", verification_status="supports")
        response = self.client.get(reverse("debates:chat_detail", args=[self.debate.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "FINAL JUDGEMENT")
        self.assertContains(response, "Executive answer text.")
        self.assertContains(response, "Key arguments")
        self.assertContains(response, "Argument for A")
        self.assertContains(response, "Full rubric scores")
        self.assertContains(response, "Model suggested source")
        self.assertContains(response, "Model provided (unverified)")
        self.assertContains(response, "User checked source")
        self.assertContains(response, "Add evidence record")
        self.assertContains(response, "Re-run Judge with current evidence")

    def test_add_chat_evidence_requires_manual_check_for_verified_status(self):
        url = reverse("debates:chat_evidence", args=[self.debate.pk])
        bad = self.client.post(url, {"title": "Unsafe", "source_url": "javascript:alert(1)", "verification_status": "supports", "manually_checked": "on"})
        self.assertRedirects(bad, reverse("debates:chat_detail", args=[self.debate.pk]))
        self.assertFalse(ChatEvidence.objects.filter(debate=self.debate).exists())
        self.client.post(url, {"title": "Checked source", "source_url": "https://example.com", "excerpt": "Excerpt", "verification_status": "supports"})
        self.assertFalse(ChatEvidence.objects.filter(debate=self.debate, title="Checked source").exists())
        self.client.post(url, {"title": "Checked source", "source_url": "https://example.com", "excerpt": "Excerpt", "verification_status": "supports", "manually_checked": "on"})
        evidence = ChatEvidence.objects.get(debate=self.debate, title="Checked source")
        self.assertEqual(evidence.provenance, "manually_checked")
        self.assertEqual(evidence.verification_status, "supports")

    def test_chat_progress_endpoint(self):
        response = self.client.get(reverse("debates:chat_progress", args=[self.debate.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["message_count"], 1)
        self.assertEqual(response.json()["total_messages"], 4)

    def test_debate_detail_redirects_to_chat(self):
        response = self.client.get(reverse("debates:detail", args=[self.debate.pk]))
        self.assertRedirects(response, reverse("debates:chat_detail", args=[self.debate.pk]))

    def test_cancel_chat_debate(self):
        response = self.client.post(reverse("debates:chat_cancel", args=[self.debate.pk]))
        self.assertRedirects(response, reverse("debates:chat_detail", args=[self.debate.pk]))
        self.debate.refresh_from_db()
        self.assertEqual(self.debate.status, "cancelled")


class ChatRecoveryTests(TestCase):
    def test_recovery_marks_interrupted_chat_partial_and_preserves_messages(self):
        model = AvailableModel.objects.create(model_id="chat-recover", display_name="Recover Model")
        debate = Debate.objects.create(question="Recover chat", kind="chat", status="running", chat_rounds=1)
        participant = DebateParticipant.objects.create(debate=debate, model=model, status="queued")
        ChatMessage.objects.create(debate=debate, participant=participant, sequence=1, content="Saved message", status="completed")
        call_command("recover_interrupted_runs")
        debate.refresh_from_db()
        self.assertEqual(debate.status, "partial")
        self.assertEqual(debate.chat_messages.count(), 1)
        participant.refresh_from_db()
        self.assertEqual(participant.status, "completed")
