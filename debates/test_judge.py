import json
from types import SimpleNamespace
from unittest.mock import patch
from django.test import TestCase
from opencode.models import AvailableModel
from debates.models import Debate, DebateParticipant, ModelResponse
from debates.structured_models import StructuredDebateRun, DebateRound, DebateTurn, DebateClaim
from debates.judge_models import FinalDecision
from debates.judge_services import DEFAULT_RUBRIC, normalize_rubric, add_evidence, run_judge


class RubricTests(TestCase):
    def test_default_rubric_totals_one_hundred(self):
        self.assertEqual(sum(normalize_rubric(DEFAULT_RUBRIC).values()), 100)

    def test_rejects_weights_not_totaling_one_hundred(self):
        invalid = dict(DEFAULT_RUBRIC)
        invalid["factual_accuracy"] = 24
        with self.assertRaises(ValueError):
            normalize_rubric(invalid)

    def test_rejects_fractional_rubric_weights(self):
        invalid = dict(DEFAULT_RUBRIC)
        invalid["factual_accuracy"] = 24.5
        invalid["evidence_quality"] = 26.5
        with self.assertRaises(ValueError):
            normalize_rubric(invalid)


class EvidenceTests(TestCase):
    def setUp(self):
        model = AvailableModel.objects.create(model_id="evidence-model", display_name="Evidence Model")
        debate = Debate.objects.create(question="Q")
        participant = DebateParticipant.objects.create(debate=debate, model=model, status="completed")
        response = ModelResponse.objects.create(participant=participant, content="A claim.")
        self.claim = DebateClaim.objects.create(response=response, claim_key="C1", text="A factual claim.")

    def test_unverified_evidence_does_not_upgrade_claim(self):
        add_evidence(self.claim, "Source not checked", "https://example.com", "Excerpt")
        self.claim.refresh_from_db()
        self.assertEqual(self.claim.verification_status, "unverified")

    def test_cannot_mark_evidence_verified_without_manual_review(self):
        with self.assertRaises(ValueError):
            add_evidence(self.claim, "Source", verification_status="supports", manually_checked=False)

    def test_rejects_non_http_evidence_urls(self):
        with self.assertRaises(ValueError):
            add_evidence(self.claim, "Unsafe", "javascript:alert(1)")

    def test_manually_reviewed_evidence_updates_claim_status(self):
        evidence = add_evidence(self.claim, "Checked source", "https://example.com", "Excerpt", "supports", True)
        self.claim.refresh_from_db()
        self.assertEqual(evidence.provenance, "manually_checked")
        self.assertEqual(self.claim.verification_status, "supports")

    def test_unverified_source_does_not_override_reviewed_support(self):
        add_evidence(self.claim, "Reviewed source", verification_status="supports", manually_checked=True)
        add_evidence(self.claim, "Unchecked source", verification_status="unverified", manually_checked=False)
        self.claim.refresh_from_db()
        self.assertEqual(self.claim.verification_status, "supports")

    def test_conflicting_evidence_becomes_insufficient(self):
        add_evidence(self.claim, "Supporting source", verification_status="supports", manually_checked=True)
        add_evidence(self.claim, "Contrary source", verification_status="contradicts", manually_checked=True)
        self.claim.refresh_from_db()
        self.assertEqual(self.claim.verification_status, "insufficient")


class JudgeEvaluationTests(TestCase):
    def setUp(self):
        self.model_a = AvailableModel.objects.create(model_id="judge-a", display_name="Secret Model A")
        self.model_b = AvailableModel.objects.create(model_id="judge-b", display_name="Secret Model B")
        self.judge_model = AvailableModel.objects.create(model_id="judge-c", display_name="Independent Judge")
        self.debate = Debate.objects.create(question="Should cities restrict cars?", status="completed")
        self.participant_a = DebateParticipant.objects.create(debate=self.debate, model=self.model_a, status="completed")
        self.participant_b = DebateParticipant.objects.create(debate=self.debate, model=self.model_b, status="completed")
        ModelResponse.objects.create(participant=self.participant_a, content="Position A supports restrictions.")
        ModelResponse.objects.create(participant=self.participant_b, content="Position B opposes restrictions.")
        self.run = StructuredDebateRun.objects.create(debate=self.debate, status="completed")
        round_obj = DebateRound.objects.create(run=self.run, number=1, stage="final", status="completed")
        DebateTurn.objects.create(round=round_obj, participant=self.participant_a, status="completed", content="Final A.")
        DebateTurn.objects.create(round=round_obj, participant=self.participant_b, status="completed", content="Final B.")

    def _judge_payload(self, positions=("Position 1", "Position 2"), outcome="split_decision"):
        return {
            "overall_explanation": "The evidence is limited but positions can be compared.",
            "scores": [
                {"position": position, "dimension": key, "score": 7,
                 "explanation": "Reasoned assessment based on transcript.",
                 "transcript_refs": [f"opening:{self.participant_a.pk}", f"opening:{self.participant_b.pk}"]}
                for position in positions for key in DEFAULT_RUBRIC
            ],
            "outcome": outcome,
            "executive_answer": "There is no single decisive answer from the supplied material.",
            "best_supported_position": "A conditional approach is best supported.",
            "supporting_arguments": ["Traffic impacts vary by location."],
            "strongest_objections": ["Access needs may be harmed."],
            "limitations": ["No independent source retrieval was performed."],
            "unresolved_questions": ["What are local transport alternatives?"],
            "uncertainty": "Material uncertainty remains.",
            "minority_report": "The opposing position raises a meaningful accessibility concern.",
        }

    @patch("debates.judge_services.OpenCodeClient")
    def test_blind_judge_saves_scores_refs_and_final_decision(self, client):
        client.return_value.create_chat_completion.return_value = {"content": json.dumps(self._judge_payload()), "usage": {"total_tokens": 123}}
        evaluation = run_judge(self.debate, self.judge_model, blind=True)
        self.assertEqual(evaluation.status, "completed")
        self.assertEqual(evaluation.scores.count(), len(DEFAULT_RUBRIC) * 2)
        self.assertEqual(evaluation.decision.outcome, "split_decision")
        self.assertEqual(evaluation.position_totals, {"Position 1": 7.0, "Position 2": 7.0})
        self.assertTrue(all(score.transcript_refs for score in evaluation.scores.all()))
        prompt = client.return_value.create_chat_completion.call_args.args[1]
        self.assertNotIn("Secret Model A", prompt)
        self.assertNotIn("Secret Model B", prompt)
        self.assertIn("Position", prompt)

    @patch("debates.judge_services.OpenCodeClient")
    def test_blind_false_discloses_participant_labels(self, client):
        payload = self._judge_payload(("Secret Model A", "Secret Model B"))
        client.return_value.create_chat_completion.return_value = {"content": json.dumps(payload), "usage": {}}
        evaluation = run_judge(self.debate, self.judge_model, blind=False)
        self.assertEqual(evaluation.status, "completed")
        prompt = client.return_value.create_chat_completion.call_args.args[1]
        self.assertIn("Secret Model A", prompt)
        self.assertIn("Secret Model B", prompt)

    @patch("debates.judge_services.OpenCodeClient")
    def test_invalid_transcript_reference_fails_evaluation(self, client):
        payload = self._judge_payload()
        for score in payload["scores"]:
            score["transcript_refs"] = ["invented:999"]
        client.return_value.create_chat_completion.return_value = {"content": json.dumps(payload), "usage": {}}
        evaluation = run_judge(self.debate, self.judge_model, blind=True)
        self.assertEqual(evaluation.status, "failed")
        self.assertFalse(FinalDecision.objects.filter(evaluation=evaluation).exists())

    @patch("debates.judge_services.OpenCodeClient")
    def test_all_four_decision_outcomes_are_supported(self, client):
        for outcome in ("winner", "qualified_consensus", "split_decision", "inconclusive"):
            client.return_value.create_chat_completion.return_value = {
                "content": json.dumps(self._judge_payload(outcome=outcome)), "usage": {},
            }
            evaluation = run_judge(self.debate, self.judge_model, blind=True)
            self.assertEqual(evaluation.status, "completed")
            self.assertEqual(evaluation.decision.outcome, outcome)


class JudgeViewTests(TestCase):
    def setUp(self):
        self.model_a = AvailableModel.objects.create(model_id="view-a", display_name="Participant A")
        self.model_b = AvailableModel.objects.create(model_id="view-b", display_name="Participant B")
        self.judge_model = AvailableModel.objects.create(model_id="view-judge", display_name="Independent Judge")
        self.debate = Debate.objects.create(question="Q", status="completed")
        DebateParticipant.objects.create(debate=self.debate, model=self.model_a, status="completed")
        DebateParticipant.objects.create(debate=self.debate, model=self.model_b, status="completed")
        StructuredDebateRun.objects.create(debate=self.debate, status="completed")

    @patch("debates.judge_views.run_judge", return_value=SimpleNamespace(status="completed", error_message=""))
    def test_view_runs_only_an_independent_enabled_judge_model(self, mocked_judge):
        from debates.judge_services import DEFAULT_RUBRIC
        data = {"evaluator_model": str(self.judge_model.pk), "blind": "on"}
        data.update({key: str(value) for key, value in DEFAULT_RUBRIC.items()})
        response = self.client.post(f"/debates/{self.debate.pk}/judge/", data)
        self.assertEqual(response.status_code, 302)
        mocked_judge.assert_called_once()

    def test_view_rejects_a_participant_model_as_judge(self):
        from debates.judge_services import DEFAULT_RUBRIC
        data = {"evaluator_model": str(self.model_a.pk), "blind": "on"}
        data.update({key: str(value) for key, value in DEFAULT_RUBRIC.items()})
        response = self.client.post(f"/debates/{self.debate.pk}/judge/", data)
        self.assertEqual(response.status_code, 404)

    def test_participant_cannot_be_reused_as_judge(self):
        with self.assertRaises(ValueError):
            run_judge(self.debate, self.model_a, blind=True)

    def test_view_rejects_malformed_judge_model_without_server_error(self):
        from debates.judge_services import DEFAULT_RUBRIC
        data = {"evaluator_model": "not-a-number", "blind": "on"}
        data.update({key: str(value) for key, value in DEFAULT_RUBRIC.items()})
        response = self.client.post(f"/debates/{self.debate.pk}/judge/", data, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Select a valid independent Judge model.")
