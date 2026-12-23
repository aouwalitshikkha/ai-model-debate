"""Small HTTP client for the documented OpenCode Console inference API."""
import os
import time

import httpx

from .exceptions import (
    OpenCodeAuthenticationError,
    OpenCodeConfigurationError,
    OpenCodeRateLimitError,
    OpenCodeRequestError,
    OpenCodeResponseError,
)

DEFAULT_BASE_URL = "https://opencode.ai"


class OpenCodeClient:
    def __init__(self, api_key=None, base_url=None, timeout=None):
        self.api_key = (api_key if api_key is not None else os.getenv("OPENCODE_API_KEY", "")).strip()
        self.base_url = (base_url or os.getenv("OPENCODE_BASE_URL", DEFAULT_BASE_URL)).rstrip("/")
        try:
            self.timeout = float(timeout or os.getenv("OPENCODE_TIMEOUT_SECONDS", "45"))
        except (TypeError, ValueError) as exc:
            raise OpenCodeConfigurationError("OpenCode timeout must be a number between 5 and 180 seconds.") from exc
        if not self.api_key:
            raise OpenCodeConfigurationError("OpenCode API key is not configured. Add OPENCODE_API_KEY to your local .env file.")
        if not self.base_url.startswith("https://"):
            raise OpenCodeConfigurationError("OpenCode base URL must use HTTPS.")
        if self.timeout < 5 or self.timeout > 180:
            raise OpenCodeConfigurationError("OpenCode timeout must be between 5 and 180 seconds.")

    @staticmethod
    def _headers(api_key):
        return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "Accept": "application/json"}

    @staticmethod
    def _raise_for_response(response):
        if response.status_code in (401, 403):
            raise OpenCodeAuthenticationError("OpenCode rejected the API key or this account is not permitted to use this API/model.")
        if response.status_code == 429:
            raise OpenCodeRateLimitError("OpenCode rate limit reached. Wait before trying again.")
        if response.status_code >= 400:
            raise OpenCodeRequestError(f"OpenCode returned HTTP {response.status_code}. Check the model, account access, and API status.")

    def list_models(self):
        url = f"{self.base_url}/inference/v1/models"
        last_error = None
        for attempt in range(3):
            try:
                response = httpx.get(url, headers=self._headers(self.api_key), timeout=self.timeout)
                if response.status_code >= 500 or response.status_code == 429:
                    if attempt < 2:
                        time.sleep(0.5 * (attempt + 1))
                        continue
                self._raise_for_response(response)
                try:
                    payload = response.json()
                except (ValueError, TypeError) as exc:
                    raise OpenCodeResponseError("OpenCode model catalogue response was not valid JSON.") from exc
                models = payload.get("data") if isinstance(payload, dict) else None
                if models is None and isinstance(payload, dict):
                    models = payload.get("models")
                if not isinstance(models, list):
                    raise OpenCodeResponseError("OpenCode model catalogue response did not contain a model list.")
                return [item for item in models if isinstance(item, dict) and item.get("id") and item.get("type", "chat") == "chat"]
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last_error = exc
                if attempt < 2:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                raise OpenCodeRequestError("Could not reach OpenCode. Check your internet connection and try again.") from exc
        if last_error:
            raise OpenCodeRequestError("Could not retrieve the OpenCode model catalogue.") from last_error
        raise OpenCodeRequestError("Could not retrieve the OpenCode model catalogue.")

    def create_chat_completion(self, model_id, prompt, max_tokens=1200):
        """Use the documented OpenAI-compatible chat endpoint; no automatic POST retry."""
        if not model_id or len(model_id) > 255:
            raise OpenCodeConfigurationError("Select a valid model from the discovered model list.")
        if not prompt or not prompt.strip():
            raise OpenCodeConfigurationError("Enter a prompt before testing a model.")
        payload = {
            "model": model_id,
            "messages": [{"role": "user", "content": prompt.strip()}],
            "max_tokens": max_tokens,
        }
        try:
            response = httpx.post(
                f"{self.base_url}/inference/openai/v1/chat/completions",
                headers=self._headers(self.api_key), json=payload, timeout=self.timeout,
            )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise OpenCodeRequestError("The OpenCode request timed out or the network connection failed. No automatic retry was made to avoid duplicate usage.") from exc
        self._raise_for_response(response)
        try:
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("Response body is not an object")
            choices = data.get("choices") or []
            message = choices[0].get("message", {}) if choices and isinstance(choices[0], dict) else {}
            content = message.get("content", "") if isinstance(message, dict) else ""
            if isinstance(content, list):
                content = "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
            if not isinstance(content, str) or not content.strip():
                raise ValueError("No text content in first choice")
            usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
            normalized_usage = {
                key: usage[key] for key in ("prompt_tokens", "completion_tokens", "total_tokens", "cost") if key in usage
            }
            return {"content": content, "usage": normalized_usage, "response_id": data.get("id")}
        except (ValueError, TypeError, IndexError, KeyError) as exc:
            raise OpenCodeResponseError("OpenCode returned a response in an unexpected format.") from exc
