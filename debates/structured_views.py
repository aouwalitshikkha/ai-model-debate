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
        with transaction.atomic():
            run = StructuredDebateRun.objects.create(debate=debate, status="queued")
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
