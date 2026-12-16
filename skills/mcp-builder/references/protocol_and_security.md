# MCP Protocol, Security & Release Guide

Language-agnostic rules for designing reliable MCP tools and preparing servers for local or GitHub distribution.

## 1. Naming & Workflow Design

- **Server / package name:** `{service}-mcp-server` (kebab-case for TS/Go/Rust/C# packages) or `{service}_mcp` (snake_case for Python modules). Avoid version numbers in the package name.
- **Tool names:** Use `snake_case` with a consistent service prefix (`{service}_{action}_{resource}`, e.g. `gh_list_issues`, `notion_create_page`).
- **Design for agent workflows, not 1:1 REST mirrors:** Combine multi-step lookups (e.g., resolve name -> ID -> fetch details) when an agent would otherwise waste turns chaining raw endpoints. Keep each tool focused and single-purpose.
- **Descriptions:** State what the tool does, what it returns, when to choose a sibling tool instead, and 1–2 concise argument examples.

## 2. Tool Annotations

Set all four hints on every tool so clients know whether auto-approval or confirmation applies:

| Annotation | Set `true` when the tool... |
| :--- | :--- |
| `readOnlyHint` | Reads state without modifying anything. |
| `destructiveHint` | Deletes, overwrites, or triggers irreversible side effects (default is `true` in MCP if omitted; explicitly set `false` on safe tools). |
| `idempotentHint` | Produces no extra effect when called repeatedly with identical arguments. |
| `openWorldHint` | Interacts with external networks, third-party APIs, or open-ended systems. |

Annotations are hints for UX/approval, never security enforcement. Enforce authorization and validation in server code.

## 3. Schemas, Outputs & Context Protection

- **Strict input validation:** Use strict object schemas (`z.strictObject` in Zod 4, `ConfigDict(extra="forbid")` in Pydantic v2, or equivalent) with min/max bounds and field descriptions on every parameter.
- **Dual format when useful:** For human-facing inspection tools, offer `response_format` (`"markdown"` default for compact readability, `"json"` for structured processing).
- **`structuredContent` & `outputSchema`:** When returning `structuredContent`, also serialize the JSON in `content` as a `text` block for backward compatibility. Only declare `outputSchema` on tools that always return matching JSON, because schema mismatches fail the call.
- **Pagination:** List/search tools should accept `limit` (sensible default like `20`, bounded max) and `offset` or `cursor`, returning `total_count` (if known), `count`, `has_more`, and `next_offset`/`next_cursor`.
- **Character budget:** Cap serialized output (e.g. `25_000` chars). Shrink the item array before serializing rather than slicing mid-JSON, and set `next_offset`/`next_cursor` to the first omitted item.

## 4. Two Error Channels

- **Tool errors (`isError: true`):** Returned inside `CallToolResult` so the model reads them and self-corrects. Include what failed and a concrete next step (e.g., `"404: Project 'foo' not found. Call jira_list_projects to get valid keys."`). Never leak stack traces, tokens, or raw internal paths.
- **Protocol errors (JSON-RPC error):** Used for transport/framework failures or `resources/read` and `prompts/get` errors where `isError` does not exist.

## 5. Security Hardening

- **Secrets:** Read API keys/tokens strictly from environment variables (injected via `mcp_config.json` `env`). Fail fast at startup with a clear `stderr` error naming the missing variable. Never read `.env` silently from arbitrary working directories in production unless documented.
- **Filesystem containment:** Resolve paths to their real canonical target (`fs.realpath` / `Path.resolve()`) and verify the resolved path stays inside the allowed root before reading or writing.
- **Command execution:** Pass arguments as an array with shell disabled (`shell: false`). Never interpolate user/model input into a shell string.
- **HTTP transport hardening:** Bind local Streamable HTTP servers to `127.0.0.1` (never `0.0.0.0` locally), validate `Host` and `Origin` headers to block DNS rebinding, and enforce Bearer/OAuth 2.1 validation (including `expectedResource` / audience check) if exposed beyond localhost.
- **Mutation guardrails:** For external sends, purchases, or deletes, provide a `dry_run` / `preview` / `draft` mode or require an explicit two-step confirmation token.

## 6. GitHub Release Checklist

When the server is meant for a GitHub repository:
- [ ] `README.md` with prerequisites, build/run commands, `mcp_config.json` copy-paste snippet, required env vars, and tool list.
- [ ] `.env.example` listing variable names with dummy placeholders (no real secrets).
- [ ] `.gitignore` excluding `.env`, secret files, build outputs (`dist/`, `bin/`, `obj/`, `target/`), local databases, and `.venv`/`node_modules`.
- [ ] Lockfile committed (`package-lock.json`, `uv.lock`, `go.sum`, `Cargo.lock`) for reproducible installs.
- [ ] Smoke test script/command documented so contributors can verify changes over `stdio`.
