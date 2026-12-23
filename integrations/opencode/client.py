"""Small HTTP client for the documented OpenCode Console inference API."""
import json
import os
import time
import uuid

import httpx

from .exceptions import (
    OpenCodeAuthenticationError,
    OpenCodeConfigurationError,
    OpenCodeRateLimitError,
    OpenCodeRequestError,
    OpenCodeResponseError,
)

DEFAULT_BASE_URL = "https://opencode.ai"
API_MODES = {
    "standard": ("/inference/v1/models", "/inference/openai/v1/chat/completions"),
    "go": ("/inference/go/v1/models", "/inference/go/openai/v1/chat/completions"),
}
USER_AGENT = "DebateCore/1.0"


class OpenCodeClient:
    def __init__(self, api_key=None, base_url=None, timeout=None, api_mode=None):
        self.api_key = (api_key if api_key is not None else os.getenv("OPENCODE_API_KEY", "")).strip()
        self.base_url = (base_url or os.getenv("OPENCODE_BASE_URL", DEFAULT_BASE_URL)).rstrip("/")
        self.api_mode = (api_mode if api_mode is not None else os.getenv("OPENCODE_API_MODE", "standard")).strip().lower() or "standard"
        try:
            self.timeout = float(timeout or os.getenv("OPENCODE_TIMEOUT_SECONDS", "45"))
        except (TypeError, ValueError) as exc:
            raise OpenCodeConfigurationError("OpenCode timeout must be a number between 5 and 180 seconds.") from exc
        if not self.api_key:
            raise OpenCodeConfigurationError("OpenCode API key is not configured. Add OPENCODE_API_KEY to your local .env file.")
        if not self.base_url.startswith("https://"):
            raise OpenCodeConfigurationError("OpenCode base URL must use HTTPS.")
        if self.api_mode not in API_MODES:
            raise OpenCodeConfigurationError("OPENCODE_API_MODE must be either standard or go.")
        if self.timeout < 5 or self.timeout > 180:
            raise OpenCodeConfigurationError("OpenCode timeout must be between 5 and 180 seconds.")
        self.models_path, self.chat_path = API_MODES[self.api_mode]

    @staticmethod
    def _headers(api_key, api_mode="standard", session_id=None):
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        if api_mode == "go":
            headers["x-opencode-session"] = session_id or f"debatecore-{uuid.uuid4().hex}"
        return headers

    @staticmethod
    def _raise_for_response(response):
        if response.status_code in (401, 403):
            raise OpenCodeAuthenticationError("OpenCode rejected the API key or this account is not permitted to use this API/model.")
        if response.status_code == 429:
            raise OpenCodeRateLimitError("OpenCode rate limit reached. Wait before trying again.")
        if response.status_code >= 400:
            raise OpenCodeRequestError(f"OpenCode returned HTTP {response.status_code}. Check the model, account access, and API status.")

    def list_models(self):
        url = f"{self.base_url}{self.models_path}"
        last_error = None
        for attempt in range(3):
            try:
                response = httpx.get(url, headers=self._headers(self.api_key, self.api_mode), timeout=self.timeout)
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

    def create_chat_completion(self, model_id, prompt, max_tokens=None, session_id=None):
        """Use the documented OpenAI-compatible chat endpoint; no automatic POST retry."""
        if max_tokens is None:
            try:
                max_tokens = max(1, int(os.getenv("OPENCODE_MAX_TOKENS", "32000")))
            except ValueError:
                max_tokens = 32000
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
                f"{self.base_url}{self.chat_path}",
                headers=self._headers(self.api_key, self.api_mode, session_id), json=payload, timeout=self.timeout,
            )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise OpenCodeRequestError("The OpenCode request timed out or the network connection failed. No automatic retry was made to avoid duplicate usage.") from exc
        self._raise_for_response(response)
        try:
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("Response body is not an object")
            choices = data.get("choices") or []
            choice = choices[0] if choices and isinstance(choices[0], dict) else {}
            message = choice.get("message", {}) if isinstance(choice.get("message"), dict) else {}
            content = message.get("content", "") if isinstance(message, dict) else ""
            if isinstance(content, list):
                content = "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
            if not isinstance(content, str) or not content.strip():
                if choice.get("finish_reason") == "length":
                    raise OpenCodeResponseError(
                        "OpenCode ran out of output tokens before producing visible text. "
                        "Increase OPENCODE_MAX_TOKENS or the structured token limit, or use a non-reasoning model."
                    )
                if message.get("reasoning_content"):
                    raise OpenCodeResponseError(
                        "OpenCode returned reasoning only and no final answer. "
                        "Increase the token budget or use a non-reasoning model."
                    )
                raise OpenCodeResponseError("OpenCode returned no answer text.")
            usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
            normalized_usage = {
                key: usage[key] for key in ("prompt_tokens", "completion_tokens", "total_tokens", "cost") if key in usage
            }
            return {"content": content, "usage": normalized_usage, "response_id": data.get("id")}
        except (ValueError, TypeError, IndexError, KeyError) as exc:
            raise OpenCodeResponseError("OpenCode returned a response in an unexpected format.") from exc

    def create_chat_completion_with_tools(self, model_id, prompt, tools, tool_runner, max_tokens=None, session_id=None, max_tool_rounds=8):
        """Run an OpenAI-compatible chat with tool calls, executing tool_runner(name, args)."""
        if not tools:
            return self.create_chat_completion(model_id, prompt, max_tokens=max_tokens, session_id=session_id)
        if max_tokens is None:
            try:
                max_tokens = max(1, int(os.getenv("OPENCODE_MAX_TOKENS", "32000")))
            except ValueError:
                max_tokens = 32000
        if not model_id or len(model_id) > 255:
            raise OpenCodeConfigurationError("Select a valid model from the discovered model list.")
        if not prompt or not prompt.strip():
            raise OpenCodeConfigurationError("Enter a prompt before testing a model.")
        messages = [{"role": "user", "content": prompt.strip()}]
        for round_index in range(max_tool_rounds + 1):
            payload = {
                "model": model_id, "messages": messages, "max_tokens": max_tokens,
                "tools": tools, "tool_choice": "auto",
            }
            try:
                response = httpx.post(
                    f"{self.base_url}{self.chat_path}",
                    headers=self._headers(self.api_key, self.api_mode, session_id),
                    json=payload, timeout=self.timeout,
                )
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                raise OpenCodeRequestError(
                    "The OpenCode request timed out or the network connection failed. No automatic retry was made to avoid duplicate usage."
                ) from exc
            self._raise_for_response(response)
            try:
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError("Response body is not an object")
                choices = data.get("choices") or []
                choice = choices[0] if choices and isinstance(choices[0], dict) else {}
                message = choice.get("message", {}) if isinstance(choice.get("message"), dict) else {}
                content = message.get("content", "")
                if isinstance(content, list):
                    content = "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
                content = content if isinstance(content, str) else ""
                tool_calls = message.get("tool_calls") if isinstance(message.get("tool_calls"), list) else []
                if tool_calls and round_index < max_tool_rounds:
                    messages.append({"role": "assistant", "content": content or None, "tool_calls": tool_calls})
                    for call in tool_calls[:8]:
                        if not isinstance(call, dict):
                            continue
                        function = call.get("function") if isinstance(call.get("function"), dict) else {}
                        name = str(function.get("name") or "")
                        raw_arguments = function.get("arguments")
                        try:
                            arguments = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
                        except ValueError:
                            arguments = {}
                        if not isinstance(arguments, dict):
                            arguments = {}
                        try:
                            result = tool_runner(name, arguments)
                        except Exception as exc:
                            result = f"Tool error: {exc}"
                        messages.append({
                            "role": "tool", "tool_call_id": str(call.get("id") or ""),
                            "content": str(result)[:12000],
                        })
                    continue
                if not tool_calls and content.strip():
                    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
                    normalized_usage = {
                        key: usage[key] for key in ("prompt_tokens", "completion_tokens", "total_tokens", "cost") if key in usage
                    }
                    return {
                        "content": content, "usage": normalized_usage, "response_id": data.get("id"),
                        "tool_rounds": round_index,
                    }
                # Tool-call limit reached or empty answer: force one final no-tools answer.
                return self._chat_final_without_tools(model_id, messages, max_tokens, session_id)
            except OpenCodeResponseError:
                raise
            except (ValueError, TypeError, IndexError, KeyError) as exc:
                raise OpenCodeResponseError("OpenCode returned a response in an unexpected format.") from exc
        raise OpenCodeResponseError("OpenCode did not produce a final answer after tool calls.")

    def _chat_final_without_tools(self, model_id, messages, max_tokens, session_id):
        final_messages = list(messages) + [{
            "role": "user",
            "content": "Tool phase is over. Do not request any more tools. Using the information you already gathered, write your complete final answer now as plain text.",
        }]
        payload = {"model": model_id, "messages": final_messages, "max_tokens": max_tokens}
        try:
            response = httpx.post(
                f"{self.base_url}{self.chat_path}",
                headers=self._headers(self.api_key, self.api_mode, session_id),
                json=payload, timeout=self.timeout,
            )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise OpenCodeRequestError(
                "The OpenCode request timed out or the network connection failed. No automatic retry was made to avoid duplicate usage."
            ) from exc
        self._raise_for_response(response)
        try:
            data = response.json()
            choices = data.get("choices") or [] if isinstance(data, dict) else []
            choice = choices[0] if choices and isinstance(choices[0], dict) else {}
            message = choice.get("message", {}) if isinstance(choice.get("message"), dict) else {}
            content = message.get("content", "")
            if isinstance(content, list):
                content = "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
            if isinstance(content, str) and content.strip():
                usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
                normalized_usage = {
                    key: usage[key] for key in ("prompt_tokens", "completion_tokens", "total_tokens", "cost") if key in usage
                }
                return {
                    "content": content, "usage": normalized_usage, "response_id": data.get("id"),
                    "tool_rounds": -1,
                }
            if choice.get("finish_reason") == "length":
                raise OpenCodeResponseError(
                    "OpenCode ran out of output tokens before producing visible text. "
                    "Increase OPENCODE_MAX_TOKENS or use a non-reasoning model."
                )
            if message.get("reasoning_content"):
                raise OpenCodeResponseError(
                    "OpenCode returned reasoning only and no final answer after tool calls. "
                    "Increase the token budget or use a non-reasoning model."
                )
            raise OpenCodeResponseError("OpenCode returned no answer text after tool calls.")
        except OpenCodeResponseError:
            raise
        except (ValueError, TypeError, IndexError, KeyError) as exc:
            raise OpenCodeResponseError("OpenCode returned a response in an unexpected format.") from exc
