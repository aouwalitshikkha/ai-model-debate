from django.http import JsonResponse
from django.shortcuts import render
from django.conf import settings

from opencode.models import AvailableModel


def home(request):
    """Render the initial local dashboard."""
    return render(request, "dashboard/home.html", {
        "available_model_count": AvailableModel.objects.filter(enabled=True).count(),
        "opencode_configured": bool(settings.OPENCODE_API_KEY),
    })


def health(request):
    """Lightweight health endpoint for local diagnostics."""
    return JsonResponse({"status": "ok", "application": "DebateCore"})
