from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from integrations.mcp import (
    McpStdioClient, add_custom_server, discover_servers, remove_custom_server,
    set_server_enabled,
)


def mcp_settings(request):
    if request.method == "POST":
        action = request.POST.get("action", "")
        name = request.POST.get("name", "").strip()
        if action == "toggle" and name:
            enabled = request.POST.get("enabled") == "1"
            set_server_enabled(name, enabled)
            messages.success(request, f"{name} {'enabled' if enabled else 'disabled'} for evidence cross-checks.")
        elif action == "add":
            try:
                add_custom_server(name, request.POST.get("command_json", ""), request.POST.get("env_json", ""), request.POST.get("cwd", ""))
                messages.success(request, f"Custom MCP server '{name}' saved.")
            except ValueError as exc:
                messages.error(request, str(exc))
        elif action == "delete" and name:
            if remove_custom_server(name):
                messages.success(request, f"Custom MCP server '{name}' removed.")
            else:
                messages.error(request, "Custom MCP server not found.")
        elif action == "test" and name:
            server = discover_servers().get(name)
            if not server:
                messages.error(request, "MCP server not found.")
            elif server["type"] != "local":
                messages.error(request, "Only local stdio MCP servers can be tested directly here.")
            else:
                client = McpStdioClient(server, timeout=15)
                try:
                    client.start()
                    tools = client.list_tools()
                    names = ", ".join(str(tool.get("name")) for tool in tools[:12] if isinstance(tool, dict))
                    messages.success(request, f"{name} connected. {len(tools)} tools: {names or '(no tools)'}")
                except Exception as exc:
                    messages.error(request, f"{name} connection failed: {exc}")
                finally:
                    client.close()
        return redirect("opencode:mcp")
    servers = sorted(discover_servers().values(), key=lambda item: item["name"])
    enabled_count = sum(1 for server in servers if server["enabled"])
    return render(request, "opencode/mcp.html", {"servers": servers, "enabled_count": enabled_count})
