import json
from collections import Counter
from django.db.models import Count, Avg
from django.http import JsonResponse, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET
from .models import Debate, DebateParticipant
from .structured_models import DebateTurn, DebateClaim
from .judge_models import JudgeEvaluation, FinalDecision


def _debate_payload(debate):
    participants = []
    for participant in debate.participants.select_related("model").all():
        response = getattr(participant, "response", None)
        participants.append({
            "id": participant.pk, "model_id": participant.model.model_id,
            "model_name": participant.model.display_name, "status": participant.status,
            "latency_ms": participant.latency_ms, "usage": participant.usage,
            "error": participant.error_message, "response": response.content if response else None,
        })
    run = getattr(debate, "structured_run", None)
    rounds = []
    if run:
        for round_obj in run.rounds.prefetch_related("turns__participant__model").all():
            rounds.append({
                "number": round_obj.number, "stage": round_obj.stage, "status": round_obj.status,
                "turns": [{
                    "id": turn.pk, "model": turn.participant.model.display_name,
                    "status": turn.status, "content": turn.content, "latency_ms": turn.latency_ms,
                    "usage": turn.usage, "error": turn.error_message,
                } for turn in round_obj.turns.all()],
            })
    evaluations = []
    for evaluation in debate.judge_evaluations.select_related("evaluator_model").prefetch_related("scores").all():
        item = {
            "id": evaluation.pk, "model": evaluation.evaluator_model.display_name,
            "status": evaluation.status, "blind": evaluation.blind, "rubric": evaluation.rubric,
            "position_totals": evaluation.position_totals, "overall_explanation": evaluation.overall_explanation,
            "usage": evaluation.usage, "latency_ms": evaluation.latency_ms, "error": evaluation.error_message,
            "scores": [{
                "position": score.position_label, "dimension": score.dimension, "weight": score.weight,
                "score": str(score.score), "explanation": score.explanation,
                "transcript_refs": score.transcript_refs,
            } for score in evaluation.scores.all()],
        }
        try:
            decision = evaluation.decision
            item["decision"] = {
                "outcome": decision.outcome, "executive_answer": decision.executive_answer,
                "best_supported_position": decision.best_supported_position,
                "supporting_arguments": decision.supporting_arguments,
                "strongest_objections": decision.strongest_objections,
                "limitations": decision.limitations, "unresolved_questions": decision.unresolved_questions,
                "uncertainty": decision.uncertainty, "minority_report": decision.minority_report,
            }
        except FinalDecision.DoesNotExist:
            item["decision"] = None
        evaluations.append(item)
    claims = [{
        "id": claim.pk, "claim_key": claim.claim_key, "text": claim.text,
        "claim_type": claim.claim_type, "verification_status": claim.verification_status,
        "model": claim.response.participant.model.display_name,
        "evidence": [{
            "title": evidence.title, "url": evidence.source_url, "excerpt": evidence.excerpt,
            "provenance": evidence.provenance, "verification_status": evidence.verification_status,
            "checked_at": evidence.checked_at.isoformat() if evidence.checked_at else None,
        } for evidence in claim.evidence.all()],
    } for claim in DebateClaim.objects.filter(response__participant__debate=debate).select_related("response__participant__model").prefetch_related("evidence")]
    return {
        "schema_version": "1.0", "exported_at": timezone.now().isoformat(),
        "debate": {"id": debate.pk, "question": debate.question, "status": debate.status,
                   "created_at": debate.created_at.isoformat(), "started_at": debate.started_at.isoformat() if debate.started_at else None,
                   "completed_at": debate.completed_at.isoformat() if debate.completed_at else None,
                   "error": debate.error_message, "max_concurrency": debate.max_concurrency},
        "participants": participants, "structured_run": {
            "status": run.status, "cross_examination_rounds": run.cross_examination_rounds,
            "rebuttal_rounds": run.rebuttal_rounds, "rounds": rounds,
        } if run else None,
        "claims": claims, "judge_evaluations": evaluations,
        "limitations": ["Model-generated assessments are not ground truth.",
                        "Evidence statuses marked manually checked represent the local operator's review.",
                        "No independent source browsing or verification is implied by this export."],
    }


@require_GET
def debate_progress(request, pk):
    debate = get_object_or_404(Debate, pk=pk)
    payload = {
        "debate_status": debate.status,
        "participants": list(debate.participants.values("id", "status", "latency_ms")),
        "structured_status": debate.structured_run.status if hasattr(debate, "structured_run") else None,
        "rounds": list(debate.structured_run.rounds.values("number", "stage", "status")) if hasattr(debate, "structured_run") else [],
        "judges": list(debate.judge_evaluations.values("id", "status")),
    }
    return JsonResponse(payload)


@require_GET
def export_debate_json(request, pk):
    debate = get_object_or_404(Debate, pk=pk)
    response = HttpResponse(json.dumps(_debate_payload(debate), ensure_ascii=False, indent=2), content_type="application/json; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="debatecore-run-{debate.pk}.json"'
    return response


@require_GET
def export_debate_markdown(request, pk):
    debate = get_object_or_404(Debate, pk=pk)
    data = _debate_payload(debate)
    lines = [f"# DebateCore — Run #{debate.pk}", "", f"**Status:** {debate.status}", "",
             "## Question", "", debate.question, "", "## Independent responses", ""]
    for participant in data["participants"]:
        lines += [f"### {participant['model_name']} — {participant['status']}", "",
                  participant["response"] or participant["error"] or "No response saved.", ""]
        if participant["latency_ms"] is not None:
            lines.append(f"*Latency: {participant['latency_ms']} ms*")
            lines.append("")
    if data["structured_run"]:
        lines += ["## Structured debate", ""]
        for round_data in data["structured_run"]["rounds"]:
            lines += [f"### Round {round_data['number']} — {round_data['stage']} ({round_data['status']})", ""]
            for turn in round_data["turns"]:
                lines += [f"#### {turn['model']} — {turn['status']}", "", turn["content"] or turn["error"], ""]
    lines += ["## Claims and evidence", ""]
    for claim in data["claims"]:
        lines += [f"### Claim {claim['claim_key']} — {claim['verification_status']}", "", claim["text"], ""]
        for evidence in claim["evidence"]:
            lines += [f"- **{evidence['title']}** — {evidence['verification_status']} ({evidence['provenance']})"]
            if evidence["url"]:
                lines.append(f"  - Source: {evidence['url']}")
            if evidence["excerpt"]:
                lines.append(f"  - Excerpt: {evidence['excerpt']}")
    lines += ["", "## Judge evaluations", ""]
    for evaluation in data["judge_evaluations"]:
        lines += [f"### Evaluation #{evaluation['id']} — {evaluation['status']}", "", evaluation["overall_explanation"], ""]
        if evaluation["decision"]:
            decision = evaluation["decision"]
            lines += [f"**Outcome:** {decision['outcome']}", "", decision["executive_answer"], "",
                      f"**Uncertainty:** {decision['uncertainty']}", ""]
            if decision["minority_report"]:
                lines += ["**Minority report**", "", decision["minority_report"], ""]
        for score in evaluation["scores"]:
            lines += [f"- {score['position']} / {score['dimension']}: {score['score']}/10 (weight {score['weight']}%) — {score['explanation']}"]
    lines += ["", "## Export limitations", ""] + [f"- {item}" for item in data["limitations"]]
    response = HttpResponse("\n".join(lines), content_type="text/markdown; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="debatecore-run-{debate.pk}.md"'
    return response


def debate_history(request):
    query = request.GET.get("q", "").strip()[:200]
    status = request.GET.get("status", "").strip()
    debates = Debate.objects.annotate(participant_count=Count("participants", distinct=True)).order_by("-created_at")
    if query:
        debates = debates.filter(question__icontains=query)
    valid_statuses = {choice[0] for choice in Debate.STATUS_CHOICES}
    if status in valid_statuses:
        debates = debates.filter(status=status)
    return render(request, "debates/history.html", {"debates": debates[:200], "query": query, "selected_status": status})


def evidence_explorer(request):
    query = request.GET.get("q", "").strip()[:200]
    status = request.GET.get("status", "").strip()
    claims = DebateClaim.objects.select_related("response__participant__model", "response__participant__debate").prefetch_related("evidence").order_by("-created_at")
    if query:
        claims = claims.filter(text__icontains=query)
    valid = {choice[0] for choice in DebateClaim.VERIFICATION_CHOICES}
    if status in valid:
        claims = claims.filter(verification_status=status)
    return render(request, "debates/evidence.html", {"claims": claims[:300], "query": query, "selected_status": status})


def judge_room(request):
    evaluations = JudgeEvaluation.objects.select_related("debate", "evaluator_model").prefetch_related("scores").order_by("-created_at")[:100]
    return render(request, "debates/judge_room.html", {"evaluations": evaluations})


def debate_analytics(request):
    debates = Debate.objects.all()
    participants = DebateParticipant.objects.select_related("model")
    latencies = list(participants.exclude(latency_ms__isnull=True).values_list("latency_ms", flat=True))
    turn_latencies = list(DebateTurn.objects.exclude(latency_ms__isnull=True).values_list("latency_ms", flat=True))
    usage_rows = list(participants.values_list("usage", flat=True)) + list(DebateTurn.objects.values_list("usage", flat=True))
    totals = Counter()
    for usage in usage_rows:
        if not isinstance(usage, dict):
            continue
        for key in ("input_tokens", "prompt_tokens"):
            if isinstance(usage.get(key), (int, float)):
                totals["input_tokens"] += usage[key]
                break
        for key in ("output_tokens", "completion_tokens"):
            if isinstance(usage.get(key), (int, float)):
                totals["output_tokens"] += usage[key]
                break
    return render(request, "debates/analytics.html", {
        "total_debates": debates.count(), "status_counts": debates.values("status").annotate(total=Count("id")).order_by("status"),
        "participant_count": participants.count(), "completed_participants": participants.filter(status="completed").count(),
        "failed_participants": participants.filter(status="failed").count(),
        "average_latency": round(sum(latencies + turn_latencies) / len(latencies + turn_latencies)) if latencies or turn_latencies else None,
        "input_tokens": int(totals["input_tokens"]), "output_tokens": int(totals["output_tokens"]),
        "token_data_available": bool(totals), "model_stats": participants.values("model__display_name").annotate(
            runs=Count("id"), avg_latency=Avg("latency_ms"), completed=Count("id", filter=__import__("django").db.models.Q(status="completed"))
        ).order_by("-runs")[:20],
    })
