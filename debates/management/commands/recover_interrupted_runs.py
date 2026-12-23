from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from debates.models import Debate, DebateParticipant
from debates.structured_models import StructuredDebateRun, DebateRound, DebateTurn
from debates.judge_models import JudgeEvaluation


class Command(BaseCommand):
    help = "Mark in-process work interrupted by an application restart without deleting saved results."

    def handle(self, *args, **options):
        now = timezone.now()
        summary = {"debates": 0, "participants": 0, "structured_runs": 0, "rounds": 0, "turns": 0, "judges": 0}
        with transaction.atomic():
            for debate in Debate.objects.filter(status__in=["queued", "running"]).order_by("pk"):
                if getattr(debate, "kind", "independent") == "chat":
                    for participant in debate.participants.all():
                        has_completed = debate.chat_messages.filter(participant=participant, status="completed").exists()
                        participant.status = "completed" if has_completed else "failed"
                        participant.error_message = "" if has_completed else "Interrupted by application restart; no completed chat messages were saved."
                        participant.completed_at = now
                        participant.save(update_fields=["status", "error_message", "completed_at"])
                        summary["participants"] += 1
                    expected = debate.participants.count() * (debate.chat_rounds + 1)
                    message_count = debate.chat_messages.count()
                    completed_messages = debate.chat_messages.filter(status="completed").count()
                    if expected and message_count == expected and completed_messages == expected:
                        debate.status = "completed"
                        debate.error_message = ""
                    else:
                        debate.status = "partial" if completed_messages else "failed"
                        debate.error_message = "Chat debate was interrupted by application restart. Saved messages were preserved."
                    debate.completed_at = now
                    debate.save(update_fields=["status", "completed_at", "error_message"])
                    summary["debates"] += 1
                    continue
                changed = debate.participants.filter(status__in=["queued", "running"]).update(
                    status="failed", error_message="Interrupted by application restart; this participant was not automatically retried.",
                    completed_at=now,
                )
                summary["participants"] += changed
                completed = debate.participants.filter(status="completed").count()
                total = debate.participants.count()
                if total and completed == total:
                    debate.status = "completed"
                    debate.error_message = ""
                else:
                    debate.status = "partial" if completed else "failed"
                    debate.error_message = "Execution was interrupted by application restart. Existing participant results were preserved."
                debate.completed_at = now
                debate.save(update_fields=["status", "completed_at", "error_message"])
                summary["debates"] += 1

            # A user-cancelled debate remains cancelled; only its abandoned in-flight rows are finalized.
            for debate in Debate.objects.filter(status="cancelled"):
                summary["participants"] += debate.participants.filter(status__in=["queued", "running"]).update(
                    status="cancelled", error_message="Cancelled before the application stopped.", completed_at=now,
                )

            for run in StructuredDebateRun.objects.filter(status__in=["queued", "running"]).select_related("debate"):
                for round_obj in run.rounds.filter(status__in=["queued", "running"]):
                    summary["turns"] += round_obj.turns.filter(status="failed", error_message="Not started").update(
                        error_message="Interrupted by application restart before this turn completed."
                    )
                    completed_turns = round_obj.turns.filter(status="completed").count()
                    total_turns = round_obj.turns.count()
                    if total_turns and completed_turns == total_turns:
                        round_obj.status = "completed"
                    else:
                        round_obj.status = "partial" if completed_turns else "failed"
                    round_obj.completed_at = now
                    round_obj.save(update_fields=["status", "completed_at"])
                    summary["rounds"] += 1
                round_statuses = list(run.rounds.values_list("status", flat=True))
                expected_rounds = run.cross_examination_rounds + run.rebuttal_rounds + 1
                if len(round_statuses) == expected_rounds and all(status == "completed" for status in round_statuses):
                    run.status = "completed"
                    run.error_message = ""
                elif any(status in {"completed", "partial"} for status in round_statuses):
                    run.status = "partial"
                    run.error_message = "Structured debate was interrupted by application restart. Saved turns were preserved."
                else:
                    run.status = "failed"
                    run.error_message = "Structured debate was interrupted by application restart before a usable round completed."
                run.completed_at = now
                run.save(update_fields=["status", "completed_at", "error_message"])
                summary["structured_runs"] += 1

            for run in StructuredDebateRun.objects.filter(status="cancelled"):
                for round_obj in run.rounds.filter(status__in=["queued", "running"]):
                    round_obj.turns.filter(status="failed", error_message="Not started").update(
                        error_message="Structured debate was cancelled before this turn started."
                    )
                    round_obj.status = "cancelled"
                    round_obj.completed_at = now
                    round_obj.save(update_fields=["status", "completed_at"])
                    summary["rounds"] += 1

            for evaluation in JudgeEvaluation.objects.filter(status="queued"):
                evaluation.status = "failed"
                evaluation.error_message = "Judge evaluation was interrupted by application restart; run it again if needed."
                evaluation.completed_at = now
                evaluation.save(update_fields=["status", "error_message", "completed_at"])
                summary["judges"] += 1

        self.stdout.write(self.style.SUCCESS(
            "Recovery complete: " + ", ".join(f"{key}={value}" for key, value in summary.items())
        ))
