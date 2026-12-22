from django.http import JsonResponse
from django.shortcuts import render


def home(request):
    """Render the initial local dashboard."""
    return render(request, "dashboard/home.html")


def health(request):
    """Lightweight health endpoint for local diagnostics."""
    return JsonResponse({"status": "ok", "application": "DebateCore"})
