import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from django.db import close_old_connections
from django.utils import timezone
from integrations.opencode.client import OpenCodeClient
from integrations.opencode.exceptions import OpenCodeError
from .models import DebateParticipant, ModelResponse
from .structured_models import StructuredDebateRun, DebateRound, DebateTurn

logger = logging.getLogger(__name__)
_LOCK = threading.Lock()
_ACTIVE = set()
STAGES = [("critique", "Cross-examination"), ("rebuttal", "Rebuttal"), ("final", "Final position")]

def _context_for(round_obj):
    previous = list(round_obj.run.rounds.filter(number__lt=round_obj.number).prefetch_related("turns__participant__model"))
    chunks = []
    for prior in previous:
        for turn in prior.turns.filter(status="completed").select_related("participant__model"):
            chunks.append(f"{turn.participant.model.display_name}: {turn.content[:2500]}")
    if round_obj.number == 1:
        opening = ModelResponse.objects.filter(participant__debate=round_obj.run.debate).select_related("participant__model")
        chunks.extend(f"{item.participant.model.display_name} (opening): {item.content[:2500]}" for item in opening)
    return "\n\n".join(chunks)[-12000:]

def _run_turn(turn_id, question, context, stage):
    close_old_connections()
    turn = DebateTurn.objects.select_related("participant__model").get(pk=turn_id)
    prompt = (f"You are participating in a structured multi-model debate.\n\nOriginal question:\n{question}\n\nStage: {stage}.\n\nPrevious contributions from the debate participants:\n{context or 'No prior contributions available.'}\n\nRespond to the strongest relevant arguments. Be specific, identify unsupported assumptions, and explain your reasoning. Do not impersonate another model. Keep your response under 900 words.")
    started = time.monotonic()
    try:
        result = OpenCodeClient().create_chat_completion(turn.participant.model.model_id, prompt, max_tokens=1400)
        turn.status, turn.content = "completed", result["content"]
        turn.usage = result.get("usage", {})
        turn.latency_ms = max(0, int((time.monotonic() - started) * 1000))
    except OpenCodeError as exc:
        turn.status, turn.error_message = "failed", str(exc)[:500]
    except Exception:
        logger.exception("Unexpected structured turn failure (turn_id=%s)", turn_id)
        turn.status, turn.error_message = "failed", "Unexpected execution error. Check the local application log."
    turn.save(update_fields=["status", "content", "usage", "latency_ms", "error_message"])
    close_old_connections()

def _execute(run_id):
    close_old_connections()
    try:
        run = StructuredDebateRun.objects.select_related("debate").get(pk=run_id)
        started_at = timezone.now()
        claimed = StructuredDebateRun.objects.filter(pk=run_id, status="queued").update(status="running", started_at=started_at)
        if not claimed:
            return
        run.refresh_from_db()
        participants = list(run.debate.participants.filter(status="completed").select_related("model"))
        for number, (stage, label) in enumerate(STAGES, start=1):
            run.refresh_from_db()
            if run.status == "cancelled":
                break
            round_obj = DebateRound.objects.create(run=run, number=number, stage=stage, status="running")
            context = _context_for(round_obj)
            DebateTurn.objects.bulk_create([DebateTurn(round=round_obj, participant=p, status="failed", error_message="Not started") for p in participants])
            turn_ids = list(round_obj.turns.values_list("id", flat=True))
            with ThreadPoolExecutor(max_workers=min(run.debate.max_concurrency, 5), thread_name_prefix="debate-round") as pool:
                futures = [pool.submit(_run_turn, tid, run.debate.question, context, label) for tid in turn_ids]
                for future in as_completed(futures):
                    future.result()
            round_obj.refresh_from_db()
            done = round_obj.turns.filter(status="completed").count()
            round_obj.status = "completed" if done == len(participants) else ("partial" if done else "failed")
            round_obj.completed_at = timezone.now()
            round_obj.save(update_fields=["status", "completed_at"])
        run.refresh_from_db()
        statuses = list(run.rounds.values_list("status", flat=True))
        if run.status != "cancelled":
            run.status = "completed" if len(statuses) == len(STAGES) and all(s == "completed" for s in statuses) else ("partial" if any(s in {"completed", "partial"} for s in statuses) else "failed")
        run.completed_at = timezone.now()
        run.save(update_fields=["status", "completed_at"])
    except Exception:
        logger.exception("Structured debate coordinator failed (run_id=%s)", run_id)
        StructuredDebateRun.objects.filter(pk=run_id).exclude(status="cancelled").update(status="failed", error_message="The debate coordinator failed. Check the local application log.", completed_at=timezone.now())
    finally:
        close_old_connections()
        with _LOCK:
            _ACTIVE.discard(run_id)

def start_structured_run(run_id):
    with _LOCK:
        if run_id in _ACTIVE:
            return False
        run = StructuredDebateRun.objects.get(pk=run_id)
        if run.status != "queued":
            return False
        _ACTIVE.add(run_id)
        threading.Thread(target=_execute, args=(run_id,), daemon=True, name=f"structured-debate-{run_id}").start()
    return True

def cancel_structured_run(run):
    if run.status not in {"queued", "running"}:
        return False
    StructuredDebateRun.objects.filter(pk=run.pk, status__in=["queued", "running"]).update(status="cancelled", completed_at=timezone.now())
    return True
