---
name: doc-coauthoring
description: >-
  Collaborative authoring for substantial documents — reports, essays, research
  memos, legal or academic drafts, proposals, personal statements, plans, or
  technical specs. Use whenever the user wants to co-author, draft, structure,
  or write a serious document from scratch or messy notes (e.g. "같이 써보자",
  "문서 작성 도와줘", "초안 같이 잡아줘", "보고서/에세이/제안서/자소서/메모/기획서 써줘",
  "글 구조 잡고 같이 쓰자", "write a doc", "draft a proposal", "co-author").
  Do NOT use for quick emails, short replies, minor proofreading, translation,
  or pure format export (use pdf-make or kordoc instead).
---

# Doc Co-Authoring

Collaboratively build high-clarity documents in three stages: **Context Gathering**, **Iterative Drafting**, and **Blind Reader Testing**. This prevents generic AI filler ("slop"), captures the user's real intent upfront, and verifies the finished text works for readers with no prior context.

## Kickoff & Pacing

When starting a substantial writing task, briefly propose the 3-stage workflow and recommend a drafting pace based on length and stakes — let the user accept, switch pace, or go freeform:
- **Standard pace (default for 1–3 page memos, essays, reports):** Gather context → agree on outline → confirm key points briefly and draft 1–2 sections at a time → surgical edits → full-doc pass → optional Reader Test.
- **Deep pace (for high-stakes, complex, or long docs — proposals, statements of purpose, legal/academic drafts, specs):** Full section-by-section cycle (targeted questions → brainstormed angles → user curation → draft → surgical edits) → full-doc pass → Reader Test.

Stay procedural and respect user agency: if the user wants to skip a step or speed up, adapt immediately without selling the process.

---

## Stage 1: Context Gathering

Close the gap between what the user knows and what you know before writing prose.

1. **Meta-context (ask concisely; shorthand answers welcome):**
   - Document type and target language/tone
   - Primary audience and what they already know
   - Desired outcome/impact on the reader
   - Required template, length limit, or formatting constraints
2. **Pull existing materials first:** If the user references local files, HWP/PDF/DOCX (`kordoc` / `markitdown`), Google Docs/Drive (`gdocs` / `gdrive`), or web sources, read them before asking follow-up questions.
3. **Info dump:** Invite the user to dump raw background, arguments, constraints, rejected alternatives, or messy notes without worrying about structure.
4. **Gap-closing questions:** Once the initial dump is in, ask **3–7 numbered clarifying questions** targeting missing facts, trade-offs, or logical gaps (not basics already covered). Encourage shorthand replies (e.g., `1: yes, 2: skip, 3: focus on X`).
5. **Transition:** When your questions shift from basic facts to nuances and edge cases, confirm whether the user has anything else to add before moving to Stage 2.

---

## Stage 2: Structure & Iterative Drafting

Build the document cleanly on disk so the conversation stays focused on decisions rather than reprinting walls of text.

### 1. Agree on Outline & Create Scaffold
- Propose a logical section outline (3–6 sections unless a template dictates otherwise) and confirm with the user.
- Create the working Markdown file with headers and brief placeholders (`[TBD]`) using `write_file`:
  - Save in the user's requested path or active workspace; if neither exists, create a markdown artifact (or file in `scratch/` if they want a persistent local file).
  - Always share a clickable `file:///` link after creating or editing the document.
  - Keep Q&A, outlines, and brainstorming lists in chat — never pollute the document file with brainstorming notes.

### 2. Draft Sections (Hardest First)
Start with the section that carries the **most unknowns or core argument** (e.g., core thesis, legal analysis, proposal rationale). Leave introductions, abstracts, and executive summaries for last so they reflect the actual finished text.

- **In Standard pace:** Briefly list the 3–6 key points planned for the next 1–2 sections, get a quick thumbs-up or tweak, then draft them into the file via `edit_file`.
- **In Deep pace (one section at a time):**
  1. Ask 3–5 focused questions on what this section must prove or cover.
  2. Brainstorm 5–12 numbered angles, evidence points, or caveats (including overlooked details from Stage 1).
  3. Let the user curate (`keep 1,4,7`, `cut 3`, `merge 5+6`, or freeform feedback) and check if anything critical is missing.
  4. Draft the section into the file via `edit_file`.

### 3. Surgical Refinement & Voice Learning
- After drafting the first section, invite the user to give **specific revision directives** (e.g., *"cut paragraph 2"*, *"sharper tone"*, *"too abstract here"*) rather than silently rewriting, so you learn their exact voice and density for remaining sections. If they edit the file directly, read the diff and internalize their style preferences.
- Apply every revision via `edit_file` — never reprint the full document in chat.
- If a section goes through 3 minor rounds without substantive change, ask what can be cut without losing meaning, then move on.

### 4. Whole-Document Anti-Slop Pass
Once all sections are drafted, re-read the entire file and report concrete issues before fixing them:
- Cross-section flow, transitions, and logical consistency (no contradictions or repeated points)
- AI filler ("slop"): throat-clearing intros, vague qualifiers, padded lists, or generic conclusions
- Alignment with audience knowledge, length limits, and desired impact

---

## Stage 3: Blind Reader Testing

Verify that the document stands on its own without the author's unwritten mental model.

1. **Predict reader questions:** List 5–8 realistic questions the target audience would ask while reading (or evaluating) this document. Let the user tweak the list if they want.
2. **Run a fresh-context subagent (`research`):** Invoke **one** `research` subagent with *zero* conversation history. Pass **only**:
   - The path to the finished document (instructing it to read the file directly)
   - The intended audience and document purpose (1–2 lines)
   - The 5–8 reader questions to answer strictly from the text
   - Three diagnostic checks: (a) ambiguous or confusing passages, (b) unstated assumptions or missing background, (c) internal contradictions or weak logical leaps
3. **Report & patch gaps:** Summarize where the blind reader answered accurately versus where it hesitated, misread, or flagged missing premises. Fix real gaps via `edit_file` (re-testing if major revisions were made).

---

## Final Handoff

Once Reader Testing passes (or is skipped by user choice):
1. Remind the user to do a final personal read-through — especially factual claims, citations, numbers, and links.
2. Share the final file link. If the user needs a polished PDF export or HWPX conversion, offer to hand off to `pdf-make` or `kordoc`.
