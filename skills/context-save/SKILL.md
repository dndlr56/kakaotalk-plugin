---
name: context-save
description: >-
  Save, list, restore, and archive working context checkpoints across chat
  sessions so work can resume seamlessly in a new conversation without losing
  decisions, rationale, or next steps. Use whenever the user asks to save
  context, create a checkpoint, wrap up for today, resume where they left off,
  load a previous session, list saved checkpoints, or archive finished work
  (e.g. "맥락 저장해줘", "체크포인트 저장", "여기까지 정리해놔", "저번에 하던 거 불러와줘",
  "저번 거 이어서 하자", "어디까지 했지", "저장된 목록 보여줘", "체크포인트 정리해줘").
  Do NOT use for in-session history compression (`/compact`) or resuming an
  earlier topic within the current conversation.
---

# Context Save & Restore

Persist working state to disk so any future conversation can pick up cleanly without repeating work or re-litigating decisions.

## Storage & Rules

- **Root folder:** `%USERPROFILE%\.gemini\antigravity\scratch\checkpoints\`
- **Index file:** `%USERPROFILE%\.gemini\antigravity\scratch\checkpoints\INDEX.md` (tracks **active** checkpoints only, newest first)
- **Active files:** `%USERPROFILE%\.gemini\antigravity\scratch\checkpoints\YYYYMMDD-HHMMSS-<slug>.md`
- **Archive folder:** `%USERPROFILE%\.gemini\antigravity\scratch\checkpoints\archive\` (holds completed or superseded checkpoints)
- **Read/write boundary:** Only read workspace state and read/write files inside the checkpoints directory. Never edit project files or implement tasks during save, list, restore, or archive.
- **Language:** Write checkpoint content in the user's conversation language (default Korean). Keep YAML keys in English and filenames in ASCII kebab-case (`YYYYMMDD-HHMMSS-<short-slug>.md`) for reliable Windows/PowerShell handling.
- **No silent deletion:** Never permanently delete checkpoint files unless the user explicitly asks to delete them and confirms. Archiving is the default cleanup action.
- **Sandbox-safe archiving:** Move archived files into `archive\` via `Move-Item`; if shell access to the checkpoints folder is blocked from another workspace's sandbox, fall back to setting `status: archived` in the file's YAML frontmatter and removing its row from `INDEX.md`.

## Detect Mode

Route from the user's intent:
- **Save** — save current progress, wrap up, create a checkpoint (optional title/topic).
- **Restore** — resume previous work, load a checkpoint, "where was I?" (optional keyword, topic, or index number).
- **List** — show saved checkpoints (active by default; mention archive count if present).
- **Archive / Clean** — mark a topic done, tidy old checkpoints, or explicitly delete when requested.

---

## 1. Save Flow

1. **Identify topic & check for duplicates:** Infer a concise `title` and stable `topic` key (kebab-case, e.g. `q3-report` or `website-redesign`) from the user's input or conversation. Read `INDEX.md` (if it exists) to check whether an active checkpoint already exists for the same `topic` and `project`.
2. **Gather factual state:**
   - Record current local timestamp (`YYYY-MM-DD HH:MM`), active workspace path (or `none`), and important referenced/created file paths (`key_files`).
   - **Git repos only:** If an active workspace is a Git repository, run a single read-only command to capture branch, short `HEAD` SHA, and `git status --short`. Skip Git checks entirely outside a Git repo.
3. **Write the checkpoint file** using this template:

```markdown
---
title: "<Concise human-readable title>"
topic: "<stable-topic-slug>"
project: "<workspace path or none>"
saved_at: "YYYY-MM-DD HH:MM"
status: active
git_branch: "<optional: omit if not a git repo>"
git_head: "<optional: short SHA, omit if not a git repo>"
key_files:
  - "<optional: absolute paths of key files created or referenced>"
---

# <Title>

## Goal
1–2 sentences stating what this effort is aiming to accomplish.

## Current State & Done
- Concrete completed items with file paths or outcomes.

## Key Decisions & Rationale
- **Decision:** What was chosen — *why*, and what alternative was rejected (prevents re-litigating in future sessions).

## Next Steps
1. Actionable next steps whose preconditions, files, or facts were directly verified in this session.

## Verify First
- Items relying on assumptions, unverified paths/tools, failed runs, or external state that the next session must inspect read-only before acting. (Omit section if none.)

## Key References
- `path/or/url` — 1-line note on why it matters.
```

4. **Update `INDEX.md` & supersede old active copy:**
   - Ensure `INDEX.md` has a Markdown table: `| # | Saved | Topic | Project | Title | File | Summary |` (newest row at top).
   - If an older **active** checkpoint had the exact same `topic` and `project`, archive that older file (per the sandbox-safe archiving rule above, keeping history intact) and replace its row in `INDEX.md` with the new one.
5. **Confirm:** Reply concisely with a clickable link to the saved file, a 2–3 bullet recap of what was captured, and note if a previous checkpoint on the same topic was archived.

---

## 2. Restore Flow

1. **Locate candidates:** Read `INDEX.md`. If `INDEX.md` is missing or looks stale, list `*.md` files in the checkpoints root via PowerShell (`Get-ChildItem`) sorted descending by filename (`YYYYMMDD-HHMMSS` prefix, never filesystem mtime); if shell listing is blocked from another workspace's sandbox, inform the user instead of bypassing sandbox. Check `archive\` only if the user explicitly asks for archived/completed work or no active checkpoint matches.
2. **Select without silent guessing:**
   - If the user named a keyword, topic, or index number → match that checkpoint directly.
   - Else if an active workspace is open → filter first to active checkpoints matching that workspace path (keep others as fallback).
   - If **exactly one** candidate matches → load it.
   - If **multiple active checkpoints with different topics** exist (common when no workspace is open) → display the numbered active list and ask which one to load, marking the newest as `(Recommended)`. Wait for the user's choice before loading.
3. **Drift check (read-only, only when relevant):** After reading the chosen checkpoint file:
   - If `git_head` is recorded and the repo is accessible, compare against current `HEAD`. If commits landed or diverged since `saved_at`, warn the user and treat **all** `Next Steps` as `Verify First`.
   - For `key_files`, check existence and modification time against `saved_at` when files may have changed externally (e.g., older checkpoint, active codebase, or before editing them); skip redundant checks when resuming a recent non-code session just to review context.
4. **Present resume brief:** Summarize cleanly:
   - Header: Title, Saved time, Project, Status, and any **Drift Warnings** up front.
   - **Goal & Key Decisions** (short bullets)
   - **Next Steps** vs **Verify First** (keep the distinction clear so unverified assumptions are checked before acting)
   - **Key References** (clickable `file:///` links)
5. **Continue naturally:** If the user included a specific question or instruction alongside the restore request, answer or act on it right after the brief. Otherwise, ask whether to start on the first next step (verifying read-only first if under `Verify First`), show the full checkpoint file, or keep the context loaded.

---

## 3. List & Archive Flow

- **List:** Read `INDEX.md` and present active checkpoints in a clean numbered table, plus the count of archived checkpoints if `archive\` exists. If there are more than 10 active checkpoints or any older than 30 days, gently offer to archive stale ones.
- **Archive:** Archive the specified checkpoint file(s) using the sandbox-safe archiving rule above, remove their rows from `INDEX.md`, and report what was archived.
- **Delete (explicit request only):** Confirm the exact filename(s) with the user first, then remove the file(s) and update `INDEX.md`.
