import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from django.db import close_old_connections, transaction
from django.db.models import Count
from django.utils import timezone
from integrations.opencode.client import OpenCodeClient
from integrations.opencode.exceptions import OpenCodeError
from .models import Debate, DebateParticipant, ModelResponse

logger = logging.getLogger(__name__)
_ACTIVE_LOCK = threading.Lock()
_ACTIVE_RUNS = set()
MAX_PARTICIPANTS = 10
MAX_CONCURRENCY = 5

def _is_cancelled(debate_id):
    close_old_connections()
    return Debate.objects.filter(pk=debate_id, status="cancelled").exists()

def _run_participant(participant_id, question, debate_id):
    close_old_connections()
    participant = DebateParticipant.objects.select_related("model").get(pk=participant_id)
    if _is_cancelled(debate_id):
        DebateParticipant.objects.filter(pk=participant_id, status="queued").update(status="cancelled", completed_at=timezone.now())
        close_old_connections()
        return
    claimed = DebateParticipant.objects.filter(pk=participant_id, status="queued").update(status="running")
    if not claimed:
        close_old_connections()
        return
    # Re-check after claiming the participant to avoid starting work after a cancellation race.
    if _is_cancelled(debate_id):
        DebateParticipant.objects.filter(pk=participant_id, status="running").update(status="cancelled", completed_at=timezone.now())
        close_old_connections()
        return
    close_old_connections()
    started = time.monotonic()
    try:
        result = OpenCodeClient().create_chat_completion(participant.model.model_id, question)
        latency = max(0, int((time.monotonic() - started) * 1000))
        with transaction.atomic():
            current = DebateParticipant.objects.get(pk=participant_id)
            ModelResponse.objects.update_or_create(participant=current, defaults={"content": result["content"], "raw_usage": result.get("usage", {})})
            current.status = "completed"
            current.latency_ms = latency
            current.usage = result.get("usage", {})
            current.completed_at = timezone.now()
            current.save(update_fields=["status", "latency_ms", "usage", "completed_at"])
    except OpenCodeError as exc:
        DebateParticipant.objects.filter(pk=participant_id).update(status="failed", error_message=str(exc)[:500], completed_at=timezone.now())
    except Exception:
        logger.exception("Unexpected participant execution error (participant_id=%s)", participant_id)
        DebateParticipant.objects.filter(pk=participant_id).update(status="failed", error_message="Unexpected execution error. Check the local application log.", completed_at=timezone.now())
    finally:
        close_old_connections()

def _execute_debate(debate_id):
    close_old_connections()
    try:
        debate = Debate.objects.get(pk=debate_id)
        if debate.status == "cancelled":
            return
        Debate.objects.filter(pk=debate_id, status="queued").update(status="running", started_at=timezone.now())
        participant_ids = list(debate.participants.values_list("id", flat=True))
        with ThreadPoolExecutor(max_workers=debate.max_concurrency, thread_name_prefix="debate-model") as pool:
            futures = [pool.submit(_run_participant, pid, debate.question, debate_id) for pid in participant_ids]
            for future in as_completed(futures):
                future.result()
        close_old_connections()
        debate.refresh_from_db()
        counts = {row["status"]: row["count"] for row in debate.participants.values("status").annotate(count=Count("id"))}
        if debate.status == "cancelled":
            debate.participants.filter(status="queued").update(status="cancelled", completed_at=timezone.now())
        elif counts.get("completed", 0) == debate.participants.count():
            debate.status = "completed"
        elif counts.get("completed", 0):
            debate.status = "partial"
        else:
            debate.status = "failed"
        debate.completed_at = timezone.now()
        debate.save(update_fields=["status", "completed_at"])
    except Exception:
        logger.exception("Debate coordinator failed (debate_id=%s)", debate_id)
        Debate.objects.filter(pk=debate_id).exclude(status="cancelled").update(status="failed", error_message="The execution coordinator failed. Check the local application log.", completed_at=timezone.now())
    finally:
        close_old_connections()
        with _ACTIVE_LOCK:
            _ACTIVE_RUNS.discard(debate_id)

def start_debate(debate_id):
    with _ACTIVE_LOCK:
        if debate_id in _ACTIVE_RUNS:
            return False
        debate = Debate.objects.get(pk=debate_id)
        if debate.status != "queued":
            return False
        _ACTIVE_RUNS.add(debate_id)
        threading.Thread(target=_execute_debate, args=(debate_id,), daemon=True, name=f"debate-{debate_id}").start()
    return True

def cancel_debate(debate):
    if debate.status not in {"queued", "running"}:
        return False
    Debate.objects.filter(pk=debate.pk, status__in=["queued", "running"]).update(status="cancelled", completed_at=timezone.now())
    debate.participants.filter(status="queued").update(status="cancelled", completed_at=timezone.now())
    return True
