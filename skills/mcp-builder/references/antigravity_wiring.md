# Antigravity & Windows Wiring Guide

How to register, reload, bundle, and hand off custom MCP servers in Antigravity on Windows.

## 1. Standalone vs. Plugin Bundle

| Deployment shape | Config location | When to choose |
| :--- | :--- | :--- |
| **Standalone server** | `%USERPROFILE%\.gemini\config\mcp_config.json` | Single utility server or quick local tool always active across sessions. |
| **Plugin bundle** | `%USERPROFILE%\.gemini\config\plugins\<name>\mcp_config.json` | Server paired with skills, `rules/AGENTS.md`, hooks, or an MCP App UI, or when you want a one-click on/off toggle in **Customizations**. |

Note: If you move an existing standalone server into a plugin later, warn the user that its lifecycle becomes tied to that plugin's enable/disable toggle.

## 2. Plugin Variables & Namespacing

Inside `plugins/<name>/mcp_config.json`, Antigravity expands two path tokens:
- `${PLUGIN_ROOT}`: Absolute path to the plugin directory.
- `${PLUGIN_DATA}`: Persistent per-plugin data directory managed by Antigravity.

Antigravity automatically namespaces every plugin MCP server as **`<plugin>_<server>`** (for example, plugin `tasks` with server key `api` becomes `tasks_api`). Keep the server key inside `plugin/mcp_config.json` short so it does not double-prefix, while still prefixing individual tool names (`tasks_list_items`) to avoid tool-level ambiguity.

## 3. Windows `mcp_config.json` Templates

Use direct Windows executables and forward slashes (or escaped backslashes). Avoid `bash` wrappers on Windows.

**TypeScript / Node.js (`stdio`):**
```json
{
  "mcpServers": {
    "my-service": {
      "command": "node",
      "args": ["C:/Users/<USERNAME>/.gemini/antigravity/scratch/my-service-mcp-server/dist/index.js"],
      "env": {
        "MY_SERVICE_API_KEY": "replace-with-key"
      }
    }
  }
}
```

**Python via `uv` (`stdio`):**
```json
{
  "mcpServers": {
    "my-python-mcp": {
      "command": "uv",
      "args": [
        "--directory",
        "C:/Users/<USERNAME>/.gemini/antigravity/scratch/my_service_mcp",
        "run",
        "server.py"
      ],
      "env": {
        "MY_SERVICE_API_KEY": "replace-with-key"
      }
    }
  }
}
```

**Compiled Go / Rust / C# Native Binary (`stdio`):**
```json
{
  "mcpServers": {
    "my-native-mcp": {
      "command": "${PLUGIN_ROOT}/bin/my-native-mcp.exe",
      "args": ["--data-dir", "${PLUGIN_DATA}"]
    }
  }
}
```

**C# / .NET Project (during development before `dotnet publish`):**
```json
{
  "mcpServers": {
    "my-dotnet-mcp": {
      "command": "dotnet",
      "args": ["run", "--project", "C:/path/to/MyMcpServer.csproj", "--no-build"]
    }
  }
}
```

**Remote Streamable HTTP:**
```json
{
  "mcpServers": {
    "remote-service": {
      "url": "https://mcp.example.com/mcp"
    }
  }
}
```
Antigravity does not support legacy HTTP+SSE (`2024-11-05`). If a third-party server only speaks SSE, bridge it with a `stdio` wrapper such as `npx -y mcp-remote <sse-url>`.

## 4. Reloading MCP Servers on Windows

1. **UI (always works):** Open **Additional Options (...) > MCP Servers** and click **Restart** on the server.
2. **PowerShell RPC (from an Antigravity terminal when localhost is reachable):**
   ```powershell
   $addr = if ($env:ANTIGRAVITY_LS_ADDRESS) { $env:ANTIGRAVITY_LS_ADDRESS } else { 'localhost:5387' }
   $headers = @{}
   if ($env:ANTIGRAVITY_CSRF_TOKEN) { $headers['x-codeium-csrf-token'] = $env:ANTIGRAVITY_CSRF_TOKEN }
   $body = @{ serverName = 'my-service' } | ConvertTo-Json -Compress
   Invoke-RestMethod -Method Post `
     -Uri "http://$addr/exa.language_server_pb.LanguageServerService/RefreshMcpServers" `
     -ContentType 'application/json' -Headers $headers -Body $body
   ```
   For a plugin server, pass `<plugin>_<server>` as `serverName`. If a sandboxed terminal blocks loopback HTTP, tell the user to restart from **MCP Servers** in the UI (or link `[<name>](customization://<dir>)` for plugins).

## 5. Sibling Skill Handoff Map

- **Interactive HTML UI in chat / side pane / sidebar:** Load `mcp-app-development` (uses `ui://` resources + `@modelcontextprotocol/ext-apps`).
- **Plugin creation, inventory, enable/disable links:** Load `plugin` (handles `plugin.json`, `customization://<dir>` links, and `GetAllPlugins`).
- **Customization roots, rules, hooks, `mcp_config.json` basics:** Load `agy-customizations`.
- **Up-to-date SDK signatures:** Call `context7` (`resolve-library-id` -> `query-docs`) before coding.
- **Structured planning, TDD, debugging, final verification:** Follow `superpowers` skills when building non-trivial servers.
