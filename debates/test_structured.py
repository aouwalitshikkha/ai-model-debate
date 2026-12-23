from unittest.mock import patch
from django.test import TestCase
from debates.models import Debate, DebateParticipant, ModelResponse, StructuredDebateRun, DebateRound, DebateTurn, DebateClaim, DebateCritique, DebateRebuttal, DebateRevision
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
        participant = self.debate.participants.first()
        participant.status = "failed"
        participant.save(update_fields=["status"])
        self.client.post(f"/debates/{self.debate.pk}/structured/start/")
        self.assertFalse(StructuredDebateRun.objects.filter(debate=self.debate).exists())

    def test_start_rejects_round_count_above_limit(self):
        self.client.post(f"/debates/{self.debate.pk}/structured/start/", {"cross_examination_rounds": "4", "rebuttal_rounds": "1"})
        self.assertFalse(StructuredDebateRun.objects.filter(debate=self.debate).exists())


class StructuredExtractionTests(TestCase):
    def setUp(self):
        model_a = AvailableModel.objects.create(model_id="extract-a", display_name="Extractor A")
        model_b = AvailableModel.objects.create(model_id="extract-b", display_name="Extractor B")
        self.debate = Debate.objects.create(question="Should cities restrict cars?", status="completed")
        self.owner = DebateParticipant.objects.create(debate=self.debate, model=model_a, status="completed")
        self.other = DebateParticipant.objects.create(debate=self.debate, model=model_b, status="completed")
        self.run = StructuredDebateRun.objects.create(debate=self.debate)
        self.response = ModelResponse.objects.create(participant=self.other, content="Cars create congestion.")
        self.round = DebateRound.objects.create(run=self.run, number=1, stage="critique")
        self.turn = DebateTurn.objects.create(round=self.round, participant=self.owner, status="completed", content="Critique")

    def test_json_parser_accepts_fenced_json(self):
        from debates.structured_services import _json_payload
        self.assertEqual(_json_payload(' ```json\n{"claims": []}\n``` '), {"claims": []})

    @patch("debates.structured_services._call_model", return_value={"content": '{"claims":[{"id":"C1","text":"Cars create congestion.","type":"factual"}],"arguments":[{"id":"A1","conclusion":"Restrict cars","premises":["Congestion is harmful"],"reasoning":"Reduce traffic","claim_refs":["C1"]}]}'})
    def test_extraction_persists_claims_and_arguments(self, mocked):
        from debates.structured_services import extract_response
        self.assertTrue(extract_response(self.response))
        self.assertEqual(self.response.structured_claims.count(), 1)
        self.assertEqual(self.response.structured_arguments.count(), 1)
        self.assertEqual(self.response.structured_extraction.status, "completed")

    @patch("debates.structured_services._call_model", return_value={"content": "not json"})
    def test_invalid_extraction_keeps_raw_output_and_marks_failure(self, mocked):
        from debates.structured_services import extract_response
        self.assertFalse(extract_response(self.response))
        self.assertEqual(self.response.structured_extraction.status, "failed")
        self.assertEqual(self.response.structured_extraction.raw_output, "not json")

    def test_critique_must_target_another_participants_claim_and_deduplicates(self):
        from debates.structured_services import _save_critique
        target = DebateClaim.objects.create(response=self.response, claim_key="C1", text="Cars create congestion.")
        item = {"target_claim_id": target.pk, "category": "unsupported_assertion", "explanation": "No evidence was supplied."}
        self.assertTrue(_save_critique(self.turn, item, self.run))
        self.assertTrue(_save_critique(self.turn, item, self.run))
        self.assertEqual(DebateCritique.objects.count(), 1)

    def test_critique_cannot_target_own_claim(self):
        from debates.structured_services import _save_critique
        own_response = ModelResponse.objects.create(participant=self.owner, content="My position")
        own_claim = DebateClaim.objects.create(response=own_response, claim_key="C1", text="Own claim")
        item = {"target_claim_id": own_claim.pk, "category": "unsupported_assertion", "explanation": "Challenge"}
        self.assertFalse(_save_critique(self.turn, item, self.run))


    def test_rebuttal_classification_and_position_revision_are_persisted(self):
        from debates.structured_services import _save_critique, _persist_stage_output
        target = DebateClaim.objects.create(response=self.response, claim_key="C2", text="Cars create congestion.")
        _save_critique(self.turn, {"target_claim_id": target.pk, "category": "missing_evidence", "explanation": "Source not provided."}, self.run)
        critique = DebateCritique.objects.get(target_claim=target)
        rebuttal_round = DebateRound.objects.create(run=self.run, number=2, stage="rebuttal")
        rebuttal_turn = DebateTurn.objects.create(round=rebuttal_round, participant=self.other, status="completed", content="")
        rebuttal_turn.content = '{"rebuttals":[{"critique_id":%s,"classification":"partially_accepted","explanation":"Partly valid.","revised_position":"I qualify my claim."}]}' % critique.pk
        _persist_stage_output(rebuttal_turn, "rebuttal", self.run)
        rebuttal = DebateRebuttal.objects.get(critique=critique, participant=self.other)
        self.assertEqual(rebuttal.classification, "partially_accepted")
        self.assertEqual(rebuttal.source_turn, rebuttal_turn)
        self.assertEqual(DebateRevision.objects.get(rebuttal=rebuttal).position, "I qualify my claim.")

    def test_invalid_rebuttal_classification_is_not_persisted(self):
        from debates.structured_services import _save_critique, _persist_stage_output
        target = DebateClaim.objects.create(response=self.response, claim_key="C3", text="Claim.")
        _save_critique(self.turn, {"target_claim_id": target.pk, "category": "missing_evidence", "explanation": "No evidence."}, self.run)
        critique = DebateCritique.objects.get(target_claim=target)
        rebuttal_round = DebateRound.objects.create(run=self.run, number=2, stage="rebuttal")
        rebuttal_turn = DebateTurn.objects.create(round=rebuttal_round, participant=self.other, status="completed", content='{"rebuttals":[{"critique_id":%s,"classification":"invented","explanation":"No"}]}' % critique.pk)
        _persist_stage_output(rebuttal_turn, "rebuttal", self.run)
        self.assertFalse(DebateRebuttal.objects.filter(critique=critique).exists())

    def test_argument_targeted_critique_can_be_rebutted(self):
        from debates.structured_services import _save_critique, _persist_stage_output
        from debates.models import DebateArgument
        target = DebateArgument.objects.create(response=self.response, argument_key="A1", conclusion="Restrict cars")
        self.assertTrue(_save_critique(self.turn, {"target_argument_id": target.pk, "category": "invalid_inference", "explanation": "Inference is weak."}, self.run))
        critique = DebateCritique.objects.get(target_argument=target)
        rebuttal_round = DebateRound.objects.create(run=self.run, number=2, stage="rebuttal")
        rebuttal_turn = DebateTurn.objects.create(
            round=rebuttal_round, participant=self.other, status="completed",
            content='{"rebuttals":[{"critique_id":%s,"classification":"accepted","explanation":"Fair point.","revised_position":"I revise the argument."}]}' % critique.pk,
        )
        _persist_stage_output(rebuttal_turn, "rebuttal", self.run)
        rebuttal = DebateRebuttal.objects.get(critique=critique, participant=self.other)
        self.assertEqual(rebuttal.classification, "accepted")
        self.assertEqual(rebuttal.revised_position, "I revise the argument.")
        self.assertEqual(DebateRevision.objects.get(rebuttal=rebuttal).position, "I revise the argument.")

    def test_malformed_rebuttal_payload_is_ignored_without_error(self):
        from debates.structured_services import _persist_stage_output
        rebuttal_round = DebateRound.objects.create(run=self.run, number=2, stage="rebuttal")
        rebuttal_turn = DebateTurn.objects.create(
            round=rebuttal_round, participant=self.other, status="completed",
            content='{"rebuttals":[{"critique_id":"not-a-number","classification":"accepted","explanation":"x"},{"critique_id":null,"classification":"rejected"}]}',
        )
        _persist_stage_output(rebuttal_turn, "rebuttal", self.run)
        self.assertEqual(DebateRebuttal.objects.count(), 0)
