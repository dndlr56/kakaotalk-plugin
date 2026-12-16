#!/usr/bin/env node
/**
 * Alexandria Library deterministic helper CLI (Node.js v20+, zero npm dependencies).
 *
 * Commands:
 *   node lib-tool.mjs reflow <input-file> [-o <output-file>]
 *   node lib-tool.mjs web-clean <url> [-o <output-file>]
 *   node lib-tool.mjs yt-info <youtube-url> [-o <output-file>]
 *   node lib-tool.mjs index-sync [--vault <path>] [--check-only]
 */

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const DEFAULT_VAULT = process.env.ALEXANDRIA_VAULT || path.join(os.homedir(), 'Desktop', 'Alexandria');
const CONTENT_FOLDERS = ['notes', 'clippings', 'media', 'docs', 'records', 'wiki'];

function parseArgs(argv) {
  const args = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const token = argv[i];
    if (token === '-o' || token === '--out') {
      args.out = argv[++i];
    } else if (token === '--vault') {
      args.vault = argv[++i];
    } else if (token === '--check-only') {
      args.checkOnly = true;
    } else {
      args._.push(token);
    }
  }
  return args;
}

/**
 * Protect single '~' outside fenced code, inline code, and URLs by replacing with '∼'
 * so GFM renderers never turn Korean ranges (10~20%, 2024~2026) into strikethrough.
 * Intentional '~~strikethrough~~' is preserved.
 */
function protectMarkdownTildes(markdown) {
  const lines = markdown.split('\n');
  let inFence = false;
  return lines
    .map((line) => {
      const trimmed = line.trimStart();
      if (/^(`{3,}|~{3,})/.test(trimmed)) {
        inFence = !inFence;
        return line;
      }
      if (inFence) return line;

      // Split inline code spans and URLs so they stay untouched
      const tokenRe = /(`+[^`]*`+|https?:\/\/[^\s)>\]"']+)/g;
      let result = '';
      let lastIdx = 0;
      for (const match of line.matchAll(tokenRe)) {
        result += replaceSingleTilde(line.slice(lastIdx, match.index));
        result += match[0];
        lastIdx = match.index + match[0].length;
      }
      result += replaceSingleTilde(line.slice(lastIdx));
      return result;
    })
    .join('\n');
}

function replaceSingleTilde(segment) {
  return segment.replace(/(?<!~)~(?!~)/g, '∼');
}

/**
 * Reflow mechanically wrapped OCR / PDF / scanned book text into clean paragraphs.
 */
function reflowText(raw) {
  const normalized = raw.replace(/^\uFEFF/, '').normalize('NFC').replace(/\r\n?/g, '\n');
  const rawLines = normalized.split('\n');

  // Strip standalone page-number markers surrounded by blank lines
  const cleanedLines = rawLines.filter((line, idx) => {
    const t = line.trim();
    if (!t) return true;
    const prevBlank = idx === 0 || rawLines[idx - 1].trim() === '';
    const nextBlank = idx === rawLines.length - 1 || rawLines[idx + 1].trim() === '';
    if (prevBlank && nextBlank) {
      if (/^[-–—]?\s*\d{1,4}\s*[-–—]?$/.test(t)) return false;
      if (/^page\s+\d+(\s+of\s+\d+)?$/i.test(t)) return false;
    }
    return true;
  });

  const out = [];
  let inFence = false;
  let inFrontmatter = false;

  const isStructural = (line) => {
    const t = line.trim();
    if (!t) return true;
    if (/^(#{1,6}\s|>|\|.*\|?\s*$|[-*+]\s|\d+[.)]\s|[가-하][.)]\s|\(\d+\)\s|[①-⑳□○ㅇ※▪•])/.test(t)) {
      return true;
    }
    if (/^([-*_]\s*){3,}$/.test(t)) return true;
    if (/^<\/?[a-zA-Z][^>]*>/.test(t)) return true;
    return false;
  };

  const endsSentence = (line) => {
    const t = line.trimEnd();
    return /([.?!:;…।]|다\.|요\.|음\.|함\.|임\.|됨\.|["'”’)\]])$/.test(t) &&
      !/\b(Mr|Mrs|Ms|Dr|Prof|vs|etc|e\.g|i\.e|Fig|No|Vol|pp|Art|cf)\.$/i.test(t);
  };

  for (let i = 0; i < cleanedLines.length; i++) {
    const line = cleanedLines[i].replace(/[ \t]+$/g, '');
    const t = line.trim();

    if (i === 0 && t === '---') {
      inFrontmatter = true;
      out.push(line);
      continue;
    }
    if (inFrontmatter) {
      out.push(line);
      if (t === '---' || t === '...') inFrontmatter = false;
      continue;
    }

    if (/^(`{3,}|~{3,})/.test(t)) {
      inFence = !inFence;
      out.push(line);
      continue;
    }
    if (inFence) {
      out.push(line);
      continue;
    }

    if (out.length === 0 || !t || isStructural(line)) {
      out.push(line);
      continue;
    }

    const prev = out[out.length - 1];
    if (!prev.trim() || isStructural(prev) || endsSentence(prev)) {
      out.push(line);
      continue;
    }

    // Join hyphenated English line-break ("trans-\nformation" -> "transformation")
    if (/[a-zA-Z]-$/.test(prev.trimEnd()) && /^[a-z]/.test(t)) {
      out[out.length - 1] = prev.trimEnd().slice(0, -1) + t;
    } else {
      out[out.length - 1] = prev.trimEnd() + ' ' + t;
    }
  }

  const collapsed = out.join('\n').replace(/\n{3,}/g, '\n\n').trim() + '\n';
  return protectMarkdownTildes(collapsed);
}

function decodeHtmlEntities(str) {
  if (!str) return '';
  const named = {
    amp: '&',
    lt: '<',
    gt: '>',
    quot: '"',
    apos: "'",
    nbsp: ' ',
    ndash: '–',
    mdash: '—',
    hellip: '…',
    lsquo: '‘',
    rsquo: '’',
    ldquo: '“',
    rdquo: '”',
  };
  return str
    .replace(/&#(\d+);/g, (_, dec) => String.fromCodePoint(Number(dec)))
    .replace(/&#x([0-9a-fA-F]+);/g, (_, hex) => String.fromCodePoint(parseInt(hex, 16)))
    .replace(/&([a-zA-Z]+);/g, (full, name) => named[name] ?? full);
}

/**
 * Lightweight zero-credit HTML -> Markdown extractor for standard articles/blogs.
 */
async function webClean(url) {
  const res = await fetch(url, {
    headers: {
      'User-Agent':
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
      Accept: 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
      'Accept-Language': 'ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7',
    },
    redirect: 'follow',
  });

  if (!res.ok) {
    const err = new Error(`FALLBACK_NEEDED: HTTP ${res.status} ${res.statusText}`);
    err.code = 2;
    throw err;
  }

  const html = await res.text();
  const titleMatch =
    html.match(/<meta[^>]+property=["']og:title["'][^>]+content=["']([^"']+)["']/i) ||
    html.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
  const authorMatch =
    html.match(/<meta[^>]+name=["']author["'][^>]+content=["']([^"']+)["']/i) ||
    html.match(/<meta[^>]+property=["']article:author["'][^>]+content=["']([^"']+)["']/i);
  const dateMatch =
    html.match(/<meta[^>]+property=["']article:published_time["'][^>]+content=["']([^"']+)["']/i) ||
    html.match(/<time[^>]+datetime=["']([^"']+)["']/i);

  let body = html
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/<(script|style|noscript|svg|iframe|nav|footer|aside|form|button)[^>]*>[\s\S]*?<\/\1>/gi, '');

  const mainMatch =
    body.match(/<article[^>]*>([\s\S]*?)<\/article>/i) ||
    body.match(/<main[^>]*>([\s\S]*?)<\/main>/i) ||
    body.match(/<body[^>]*>([\s\S]*?)<\/body>/i);
  body = mainMatch ? mainMatch[1] : body;

  // Convert core HTML tags to Markdown
  body = body
    .replace(/<h([1-6])[^>]*>([\s\S]*?)<\/h\1>/gi, (_, lvl, txt) => `\n\n${'#'.repeat(Number(lvl))} ${stripTags(txt).trim()}\n\n`)
    .replace(/<pre[^>]*><code[^>]*>([\s\S]*?)<\/code><\/pre>/gi, (_, code) => `\n\n\`\`\`\n${decodeHtmlEntities(stripTags(code)).trim()}\n\`\`\`\n\n`)
    .replace(/<pre[^>]*>([\s\S]*?)<\/pre>/gi, (_, code) => `\n\n\`\`\`\n${decodeHtmlEntities(stripTags(code)).trim()}\n\`\`\`\n\n`)
    .replace(/<code[^>]*>([\s\S]*?)<\/code>/gi, (_, code) => `\`${decodeHtmlEntities(stripTags(code)).trim()}\``)
    .replace(/<a[^>]+href=["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/gi, (_, href, txt) => {
      const label = stripTags(txt).trim();
      if (!label || href.startsWith('javascript:')) return label;
      try {
        const abs = new URL(href, url).href;
        return `[${label}](${abs})`;
      } catch {
        return label;
      }
    })
    .replace(/<(strong|b)[^>]*>([\s\S]*?)<\/\1>/gi, (_, __, txt) => `**${stripTags(txt).trim()}**`)
    .replace(/<(em|i)[^>]*>([\s\S]*?)<\/\1>/gi, (_, __, txt) => `*${stripTags(txt).trim()}*`)
    .replace(/<blockquote[^>]*>([\s\S]*?)<\/blockquote>/gi, (_, txt) => {
      const lines = stripTags(txt).trim().split('\n').map((l) => `> ${l.trim()}`);
      return `\n\n${lines.join('\n')}\n\n`;
    })
    .replace(/<li[^>]*>([\s\S]*?)<\/li>/gi, (_, txt) => `\n- ${stripTags(txt).trim()}`)
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/<\/(p|div|section|tr|ul|ol)>/gi, '\n\n');

  const text = decodeHtmlEntities(stripTags(body))
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim();

  if (text.length < 220) {
    const err = new Error('FALLBACK_NEEDED: Extracted body too short (likely JS-rendered or gated page)');
    err.code = 2;
    throw err;
  }

  const metaHeader = [
    `TITLE: ${decodeHtmlEntities(titleMatch?.[1]?.trim() || '')}`,
    `AUTHOR: ${decodeHtmlEntities(authorMatch?.[1]?.trim() || '')}`,
    `PUBLISHED: ${dateMatch?.[1]?.trim() || ''}`,
    `SOURCE_URL: ${res.url || url}`,
    '---',
    '',
  ].join('\n');

  return metaHeader + protectMarkdownTildes(text) + '\n';
}

function stripTags(html) {
  return html.replace(/<[^>]+>/g, '');
}

function extractYouTubeId(input) {
  try {
    const u = new URL(input);
    if (u.hostname.includes('youtu.be')) return u.pathname.slice(1).split('/')[0];
    if (u.searchParams.get('v')) return u.searchParams.get('v');
    const parts = u.pathname.split('/').filter(Boolean);
    const idx = parts.findIndex((p) => ['shorts', 'live', 'embed'].includes(p));
    if (idx !== -1 && parts[idx + 1]) return parts[idx + 1];
  } catch {
    // Fallback regex
  }
  const m = input.match(/(?:v=|youtu\.be\/|shorts\/|live\/)([a-zA-Z0-9_-]{11})/);
  return m ? m[1] : null;
}

function formatTimestamp(sec) {
  const total = Math.max(0, Math.floor(Number(sec) || 0));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  return h > 0
    ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
    : `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

/**
 * Extract YouTube video metadata + captions (if available) without external binaries.
 */
async function ytInfo(url) {
  const videoId = extractYouTubeId(url);
  if (!videoId) throw new Error(`Invalid YouTube URL: ${url}`);

  const watchUrl = `https://www.youtube.com/watch?v=${videoId}`;
  const res = await fetch(watchUrl, {
    headers: {
      'User-Agent':
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
      'Accept-Language': 'ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7',
    },
  });
  if (!res.ok) throw new Error(`YouTube fetch failed: HTTP ${res.status}`);
  const html = await res.text();

  const prMatch = html.match(/ytInitialPlayerResponse\s*=\s*(\{[\s\S]*?\});\s*(?:var\s|<\/script>)/);
  if (!prMatch) throw new Error('FALLBACK_NEEDED: Could not locate ytInitialPlayerResponse');

  const player = JSON.parse(prMatch[1]);
  const details = player.videoDetails || {};
  const micro = player.microformat?.playerMicroformatRenderer || {};
  const tracks = player.captions?.playerCaptionsTracklistRenderer?.captionTracks || [];

  const pickOrder = [
    (t) => t.languageCode === 'ko' && t.kind !== 'asr',
    (t) => t.languageCode?.startsWith('en') && t.kind !== 'asr',
    (t) => t.languageCode === 'ko',
    (t) => t.languageCode?.startsWith('en'),
    () => true,
  ];
  let chosen = null;
  for (const pred of pickOrder) {
    chosen = tracks.find(pred);
    if (chosen) break;
  }

  let transcriptText = '';
  let captionLang = 'none';
  if (chosen?.baseUrl) {
    captionLang = `${chosen.languageCode}${chosen.kind === 'asr' ? ' (auto)' : ''}`;
    const capRes = await fetch(chosen.baseUrl);
    if (capRes.ok) {
      const xml = await capRes.text();
      const segs = [...xml.matchAll(/<text\s+start=["']([\d.]+)["'][^>]*>([\s\S]*?)<\/text>/g)].map((m) => ({
        start: parseFloat(m[1]),
        text: decodeHtmlEntities(stripTags(m[2])).replace(/\s+/g, ' ').trim(),
      }));

      // Group into ~60s timestamped blocks
      const blocks = [];
      let bucketStart = null;
      let bucketWords = [];
      for (const seg of segs) {
        if (!seg.text) continue;
        if (bucketStart === null) bucketStart = seg.start;
        bucketWords.push(seg.text);
        if (seg.start - bucketStart >= 60) {
          blocks.push(`[${formatTimestamp(bucketStart)}] ${bucketWords.join(' ')}`);
          bucketStart = null;
          bucketWords = [];
        }
      }
      if (bucketWords.length > 0) {
        blocks.push(`[${formatTimestamp(bucketStart ?? 0)}] ${bucketWords.join(' ')}`);
      }
      transcriptText = blocks.join('\n\n');
    }
  }

  return [
    `TITLE: ${details.title || ''}`,
    `CHANNEL: ${details.author || ''}`,
    `PUBLISHED: ${micro.publishDate || micro.uploadDate || ''}`,
    `DURATION_SEC: ${details.lengthSeconds || ''}`,
    `CAPTIONS: ${captionLang}`,
    `SOURCE_URL: ${watchUrl}`,
    '',
    '## Description',
    details.shortDescription || '',
    '',
    '## Transcript',
    transcriptText || '[NO_CAPTIONS_AVAILABLE — use audio transcription fallback if needed]',
    '',
  ].join('\n');
}

/**
 * Minimal YAML frontmatter parser for standardized Alexandria notes.
 */
function parseFrontmatter(content) {
  const norm = content.replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n');
  if (!norm.startsWith('---\n')) return null;
  const endIdx = norm.indexOf('\n---\n', 4);
  if (endIdx === -1) return null;
  const yamlBlock = norm.slice(4, endIdx);
  const body = norm.slice(endIdx + 5);

  const meta = { tags: [], related: [] };
  let currentListKey = null;

  for (const line of yamlBlock.split('\n')) {
    if (!line.trim() || line.trimStart().startsWith('#')) continue;
    const listMatch = line.match(/^\s*-\s+(.*)$/);
    if (listMatch && currentListKey) {
      meta[currentListKey].push(unquoteYaml(listMatch[1].trim()));
      continue;
    }
    const kvMatch = line.match(/^([a-zA-Z0-9_]+):\s*(.*)$/);
    if (kvMatch) {
      const [, key, rawVal] = kvMatch;
      const val = rawVal.trim();
      if (val === '') {
        currentListKey = key;
        if (!Array.isArray(meta[key])) meta[key] = [];
      } else if (val.startsWith('[') && val.endsWith(']')) {
        currentListKey = null;
        meta[key] = val
          .slice(1, -1)
          .split(',')
          .map((s) => unquoteYaml(s.trim()))
          .filter(Boolean);
      } else {
        currentListKey = null;
        meta[key] = unquoteYaml(val);
      }
    }
  }
  return { meta, body };
}

function unquoteYaml(str) {
  if ((str.startsWith('"') && str.endsWith('"')) || (str.startsWith("'") && str.endsWith("'"))) {
    return str.slice(1, -1).replace(/\\"/g, '"').replace(/\\\\/g, '\\');
  }
  return str;
}

function escapeTableCell(str) {
  return String(str || '')
    .replace(/\r?\n/g, ' ')
    .replace(/\|/g, '\\|')
    .trim();
}

/**
 * Scan vault folders, validate frontmatter & wikilinks, and rebuild INDEX.md Catalog table.
 */
function syncIndex(vaultRoot, checkOnly = false) {
  if (!fs.existsSync(vaultRoot)) {
    throw new Error(`Vault root does not exist: ${vaultRoot}`);
  }

  const entries = [];
  const warnings = [];
  const allSlugs = new Set();
  const seenUrls = new Map();

  for (const folder of CONTENT_FOLDERS) {
    const dirPath = path.join(vaultRoot, folder);
    if (!fs.existsSync(dirPath)) continue;

    for (const dirent of fs.readdirSync(dirPath, { withFileTypes: true })) {
      if (dirent.name.startsWith('.')) continue;
      if (!dirent.isFile() || !dirent.name.endsWith('.md')) continue;

      const fullPath = path.join(dirPath, dirent.name);
      const relPath = `${folder}/${dirent.name.normalize('NFC')}`;
      const baseSlug = path.basename(dirent.name, '.md').normalize('NFC');
      allSlugs.add(baseSlug);
      allSlugs.add(`${folder}/${baseSlug}`);

      const raw = fs.readFileSync(fullPath, 'utf8');
      const parsed = parseFrontmatter(raw);
      if (!parsed) {
        warnings.push(`[MISSING_FRONTMATTER] ${relPath}`);
        entries.push({
          date: '0000-00-00',
          folder,
          mode: '-',
          title: baseSlug,
          tags: '',
          relPath,
          fileName: dirent.name.normalize('NFC'),
          summary: '(YAML frontmatter 누락)',
          body: raw,
        });
        continue;
      }

      const { meta, body } = parsed;
      for (const reqKey of ['title', 'date', 'mode', 'summary']) {
        if (!meta[reqKey]) warnings.push(`[MISSING_KEY:${reqKey}] ${relPath}`);
      }

      if (meta.source_url) {
        const prev = seenUrls.get(meta.source_url);
        if (prev) warnings.push(`[DUPLICATE_URL] ${relPath} shares source_url with ${prev}`);
        else seenUrls.set(meta.source_url, relPath);
      }

      if (meta.status === 'archived') continue;

      entries.push({
        date: meta.date || '0000-00-00',
        folder,
        mode: meta.mode || '-',
        title: meta.title || baseSlug,
        tags: Array.isArray(meta.tags) ? meta.tags.map((t) => (t.startsWith('#') ? t : `#${t}`)).join(' ') : '',
        relPath,
        fileName: dirent.name.normalize('NFC'),
        summary: meta.summary || '',
        related: Array.isArray(meta.related) ? meta.related : [],
        body,
      });
    }
  }

  // Check [[wikilinks]] across frontmatter related + bodies
  const wikiRe = /\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]/g;
  for (const item of entries) {
    const combinedText = [...(item.related || []), item.body].join('\n');
    const checked = new Set();
    for (const m of combinedText.matchAll(wikiRe)) {
      const target = m[1].trim().replace(/\.md$/i, '').normalize('NFC');
      if (checked.has(target)) continue;
      checked.add(target);
      if (!allSlugs.has(target)) {
        warnings.push(`[BROKEN_WIKILINK] ${item.relPath} -> [[${target}]]`);
      }
    }
  }

  // Sort newest date first, then filename descending
  entries.sort((a, b) => {
    if (a.date !== b.date) return b.date.localeCompare(a.date);
    return b.relPath.localeCompare(a.relPath);
  });

  const indexPath = path.join(vaultRoot, 'INDEX.md');
  const tableHeader = [
    '## Catalog',
    '',
    '| Date | Folder | Mode | Title | Tags | File | Summary |',
    '| :--- | :--- | :--- | :--- | :--- | :--- | :--- |',
  ];
  const rows = entries.map((e) => {
    const cleanLink = e.relPath.replace(/ /g, '%20');
    return `| ${escapeTableCell(e.date)} | \`${e.folder}\` | \`${escapeTableCell(e.mode)}\` | ${escapeTableCell(e.title)} | ${escapeTableCell(e.tags)} | [${escapeTableCell(e.fileName)}](${cleanLink}) | ${escapeTableCell(e.summary)} |`;
  });
  const catalogSection = [...tableHeader, ...rows, ''].join('\n');

  if (!checkOnly) {
    let existing = fs.existsSync(indexPath) ? fs.readFileSync(indexPath, 'utf8').replace(/\r\n?/g, '\n') : '';
    const catIdx = existing.indexOf('## Catalog');
    if (catIdx !== -1) {
      existing = existing.slice(0, catIdx).trimEnd() + '\n\n' + catalogSection;
    } else {
      existing = (existing ? existing.trimEnd() + '\n\n---\n\n' : '# Alexandria Library Index\n\n') + catalogSection;
    }
    fs.writeFileSync(indexPath, existing, 'utf8');
  }

  return { count: entries.length, warnings, checkOnly };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const cmd = args._[0];

  if (cmd === 'reflow') {
    const inFile = args._[1];
    if (!inFile) throw new Error('Usage: lib-tool.mjs reflow <input-file> [-o <output-file>]');
    const raw = fs.readFileSync(inFile, 'utf8');
    const out = reflowText(raw);
    if (args.out) fs.writeFileSync(args.out, out, 'utf8');
    else process.stdout.write(out);
    return;
  }

  if (cmd === 'web-clean') {
    const url = args._[1];
    if (!url) throw new Error('Usage: lib-tool.mjs web-clean <url> [-o <output-file>]');
    const out = await webClean(url);
    if (args.out) fs.writeFileSync(args.out, out, 'utf8');
    else process.stdout.write(out);
    return;
  }

  if (cmd === 'yt-info') {
    const url = args._[1];
    if (!url) throw new Error('Usage: lib-tool.mjs yt-info <youtube-url> [-o <output-file>]');
    const out = await ytInfo(url);
    if (args.out) fs.writeFileSync(args.out, out, 'utf8');
    else process.stdout.write(out);
    return;
  }

  if (cmd === 'index-sync') {
    const vault = args.vault || DEFAULT_VAULT;
    const res = syncIndex(vault, Boolean(args.checkOnly));
    console.log(`INDEX_SYNC_OK: ${res.count} entries indexed${res.checkOnly ? ' (check-only)' : ''}.`);
    if (res.warnings.length > 0) {
      console.log('WARNINGS:');
      for (const w of res.warnings) console.log(`  - ${w}`);
    }
    return;
  }

  throw new Error(`Unknown command "${cmd || ''}". Expected: reflow | web-clean | yt-info | index-sync`);
}

main().catch((err) => {
  console.error(err.message || String(err));
  process.exit(err.code === 2 ? 2 : 1);
});
