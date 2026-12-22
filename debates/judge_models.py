from django.db import models
from opencode.models import AvailableModel
from .models import Debate, DebateClaim

class DebateEvidence(models.Model):
    STATUS_CHOICES = [
        ("unverified", "Unverified"),
        ("supports", "Supports claim"),
        ("contradicts", "Contradicts claim"),
        ("insufficient", "Insufficient / inconclusive"),
    ]
    PROVENANCE_CHOICES = [("user_supplied", "User supplied"), ("manually_checked", "Manually checked by user")]
    claim = models.ForeignKey(DebateClaim, on_delete=models.CASCADE, related_name="evidence")
    title = models.CharField(max_length=300)
    source_url = models.URLField(max_length=1000, blank=True)
    excerpt = models.TextField(blank=True)
    provenance = models.CharField(max_length=30, choices=PROVENANCE_CHOICES, default="user_supplied")
    verification_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="unverified", db_index=True)
    checked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["id"]

class JudgeEvaluation(models.Model):
    STATUS_CHOICES = [("queued", "Queued"), ("completed", "Completed"), ("failed", "Failed")]
    debate = models.ForeignKey(Debate, on_delete=models.CASCADE, related_name="judge_evaluations")
    evaluator_model = models.ForeignKey(AvailableModel, on_delete=models.PROTECT, related_name="judge_evaluations")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="queued", db_index=True)
    blind = models.BooleanField(default=True)
    rubric = models.JSONField(default=dict)
    position_totals = models.JSONField(default=dict, blank=True)
    overall_explanation = models.TextField(blank=True)
    raw_output = models.TextField(blank=True)
    usage = models.JSONField(default=dict, blank=True)
    latency_ms = models.PositiveIntegerField(null=True, blank=True)
    error_message = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        ordering = ["-created_at"]

class JudgeScore(models.Model):
    evaluation = models.ForeignKey(JudgeEvaluation, on_delete=models.CASCADE, related_name="scores")
    position_label = models.CharField(max_length=120)
    dimension = models.CharField(max_length=60)
    weight = models.PositiveSmallIntegerField(default=0)
    score = models.DecimalField(max_digits=5, decimal_places=2)
    explanation = models.TextField()
    transcript_refs = models.JSONField(default=list, blank=True)
    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["evaluation", "position_label", "dimension"], name="unique_judge_position_dimension")]

class FinalDecision(models.Model):
    OUTCOMES = [(v, v.replace("_", " ").title()) for v in ("winner", "qualified_consensus", "split_decision", "inconclusive")]
    debate = models.ForeignKey(Debate, on_delete=models.CASCADE, related_name="final_decisions")
    evaluation = models.OneToOneField(JudgeEvaluation, on_delete=models.CASCADE, related_name="decision")
    outcome = models.CharField(max_length=30, choices=OUTCOMES)
    executive_answer = models.TextField()
    best_supported_position = models.TextField(blank=True)
    supporting_arguments = models.JSONField(default=list, blank=True)
    strongest_objections = models.JSONField(default=list, blank=True)
    limitations = models.JSONField(default=list, blank=True)
    unresolved_questions = models.JSONField(default=list, blank=True)
    uncertainty = models.TextField(blank=True)
    minority_report = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at"]
