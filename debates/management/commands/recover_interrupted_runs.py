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
                changed = debate.participants.filter(status__in=["queued", "running"]).update(
                    status="failed", error_message="Interrupted by application restart; this participant was not automatically retried.",
                    completed_at=now,
                )
                summary["participants"] += changed
                completed = debate.participants.filter(status="completed").count()
                debate.status = "partial" if completed else "failed"
                debate.completed_at = now
                debate.error_message = "Execution was interrupted by application restart. Existing participant results were preserved."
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
                    round_obj.status = "partial" if completed_turns else "failed"
                    round_obj.completed_at = now
                    round_obj.save(update_fields=["status", "completed_at"])
                    summary["rounds"] += 1
                completed_rounds = run.rounds.filter(status__in=["completed", "partial"]).count()
                run.status = "partial" if completed_rounds else "failed"
                run.completed_at = now
                run.error_message = "Structured debate was interrupted by application restart. Saved turns were preserved."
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
