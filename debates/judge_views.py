from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST
from opencode.models import AvailableModel
from .models import Debate
from .structured_models import DebateClaim
from .judge_services import add_evidence, normalize_rubric, DEFAULT_RUBRIC, run_judge


@require_POST
def add_claim_evidence(request, pk):
    claim = get_object_or_404(DebateClaim.objects.select_related("response__participant__debate"), pk=pk)
    debate = claim.response.participant.debate
    title = request.POST.get("title", "").strip()
    source_url = request.POST.get("source_url", "").strip()
    excerpt = request.POST.get("excerpt", "").strip()
    status = request.POST.get("verification_status", "unverified")
    manually_checked = request.POST.get("manually_checked") == "on"
    if not title:
        messages.error(request, "Evidence title is required.")
    else:
        try:
            add_evidence(claim, title, source_url, excerpt, status, manually_checked)
            messages.success(request, "Evidence record saved. Its provenance and verification status are visible in the debate.")
        except ValueError as exc:
            messages.error(request, str(exc))
    return redirect("debates:detail", pk=debate.pk)


@require_POST
def judge_debate(request, pk):
    debate = get_object_or_404(Debate, pk=pk)
    if not hasattr(debate, "structured_run") or debate.structured_run.status not in {"completed", "partial"}:
        messages.error(request, "Complete the structured debate before requesting a Judge evaluation.")
        return redirect("debates:detail", pk=pk)
    evaluator_id = request.POST.get("evaluator_model", "")
    if not evaluator_id.isascii() or not evaluator_id.isdigit():
        messages.error(request, "Select a valid independent Judge model.")
        return redirect("debates:detail", pk=pk)
    model = get_object_or_404(AvailableModel.objects.exclude(pk__in=debate.participants.values_list("model_id", flat=True)), pk=evaluator_id, enabled=True)
    try:
        rubric = normalize_rubric({key: request.POST.get(key, DEFAULT_RUBRIC[key]) for key in DEFAULT_RUBRIC})
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("debates:detail", pk=pk)
    blind = request.POST.get("blind") == "on"
    evaluation = run_judge(debate, model, rubric=rubric, blind=blind)
    if evaluation.status == "completed":
        messages.success(request, "Judge evaluation and final synthesis completed.")
    else:
        messages.error(request, f"Judge evaluation failed: {evaluation.error_message}")
    return redirect("debates:detail", pk=pk)
