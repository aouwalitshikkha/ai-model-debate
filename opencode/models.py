from django.db import models


class AvailableModel(models.Model):
    """A model returned by the authenticated OpenCode model catalogue."""

    model_id = models.CharField(max_length=255, unique=True)
    display_name = models.CharField(max_length=255)
    model_type = models.CharField(max_length=40, blank=True, default="chat")
    provider = models.CharField(max_length=120, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    enabled = models.BooleanField(default=True)
    discovered_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["display_name", "model_id"]

    def __str__(self):
        return self.display_name


class ModelTestRun(models.Model):
    """An explicitly requested single-model connectivity test and its result."""

    model = models.ForeignKey(AvailableModel, on_delete=models.PROTECT, related_name="test_runs")
    prompt = models.TextField()
    response = models.TextField(blank=True)
    usage = models.JSONField(default=dict, blank=True)
    latency_ms = models.PositiveIntegerField(null=True, blank=True)
    status = models.CharField(max_length=20, default="completed")
    error_message = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
