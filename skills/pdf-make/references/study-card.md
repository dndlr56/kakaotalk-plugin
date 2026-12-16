# Preset: `Modern Study Card` (HTML + Print CSS)

Best for visually structured PDFs: study cards, 2–3 column comparisons, dashboards, diagrams/SVGs, badge-tagged checklists, and hero-banner sheets. Restrained deep-navy / slate palette (`#0f172a` hero, `#2563eb` accent, crisp white cards).

## 1. Skeleton

```html
<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>문서 제목</title>
<style>
  @page {
    size: A4;
    margin: 16mm 17mm;
    @bottom-center {
      content: counter(page) " / " counter(pages);
      font-family: "Noto Sans KR", "Malgun Gothic", sans-serif;
      font-size: 8.5pt;
      color: #64748b;
    }
  }
  @page :first {
    @bottom-center { content: none; }
  }
  * { box-sizing: border-box; }
  img, svg { max-width: 100%; height: auto; }
  body {
    margin: 0;
    font-family: "Noto Sans KR", "Malgun Gothic", "Segoe UI Emoji", sans-serif;
    font-size: 9.4pt;
    line-height: 1.56;
    color: #1e293b;
    background: #ffffff;
    word-break: keep-all;
    hyphens: manual;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }
  h1, h2, h3, h4 { break-after: avoid; }
  p { margin: 0 0 6pt; widows: 3; orphans: 3; }
  ul, ol { margin: 4pt 0 0; padding-left: 15pt; }
  li { margin-bottom: 3pt; }
  code {
    font-family: "Consolas", "Noto Sans KR", monospace;
    font-size: 0.87em;
    line-height: inherit;
    background: #f1f5f9;
    padding: 0.8pt 3.5pt;
    border-radius: 3pt;
    color: #0f172a;
  }

  .hero {
    background: #0f172a;
    color: #f8fafc;
    padding: 16pt 18pt;
    border-radius: 8pt;
    margin-bottom: 12pt;
    break-inside: avoid;
  }
  .hero .tag { font-size: 7.6pt; letter-spacing: 0.08em; color: #93c5fd; font-weight: 700; margin-bottom: 4pt; }
  .hero h1 { margin: 0 0 5pt; font-size: 17.5pt; line-height: 1.25; }
  .hero .meta { font-size: 8.4pt; color: #cbd5e1; }

  .callout {
    background: #f1f5f9;
    border-left: 3.5pt solid #2563eb;
    padding: 9pt 11pt;
    border-radius: 0 6pt 6pt 0;
    margin-bottom: 11pt;
    break-inside: avoid;
  }
  .callout.warn { background: #fef2f2; border-left-color: #dc2626; }
  .callout-title { font-size: 9pt; font-weight: 700; color: #1d4ed8; margin-bottom: 2.5pt; }
  .callout.warn .callout-title { color: #b91c1c; }

  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 9pt; margin-bottom: 10pt; break-inside: avoid; }
  .grid-3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 8pt; margin-bottom: 10pt; break-inside: avoid; }
  .card { border: 0.8pt solid #cbd5e1; border-radius: 6pt; padding: 9pt 11pt; background: #fff; break-inside: avoid; }
  .card.accent { border-top: 2.5pt solid #2563eb; }
  .card.navy { border-top: 2.5pt solid #0f172a; }
  .card.warn { border-top: 2.5pt solid #dc2626; }
  .card h3 { margin: 0 0 4pt; font-size: 9.8pt; color: #0f172a; }

  h2 { font-size: 11.2pt; font-weight: 700; color: #0f172a; margin: 13pt 0 7pt; padding-bottom: 3pt; border-bottom: 1pt solid #e2e8f0; }

  table { width: 100%; border-collapse: collapse; font-size: 9pt; margin-bottom: 11pt; }
  thead { display: table-header-group; }
  tr { break-inside: avoid; }
  th { background: #f8fafc; color: #0f172a; font-weight: 700; text-align: left; padding: 5.5pt 8pt; border-top: 1.2pt solid #0f172a; border-bottom: 0.8pt solid #94a3b8; }
  td { padding: 5.5pt 8pt; border-bottom: 0.5pt solid #e2e8f0; vertical-align: top; }

  .pill { display: inline-block; font-size: 7.6pt; font-weight: 700; padding: 1.2pt 5.5pt; border-radius: 999pt; background: #dbeafe; color: #1e40af; margin-right: 2pt; }
  .pill.red { background: #fee2e2; color: #991b1b; }
  .pill.slate { background: #e2e8f0; color: #334155; }
</style>
</head>
<body>
  <!-- Build sections using .hero, .callout, .grid-2/.grid-3 > .card, h2, table, .pill -->
</body>
</html>
```

## 2. Print CSS Extras

- **Landscape pages for wide charts/tables:**
  ```css
  @page wide { size: A4 landscape; margin: 15mm; }
  .page-wide { page: wide; }
  ```
  Avoid `min-height` or `display: flex` vertical centering on `.page-wide` — Chromium can insert an extra blank landscape page.
- **Optional diagonal watermark:**
  ```css
  .watermark {
    position: fixed; top: 50%; left: 50%;
    transform: translate(-50%, -50%) rotate(-30deg);
    font-size: 110pt; font-weight: 700; color: rgba(200, 0, 0, 0.06);
    pointer-events: none; z-index: 9999; white-space: nowrap;
  }
  ```
