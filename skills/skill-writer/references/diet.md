# Full Skill Diet

Use this procedure when an existing skill has grown bulky, accumulated contradictory notes, drifted out of sync with its scripts/tools, or consistently wastes tokens.

## 1. Audit Before Cutting

Read the entire skill folder (`SKILL.md`, `references/`, `scripts/`, `assets/`) and report a brief diagnosis to the user before editing:
- **Size by level:** Line counts of `SKILL.md` and each reference file.
- **Bloat candidates:** General knowledge the model already knows, redundant restatements, incident stories, or long examples that belong in `references/`.
- **Drift findings:** Outdated file paths, renamed flags/scripts, dead references, or rules that contradict each other.
- **Proposed moves:** What to delete, what to move to `references/` or `scripts/`, and what to keep inline.

Confirm the plan with the user before making major structural cuts.

## 2. Lock Baseline Cases First

Before trimming, write down 5–10 realistic one-line test tasks covering:
- Every primary mode or workflow branch of the skill.
- Every safety rule or "don't" constraint (to confirm trimming does not break guardrails).
- At least 1–2 tricky edge cases or near-miss trigger queries.

Keep a snapshot or note of the original `SKILL.md` so regressions can be compared directly against the pre-diet version.

## 3. Cut and Re-Level

Apply aggressive simplification without losing behavioral precision:
- **Delete default competence:** Remove advice any capable model follows automatically (e.g., "write clean code", "be thorough", "check for syntax errors").
- **Delete human-only prose:** Move motivation, changelog history, and war stories out of the skill.
- **Collapse lists into principles:** Replace a long list of specific cases with the underlying rule; replace a list of "don'ts" with one clear positive check.
- **Tighten every sentence:** Cut filler words that do not change what the agent actually does.
- **Re-level cleanly:** Keep core workflow + 2–3 safety lines + top cheat-sheet calls in `SKILL.md`. Move deep specs, variant instructions, and long examples into `references/<topic>.md` and link each with one `case → path` line at the end of `SKILL.md`.

## 4. Verify No Regressions

1. Run representative tasks from Step 2 in fresh sessions (or parallel subagents) comparing **before** vs **after** (and **no-skill** where helpful to verify the skill still adds clear value).
2. Confirm three things before finalizing:
   - No previously passing task regressed.
   - No safety guardrail broke.
   - The skill is meaningfully leaner (report before → after line/byte counts and what moved where).
3. If any task regressed, restore only the minimal rule needed (with its *why*) rather than reverting the entire diet.
