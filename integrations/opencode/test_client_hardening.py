import httpx
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from integrations.opencode.client import OpenCodeClient
from integrations.opencode.exceptions import (
    OpenCodeAuthenticationError, OpenCodeConfigurationError,
    OpenCodeRateLimitError, OpenCodeRequestError,
)


class OpenCodeClientHardeningTests(SimpleTestCase):
    def test_missing_key_is_rejected_without_network_request(self):
        with self.assertRaises(OpenCodeConfigurationError):
            OpenCodeClient(api_key="")

    def test_http_base_url_is_rejected(self):
        with self.assertRaises(OpenCodeConfigurationError):
            OpenCodeClient(api_key="test-key", base_url="http://localhost")

    def test_timeout_outside_documented_range_is_rejected(self):
        with self.assertRaises(OpenCodeConfigurationError):
            OpenCodeClient(api_key="test-key", timeout=181)

    @patch("integrations.opencode.client.httpx.post")
    def test_invalid_credentials_return_sanitized_auth_error(self, post):
        response = MagicMock(status_code=401)
        post.return_value = response
        client = OpenCodeClient(api_key="sensitive-test-key")
        with self.assertRaises(OpenCodeAuthenticationError) as caught:
            client.create_chat_completion("provider/model", "hello")
        self.assertNotIn("sensitive-test-key", str(caught.exception))
        post.assert_called_once()

    @patch("integrations.opencode.client.httpx.post")
    def test_rate_limit_is_reported_without_post_retry(self, post):
        post.return_value = MagicMock(status_code=429)
        client = OpenCodeClient(api_key="test-key")
        with self.assertRaises(OpenCodeRateLimitError):
            client.create_chat_completion("provider/model", "hello")
        post.assert_called_once()

    @patch("integrations.opencode.client.httpx.post", side_effect=httpx.TimeoutException("secret request data"))
    def test_timeout_is_sanitized_and_post_is_not_retried(self, post):
        client = OpenCodeClient(api_key="test-key")
        with self.assertRaises(OpenCodeRequestError) as caught:
            client.create_chat_completion("provider/model", "hello")
        self.assertNotIn("secret request data", str(caught.exception))
        post.assert_called_once()
