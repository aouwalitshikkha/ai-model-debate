from django.contrib import messages
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from opencode.models import AvailableModel
from .models import Debate, DebateParticipant
from .chat_models import ChatMessage
from .chat_services import MAX_CHAT_MODELS, MAX_CHAT_ROUNDS, cancel_chat_debate, judge_model_for, start_chat_debate


def create_chat(request):
    models = AvailableModel.objects.filter(enabled=True).order_by("display_name")
    if request.method == "POST":
        question = request.POST.get("question", "").strip()
        selected = list(dict.fromkeys(request.POST.getlist("models")))
        try:
            rounds = int(request.POST.get("chat_rounds", "1"))
        except (TypeError, ValueError):
            rounds = 1
        if not question or len(question) > 10000:
            messages.error(request, "Enter a topic between 1 and 10,000 characters.")
        elif not 2 <= len(selected) <= MAX_CHAT_MODELS:
            messages.error(request, f"Select between 2 and {MAX_CHAT_MODELS} different models.")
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
                    debate = Debate.objects.create(question=question, kind="chat", status="queued", chat_rounds=rounds, max_concurrency=len(selected))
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
    return render(request, "debates/chat_detail.html", {
        "debate": debate, "participants": participants, "chat_items": chat_items,
        "total_messages": total_messages,
        "completed_count": sum(1 for item in chat_items if item["message"].status == "completed"),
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
