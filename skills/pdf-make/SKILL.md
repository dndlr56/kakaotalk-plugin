---
name: pdf-make
description: >-
  Generate clean, publication-quality PDF documents (Korean, English, or mixed)
  from any input (chat text, notes, Markdown, or content extracted from HWP,
  HWPX, DOCX, XLSX, PDF, or web pages) using HTML + local headless Edge/Chrome.
  Use whenever the user asks to create, export, format, or typeset a PDF —
  reports, legal briefs, case summaries, study notes, essays, memos, dashboards,
  or card layouts — even if they only say "PDF로 뽑아줘", "PDF로 정리해줘", or
  "export to PDF". Do not use for non-PDF document drafting or lossless
  format-only conversion of an existing HWP/HWPX file when the user wants the
  original Hancom layout preserved (use kordoc render_document instead).
---

# pdf-make

Typeset clean, offline-rendered PDFs using **HTML + CSS rendered via local headless Edge/Chrome**. A single Chromium print-CSS engine guarantees crisp Korean word-wrapping (`word-break: keep-all`), uniform line rhythm across mixed Korean/English/code text, and clean copy-paste text layers.

## 1. Prepare Input

Any input is supported — extract content first, then typeset fresh:
- **Chat prompt / notes / `.md` / `.txt`**: read directly.
- **`.hwp` / `.hwpx` / `.docx` / `.xlsx` / scanned `.pdf` / images**: extract text and tables first using `kordoc` (`parse_document`) or `markitdown`, then structure the content for PDF output.
- **Deep study notes / paper or lecture summaries**: when summarizing raw sources into a structured study PDF (rather than formatting already-written text), apply the anti-slop synthesis and genre blueprints in `%USERPROFILE%\.gemini\config\skills\library-ingest\references\note-craft.md` first (if `library-ingest` is installed).
- **Boundary with `kordoc`**: if the user wants an existing HWP/HWPX converted to PDF *keeping its original Hancom layout untouched*, use `kordoc`'s `render_document(format="pdf")` instead of this skill.

## 2. Choose Style Preset

Never use Python PDF libraries (`reportlab`, `fpdf`, `weasyprint`, `pdfkit`). Unless the user already specified a preset or style in their request, briefly present the three options below (marking the best fit for the document as recommended) and ask them to pick one before rendering:
- **`Editorial Minimal`:** reports, memos, essays, case notes, study guides, booktabs tables — restrained typography, generous margins, zero visual clutter → read [references/editorial-minimal.md](./references/editorial-minimal.md).
- **`Formal Legal / Academic` (serif variant):** legal briefs, formal opinions, academic papers using 명조체 (`Noto Serif KR`) → included in [references/editorial-minimal.md](./references/editorial-minimal.md).
- **`Modern Study Card`:** 2–3 column comparison cards, hero banners, badge/callout-heavy study sheets, dashboards, SVG diagrams → read [references/study-card.md](./references/study-card.md).

## 3. Core Typography & Print CSS Rules

- **Local system fonts only** — never load external webfonts (`<link>` / `@import`). Offline fonts prevent network failures, keep rendering fast, and preserve clean PDF copy-paste text extraction.
  - Verified local Korean fonts: `Noto Sans KR` (default sans), `Noto Serif KR` (formal/legal serif), `Malgun Gothic` (sans fallback), `HCR Batang` (serif fallback).
- **Exact print colors:** always set `-webkit-print-color-adjust: exact; print-color-adjust: exact;` on `body` so backgrounds and subtle accents print faithfully.
- **Language-aware wrapping:**
  - Korean / mixed documents: set `<html lang="ko">` with `word-break: keep-all; hyphens: manual;` so Korean words never break mid-word.
  - English-only documents: set `<html lang="en">`, omit `word-break: keep-all`, and keep `hyphens: manual;` so copied text has no phantom hyphens.
- **Page & break hygiene:** default to A4 inside `@page { size: A4; ... }`, keep headings attached to following content (`break-after: avoid;`), keep callouts/cards/table rows intact (`break-inside: avoid;` on `.card`, `.callout`, `tr` — never on long `table`s; use `thead { display: table-header-group; }`), set `p { widows: 3; orphans: 3; }`, and cap media at `img, svg { max-width: 100%; height: auto; }`.

## 4. Render Command

Render the HTML file using the bundled helper script:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "%USERPROFILE%\.gemini\config\skills\pdf-make\scripts\html-to-pdf.ps1" -InputHtml "<input.html>" -OutputPdf "<output.pdf>"
```
The helper automatically locates Edge (falling back to Chrome), passes `--no-sandbox` (required inside sandboxed shells), isolates `--user-data-dir`, handles non-ASCII/Korean output paths safely, and cleans up temporary browser artifacts.

## 5. Verify Visually and Clean Up

1. **Inspect the rendered PDF**: open `<output.pdf>` with `read_file` to visually verify every page — check for missing glyphs (`▯`), awkward page breaks, orphaned headings, clipped tables/SVGs, or unintended blank pages.
2. **Fix on defect**: if anything looks cramped, clipped, or poorly paginated, edit the `.html` source, re-render, and re-verify.
3. **Clean up temp files**: delete the intermediate `.html` file after verification succeeds, unless the user asked to keep it.
4. **Report concisely**: reply with the preset used (`Editorial Minimal`, `Formal Legal`, or `Modern Study Card`) and a clickable link to the final PDF path.
