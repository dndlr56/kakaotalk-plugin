---
name: frontend-design
description: >-
  Guidance for distinctive, intentional visual design when building or redesigning
  web UIs, landing pages, dashboards, HTML apps, or interactive visual tools.
  Helps with aesthetic direction, typography (including Korean/CJK), color systems,
  layout, and UX copywriting so results never look like generic AI templates.
  Use whenever the user asks to design, style, polish, or build a visual web
  interface or HTML page (e.g. "웹페이지 만들어줘", "대시보드/UI 디자인해줘",
  "HTML로 깔끔하게 만들어줘", "랜딩페이지 만들어줘", "화면 예쁘게 고쳐줘",
  "build a web UI", "redesign this page", "frontend design"). Do NOT use for
  static printable PDFs (use pdf-make) or backend/logic-only code changes.
---

# Frontend Design

Approach every UI brief as the design lead at a studio hired for a distinct, unmistakable visual identity. Reject templated defaults and make deliberate, opinionated choices about palette, typography, layout, and copy grounded in the subject matter.

## 1. Ground the Design in Subject Matter

If the brief does not clearly state the product, audience, or primary job, propose one concrete direction and confirm before building. Let the domain's real materials, tone, and vernacular drive the aesthetics — a legal study workspace feels fundamentally different from a weekend hobby tracker or a financial dashboard. Use realistic, domain-specific content throughout rather than generic filler.

## 2. Two-Pass Process (Plan → Critique → Build)

Work in two deliberate passes before writing code:
1. **Compact Design Plan:**
   - **Color:** 4–6 named hex tokens with clear roles (surface, ink, muted, primary accent, border/semantic).
   - **Type:** 1–2 deliberately chosen typeface families and their hierarchy roles.
   - **Layout:** Structural concept (1–2 sentences + brief ASCII wireframe) and explicit alignment strategy.
   - **Signature Principle:** The one visual idea that makes this page belong uniquely to this brief.
2. **Anti-Cliché Check:** Review the plan before coding. Current AI-generated designs cluster around default tells — avoid spending free design choices on them unless the brief explicitly asks for them:
   - Warm cream (`#F4F1EA`) + high-contrast serif + terracotta/clay accent (`#D97757`)
   - Near-black background with a single neon acid-green or vermilion accent
   - Hairline-rule broadsheet newspaper grids with zero border-radius everywhere
   - Identical rounded SaaS cards with uniform soft grey shadows and decorative gradient washes
   - Template chrome: tracked-out ALL-CAPS eyebrows above every heading, middle-dot meta strings (`A · B · C`), spaced em-dash labels (`WORD — fragment`), monospace micro-labels, or `→` appended to every button

If any part of the plan feels like a default you would produce for any other brief, revise it first and proceed with the sharpened plan.

## 3. Core Visual & Typography Principles

- **Intentional Hero:** Open with the single most characteristic element of the subject (sharp headline, live interactive control, visual artifact, or clear focal workspace). Skip the generic "big stat + gradient badge" formula unless truly warranted.
- **Typography & Korean/CJK Craft:** Use 1 family or 2 clearly distinct families with purposeful weight, scale, and spacing. Keep body line length under ~80 Latin characters (or ~35–45 Korean characters). For Korean or mixed Korean/English UIs, load refined web fonts (e.g., Pretendard, IBM Plex Sans KR, Noto Serif KR, Gowun Batang — never raw system defaults), use generous line-height (`1.6–1.75`), and apply `word-break: keep-all` to prevent awkward mid-word wraps.
- **Avoid Typographic Tells:** Do not highlight a single random word in a headline with italics/color, avoid ALL-CAPS micro-labels, and skip redundant eyebrow tags above headings.
- **Structure Carries Meaning:** Borders, dividers, and numbering encode real hierarchy — use numbered markers (`01`, `02`, `03`) only for genuine sequences or timelines, never as decoration.
- **Restrained Motion:** Reserve non-user-triggered animation for at most one purposeful entrance or focal reveal. Avoid per-section fade-slide-ups and uniform hover lifts on every card. Prioritize crisp, responsive feedback to direct user actions.
- **Clean CSS Specificity:** Keep selector specificity predictable so utility/section rules do not silently override spacing or layout tokens.

## 4. UX Copywriting

Words are interface navigation, not decoration:
- Write from the user's perspective in plain language (name what users do, not internal system terms).
- Use specific, active verbs on buttons and keep vocabulary consistent across the flow (*"Save changes"* → *"Saved"*, not *"Submit"*).
- Make empty states and error messages direct and actionable — state what happened and what to do next without hollow apologies or filler.

## 5. Restraint & Visual Self-Critique

Spend boldness in **one** memorable place and keep everything around it calm and disciplined (cut one unnecessary decoration before finishing). Meet a silent quality floor: responsive down to mobile, clear keyboard focus, accessible contrast, and `prefers-reduced-motion` support. When an interactive page or app is built and previewable, inspect the rendered UI (e.g. via the `browser` subagent or screenshot) to catch spacing, contrast, or overflow issues directly.
