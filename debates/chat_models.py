from django.db import models


class ChatMessage(models.Model):
    STATUS_CHOICES = [("completed", "Completed"), ("failed", "Failed")]
    MESSAGE_TYPE_CHOICES = [("debate", "Debate"), ("decision", "Final decision")]
    debate = models.ForeignKey("debates.Debate", on_delete=models.CASCADE, related_name="chat_messages")
    participant = models.ForeignKey("debates.DebateParticipant", on_delete=models.CASCADE, null=True, blank=True, related_name="chat_messages")
    judge_model = models.ForeignKey("opencode.AvailableModel", on_delete=models.SET_NULL, null=True, blank=True, related_name="chat_decisions")
    message_type = models.CharField(max_length=20, choices=MESSAGE_TYPE_CHOICES, default="debate")
    sequence = models.PositiveIntegerField()
    round_number = models.PositiveSmallIntegerField(default=0)
    content = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="completed")
    error_message = models.CharField(max_length=500, blank=True)
    latency_ms = models.PositiveIntegerField(null=True, blank=True)
    usage = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sequence"]
        constraints = [models.UniqueConstraint(fields=["debate", "sequence"], name="unique_chat_message_sequence")]

    def __str__(self):
        return f"Chat message {self.sequence} ({self.message_type})"
