---
name: skill-writer
description: >-
  Create new Antigravity skills, turn a working conversation or repeated workflow
  into a reusable skill, improve or refactor an existing SKILL.md without bloat,
  put an overgrown skill on a diet, or optimize a skill's description for reliable
  triggering. Use whenever the user asks to write, draft, edit, audit, trim, or
  tune a skill, or says "save this workflow as a skill" or "add this rule to my
  skill", even if they do not mention "SKILL.md".
---

# Skill Writer

Create and refine lean, reliable Antigravity skills. Combine iterative testing with strict anti-bloat discipline so skills trigger accurately and stay sharp.

## 1. Locate Scope and Mode

First determine **mode** (new skill, targeted edit, or full diet) and **storage location**:
- **Global (all projects):** `~/.gemini/config/skills/<skill-name>/SKILL.md`
- **Workspace (project-specific, overrides global):** `.agents/skills/<skill-name>/SKILL.md`

Standard folder layout:
```text
<skill-name>/
├── SKILL.md          # Required: frontmatter + core workflow
├── references/       # Optional: deep docs, variant guides, long examples
├── scripts/          # Optional: deterministic helper scripts
└── assets/           # Optional: templates, fonts, static files for output
```

For a **new skill**, capture intent before drafting (if turning the current conversation into a skill, extract answers from the conversation history first and confirm):
1. What task or workflow should this skill handle?
2. What user phrasings or situations should trigger it?
3. What is the expected output format (and any concrete examples)?
4. Global or workspace scope?

## 2. Information Levels (Progressive Disclosure)

Place every piece of information on the lowest level that still reaches the agent before it is needed:

| Level | Holds | Loaded |
| :--- | :--- | :--- |
| `description` | Role/scope + trigger cues (all "when to use" lives here; never summarize internal steps) | Every session |
| `SKILL.md` body | Core steps, key rules, output template, pointers (<200 lines ideal, <500 hard cap) | When triggered |
| `references/` | Edge cases, domain variants, long examples, checklists (behind a `case → file` line) | Only when relevant |
| `scripts/` | Repetitive or deterministic logic (executed without loading full code unless needed) | On execution |
| `assets/` | Output templates and static resources | When producing output |

## 3. Authoring Principles

- **Write skill files in English; localize trigger cues.** Author `SKILL.md`, `references/`, and `scripts/` in English for token efficiency and instruction clarity, while keeping chat explanations in the user's language and including natural target-language (e.g., Korean) trigger phrases in `description`.
- **Make `description` pushy, without summarizing the workflow.** Agents tend to undertrigger skills, so state the skill's role/scope, specific user intents, synonyms, indirect phrasings, and `Do NOT use` boundaries. Never summarize internal steps or phases in `description`, or agents may mimic the summary and skip reading `SKILL.md`.
- **Explain the *why*, not ALL-CAPS commands.** Prefer concise imperative rules paired with a brief reason over heavy-handed `ALWAYS` / `NEVER` blocks. Models generalize much better when they understand the goal behind a rule.
- **Rule, not story.** State each rule under a short label as a positive instruction. Do not narrate past incidents or bugs inside `SKILL.md`.
- **Match the rule form to the failure.** Different failure modes respond to different instruction shapes:

  | Failure mode | Effective form | Avoid |
  | :--- | :--- | :--- |
  | Wrong output shape (bloat, wrong order) | Positive recipe (exact parts and order) | `"Don't X"` lists (often backfire under competing goals) |
  | Missing required element | Required slot inside the output template | Prose reminders near the template |
  | Rule skipped under pressure | Explicit gate/check before proceeding | Soft guidance (`"prefer..."`, `"consider..."`) |
  | Conditional exception | Observable condition (`if X exists, do Y`) | Vague nuance clauses (`"unless it matters"`) |
- **Show, don't over-explain.** A compact output template or 1–2 concrete input→output examples beats a paragraph of prose.
- **Keep safety lines inline.** For risky areas (destructive writes, external sharing/sending, paid actions), keep 2–3 clear guardrails directly in `SKILL.md`.
- **Bundle repeated work.** If test runs repeatedly invent the same helper script or command chain, save it once under `scripts/` and call it from `SKILL.md`.

## 4. Edit Ladder (Modifying an Existing Skill)

Stop at the first step that solves the problem:
1. **Fix it below the skill.** If a script check, validation, or clearer error message solves the issue, fix the script instead of adding prose.
2. **Earn its place.** Only add an instruction if a fresh session would fail without it. Omit general knowledge the model already has.
3. **Edit, don't append.** Update the existing rule covering that concept instead of adding warnings at the bottom. Each idea lives in one place.
4. **Drop it to a lower level.** Move situational guidance into `references/` and leave a one-line pointer in `SKILL.md`.
5. **Generalize from feedback.** Never patch a skill with narrow hacks for a single example; refine the underlying principle so it holds across varied inputs.

## 5. Verify and Iterate

Match test depth to the change so verification stays useful without wasting tokens:
- **Targeted edits or simple skills (lightweight check):** Run 1–2 realistic smoke prompts (or review against recent real usage) to confirm the edit works and introduces no regressions.
- **New complex skills, full diets, or inconsistent triggers (thorough check):**
  1. **Draft 2–3 realistic test prompts** matching how the user actually speaks (concrete details, casual phrasing, edge cases), and confirm them with the user.
  2. **Run fresh tests.** Evaluate in a clean context (or use subagents to compare *with-skill* vs *baseline* — no skill for new skills, previous copy for edits) using the user's everyday model. When tuning a stubborn rule, run 3–5 reps and verify outputs converge on the same shape.
  3. **Inspect both outputs and process.** Check whether outputs meet the user's bar and whether the agent wasted steps or misread any instruction.
  4. **Tune triggering (optional).** If triggering feels inconsistent, test a small set of realistic *should-trigger* and tricky *near-miss should-not-trigger* prompts and refine `description`.
  5. **Repeat** until the user is satisfied or edits stop yielding meaningful gains.

## Look Up the Rest

- Auditing, trimming, or refactoring a large, bloated, or drifted skill → read [references/diet.md](./references/diet.md).
