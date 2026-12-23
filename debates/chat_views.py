from urllib.parse import urlsplit
from pathlib import Path

from django.contrib import messages
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from opencode.models import AvailableModel
from .models import Debate, DebateParticipant
from .chat_models import ChatMessage, ChatEvidence
from .judge_models import FinalDecision
from .chat_services import (
    MAX_CHAT_MODELS, MAX_CHAT_ROUNDS, _run_chat_decision,
    cancel_chat_debate, judge_model_for, start_chat_debate,
)


def create_chat(request):
    models = AvailableModel.objects.filter(enabled=True).order_by("display_name")
    if request.method == "POST":
        question = request.POST.get("question", "").strip()
        selected = list(dict.fromkeys(request.POST.getlist("models")))
        workspace_raw = request.POST.get("workspace_dir", "").strip()
        workspace_path = None
        if workspace_raw:
            workspace_path = Path(workspace_raw).expanduser().resolve()
        try:
            rounds = int(request.POST.get("chat_rounds", "1"))
        except (TypeError, ValueError):
            rounds = 1
        if not question:
            messages.error(request, "Enter a topic.")
        elif not 2 <= len(selected) <= MAX_CHAT_MODELS:
            messages.error(request, f"Select between 2 and {MAX_CHAT_MODELS} different models.")
        elif workspace_path is not None and not workspace_path.is_dir():
            messages.error(request, "The workspace directory does not exist. Enter an existing folder path or leave it blank.")
        elif not all(value.isascii() and value.isdigit() for value in selected):
            messages.error(request, "One or more selected models are no longer available. Refresh the model catalogue.")
        elif not 1 <= rounds <= MAX_CHAT_ROUNDS:
            messages.error(request, f"Conversation rounds must be between 1 and {MAX_CHAT_ROUNDS}.")
        else:
            chosen = {model.pk: model for model in models.filter(pk__in=[int(value) for value in selected])}
            if len(chosen) != len(selected):
                messages.error(request, "One or more selected models are no longer available. Refresh the model catalogue.")
            else:
                with transaction.atomic():
                    debate = Debate.objects.create(
                        question=question, kind="chat", status="queued", chat_rounds=rounds,
                        max_concurrency=len(selected),
                        workspace_dir=str(workspace_path) if workspace_path is not None else "",
                    )
                    for value in selected:
                        DebateParticipant.objects.create(debate=debate, model=chosen[int(value)])
                start_chat_debate(debate.pk)
                return redirect("debates:chat_detail", pk=debate.pk)
    return render(request, "debates/chat_create.html", {
        "models": models, "max_models": MAX_CHAT_MODELS, "max_rounds": MAX_CHAT_ROUNDS,
    })


def chat_detail(request, pk):
    debate = get_object_or_404(Debate.objects.prefetch_related("participants__model"), pk=pk, kind="chat")
    participants = list(debate.participants.select_related("model").order_by("id"))
    side_map = {participant.pk: ("right" if index % 2 else "left") for index, participant in enumerate(participants)}
    color_map = {participant.pk: index % 5 for index, participant in enumerate(participants)}
    chat_items = []
    for message in debate.chat_messages.select_related("participant__model", "judge_model").order_by("sequence"):
        if message.message_type == "decision":
            chat_items.append({"message": message, "side": "decision", "color": 0})
        else:
            chat_items.append({
                "message": message,
                "side": side_map.get(message.participant_id, "left"),
                "color": color_map.get(message.participant_id, 0),
            })
    total_messages = len(participants) * (debate.chat_rounds + 1) + (1 if judge_model_for(debate) else 0)
    judge_evaluation = debate.judge_evaluations.select_related("evaluator_model").order_by("-created_at").first()
    judge_scores = list(judge_evaluation.scores.all()) if judge_evaluation else []
    try:
        final_decision = judge_evaluation.decision if judge_evaluation else None
    except FinalDecision.DoesNotExist:
        final_decision = None
    position_totals = list(judge_evaluation.position_totals.items()) if judge_evaluation else []
    chat_evidence = list(debate.chat_evidence.all())
    decision_message = debate.chat_messages.filter(message_type="decision").order_by("-sequence").first()
    return render(request, "debates/chat_detail.html", {
        "debate": debate, "participants": participants, "chat_items": chat_items,
        "total_messages": total_messages,
        "completed_count": sum(1 for item in chat_items if item["message"].status == "completed"),
        "judge_evaluation": judge_evaluation, "judge_scores": judge_scores,
        "final_decision": final_decision, "position_totals": position_totals,
        "chat_evidence": chat_evidence, "decision_message": decision_message,
    })


@require_GET
def chat_progress(request, pk):
    debate = get_object_or_404(Debate, pk=pk, kind="chat")
    messages = debate.chat_messages.all()
    return JsonResponse({
        "debate_status": debate.status,
        "message_count": messages.count(),
        "completed": messages.filter(status="completed").count(),
        "failed": messages.filter(status="failed").count(),
        "last_sequence": messages.order_by("-sequence").values_list("sequence", flat=True).first() or 0,
        "total_messages": debate.participants.count() * (debate.chat_rounds + 1) + (1 if judge_model_for(debate) else 0),
    })


@require_POST
def cancel_chat(request, pk):
    debate = get_object_or_404(Debate, pk=pk, kind="chat")
    if cancel_chat_debate(debate):
        messages.info(request, "Chat debate cancellation requested.")
    else:
        messages.warning(request, "This chat debate is no longer cancellable.")
    return redirect("debates:chat_detail", pk=pk)


@require_POST
def add_chat_evidence(request, pk):
    debate = get_object_or_404(Debate, pk=pk, kind="chat")
    title = request.POST.get("title", "").strip()
    source_url = request.POST.get("source_url", "").strip()
    excerpt = request.POST.get("excerpt", "").strip()
    note = request.POST.get("note", "").strip()
    status = request.POST.get("verification_status", "unverified")
    manually_checked = request.POST.get("manually_checked") == "on"
    valid_statuses = {choice[0] for choice in ChatEvidence.STATUS_CHOICES}
    parsed = urlsplit(source_url) if source_url else None
    if not title:
        messages.error(request, "Evidence title is required.")
    elif status not in valid_statuses:
        messages.error(request, "Choose a valid evidence status.")
    elif source_url and (parsed.scheme not in {"http", "https"} or not parsed.netloc):
        messages.error(request, "Evidence URLs must use HTTP or HTTPS.")
    elif status != "unverified" and not manually_checked:
        messages.error(request, "Tick manual review before assigning a verified status.")
    else:
        ChatEvidence.objects.create(
            debate=debate, title=title[:300], source_url=source_url[:1000], excerpt=excerpt[:2000], note=note[:500],
            provenance="manually_checked" if manually_checked else "user_supplied",
            verification_status=status, checked_at=timezone.now() if manually_checked else None,
        )
        messages.success(request, "Evidence saved in the chat ledger.")
    return redirect("debates:chat_detail", pk=pk)


@require_POST
def rerun_chat_judge(request, pk):
    debate = get_object_or_404(Debate, pk=pk, kind="chat")
    if debate.status not in {"completed", "partial"}:
        messages.error(request, "Finish the chat debate before running the Judge.")
        return redirect("debates:chat_detail", pk=pk)
    last_sequence = debate.chat_messages.order_by("-sequence").values_list("sequence", flat=True).first() or 0
    decision = _run_chat_decision(debate.pk, last_sequence + 1)
    if decision and decision.status == "completed":
        messages.success(request, "Judge refreshed with the current evidence ledger.")
    else:
        messages.error(request, "Judge could not complete. Check the evaluation error below.")
    return redirect("debates:chat_detail", pk=pk)
