"""Minimal MCP (stdio) client and config discovery for DebateCore."""
import json
import os
import queue
import subprocess
import threading
import time
from pathlib import Path


def _project_root():
    return Path(__file__).resolve().parent.parent


def preferences_path():
    return _project_root() / "mcp_preferences.json"


def custom_servers_path():
    return _project_root() / "mcp_servers.json"


def opencode_config_path():
    configured = os.getenv("OPENCODE_CONFIG_PATH", "").strip()
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".config" / "opencode" / "opencode.jsonc"


def strip_jsonc(text):
    out = []
    i = 0
    n = len(text)
    in_str = False
    esc = False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue
        out.append(c)
        i += 1
    stripped = "".join(out)
    result = []
    in_str = False
    esc = False
    i = 0
    while i < len(stripped):
        c = stripped[i]
        if in_str:
            result.append(c)
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            result.append(c)
            i += 1
            continue
        if c == ",":
            j = i + 1
            while j < len(stripped) and stripped[j].isspace():
                j += 1
            if j < len(stripped) and stripped[j] in "}]":
                i += 1
                continue
        result.append(c)
        i += 1
    return "".join(result)


def _read_jsonc(path):
    try:
        return json.loads(strip_jsonc(Path(path).read_text(encoding="utf-8")))
    except Exception:
        return None


def _normalize_server(name, cfg, source):
    if not isinstance(cfg, dict):
        return None
    server_type = cfg.get("type") or cfg.get("transport")
    if server_type not in {"local", "remote"}:
        server_type = "local" if cfg.get("command") else "remote"
    command = cfg.get("command")
    if isinstance(command, str):
        command = [command]
    if not isinstance(command, list):
        command = []
    command = [str(part) for part in command if str(part).strip()]
    env = cfg.get("environment") or cfg.get("env") or {}
    if not isinstance(env, dict):
        env = {}
    return {
        "name": name,
        "type": server_type,
        "command": command,
        "environment": {str(k): str(v) for k, v in env.items()},
        "cwd": str(cfg.get("cwd") or cfg.get("working_directory") or ""),
        "url": str(cfg.get("url") or ""),
        "source": source,
    }


def _load_preferences():
    path = preferences_path()
    if not path.exists():
        return {}
    data = _read_jsonc(path)
    return data if isinstance(data, dict) else {}


def set_server_enabled(name, enabled):
    prefs = _load_preferences()
    prefs[str(name)] = bool(enabled)
    preferences_path().write_text(json.dumps(prefs, indent=2), encoding="utf-8")


def load_custom_servers():
    path = custom_servers_path()
    if not path.exists():
        return {}
    data = _read_jsonc(path)
    if not isinstance(data, dict):
        return {}
    servers = data.get("servers", data)
    return servers if isinstance(servers, dict) else {}


def save_custom_servers(servers):
    custom_servers_path().write_text(json.dumps({"servers": servers}, indent=2), encoding="utf-8")


def discover_servers():
    servers = {}
    config = _read_jsonc(opencode_config_path())
    if isinstance(config, dict):
        mcp = config.get("mcp") or {}
        if isinstance(mcp, dict) and isinstance(mcp.get("servers"), dict):
            mcp = mcp["servers"]
        if isinstance(mcp, dict):
            for name, cfg in mcp.items():
                normalized = _normalize_server(name, cfg, "OpenCode config")
                if normalized:
                    servers[name] = normalized
    for name, cfg in load_custom_servers().items():
        normalized = _normalize_server(name, cfg, "DebateCore custom")
        if normalized:
            normalized["custom"] = True
            servers[name] = normalized
    prefs = _load_preferences()
    for name, server in servers.items():
        server["enabled"] = bool(prefs.get(name)) and server["type"] == "local" and bool(server["command"])
    return servers


def enabled_servers():
    return {name: server for name, server in discover_servers().items() if server["enabled"] and server["type"] == "local" and server["command"]}


def add_custom_server(name, command_json, env_json="", cwd=""):
    name = (name or "").strip()
    if not name or any(ch in name for ch in "\r\n\t"):
        raise ValueError("Server name is required and must be a single line.")
    if any(ch.isspace() for ch in name):
        raise ValueError("Server name cannot contain spaces.")
    try:
        command = json.loads(command_json)
    except Exception as exc:
        raise ValueError("Command must be a valid JSON array, e.g. [\"python\", \"server.py\"].") from exc
    if not isinstance(command, list) or not command or not all(isinstance(part, str) and part.strip() for part in command):
        raise ValueError("Command must be a non-empty JSON array of strings.")
    env = {}
    if (env_json or "").strip():
        try:
            env = json.loads(env_json)
        except Exception as exc:
            raise ValueError("Environment must be a valid JSON object, e.g. {\"TOKEN\": \"...\"}.") from exc
        if not isinstance(env, dict):
            raise ValueError("Environment must be a JSON object.")
    servers = load_custom_servers()
    servers[name] = {"type": "local", "command": command, "environment": {str(k): str(v) for k, v in env.items()}, "cwd": (cwd or "").strip()}
    save_custom_servers(servers)


def remove_custom_server(name):
    servers = load_custom_servers()
    if name in servers:
        servers.pop(name, None)
        save_custom_servers(servers)
        return True
    return False


class McpError(Exception):
    pass


class McpStdioClient:
    def __init__(self, server, timeout=20):
        self.server = server
        self.timeout = timeout
        self.process = None
        self._messages = queue.Queue()
        self._stderr_lines = []
        self._next_id = 1
        self._reader = None
        self._stderr_reader = None

    def start(self):
        command = list(self.server.get("command") or [])
        if not command:
            raise McpError("Server has no command configured.")
        if os.name == "nt" and command[0].lower().endswith((".cmd", ".bat")):
            command = ["cmd.exe", "/d", "/s", "/c", *command]
        env = os.environ.copy()
        env.update({str(k): str(v) for k, v in (self.server.get("environment") or {}).items()})
        cwd = self.server.get("cwd") or None
        try:
            self.process = subprocess.Popen(
                command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace", bufsize=1, env=env, cwd=cwd,
            )
        except Exception as exc:
            raise McpError(f"Could not start MCP server: {exc}") from exc
        self._reader = threading.Thread(target=self._read_stdout, daemon=True)
        self._reader.start()
        self._stderr_reader = threading.Thread(target=self._read_stderr, daemon=True)
        self._stderr_reader.start()
        init = self._request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "DebateCore", "version": "1.0"},
        }, timeout=self.timeout)
        if not isinstance(init, dict):
            raise McpError("MCP initialize returned an unexpected response.")
        self._notify("notifications/initialized")
        return self

    def _read_stdout(self):
        try:
            for line in self.process.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    self._messages.put(json.loads(line))
                except ValueError:
                    continue
        except Exception:
            pass

    def _read_stderr(self):
        try:
            for line in self.process.stderr:
                self._stderr_lines.append(line.strip()[:500])
                if len(self._stderr_lines) > 20:
                    self._stderr_lines.pop(0)
        except Exception:
            pass

    def _send(self, payload):
        if not self.process or self.process.poll() is not None:
            raise McpError("MCP server is not running.")
        try:
            self.process.stdin.write(json.dumps(payload) + "\n")
            self.process.stdin.flush()
        except Exception as exc:
            raise McpError(f"Could not write to MCP server: {exc}") from exc

    def _notify(self, method, params=None):
        payload = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            payload["params"] = params
        self._send(payload)

    def _request(self, method, params=None, timeout=None):
        request_id = self._next_id
        self._next_id += 1
        payload = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            payload["params"] = params
        self._send(payload)
        deadline = time.monotonic() + (timeout or self.timeout)
        while time.monotonic() < deadline:
            remaining = max(0.05, deadline - time.monotonic())
            try:
                message = self._messages.get(timeout=remaining)
            except queue.Empty:
                break
            if isinstance(message, dict) and message.get("id") == request_id:
                if "error" in message:
                    raise McpError(str(message["error"].get("message") or message["error"]))
                return message.get("result")
        detail = " | ".join(self._stderr_lines[-3:]) if self._stderr_lines else "server did not respond"
        raise McpError(f"MCP request '{method}' timed out or failed: {detail}")

    def list_tools(self):
        result = self._request("tools/list", {})
        tools = result.get("tools") if isinstance(result, dict) else []
        return tools if isinstance(tools, list) else []

    def call_tool(self, name, arguments):
        result = self._request("tools/call", {"name": name, "arguments": arguments or {}}, timeout=max(self.timeout, 60))
        parts = []
        if isinstance(result, dict):
            content = result.get("content")
            if isinstance(content, list):
                for item in content:
                    if isinstance(item, dict):
                        if item.get("type") == "text":
                            parts.append(str(item.get("text", "")))
                        elif item.get("type") == "resource":
                            resource = item.get("resource") or {}
                            parts.append(str(resource.get("text") or resource.get("uri") or ""))
            if not parts and result.get("structuredContent") is not None:
                parts.append(json.dumps(result["structuredContent"]))
            if result.get("isError"):
                raise McpError("\n".join(parts) or "MCP tool returned an error.")
        return "\n".join(parts) if parts else "(no text output)"

    def close(self):
        if self.process:
            try:
                if self.process.poll() is None:
                    self.process.terminate()
                    try:
                        self.process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        self.process.kill()
            except Exception:
                pass
            self.process = None


def _sanitize_tool_name(value):
    cleaned = "".join(ch if (ch.isalnum() or ch in "_-") else "_" for ch in value)
    return cleaned[:64] or "tool"


class McpSession:
    """Start enabled local MCP servers for one operation and expose combined tools."""

    def __init__(self, servers=None, allowed_tools=None):
        self.servers = servers if servers is not None else enabled_servers()
        self.allowed_tools = set(allowed_tools) if allowed_tools is not None else None
        self.clients = []
        self.tool_map = {}
        self.openai_tools = []
        self.errors = []

    def __enter__(self):
        for server_name, server in self.servers.items():
            client = McpStdioClient(server)
            try:
                client.start()
                tools = client.list_tools()
                for tool in tools:
                    if not isinstance(tool, dict) or not tool.get("name"):
                        continue
                    original_name = str(tool["name"])
                    if self.allowed_tools is not None and original_name not in self.allowed_tools:
                        continue
                    exposed_name = _sanitize_tool_name(f"{server_name}__{original_name}")
                    suffix = 1
                    while exposed_name in self.tool_map:
                        suffix += 1
                        exposed_name = _sanitize_tool_name(f"{server_name}__{original_name}_{suffix}")
                    schema = tool.get("inputSchema") or tool.get("input_schema") or {"type": "object", "properties": {}}
                    if not isinstance(schema, dict):
                        schema = {"type": "object", "properties": {}}
                    self.tool_map[exposed_name] = (client, original_name)
                    self.openai_tools.append({
                        "type": "function",
                        "function": {
                            "name": exposed_name,
                            "description": str(tool.get("description") or f"{server_name} tool {original_name}")[:1024],
                            "parameters": schema,
                        },
                    })
                self.clients.append(client)
            except Exception as exc:
                client.close()
                self.errors.append(f"{server_name}: {exc}")
        return self

    def call(self, exposed_name, arguments):
        entry = self.tool_map.get(exposed_name)
        if not entry:
            raise McpError(f"Unknown MCP tool: {exposed_name}")
        client, original_name = entry
        return client.call_tool(original_name, arguments if isinstance(arguments, dict) else {})

    def close(self):
        for client in self.clients:
            client.close()
        self.clients = []
        self.tool_map = {}
        self.openai_tools = []

    def __exit__(self, *args):
        self.close()
        return False
