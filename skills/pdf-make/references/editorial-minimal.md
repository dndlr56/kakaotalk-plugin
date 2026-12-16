# Preset: `Editorial Minimal` & `Formal Legal / Academic` (HTML + Print CSS)

Best for reports, case summaries, study notes, memos, and essays. Generous margins, clean typographic hierarchy, booktabs tables (horizontal rules only), crisp Korean `word-break: keep-all`, and restrained monochrome ink accents.

## 1. Default Skeleton: `Editorial Minimal` (Sans-Serif)

```html
<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>문서 제목</title>
<style>
  @page {
    size: A4;
    margin: 22mm 23mm 21mm 23mm;
    @top-left {
      content: "CATEGORY";
      font-family: "Noto Sans KR", "Malgun Gothic", sans-serif;
      font-size: 8pt;
      letter-spacing: 0.06em;
      color: #71717a;
    }
    @top-right {
      content: "문서 제목";
      font-family: "Noto Sans KR", "Malgun Gothic", sans-serif;
      font-size: 8pt;
      color: #71717a;
    }
    @bottom-center {
      content: counter(page) " / " counter(pages);
      font-family: "Noto Sans KR", "Malgun Gothic", sans-serif;
      font-size: 8.5pt;
      color: #71717a;
    }
  }
  @page :first {
    @top-left { content: none; }
    @top-right { content: none; }
  }

  * { box-sizing: border-box; }
  img, svg { max-width: 100%; height: auto; }

  body {
    margin: 0;
    font-family: "Noto Sans KR", "Malgun Gothic", "Segoe UI Emoji", sans-serif;
    font-size: 9.8pt;
    line-height: 1.68;
    color: #18181b;
    background: #ffffff;
    word-break: keep-all;
    hyphens: manual;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }

  /* Editorial header */
  .doc-header { margin-bottom: 14pt; padding-bottom: 10pt; border-bottom: 1.2pt solid #18181b; break-inside: avoid; }
  .doc-kicker { font-size: 8pt; letter-spacing: 0.1em; color: #71717a; font-weight: 600; margin-bottom: 4pt; }
  .doc-title { margin: 0 0 5pt; font-size: 19.5pt; font-weight: 700; line-height: 1.25; color: #09090b; }
  .doc-meta { font-size: 8.8pt; color: #52525b; }

  /* Headings */
  h2 {
    margin: 18pt 0 8pt;
    padding-bottom: 3.5pt;
    font-size: 12pt;
    font-weight: 700;
    line-height: 1.35;
    color: #09090b;
    border-bottom: 0.6pt solid #d4d4d8;
    break-after: avoid;
  }
  h3 {
    margin: 13pt 0 5pt;
    font-size: 10.2pt;
    font-weight: 700;
    line-height: 1.4;
    color: #27272a;
    break-after: avoid;
  }

  /* Body rhythm */
  p { margin: 0 0 8.5pt; widows: 3; orphans: 3; }
  ul, ol { margin: 3pt 0 9.5pt; padding-left: 16pt; }
  li { margin-bottom: 4.5pt; }
  li > ul, li > ol { margin-top: 3.5pt; margin-bottom: 3pt; }

  code {
    font-family: "Consolas", "Noto Sans KR", monospace;
    font-size: 0.87em;
    line-height: inherit;
    background: #f4f4f5;
    color: #18181b;
    padding: 0.6pt 3.5pt;
    border-radius: 2.5pt;
  }

  /* Left-accent editorial callout */
  .callout {
    margin: 10pt 0 13pt;
    padding: 6pt 10pt 6pt 11pt;
    border-left: 2pt solid #18181b;
    background: #fafafa;
    break-inside: avoid;
  }
  .callout-title { font-weight: 700; font-size: 9.4pt; color: #09090b; margin-bottom: 2.5pt; }
  .callout p:last-child { margin-bottom: 0; }

  /* Booktabs table (horizontal rules only) */
  table { width: 100%; border-collapse: collapse; font-size: 9.2pt; line-height: 1.58; margin: 8pt 0 12pt; }
  thead { display: table-header-group; }
  tr { break-inside: avoid; }
  th {
    text-align: left;
    font-weight: 700;
    color: #09090b;
    padding: 6pt 7pt;
    border-top: 1pt solid #18181b;
    border-bottom: 0.8pt solid #18181b;
    background: transparent;
  }
  td {
    padding: 6pt 7pt;
    border-bottom: 0.45pt solid #d4d4d8;
    vertical-align: top;
  }
  tbody tr:last-child td { border-bottom: 0.8pt solid #18181b; }
</style>
</head>
<body>
  <header class="doc-header">
    <div class="doc-kicker">CATEGORY · SUBTITLE</div>
    <h1 class="doc-title">문서 제목</h1>
    <div class="doc-meta">작성일: YYYY. MM. DD. &nbsp;|&nbsp; 작성자 / 과목</div>
  </header>
  <!-- Body sections using .callout, h2, h3, p, ul, ol, table -->
</body>
</html>
```

## 2. Optional Variants

### Formal Legal / Academic Serif Variant (`명조체`)
Use when the user requests a formal legal brief, opinion, or academic paper look. Add after the base `body` styles:
```css
body {
  font-family: "Noto Serif KR", "HCR Batang", "Batang", serif;
  font-size: 10.2pt;
  line-height: 1.78;
}
p { text-align: justify; text-indent: 1em; }
.callout p, td p, li p { text-indent: 0; text-align: left; }
```

### Cover Page (Long Reports)
Place a `.cover` block before content and suppress `@bottom-center` inside `@page :first`:
```css
.cover { padding-top: 48mm; page-break-after: always; }
.cover-rule { width: 55mm; height: 1.5pt; background: #18181b; margin: 16pt 0; }
```

### Dense 2-Column Exam Cheat Sheet
Reduce `@page` margin to `14mm`, set `body { font-size: 8.6pt; line-height: 1.48; }`, and wrap body sections in `.cols-2 { column-count: 2; column-gap: 14pt; }`.
