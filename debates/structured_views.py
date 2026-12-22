from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from .models import Debate
from .structured_models import StructuredDebateRun
from .structured_services import start_structured_run, cancel_structured_run

@require_POST
def start_structured(request, pk):
    debate = get_object_or_404(Debate.objects.prefetch_related("participants"), pk=pk)
    if debate.status not in {"completed", "partial"}:
        messages.error(request, "The independent model run must finish before structured debate can begin.")
    elif debate.participants.filter(status="completed").count() < 2:
        messages.error(request, "At least two successful model responses are required.")
    elif hasattr(debate, "structured_run"):
        messages.warning(request, "A structured debate run already exists for this independent run.")
    else:
        try:
            cross_rounds = int(request.POST.get("cross_examination_rounds", "1"))
            rebuttal_rounds = int(request.POST.get("rebuttal_rounds", "1"))
        except (TypeError, ValueError):
            cross_rounds, rebuttal_rounds = 1, 1
        if not 1 <= cross_rounds <= 3 or not 1 <= rebuttal_rounds <= 3:
            messages.error(request, "Each debate stage must be configured between 1 and 3 rounds.")
            return redirect("debates:detail", pk=pk)
        with transaction.atomic():
            run = StructuredDebateRun.objects.create(debate=debate, status="queued", cross_examination_rounds=cross_rounds, rebuttal_rounds=rebuttal_rounds)
        start_structured_run(run.pk)
        messages.success(request, "Structured debate started.")
    return redirect("debates:detail", pk=pk)

@require_POST
def cancel_structured(request, pk):
    run = get_object_or_404(StructuredDebateRun, pk=pk)
    if cancel_structured_run(run):
        messages.info(request, "Cancellation requested. In-flight provider requests may finish.")
    else:
        messages.warning(request, "This structured run is no longer cancellable.")
    return redirect("debates:detail", pk=run.debate_id)
