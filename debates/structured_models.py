from django.db import models
from .models import Debate, DebateParticipant, ModelResponse

class StructuredDebateRun(models.Model):
    STATUS_CHOICES = [(v, v.title()) for v in ("queued", "running", "completed", "partial", "failed", "cancelled")]
    debate = models.OneToOneField(Debate, on_delete=models.CASCADE, related_name="structured_run")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="queued", db_index=True)
    cross_examination_rounds = models.PositiveSmallIntegerField(default=1)
    rebuttal_rounds = models.PositiveSmallIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.CharField(max_length=500, blank=True)

class DebateRound(models.Model):
    STAGE_CHOICES = [("critique", "Cross-examination"), ("rebuttal", "Rebuttal"), ("final", "Final position")]
    run = models.ForeignKey(StructuredDebateRun, on_delete=models.CASCADE, related_name="rounds")
    number = models.PositiveSmallIntegerField()
    stage = models.CharField(max_length=20, choices=STAGE_CHOICES)
    status = models.CharField(max_length=20, default="queued")
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        ordering = ["number"]
        constraints = [models.UniqueConstraint(fields=["run", "number"], name="unique_structured_round_number")]

class DebateTurn(models.Model):
    round = models.ForeignKey(DebateRound, on_delete=models.CASCADE, related_name="turns")
    participant = models.ForeignKey(DebateParticipant, on_delete=models.CASCADE, related_name="structured_turns")
    status = models.CharField(max_length=20, choices=[("completed", "Completed"), ("failed", "Failed")])
    content = models.TextField(blank=True)
    latency_ms = models.PositiveIntegerField(null=True, blank=True)
    usage = models.JSONField(default=dict, blank=True)
    error_message = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["round", "participant"], name="unique_turn_per_round_participant")]

class DebateClaim(models.Model):
    VERIFICATION_CHOICES = [("unverified", "Unverified"), ("supports", "Supported by reviewed evidence"), ("contradicts", "Contradicted by reviewed evidence"), ("insufficient", "Insufficient evidence")]
    verification_status = models.CharField(max_length=20, choices=VERIFICATION_CHOICES, default="unverified", db_index=True)
    response = models.ForeignKey(ModelResponse, on_delete=models.CASCADE, related_name="structured_claims")
    claim_key = models.CharField(max_length=40)
    text = models.TextField()
    claim_type = models.CharField(max_length=30, default="factual")
    confidence_note = models.CharField(max_length=300, blank=True)
    extraction_status = models.CharField(max_length=20, default="extracted")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["response", "claim_key"], name="unique_claim_key_per_response")]

class DebateArgument(models.Model):
    response = models.ForeignKey(ModelResponse, on_delete=models.CASCADE, related_name="structured_arguments")
    argument_key = models.CharField(max_length=40)
    conclusion = models.TextField()
    premises = models.JSONField(default=list, blank=True)
    reasoning = models.TextField(blank=True)
    claim_refs = models.JSONField(default=list, blank=True)
    extraction_status = models.CharField(max_length=20, default="extracted")
    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["response", "argument_key"], name="unique_argument_key_per_response")]

class DebateCritique(models.Model):
    CATEGORIES = [(v, v.replace("_", " ").title()) for v in ("factual_error", "unsupported_assertion", "invalid_inference", "missing_evidence", "incomplete_analysis", "contradiction", "hidden_assumption", "irrelevant_argument", "feasibility_risk")]
    source_turn = models.ForeignKey(DebateTurn, on_delete=models.CASCADE, related_name="critiques_raised")
    target_claim = models.ForeignKey(DebateClaim, on_delete=models.CASCADE, null=True, blank=True, related_name="critiques")
    target_argument = models.ForeignKey(DebateArgument, on_delete=models.CASCADE, null=True, blank=True, related_name="critiques")
    category = models.CharField(max_length=30, choices=CATEGORIES)
    explanation = models.TextField()
    why_it_matters = models.TextField(blank=True)
    requested_correction = models.TextField(blank=True)
    severity = models.CharField(max_length=10, default="medium")
    fingerprint = models.CharField(max_length=64, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

class DebateRebuttal(models.Model):
    CLASSIFICATIONS = [(v, v.replace("_", " ").title()) for v in ("accepted", "partially_accepted", "rejected", "needs_evidence")]
    source_turn = models.ForeignKey(DebateTurn, on_delete=models.CASCADE, null=True, blank=True, related_name="rebuttals_submitted")
    critique = models.ForeignKey(DebateCritique, on_delete=models.CASCADE, related_name="rebuttals")
    participant = models.ForeignKey(DebateParticipant, on_delete=models.CASCADE, related_name="structured_rebuttals")
    classification = models.CharField(max_length=24, choices=CLASSIFICATIONS)
    explanation = models.TextField()
    revised_position = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class DebateRevision(models.Model):
    participant = models.ForeignKey(DebateParticipant, on_delete=models.CASCADE, related_name="position_revisions")
    rebuttal = models.ForeignKey(DebateRebuttal, on_delete=models.CASCADE, related_name="revisions")
    version = models.PositiveSmallIntegerField()
    position = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["version"]
        constraints = [models.UniqueConstraint(fields=["participant", "version"], name="unique_participant_position_version")]


class DebateExtraction(models.Model):
    response = models.OneToOneField(ModelResponse, on_delete=models.CASCADE, related_name="structured_extraction")
    status = models.CharField(max_length=20, default="pending")
    raw_output = models.TextField(blank=True)
    error_message = models.CharField(max_length=500, blank=True)
    schema_version = models.CharField(max_length=20, default="1.0")
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
