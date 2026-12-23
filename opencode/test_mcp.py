import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse

from integrations.mcp import (
    McpSession, McpStdioClient, add_custom_server, discover_servers, enabled_servers,
    set_server_enabled, strip_jsonc,
)

FAKE_SERVER = r'''
import json, sys
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        msg = json.loads(line)
    except Exception:
        continue
    method = msg.get("method")
    if method == "initialize":
        print(json.dumps({"jsonrpc":"2.0","id":msg["id"],"result":{"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{"name":"fake","version":"1"}}}), flush=True)
    elif method == "tools/list":
        print(json.dumps({"jsonrpc":"2.0","id":msg["id"],"result":{"tools":[{"name":"echo","description":"Echo text","inputSchema":{"type":"object","properties":{"text":{"type":"string"}},"required":["text"]}}]}}), flush=True)
    elif method == "tools/call":
        args = (msg.get("params") or {}).get("arguments") or {}
        print(json.dumps({"jsonrpc":"2.0","id":msg["id"],"result":{"content":[{"type":"text","text":"echo:" + str(args.get("text",""))}]}}), flush=True)
    elif "id" in msg:
        print(json.dumps({"jsonrpc":"2.0","id":msg["id"],"error":{"message":"unknown method"}}), flush=True)
'''


class JsoncAndConfigTests(SimpleTestCase):
    def test_strip_jsonc_handles_comments_urls_and_trailing_commas(self):
        raw = '{\n// comment\n"url": "https://example.com/a", /* block */\n"list": [1, 2,],\n}'
        self.assertEqual(json.loads(strip_jsonc(raw)), {"url": "https://example.com/a", "list": [1, 2]})

    def test_discover_enable_custom_and_opencode_servers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "opencode.jsonc"
            config.write_text('''{
              // local OpenCode-like config
              "mcp": {"servers": {
                "local_a": {"type": "local", "command": ["python", "a.py"], "environment": {"TOKEN": "hidden"}},
                "remote_b": {"type": "remote", "url": "https://example.com/mcp"}
              }}
            }''', encoding="utf-8")
            prefs = root / "mcp_preferences.json"
            custom = root / "mcp_servers.json"
            with patch("integrations.mcp.opencode_config_path", return_value=config), \
                 patch("integrations.mcp.preferences_path", return_value=prefs), \
                 patch("integrations.mcp.custom_servers_path", return_value=custom):
                servers = discover_servers()
                self.assertEqual(set(servers), {"local_a", "remote_b"})
                self.assertEqual(servers["local_a"]["environment"], {"TOKEN": "hidden"})
                self.assertFalse(servers["local_a"]["enabled"])
                self.assertEqual(enabled_servers(), {})
                set_server_enabled("local_a", True)
                set_server_enabled("remote_b", True)
                self.assertEqual(list(enabled_servers()), ["local_a"])
                add_custom_server("mine", '["python", "server.py"]', '{"KEY": "value"}', "D:\\\\tools")
                servers = discover_servers()
                self.assertIn("mine", servers)
                self.assertTrue(servers["mine"]["custom"])
                self.assertEqual(servers["mine"]["command"], ["python", "server.py"])
                self.assertEqual(servers["mine"]["environment"], {"KEY": "value"})


class McpStdioClientTests(SimpleTestCase):
    def _server(self, directory):
        script = Path(directory) / "fake_mcp.py"
        script.write_text(FAKE_SERVER, encoding="utf-8")
        return {
            "name": "fake", "type": "local", "command": [sys.executable, str(script)],
            "environment": {}, "cwd": directory, "url": "",
        }

    def test_lists_and_calls_tools_over_stdio(self):
        with tempfile.TemporaryDirectory() as directory:
            client = McpStdioClient(self._server(directory), timeout=10)
            try:
                client.start()
                tools = client.list_tools()
                self.assertEqual([tool["name"] for tool in tools], ["echo"])
                self.assertEqual(client.call_tool("echo", {"text": "hello"}), "echo:hello")
            finally:
                client.close()

    def test_session_exposes_namespaced_tools_and_calls_them(self):
        with tempfile.TemporaryDirectory() as directory:
            server = self._server(directory)
            session = McpSession({"fake": server})
            with session:
                self.assertEqual(len(session.openai_tools), 1)
                tool = session.openai_tools[0]
                self.assertEqual(tool["function"]["name"], "fake__echo")
                self.assertEqual(session.call("fake__echo", {"text": "world"}), "echo:world")


class McpSettingsViewTests(SimpleTestCase):
    def test_mcp_settings_page_renders_and_handles_add(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "missing.jsonc"
            prefs = root / "mcp_preferences.json"
            custom = root / "mcp_servers.json"
            with patch("integrations.mcp.opencode_config_path", return_value=config), \
                 patch("integrations.mcp.preferences_path", return_value=prefs), \
                 patch("integrations.mcp.custom_servers_path", return_value=custom):
                response = self.client.get(reverse("opencode:mcp"))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "Add your own local MCP server")
                response = self.client.post(reverse("opencode:mcp"), {
                    "action": "add", "name": "my_server",
                    "command_json": '["python", "server.py"]', "env_json": '{"SECRET": "hidden-value"}',
                }, follow=True)
                self.assertContains(response, "my_server")
                self.assertNotContains(response, "hidden-value")
