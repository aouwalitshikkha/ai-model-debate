from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from integrations.opencode.client import OpenCodeClient
from integrations.opencode.exceptions import OpenCodeError
from .credentials import clear_api_key, get_api_key, save_api_key
from .models import AvailableModel, ModelTestRun
from .services import refresh_models, run_model_test


def model_manager(request):
    return render(request, "opencode/models.html", {
        "models": AvailableModel.objects.filter(enabled=True),
        "configured": bool(get_api_key()),
        "recent_tests": ModelTestRun.objects.select_related("model")[:5],
    })


@require_POST
def update_api_key(request):
    action = request.POST.get("action", "save")
    if action == "remove":
        try:
            clear_api_key()
        except OSError:
            messages.error(request, "The OpenCode API key could not be removed. Check the local .env file permissions and try again.")
        else:
            messages.success(request, "OpenCode API key removed from this local workspace.")
        return redirect("opencode:models")

    if action != "save":
        messages.error(request, "Choose a valid API-key action.")
        return redirect("opencode:models")

    try:
        save_api_key(request.POST.get("api_key", ""))
    except (OSError, ValueError):
        messages.error(request, "The API key could not be saved. Check the local .env file permissions and try again.")
    else:
        messages.success(request, "OpenCode API key saved. You can now refresh the model catalogue.")
    return redirect("opencode:models")


@require_POST
def refresh_model_list(request):
    try:
        count = refresh_models()
        messages.success(request, f"Model catalogue refreshed. {count} chat models available.")
    except OpenCodeError as exc:
        messages.error(request, str(exc))
    except Exception:
        messages.error(request, "Model refresh failed unexpectedly. Check the local application log.")
    return redirect("opencode:models")


@require_POST
def test_model(request):
    model = get_object_or_404(AvailableModel, pk=request.POST.get("model_id"), enabled=True)
    prompt = request.POST.get("prompt", "").strip()
    if not prompt or len(prompt) > 4000:
        messages.error(request, "Enter a prompt between 1 and 4,000 characters.")
        return redirect("opencode:models")
    try:
        test_run = run_model_test(model, prompt)
        request.session["last_model_test_id"] = test_run.pk
        messages.success(request, f"{model.display_name} responded successfully in {test_run.latency_ms} ms.")
    except OpenCodeError as exc:
        messages.error(request, str(exc))
    except Exception:
        messages.error(request, "The model test failed unexpectedly. No response was saved.")
    return redirect("opencode:models")
