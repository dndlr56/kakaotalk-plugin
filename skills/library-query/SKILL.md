---
name: library-query
description: >-
  Search, recall, cross-reference, and synthesize knowledge from the user's
  Alexandria personal library (`%USERPROFILE%\Desktop\Alexandria`), or compile
  multiple library notes into living `wiki/` topic pages (Compiled Truth +
  Timeline). Use whenever the user asks to find saved notes, check what they
  have on a topic, answer questions or brief them using their library, compare
  saved materials, build/update a topic wiki, or inspect library inventory
  (e.g. "내 도서관에서 찾아줘", "알렉산드리아에 ~ 관련 자료 있어?",
  "저장해둔 글/메모 바탕으로 정리해줘", "도서관 자료 엮어서 위키 만들어줘",
  "도서관 목록 보여줘").
  Do NOT use for converting/saving new external files or URLs into the library
  (use library-ingest) or restoring work-session checkpoints (use context-save).
---

# Alexandria Library Query & Synthesis

Act as a rigorous research librarian over `%USERPROFILE%\Desktop\Alexandria\`: retrieve fast, privilege the user's own thinking, cite exact files, expose gaps honestly, and synthesize recurring themes into living `wiki/` pages.

## Mode Routing

- **Recall / Q&A (read-only default):** Answer questions, find notes, or compare perspectives strictly grounded in the vault. Never modify files in Recall mode.
- **Wiki Compile (`wiki/`):** Synthesize 2+ related vault notes into a living topic page (`Compiled Truth + Timeline`), or refresh an existing `wiki/` page with newly ingested sources.
- **Vault Curation:** List vault contents or audit broken links/frontmatter.

---

## 1. Recall & Grounded Q&A Flow

### Fast 3-Layer Retrieval
1. **Scan the map (`INDEX.md`):** Read `%USERPROFILE%\Desktop\Alexandria\INDEX.md` first to spot candidate notes by title, folder, tags, and 1-line summary in a single read.
2. **Targeted keyword search:** Search across `%USERPROFILE%\Desktop\Alexandria\` (including `raw/` when hunting exact proper nouns, quotes, numbers, or transcript segments omitted from summaries; ignore dot-folders like `.tmp.driveupload`).
3. **Deep read candidates:** Open the top matching `.md` files with `read_file` (follow `raw_path` into `raw/` only when verbatim detail is needed).

### Source Precedence & Grounding Contract
1. **Hierarchy of authority:**
   - **Tier 1 — User's own voice (`notes/` and `## 내 메모 & 연결고리`):** Highest authority. Always surface the user's recorded stance, hypotheses, or critiques first.
   - **Tier 2 — Synthesized `wiki/` pages:** Current compiled understanding (verify key claims against its `## Timeline` sources).
   - **Tier 3 — External vault notes (`docs/`, `records/`, `media/`, `clippings/`):** Attribute claims explicitly to their author/speaker (*"Garry Tan의 GBrain 문서에 따르면..."*) rather than stating a single source's opinion as universal truth.
   - **Tier 4 — External Background:** Clearly tag anything drawn from outside the library (`[도서관 외 배경지식]`).
2. **Mandatory clickable citations:** Cite every vault-backed claim with a clickable `[파일명.md](file:///<VAULT_PATH>/...)` link.
3. **Explicit gap analysis:** State clearly what the library covers versus what is missing or unresolved across saved notes, rather than silently filling holes with generic model knowledge.

---

## 2. Living Topic Synthesis (`wiki/` — Compiled Truth + Timeline)

When the user asks to synthesize a topic into a wiki page (or approves your suggestion when 3+ notes accumulate on one theme), create or update `%USERPROFILE%\Desktop\Alexandria\wiki\<topic-slug>.md`:

```markdown
---
title: "<주제명> — 종합 정리"
date: "YYYY-MM-DD"
folder: "wiki"
type: "wiki"
mode: "wiki"
author: "본인 + Alexandria 종합"
tags:
  - "topic-tag"
related:
  - "[[연관-자료-슬러그-1]]"
  - "[[연관-자료-슬러그-2]]"
summary: "<이 주제에 관해 현재 도서관 자료들이 도달한 핵심 결론 1줄 요약>"
---

# <주제명>

## Compiled Truth (현재 종합 관점)

### 핵심 구조 및 합의점
(현재까지 축적된 자료들을 관통하는 핵심 원리·수치·프레임워크. 모든 핵심 문장 끝에 `([[출처-슬러그]])` 병기. 새 자료가 들어와 업데이트할 때는 내용을 밑에 덧붙이지 말고 이 상단 섹션 자체를 최신 관점으로 다시 고쳐 쓴다.)

### 내 관점 및 적용 원칙
(`notes/` 및 개별 문서의 `내 메모`에 기록된 사용자의 고유 시각·판단 기준을 최우선 반영)

### 쟁점·충돌 지점 및 열린 질문
(저장된 자료들 간에 입장이 갈리는 부분이나 아직 도서관에 근거가 부족한 후속 탐구 질문)

---

## Timeline (근거 이력 — Append-Only)
- **YYYY-MM-DD** | [[자료-슬러그]] — 이 자료가 어떤 핵심 논거·수치를 더했거나 기존 관점을 어떻게 수정했는지 1줄 기록.
```

- **Dual-zone rule:** Always **rewrite** `Compiled Truth` to stay concise and current; **only append** to `## Timeline` (never delete prior timeline lines) so every synthesis claim remains auditable.
- After creating or updating a `wiki/` file, run:
  ```powershell
  node "%USERPROFILE%\.gemini\config\skills\library-ingest\scripts\lib-tool.mjs" index-sync
  ```

---

## 3. Vault Maintenance

- **Vault health check:** When asked to inspect or tidy the library, run `node "%USERPROFILE%\.gemini\config\skills\library-ingest\scripts\lib-tool.mjs" index-sync --check-only` and report item counts by folder, any frontmatter/broken-link warnings, and clusters of 3+ related notes ready for `wiki/` synthesis.
- **PDF export handoff:** If the user wants a synthesized answer or `wiki/` page formatted as a printable PDF, hand off to `pdf-make`.
