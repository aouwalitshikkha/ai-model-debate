from django.db import models
from opencode.models import AvailableModel

class Debate(models.Model):
    STATUS_CHOICES = [(v, v.title()) for v in ("draft", "queued", "running", "completed", "partial", "failed", "cancelled")]
    question = models.TextField()
    KIND_CHOICES = [("independent", "Independent run"), ("chat", "Chat debate")]
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default="independent", db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft", db_index=True)
    max_concurrency = models.PositiveSmallIntegerField(default=3)
    chat_rounds = models.PositiveSmallIntegerField(default=1)
    workspace_dir = models.CharField(max_length=1024, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.CharField(max_length=500, blank=True)
    class Meta:
        ordering = ["-created_at"]
    def __str__(self):
        return self.question[:80]

class DebateParticipant(models.Model):
    STATUS_CHOICES = [(v, v.title()) for v in ("queued", "running", "completed", "failed", "cancelled")]
    debate = models.ForeignKey(Debate, on_delete=models.CASCADE, related_name="participants")
    model = models.ForeignKey(AvailableModel, on_delete=models.PROTECT, related_name="debate_participations")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="queued", db_index=True)
    latency_ms = models.PositiveIntegerField(null=True, blank=True)
    usage = models.JSONField(default=dict, blank=True)
    error_message = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["debate", "model"], name="unique_model_per_debate")]

class ModelResponse(models.Model):
    participant = models.OneToOneField(DebateParticipant, on_delete=models.CASCADE, related_name="response")
    content = models.TextField()
    raw_usage = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

# Import structured debate and Judge models so Django registers them during app loading.
from .structured_models import (  # noqa: E402,F401
    StructuredDebateRun, DebateRound, DebateTurn, DebateClaim, DebateArgument,
    DebateCritique, DebateRebuttal, DebateRevision, DebateExtraction,
)
from .judge_models import DebateEvidence, JudgeEvaluation, JudgeScore, FinalDecision  # noqa: E402,F401
from .chat_models import ChatMessage  # noqa: E402,F401
