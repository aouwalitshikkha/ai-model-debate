import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from django.test import TestCase, override_settings
from django.urls import reverse

from integrations.opencode.client import OpenCodeClient
from integrations.opencode.exceptions import OpenCodeAuthenticationError, OpenCodeResponseError
from .credentials import get_api_key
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


class OpenCodeCredentialTests(TestCase):
    def test_dashboard_can_save_replace_and_remove_api_key(self):
        with TemporaryDirectory() as directory, override_settings(BASE_DIR=Path(directory)), patch.dict(os.environ, {"OPENCODE_API_KEY": ""}):
            response = self.client.post(reverse("opencode:api_key"), {"action": "save", "api_key": "dummy-test-secret"})
            self.assertEqual(response.status_code, 302)
            self.assertEqual(get_api_key(), "dummy-test-secret")
            env_file = Path(directory) / ".env"
            self.assertIn("dummy-test-secret", env_file.read_text(encoding="utf-8"))

            page = self.client.get(reverse("opencode:models"))
            self.assertEqual(page.status_code, 200)
            self.assertContains(page, "KEY CONFIGURED")
            self.assertNotContains(page, "dummy-test-secret")

            response = self.client.post(reverse("opencode:api_key"), {"action": "save", "api_key": "replacement-test-secret"})
            self.assertEqual(response.status_code, 302)
            self.assertEqual(get_api_key(), "replacement-test-secret")
            self.assertIn("replacement-test-secret", env_file.read_text(encoding="utf-8"))
            self.assertNotIn("dummy-test-secret", env_file.read_text(encoding="utf-8"))

            response = self.client.post(reverse("opencode:api_key"), {"action": "remove"})
            self.assertEqual(response.status_code, 302)
            self.assertEqual(get_api_key(), "")
            self.assertNotIn("replacement-test-secret", env_file.read_text(encoding="utf-8"))

    def test_blank_api_key_is_rejected(self):
        with TemporaryDirectory() as directory, override_settings(BASE_DIR=Path(directory)), patch.dict(os.environ, {"OPENCODE_API_KEY": ""}):
            response = self.client.post(reverse("opencode:api_key"), {"action": "save", "api_key": "   "})
            self.assertEqual(response.status_code, 302)
            self.assertEqual(get_api_key(), "")
            self.assertFalse((Path(directory) / ".env").exists())

    def test_unknown_action_does_not_change_key(self):
        with patch.dict(os.environ, {"OPENCODE_API_KEY": "existing-test-secret"}):
            response = self.client.post(reverse("opencode:api_key"), {"action": "unknown", "api_key": "new-secret"})
            self.assertEqual(response.status_code, 302)
            self.assertEqual(get_api_key(), "existing-test-secret")


class ModelManagerViewTests(TestCase):
    def test_model_manager_loads_without_api_key(self):
        with patch.dict(os.environ, {"OPENCODE_API_KEY": ""}):
            response = self.client.get(reverse("opencode:models"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No OpenCode API key is configured")

    def test_refresh_requires_post(self):
        response = self.client.get(reverse("opencode:refresh"))
        self.assertEqual(response.status_code, 405)
