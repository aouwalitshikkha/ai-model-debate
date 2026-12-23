from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import render
from opencode.credentials import get_api_key
from opencode.models import AvailableModel
from debates.models import Debate, DebateParticipant


def home(request):
    recent_debates = Debate.objects.annotate(participant_count=Count("participants", distinct=True))[:8]
    return render(request, "dashboard/home.html", {
        "available_model_count": AvailableModel.objects.filter(enabled=True).count(),
        "opencode_configured": bool(get_api_key()),
        "total_debates": Debate.objects.count(),
        "active_debates": Debate.objects.filter(status__in=["queued", "running"]).count(),
        "completed_debates": Debate.objects.filter(status="completed").count(),
        "participant_runs": DebateParticipant.objects.count(),
        "recent_debates": recent_debates,
    })


def health(request):
    return JsonResponse({"status": "ok", "application": "DebateCore"})
