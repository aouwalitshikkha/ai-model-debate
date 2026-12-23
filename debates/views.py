from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from opencode.models import AvailableModel
from .judge_services import DEFAULT_RUBRIC
from .models import Debate, DebateParticipant
from .services import MAX_CONCURRENCY, MAX_PARTICIPANTS, cancel_debate, start_debate

def create_debate(request):
    models = AvailableModel.objects.filter(enabled=True).order_by("display_name")
    if request.method == "POST":
        question = request.POST.get("question", "").strip()
        selected = list(dict.fromkeys(request.POST.getlist("models")))
        try:
            concurrency = int(request.POST.get("max_concurrency", "3"))
        except ValueError:
            concurrency = 3
        if not question or len(question) > 10000:
            messages.error(request, "Enter a question between 1 and 10,000 characters.")
        elif not 2 <= len(selected) <= MAX_PARTICIPANTS:
            messages.error(request, f"Select between 2 and {MAX_PARTICIPANTS} different models.")
        elif not all(value.isascii() and value.isdigit() for value in selected):
            messages.error(request, "One or more selected models are no longer available. Refresh the model catalogue.")
        elif not 1 <= concurrency <= MAX_CONCURRENCY:
            messages.error(request, f"Concurrency must be between 1 and {MAX_CONCURRENCY}.")
        else:
            chosen = list(models.filter(pk__in=selected))
            if len(chosen) != len(selected):
                messages.error(request, "One or more selected models are no longer available. Refresh the model catalogue.")
            else:
                with transaction.atomic():
                    debate = Debate.objects.create(question=question, status="queued", max_concurrency=concurrency)
                    DebateParticipant.objects.bulk_create([DebateParticipant(debate=debate, model=model) for model in chosen])
                start_debate(debate.pk)
                return redirect("debates:detail", pk=debate.pk)
    return render(request, "debates/create.html", {"models": models, "max_participants": MAX_PARTICIPANTS, "max_concurrency": MAX_CONCURRENCY})

def debate_detail(request, pk):
    debate = get_object_or_404(Debate.objects.prefetch_related("participants__model", "participants__response"), pk=pk)
    if debate.kind == "chat":
        return redirect("debates:chat_detail", pk=debate.pk)
    judge_models = AvailableModel.objects.filter(enabled=True).exclude(pk__in=debate.participants.values_list("model_id", flat=True)).order_by("display_name")
    return render(request, "debates/detail.html", {
        "debate": debate, "judge_models": judge_models, "judge_rubric": DEFAULT_RUBRIC,
    })

@require_POST
def cancel(request, pk):
    debate = get_object_or_404(Debate, pk=pk)
    if cancel_debate(debate):
        messages.info(request, "Cancellation requested. In-flight provider requests may finish before the run fully stops.")
    else:
        messages.warning(request, "This debate is no longer cancellable.")
    return redirect("debates:detail", pk=pk)
