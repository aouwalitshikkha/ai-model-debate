from django.db import models
from .models import Debate, DebateParticipant

class StructuredDebateRun(models.Model):
    STATUS_CHOICES = [(v, v.title()) for v in ("queued", "running", "completed", "partial", "failed", "cancelled")]
    debate = models.OneToOneField(Debate, on_delete=models.CASCADE, related_name="structured_run")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="queued", db_index=True)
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
