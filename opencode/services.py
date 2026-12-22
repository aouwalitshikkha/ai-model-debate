import time

from django.utils import timezone

from integrations.opencode.client import OpenCodeClient
from .models import AvailableModel, ModelTestRun


def refresh_models(client=None):
    client = client or OpenCodeClient()
    discovered = client.list_models()
    seen_ids = set()
    for item in discovered:
        model_id = str(item["id"])[:255]
        seen_ids.add(model_id)
        display_name = str(item.get("name") or item.get("display_name") or model_id)[:255]
        provider = str(item.get("owned_by") or item.get("provider") or "")[:120]
        model_type = str(item.get("type") or "chat")[:40]
        AvailableModel.objects.update_or_create(
            model_id=model_id,
            defaults={"display_name": display_name, "provider": provider, "model_type": model_type, "metadata": item, "enabled": True, "discovered_at": timezone.now()},
        )
    # Do not delete unavailable models: prior test history references them.
    AvailableModel.objects.exclude(model_id__in=seen_ids).update(enabled=False)
    return len(seen_ids)


def run_model_test(model, prompt, client=None):
    client = client or OpenCodeClient()
    started = time.monotonic()
    result = client.create_chat_completion(model.model_id, prompt)
    latency_ms = max(0, int((time.monotonic() - started) * 1000))
    return ModelTestRun.objects.create(
        model=model, prompt=prompt, response=result["content"], usage=result.get("usage", {}),
        latency_ms=latency_ms, status="completed",
    )
