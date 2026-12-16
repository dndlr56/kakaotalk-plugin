---
name: mcp-builder
description: >-
  Design, architect, implement, refactor, debug, and wire custom MCP (Model
  Context Protocol) servers in the best-fit language (TypeScript, Python, C#,
  Go, Rust, Kotlin, etc.) for Antigravity or GitHub distribution. Use whenever
  the user asks to create, build, extend, or fix a custom MCP server or expose
  an external API, workflow, or local app as MCP tools (e.g., "MCP 만들어줘",
  "MCP 서버 개발", "외부 API 연동 툴 만들어줘", "로컬 앱 제어하는 MCP",
  "MCP 서버에 기능 추가해줘", "build an MCP server", "add tools to my MCP
  server"). Do NOT use for merely registering an existing third-party server in
  mcp_config.json (use agy-customizations), building an interactive HTML UI
  iframe for a tool (use mcp-app-development), or packaging/toggling plugin
  bundles alone (use plugin).
---

# MCP Builder

Build reliable, Antigravity-ready MCP servers in the language that best fits the job, verify them over the wire, and wire them cleanly into Antigravity or a publishable repo.

## 1. Fit Check & Clarify

Before writing code, verify that an MCP server is the right abstraction:
- **MCP vs. CLI + Skill gate:** MCP pays off when the agent needs typed multi-tool schemas, persistent connections/caches, OAuth or remote HTTP serving, an interactive MCP App UI, or cross-client/GitHub distribution. If a single thin local CLI wrapper plus a `SKILL.md` would do the same job with far less context overhead, point out that trade-off and confirm before proceeding.
- **Clarify only what is missing:**
  1. **Target & workflows:** Which service, local app, or workflow should Antigravity operate, and what end-to-end tasks matter most?
  2. **Safety boundaries:** Read-only, or also write/send/delete (requiring dry-run, draft, or two-step confirmation)?
  3. **Credentials & distribution:** Where do keys/tokens come from, and is this for local Antigravity (`mcp_config.json`), a toggleable plugin bundle, or a public GitHub repo?
  4. **Interactive UI:** Does any tool need a visual UI panel? (If yes, pair with the built-in `mcp-app-development` skill.)
- **Sibling skill orchestration:** Pair multi-tool or complex builds with `superpowers` (planning, TDD, systematic debugging, verification) without duplicating its steps; hand off UI iframe work to `mcp-app-development` and bundle packaging/lifecycle to `plugin`.

## 2. Select Stack & Fetch Live SDK Docs

Check which runtimes are installed (`node`, `python`, `uv`, `dotnet`, `go`, `rustc`, `java`) before committing to a stack. If the best-fit toolchain is missing, offer the strongest installed alternative or ask before installing.

| Language & SDK | Best fit |
| :--- | :--- |
| **TypeScript** (`@modelcontextprotocol/server` v2 + Zod 4) | Default for web/REST/GraphQL APIs, OAuth, remote Streamable HTTP, and servers paired with an MCP App UI (`@modelcontextprotocol/ext-apps`). On existing `@modelcontextprotocol/sdk` v1 repos, keep v1 unless asked to migrate (`npx @modelcontextprotocol/codemod@latest v1-to-v2 .`); never mix v1 and v2 imports. |
| **Python** (`mcp` / `FastMCP` + Pydantic v2 via `uv`) | Data, finance, document, or AI pipelines, Python-native libraries, rapid local prototyping, and lightweight scripting. |
| **C#** (.NET official MCP SDK) | Deep Windows-native automation (WinRT, UI Automation, Office/Excel COM, Windows OS APIs). |
| **Go** (official MCP Go SDK) | Zero-dependency single-binary distribution, fast startup, and low-memory CLI/infrastructure tools. |
| **Kotlin / Java** (official MCP SDK) | Android, Gradle, or JVM-native tooling integrations. |
| **Rust** (official `rmcp` SDK) | High-throughput local indexing, binary/file parsing, or native single-binary tools. |

- **Transport:** Use `stdio` for local Antigravity servers (default) and stateless `Streamable HTTP` for remote or multi-client servers. Antigravity does not support legacy HTTP+SSE.
- **Live SDK Lookup Gate:** Static code snippets rot quickly. Before writing SDK code, look up the current official SDK API via `context7` MCP (`resolve-library-id` -> `query-docs`) so signatures, imports, and lifespan/transport helpers match the installed version. If `context7` lacks coverage for a language SDK, fetch the official repository docs (`https://ts.sdk.modelcontextprotocol.io/v2/llms.txt`, `https://modelcontextprotocol.io/sitemap.xml`, or `https://github.com/modelcontextprotocol`).

## 3. Protocol & Safety Invariants

Read [references/protocol_and_security.md](./references/protocol_and_security.md) before designing tools. Every server must preserve these invariants:
- **Prefixed `snake_case` names:** Name tools `{service}_{action}_{resource}` so tools never collide across servers.
- **Strict schemas & annotations:** Give every argument a typed schema with constraints and descriptions; set `readOnlyHint`, `destructiveHint`, `idempotentHint`, and `openWorldHint` accurately; add `outputSchema`/`structuredContent` when returning structured JSON.
- **Context protection:** Support filtering and pagination (`limit`, `has_more`, `next_offset`/`next_cursor`) and trim item lists rather than truncating raw JSON so responses never flood agent context.
- **Actionable tool errors:** Catch expected failures and return `isError: true` with a concise message stating what failed and what to try next.
- **`stdio` stdout hygiene:** `stdout` carries JSON-RPC frames exclusively; one stray `print` or `console.log` corrupts the stream. Send all logs to `stderr`.
- **Security:** Read secrets from `env` only (fail fast if missing), canonicalize filesystem paths against a root, pass process args as arrays instead of shell strings, and guard destructive or external-send actions with dry-run, draft, or confirmation steps.

## 4. Verify Before Wiring (Required Gate)

Do not register or hand back an unverified server. Always run:
1. **Compile / typecheck / tests:** Run the stack's build, typechecker, and unit tests.
2. **Protocol smoke test (stdio):** Run the bundled zero-dependency verifier to prove `initialize` -> `tools/list` -> safe read-only `tools/call` succeeds with clean `stdout`:
   ```powershell
   node "%USERPROFILE%\.gemini\config\skills\mcp-builder\scripts\smoke_stdio.mjs" --call <readonly_tool> --args '{\"key\":\"val\"}' -- <command> <args...>
   ```
   (In Windows PowerShell 5.1, escape inner quotes as `\"` inside `--args`.)
   For Streamable HTTP servers, start locally on `127.0.0.1` and probe `initialize`, `tools/list`, and a read-only `tools/call` over HTTP.
3. **Negative input check:** Verify invalid arguments return a clean `isError: true` (or `--expect-error` in `smoke_stdio.mjs`) without crashing the server.

## 5. Wire into Antigravity & Ship

Read [references/antigravity_wiring.md](./references/antigravity_wiring.md) when configuring or packaging:
- **Project location:** Use the active workspace if relevant; otherwise create `%USERPROFILE%\.gemini\antigravity\scratch\<service>-mcp-server\` for standalone/GitHub projects, or `%USERPROFILE%\.gemini\config\plugins\<name>\` when bundling with skills, rules, or an MCP App UI.
- **Registration & reload:** Wire into `~/.gemini/config/mcp_config.json` (or `<plugin>/mcp_config.json` with `${PLUGIN_ROOT}` / `${PLUGIN_DATA}`) using explicit Windows paths/executables, then reload via **Additional Options (...) > MCP Servers** or the `RefreshMcpServers` RPC.
- **Hand-off:** Summarize the created tools, project paths, where to set `env` secrets, verification results, and 2–3 natural prompts the user can try immediately.

## Look Up the Rest

- Tool design, pagination, error channels, security, and GitHub release checklist -> [references/protocol_and_security.md](./references/protocol_and_security.md)
- Antigravity `mcp_config.json`, Windows/PowerShell reload, plugin namespacing, and sibling skill handoffs -> [references/antigravity_wiring.md](./references/antigravity_wiring.md)
- Language-agnostic JSON-RPC stdio smoke tester -> [scripts/smoke_stdio.mjs](./scripts/smoke_stdio.mjs)
