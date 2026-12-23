from unittest.mock import Mock, patch

from django.test import TestCase, override_settings
from django.urls import reverse

from integrations.opencode.client import OpenCodeClient
from integrations.opencode.exceptions import (
    OpenCodeAuthenticationError,
    OpenCodeConfigurationError,
    OpenCodeResponseError,
)
from .models import AvailableModel, ModelTestRun
from .services import refresh_models, run_model_test


class OpenCodeClientTests(TestCase):
    @patch("integrations.opencode.client.httpx.get")
    def test_model_discovery_parses_chat_models(self, mocked_get):
        mocked_get.return_value = Mock(status_code=200, json=lambda: {"data": [
            {"id": "model-a", "type": "chat", "name": "Model A"},
            {"id": "image-a", "type": "image"},
        ]})
        client = OpenCodeClient(api_key="test-key")
        models = client.list_models()
        self.assertEqual([item["id"] for item in models], ["model-a"])

    @patch("integrations.opencode.client.httpx.post")
    def test_chat_completion_parses_text_and_usage(self, mocked_post):
        mocked_post.return_value = Mock(status_code=200, json=lambda: {
            "id": "resp-1", "choices": [{"message": {"content": "Hello"}}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5},
        })
        result = OpenCodeClient(api_key="test-key").create_chat_completion("model-a", "Say hello")
        self.assertEqual(result["content"], "Hello")
        self.assertEqual(result["usage"]["total_tokens"], 5)
        self.assertEqual(mocked_post.call_args.kwargs["json"]["model"], "model-a")
        self.assertGreaterEqual(mocked_post.call_args.kwargs["json"]["max_tokens"], 4000)

    @patch("integrations.opencode.client.httpx.get")
    def test_invalid_credentials_are_reported_without_response_body(self, mocked_get):
        mocked_get.return_value = Mock(status_code=401)
        with self.assertRaises(OpenCodeAuthenticationError):
            OpenCodeClient(api_key="bad-key").list_models()

    @patch("integrations.opencode.client.httpx.post")
    def test_malformed_completion_is_rejected(self, mocked_post):
        mocked_post.return_value = Mock(status_code=200, json=lambda: {"choices": []})
        with self.assertRaises(OpenCodeResponseError):
            OpenCodeClient(api_key="test-key").create_chat_completion("model-a", "Hi")

    def test_invalid_timeout_is_configuration_error(self):
        with self.assertRaises(OpenCodeConfigurationError):
            OpenCodeClient(api_key="test-key", timeout="not-a-number")

    @patch("integrations.opencode.client.httpx.get")
    def test_malformed_model_catalogue_json_is_rejected(self, mocked_get):
        mocked_get.return_value = Mock(status_code=200, json=Mock(side_effect=ValueError("bad json")))
        with self.assertRaises(OpenCodeResponseError):
            OpenCodeClient(api_key="test-key").list_models()

    @patch("integrations.opencode.client.httpx.get")
    def test_go_mode_uses_go_catalogue_path(self, mocked_get):
        mocked_get.return_value = Mock(status_code=200, json=lambda: {"data": [{"id": "m", "type": "chat"}]})
        OpenCodeClient(api_key="test-key", api_mode="go").list_models()
        self.assertEqual(mocked_get.call_args.args[0], "https://opencode.ai/inference/go/v1/models")

    @patch("integrations.opencode.client.httpx.post")
    def test_go_mode_uses_go_chat_path_and_session_header(self, mocked_post):
        mocked_post.return_value = Mock(status_code=200, json=lambda: {"choices": [{"message": {"content": "ok"}}]})
        attachment = OpenCodeClient(api_key="test-key", api_mode="go")
        attachment.create_chat_completion("deepseek-v4.1-flash", "hi", session_id="debate-session-1")
        self.assertEqual(mocked_post.call_args.args[0], "https://opencode.ai/inference/go/openai/v1/chat/completions")
        headers = mocked_post.call_args.kwargs["headers"]
        self.assertEqual(headers["x-opencode-session"], "debate-session-1")
        self.assertEqual(headers["User-Agent"], "DebateCore/1.0")

    def test_invalid_api_mode_is_rejected(self):
        with self.assertRaises(OpenCodeConfigurationError):
            OpenCodeClient(api_key="test-key", api_mode="unknown")

    @patch("integrations.opencode.client.httpx.post")
    def test_token_limit_empty_content_has_actionable_error(self, mocked_post):
        mocked_post.return_value = Mock(status_code=200, json=lambda: {
            "choices": [{"finish_reason": "length", "message": {"content": "", "reasoning_content": "thinking..."}}],
        })
        with self.assertRaisesMessage(OpenCodeResponseError, "ran out of output tokens"):
            OpenCodeClient(api_key="test-key").create_chat_completion("model-a", "Hi")

    @patch("integrations.opencode.client.httpx.post")
    def test_reasoning_only_response_has_actionable_error(self, mocked_post):
        mocked_post.return_value = Mock(status_code=200, json=lambda: {
            "choices": [{"finish_reason": "stop", "message": {"content": None, "reasoning_content": "thinking..."}}],
        })
        with self.assertRaisesMessage(OpenCodeResponseError, "reasoning only"):
            OpenCodeClient(api_key="test-key").create_chat_completion("model-a", "Hi")

    @patch("integrations.opencode.client.httpx.post")
    def test_tool_call_loop_executes_tool_and_returns_final_answer(self, mocked_post):
        tool_response = Mock(status_code=200, json=lambda: {
            "choices": [{"finish_reason": "tool_calls", "message": {
                "role": "assistant", "content": None,
                "tool_calls": [{"id": "call_1", "type": "function", "function": {"name": "fake__echo", "arguments": "{\"text\": \"hi\"}"}}],
            }}],
        })
        final_response = Mock(status_code=200, json=lambda: {
            "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "Final verdict"}}],
            "usage": {"total_tokens": 12},
        })
        mocked_post.side_effect = [tool_response, final_response]
        runner = Mock(return_value="echo:hi")
        client = OpenCodeClient(api_key="test-key", api_mode="go")
        result = client.create_chat_completion_with_tools(
            "model-a", "Check this evidence",
            [{"type": "function", "function": {"name": "fake__echo", "parameters": {"type": "object"}}}],
            runner, session_id="session-1",
        )
        self.assertEqual(result["content"], "Final verdict")
        self.assertEqual(result["tool_rounds"], 1)
        runner.assert_called_once_with("fake__echo", {"text": "hi"})
        self.assertEqual(mocked_post.call_count, 2)
        first_payload = mocked_post.call_args_list[0].kwargs["json"]
        self.assertEqual(first_payload["tools"][0]["function"]["name"], "fake__echo")
        second_payload = mocked_post.call_args_list[1].kwargs["json"]
        self.assertEqual(second_payload["messages"][-1]["role"], "tool")
        self.assertEqual(second_payload["messages"][-1]["content"], "echo:hi")


class ModelServiceTests(TestCase):
    @patch("opencode.services.OpenCodeClient")
    def test_refresh_updates_registry_without_deleting_old_models(self, mocked_client):
        AvailableModel.objects.create(model_id="old-model", display_name="Old", enabled=True)
        mocked_client.return_value.list_models.return_value = [{"id": "new-model", "name": "New", "type": "chat"}]
        self.assertEqual(refresh_models(), 1)
        self.assertTrue(AvailableModel.objects.get(model_id="new-model").enabled)
        self.assertFalse(AvailableModel.objects.get(model_id="old-model").enabled)

    @patch("opencode.services.OpenCodeClient")
    def test_test_request_is_persisted(self, mocked_client):
        model = AvailableModel.objects.create(model_id="model-a", display_name="Model A")
        mocked_client.return_value.create_chat_completion.return_value = {"content": "Test answer", "usage": {"total_tokens": 4}}
        run = run_model_test(model, "Test prompt")
        self.assertEqual(run.response, "Test answer")
        self.assertEqual(run.usage["total_tokens"], 4)
        self.assertEqual(ModelTestRun.objects.count(), 1)


@override_settings(OPENCODE_API_KEY="")
class ModelManagerViewTests(TestCase):
    def test_model_manager_loads_without_api_key(self):
        response = self.client.get(reverse("opencode:models"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No API key detected")

    def test_refresh_requires_post(self):
        response = self.client.get(reverse("opencode:refresh"))
        self.assertEqual(response.status_code, 405)

    def test_invalid_model_id_is_rejected_without_server_error(self):
        response = self.client.post(reverse("opencode:test"), {"model_id": "not-a-number", "prompt": "Hello"}, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Select a valid model from the discovered list.")
