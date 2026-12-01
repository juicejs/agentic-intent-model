#!/usr/bin/env node
// Builds intentmodel.org into _site/ from the files of this repository.
//
// Every published file is copied exactly as it is, so the canonical address
// /specification.md and every .aim file keep their bytes. On top of that each
// .md and .aim file gets a page, the examples get a gallery, and the landing
// page is put together from README.md and chapter 2 of the specification.
// Nothing here is a second copy of the text: change the source, build again.

import { execFileSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Marked } from 'marked';
import { intentTree, relationGraph, stateDiagram } from './pictures.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..');
const out = path.join(root, '_site');

const ORIGIN = 'https://intentmodel.org';
const REPO = 'https://github.com/juicejs/agentic-intent-model';
const BRANCH = 'master';
const NAV = [
  ['Specification', '/specification.html'],
  ['Examples', '/examples/'],
  ['Reference', '/reference/'],
  ['Guides', '/guides/'],
  ['Proposals', '/proposals/'],
];
// Documents whose § numbers are those of the current specification. Proposals,
// older examples and the release notes cite the numbers of their own version,
// so their § references are left as text.
const CURRENT_SECTION_DOCS = new Set([
  'specification.md',
  'reference/diagnostics.md',
  'reference/diagnostic-codes.md',
  'guides/modelling.md',
]);
const TEXT_VIEW = new Set(['.py', '.log']);

const warnings = [];
const warn = (msg) => warnings.push(msg);
const fail = (msg) => {
  console.error(`site build failed: ${msg}`);
  process.exit(1);
};

/* ---------- small helpers ---------- */

const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const attr = (s) => esc(s).replace(/"/g, '&quot;');
const unesc = (s) =>
  s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&');
const stripTags = (html) => unesc(html.replace(/<[^>]+>/g, ''));
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');
const posix = (p) => p.split(path.sep).join('/');
const dirOf = (file) => (file.includes('/') ? file.slice(0, file.lastIndexOf('/')) : '');
const baseOf = (file) => file.slice(file.lastIndexOf('/') + 1);
const relUrl = (fromFile, toFile) => posix(path.relative(dirOf(fromFile) || '.', toFile)) || './';
const natural = (a, b) => a.localeCompare(b, 'en', { numeric: true, sensitivity: 'base' });
const firstSentence = (s) => {
  const m = s.match(/^(.*?[.!?])(\s|$)/s);
  return m ? m[1] : s;
};
const capitalise = (s) => s.charAt(0).toUpperCase() + s.slice(1);

const written = new Map(); // output path -> { title } for html pages
function emit(file, content, meta) {
  const target = path.join(out, file);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.writeFileSync(target, content);
  if (file.endsWith('.html')) written.set(file, meta || {});
}

function listFiles() {
  let names;
  try {
    names = execFileSync('git', ['ls-files', '-z', '--cached', '--others', '--exclude-standard'], {
      cwd: root,
      maxBuffer: 64 << 20,
    })
      .toString()
      .split('\0')
      .filter(Boolean);
  } catch {
    fail('git is needed to list the files to publish');
  }
  const publishable = (f) =>
    !f.split('/').some((s) => s.startsWith('.')) &&
    !f.startsWith('site/') &&
    !f.startsWith('_site/') &&
    !f.includes('node_modules/');
  return names.filter(publishable).filter((f) => fs.existsSync(path.join(root, f))).sort(natural);
}

function frontmatter(text) {
  const data = {};
  if (!text.startsWith('---\n')) return { data, body: text, lines: 0 };
  const end = text.indexOf('\n---', 3);
  if (end < 0) return { data, body: text, lines: 0 };
  const head = text.slice(4, end);
  for (const line of head.split('\n')) {
    const m = line.match(/^([\w-]+):\s*(.*)$/);
    if (m) data[m[1]] = m[2].trim().replace(/^(["'])(.*)\1$/, '$2');
  }
  const rest = text.slice(end + 4).replace(/^\n/, '');
  return { data, body: rest, head, lines: head.split('\n').length + 2 };
}

/* ---------- AIM: reading a file for its nodes and addresses ---------- */

const stripOrigin = (s) => s.replace(/\s+— from(:| \[).*$/, '');

function parseAim(file, text) {
  const fm = frontmatter(text);
  const intent = fm.data.aim || '';
  const info = {
    file,
    intent,
    kind: fm.data.kind || '',
    parent: fm.data.parent || '',
    nature: fm.data.nature || '',
    title: '',
    summary: '',
    nodes: [],
    anchors: new Map(),
    rows: 0,
    edges: [],
    requirements: [],
    refs: [],
    states: [],
    children: [],
  };
  const add = (key, line) => {
    if (!info.anchors.has(key)) info.anchors.set(key, line);
  };
  const lines = text.split('\n');
  let inFm = lines[0] === '---';
  let fence = null;
  let fenceLang = '';
  let h2 = null;
  let h3 = '';
  let state = null;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const n = i + 1;
    if (inFm) {
      if (i > 0 && line === '---') inFm = false;
      continue;
    }
    const f = line.match(/^\s*(`{3,}|~{3,})(.*)$/);
    if (fence) {
      if (f && f[1][0] === fence[0] && f[1].length >= fence.length && !f[2].trim()) fence = null;
      else if (fenceLang === 'schema' && h2 && h2.type === 'Record' && h2.name && h3 === 'Schema') {
        // §4.1: refs from each ref(...) and each Record-valued list(...), holds from each part(...)
        for (const r of line.matchAll(/\b(ref|part)\(([^()\s]+)\)/g)) info.refs.push({ from: h2, verb: r[1] === 'ref' ? 'refs' : 'holds', to: r[2] });
        for (const r of line.matchAll(/\blist\(((?:[\w.-]+#)?[A-Z]\w*)\)/g)) info.refs.push({ from: h2, verb: 'refs', to: r[1] });
      }
      continue;
    }
    if (f) {
      fence = f[1];
      fenceLang = f[2].trim().toLowerCase();
      continue;
    }
    let m;
    if ((m = line.match(/^# (.+)$/))) {
      if (!info.title) info.title = stripOrigin(m[1]).trim();
      continue;
    }
    if ((m = line.match(/^## (.+)$/))) {
      const head = stripOrigin(m[1]).trim();
      const t = head.match(/^([A-Za-z]+): (.+)$/);
      h2 = t ? { type: t[1], name: t[2].trim(), line: n } : { type: head, name: '', line: n };
      h3 = '';
      state = null;
      info.nodes.push(h2);
      if (t && h2.type === 'State' && info.kind === 'intent') {
        state = { name: h2.name, line: n, states: [], moves: [] };
        info.states.push(state);
      }
      if (t) {
        if (info.kind === 'entries') {
          info.rows++;
          add(`${intent}#Record:${h2.type}[${h2.name}]`, n);
        } else {
          add(`${intent}#${h2.type}:${h2.name}`, n);
        }
      }
      continue;
    }
    if ((m = line.match(/^### (.+)$/))) {
      h3 = stripOrigin(m[1]).trim();
      continue;
    }
    if (!h2) continue;
    if (info.kind === 'intent' && (h2.name || h2.type !== 'Requirements')) {
      for (const e of line.matchAll(/\[([a-z][a-z-]*)\]\(aim:([^)\s]*)\)/g)) info.edges.push({ from: h2, verb: e[1], to: e[2] });
    }
    if (state && h3 === 'States' && (m = line.match(/^- ([^—]+?)(?:\s+—\s+(.*))?$/))) {
      state.states.push({ name: m[1].trim(), initial: /\binitial\b/.test(m[2] || ''), final: /\bfinal\b/.test(m[2] || '') });
    }
    if (state && h3 === 'Moves' && (m = line.match(/^- (.+?) → (.+?)(?:\s+—\s+(.*))?$/))) {
      const by = [...(m[3] || '').matchAll(/\[(?:[\w.-]*#)?(?:\w+:)?([\w-]+)\]/g)].map((x) => x[1]);
      for (const from of m[1].split(/\s*,\s*/)) state.moves.push({ from: from.trim(), to: m[2].trim(), by: by.join(', ') });
    }
    if (!h2.name && h2.type === 'Children' && (m = line.match(/^- \[([^\]]+)\]/))) info.children.push(m[1].trim());
    if (h2.type === 'Summary' && !h2.name && !h3 && !info.summary && line.trim()) info.summary = line.trim();
    if ((m = line.match(/^- \*\*([^*]+)\*\*/))) {
      if (h2.type === 'Requirements' && !h2.name) {
        add(`${intent}#Requirements[${m[1]}]`, n);
        info.requirements.push({ id: m[1], line: n });
      }
      if (h2.type === 'Record' && h3 === 'Rows') add(`${intent}#Record:${h2.name}[${m[1]}]`, n);
    }
  }
  return info;
}

// One project is one example folder (or one loose .aim file): addresses are
// resolved inside it and never across projects.
const projectOf = (file) => {
  const parts = file.split('/');
  if (parts[0] === 'examples' && parts.length > 2) return `examples/${parts[1]}`;
  return file;
};

function commonPrefix(a, b) {
  const x = a.split('/');
  const y = b.split('/');
  let n = 0;
  while (n < x.length && n < y.length && x[n] === y[n]) n++;
  return n;
}

function makeResolver(aims) {
  const byProject = new Map();
  for (const info of aims.values()) {
    const p = projectOf(info.file);
    if (!byProject.has(p)) byProject.set(p, []);
    byProject.get(p).push(info);
  }
  return (address, fromFile) => {
    const from = aims.get(fromFile);
    if (!from) return null;
    let key = address.replace(/^aim:/, '');
    if (key.startsWith('#')) key = from.intent + key;
    const candidates = [];
    for (const info of byProject.get(projectOf(fromFile)) || []) {
      if (key.includes('#')) {
        if (info.anchors.has(key)) candidates.push({ file: info.file, line: info.anchors.get(key) });
      } else if (info.intent === key && info.kind === 'intent') {
        candidates.push({ file: info.file, line: 0 });
      }
    }
    if (!candidates.length) return null;
    candidates.sort(
      (a, b) =>
        (b.file === fromFile) - (a.file === fromFile) || commonPrefix(b.file, fromFile) - commonPrefix(a.file, fromFile),
    );
    return candidates[0];
  };
}

/* ---------- AIM: colouring the source ---------- */

const span = (cls, html) => `<span class="t-${cls}">${html}</span>`;

function inlineTokens(raw, resolve) {
  const re = /(`[^`\n]+`)|\[([^\]\n]*)\]\((aim:[^)\s]*)\)|\*\*([^*\n]+)\*\*/g;
  let html = '';
  let last = 0;
  let m;
  while ((m = re.exec(raw))) {
    html += esc(raw.slice(last, m.index));
    if (m[1]) {
      html += span('code', esc(m[1]));
    } else if (m[3]) {
      const target = resolve ? resolve(m[3]) : null;
      const address = target
        ? `<a class="t-addr" href="${attr(target)}">${esc(m[3])}</a>`
        : span('addr', esc(m[3]));
      const label = span(/^[a-z][a-z-]*$/.test(m[2]) ? 'verb' : 'label', esc(m[2]));
      html += span('edge', `[${label}](${address})`);
    } else {
      html += span('id', esc(m[0]));
    }
    last = re.lastIndex;
  }
  return html + esc(raw.slice(last));
}

function inlineLine(raw, resolve) {
  const k = raw.search(/ — from(:| \[)/);
  if (k < 0) return inlineTokens(raw, resolve);
  return inlineTokens(raw.slice(0, k), resolve) + span('origin', inlineTokens(raw.slice(k), resolve));
}

function schemaLine(line) {
  const m = line.match(/^(\s*)([A-Za-z_][\w-]*)(:)(\s+)(.*)$/);
  if (!m) return esc(line);
  const rest = m[5];
  let i = 0;
  let depth = 0;
  for (; i < rest.length; i++) {
    const c = rest[i];
    if (c === '(') depth++;
    else if (c === ')') depth--;
    else if (c === ' ' && depth === 0) break;
  }
  const type = rest.slice(0, i);
  const mods = rest.slice(i);
  return m[1] + span('field', esc(m[2])) + m[3] + m[4] + span('type', esc(type)) + (mods ? span('mod', esc(mods)) : '');
}

function yamlLine(line) {
  const m = line.match(/^(\s*)([\w-]+)(:)(\s*)(.*)$/);
  return m ? m[1] + span('key', esc(m[2])) + m[3] + m[4] + span('val', esc(m[5])) : esc(line);
}

function highlightAim(text, opts = {}) {
  const lines = text.replace(/\r\n/g, '\n').split('\n');
  if (lines.length > 1 && lines[lines.length - 1] === '') lines.pop();
  let inFm = false;
  let fence = null;
  let kind = opts.kind || '';
  let section = '';
  const htmlLines = lines.map((line, i) => {
    if (i === 0 && line === '---') {
      inFm = true;
      return span('fm', '---');
    }
    if (inFm) {
      if (line === '---') {
        inFm = false;
        return span('fm', '---');
      }
      const m = line.match(/^kind:\s*(\S+)/);
      if (m) kind = m[1];
      return yamlLine(line);
    }
    const f = line.match(/^(\s*)(`{3,}|~{3,})\s*([\w-]*)\s*$/);
    if (fence) {
      if (f && f[2][0] === fence.mark[0] && f[2].length >= fence.mark.length && !f[3]) {
        fence = null;
        return span('fence', esc(line));
      }
      if (fence.lang === 'schema') return schemaLine(line);
      if (fence.lang === 'yaml') return yamlLine(line);
      return span('block', esc(line));
    }
    if (f) {
      fence = { mark: f[2], lang: f[3] };
      return span('fence', esc(line));
    }
    const h = line.match(/^(#{1,6})(\s+)(.*)$/);
    if (h) {
      const depth = h[1].length;
      const k = h[3].search(/ — from(:| \[)/);
      const title = k < 0 ? h[3] : h[3].slice(0, k);
      const origin = k < 0 ? '' : span('origin', inlineTokens(h[3].slice(k), opts.resolve));
      if (depth === 3) section = title.trim();
      if (depth < 3) section = '';
      const typed = depth >= 2 && depth <= 3 ? title.match(/^([A-Za-z]+)(: )(.+)$/) : null;
      const body = typed
        ? span('type', esc(typed[1])) + typed[2] + span('name', inlineTokens(typed[3], opts.resolve))
        : span(depth === 1 ? 'name' : 'type', inlineTokens(title, opts.resolve));
      return `<span class="t-h t-h${depth}">${span('hash', h[1])}${h[2]}${body}${origin}</span>`;
    }
    if (kind === 'entries' || section === 'Rows') {
      const m = line.match(/^(\s*- )([A-Za-z][\w-]*)(:)(\s.*|)$/);
      if (m) return esc(m[1]) + span('field', esc(m[2])) + m[3] + inlineLine(m[4], opts.resolve);
    }
    return inlineLine(line, opts.resolve);
  });
  if (!opts.numbered) return htmlLines.join('\n');
  return htmlLines.map((html, i) => `<span class="line" id="L${i + 1}">${html}</span>`).join('');
}

const looksLikeAim = (text) =>
  /^---\naim:/.test(text) || /\]\(aim:/.test(text) || /^#{2,3} [A-Z][A-Za-z]+: \S/m.test(text) || /^### [A-Z][a-z]+( [a-z]+)?$/m.test(text);

function codeBlock(text, lang) {
  const l = (lang || '').toLowerCase();
  if (l === 'markdown' || l === 'md' || l === 'aim' || (!l && looksLikeAim(text))) {
    return `<pre class="code aim"><code>${highlightAim(text)}</code></pre>\n`;
  }
  if (l === 'schema') return `<pre class="code aim"><code>${text.split('\n').map(schemaLine).join('\n')}</code></pre>\n`;
  if (l === 'yaml' || l === 'yml') return `<pre class="code aim"><code>${text.split('\n').map(yamlLine).join('\n')}</code></pre>\n`;
  return `<pre class="code"><code>${esc(text)}</code></pre>\n`;
}

/* ---------- Markdown ---------- */

function slugger() {
  const seen = new Map();
  return (text) => {
    const base = text
      .toLowerCase()
      .trim()
      .replace(/[^\p{L}\p{N}\p{M}\p{Pc}\- ]/gu, '')
      .replace(/ /g, '-');
    const n = seen.get(base) || 0;
    seen.set(base, n + 1);
    return n ? `${base}-${n}` : base;
  };
}

let published = new Set();
let publishedDirs = new Set();

// A relative link in a source file, turned into a link between pages.
function rewriteHref(href, fromFile) {
  if (!href || /^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith('#') || href.startsWith('//')) return href;
  const m = href.match(/^([^#?]*)(.*)$/);
  const target = m[1].startsWith('/')
    ? posix(path.posix.normalize(m[1].slice(1)))
    : posix(path.posix.normalize(path.posix.join(dirOf(fromFile), m[1])));
  const clean = target.replace(/\/$/, '');
  if (published.has(clean)) {
    if (/(^|\/)README\.md$/.test(clean) && dirOf(clean)) return m[1].replace(/README\.md$/, '') + m[2];
    if (clean.endsWith('.md')) return m[1].replace(/\.md$/, '.html') + m[2];
    if (clean.endsWith('.aim') || TEXT_VIEW.has(path.extname(clean))) return m[1] + '.html' + m[2];
    return href;
  }
  if (publishedDirs.has(clean) || clean === '.' || clean === '') return m[1].replace(/\/?$/, '/') + m[2];
  if (!clean.startsWith('..') && fs.existsSync(path.join(root, clean))) {
    const isDir = fs.statSync(path.join(root, clean)).isDirectory();
    return `${REPO}/${isDir ? 'tree' : 'blob'}/${BRANCH}/${clean}${m[2]}`;
  }
  warn(`${fromFile}: link to ${href} leads to nothing that is published`);
  return href;
}

function markdown(src, fromFile) {
  const ctx = { headings: [], slug: slugger() };
  const md = new Marked({ gfm: true });
  md.use({
    renderer: {
      heading({ tokens, depth }) {
        const inner = this.parser.parseInline(tokens);
        const text = stripTags(inner);
        const id = ctx.slug(text);
        ctx.headings.push({ depth, id, text, html: inner });
        if (depth === 1) return `<h1 id="${id}">${inner}</h1>\n`;
        return `<h${depth} id="${id}">${inner}<a class="anchor" href="#${id}" aria-label="Link to this section">#</a></h${depth}>\n`;
      },
      link({ href, title, tokens }) {
        const inner = this.parser.parseInline(tokens);
        const to = rewriteHref(href, fromFile);
        const external = /^https?:/i.test(to) && !to.startsWith(ORIGIN);
        return `<a href="${attr(to)}"${title ? ` title="${attr(title)}"` : ''}${external ? ' rel="noopener"' : ''}>${inner}</a>`;
      },
      image({ href, title, text }) {
        return `<img src="${attr(href)}" alt="${attr(text || '')}"${title ? ` title="${attr(title)}"` : ''} loading="lazy">`;
      },
      code({ text, lang }) {
        return codeBlock(text, lang);
      },
    },
  });
  return { md, ctx };
}

function renderMarkdown(src, fromFile) {
  const { md, ctx } = markdown(src, fromFile);
  let html = md.parse(src);
  html = html.replace(/<table>/g, '<div class="table-wrap"><table>').replace(/<\/table>/g, '</table></div>');
  return { html, headings: ctx.headings };
}

const renderInline = (src, fromFile) => markdown(src, fromFile).md.parseInline(src);

// The sections of a document, keyed by the text of their level-two heading.
function sectionsOf(src) {
  const { md } = markdown(src, 'README.md');
  const tokens = md.lexer(src);
  const sections = new Map();
  let current = null;
  for (const token of tokens) {
    if (token.type === 'heading' && token.depth <= 2) {
      current = token.depth === 2 ? [] : null;
      if (current) sections.set(token.text.trim(), current);
      continue;
    }
    if (token.type === 'hr') {
      current = null;
      continue;
    }
    if (current) current.push(token);
  }
  return sections;
}

const leadAndRest = (raw) => {
  const m = raw.trim().match(/^\*\*(.+?)\*\*\s*([\s\S]*)$/);
  return m ? { lead: m[1].replace(/[.:]$/, ''), rest: m[2].replace(/^[—–-]\s*/, '') } : null;
};

/* ---------- § references of the current specification ---------- */

const sectionIds = new Map();

function linkSections(html, base) {
  let skip = 0;
  return html.replace(/(<\/?(?:a|code|pre)\b[^>]*>)|(<[^>]+>)|([^<]+)/g, (all, guard, tag, text) => {
    if (guard) {
      skip += guard[1] === '/' ? -1 : 1;
      return all;
    }
    if (tag || skip > 0) return all;
    return text.replace(/§(\d+(?:\.\d+)?)/g, (ref, num) =>
      sectionIds.has(num) ? `<a class="sec" href="${base}#${sectionIds.get(num)}">${ref}</a>` : ref,
    );
  });
}

/* ---------- page chrome ---------- */

const hashOf = (file) => crypto.createHash('sha1').update(fs.readFileSync(file)).digest('hex').slice(0, 8);
let assetVersion = '';
let specVersion = '';

const MARK = `<svg class="mark" viewBox="0 0 32 32" aria-hidden="true"><path d="M16 6 6.5 25M16 6l9.5 19M10.6 17h10.8" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><circle cx="16" cy="6" r="3.4"/><circle cx="6.5" cy="25" r="3.4"/><circle cx="25.5" cy="25" r="3.4"/></svg>`;

function shell({ title, description, url, body, bodyClass = '' }) {
  const active = NAV.find(([, href]) => url.startsWith(href.replace(/\.html$/, '')) || url === href);
  const nav = NAV.map(
    ([label, href]) => `<a href="${href}"${active && active[1] === href ? ' aria-current="page"' : ''}>${label}</a>`,
  ).join('');
  const fullTitle = url === '/' ? title : `${title} — AIM`;
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(fullTitle)}</title>
<meta name="description" content="${attr(description || '')}">
<link rel="canonical" href="${ORIGIN}${url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Agentic Intent Model">
<meta property="og:title" content="${attr(fullTitle)}">
<meta property="og:description" content="${attr(description || '')}">
<meta property="og:url" content="${ORIGIN}${url}">
<link rel="icon" type="image/svg+xml" href="/assets/favicon.svg">
<link rel="stylesheet" href="/assets/site.css?v=${assetVersion}">
<script>try{var t=localStorage.getItem('theme');if(t)document.documentElement.dataset.theme=t}catch(e){}document.documentElement.classList.add('js')</script>
</head>
<body class="${bodyClass}">
<a class="skip" href="#main">Skip to content</a>
<header class="top">
  <div class="top-inner">
    <a class="brand" href="/" aria-label="Agentic Intent Model, home">${MARK}<strong>AIM</strong><span>Agentic Intent Model</span></a>
    <nav class="top-nav" aria-label="Main">${nav}</nav>
    <div class="top-tools">
      <a class="pill" href="/reference/versions.html" title="What each version added">v${esc(specVersion)}</a>
      <button class="icon-button" type="button" data-theme-toggle aria-label="Switch between light and dark">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17Z"/></svg>
      </button>
      <a class="icon-button" href="${REPO}" aria-label="The repository on GitHub" rel="noopener">
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>
      </a>
    </div>
  </div>
</header>
<main id="main">
${body}
</main>
<footer class="foot">
  <div class="foot-inner">
    <div class="foot-brand">${MARK}<div><strong>Agentic Intent Model</strong><span>AIM v${esc(specVersion)} · MIT License · Built by <a href="https://juice.com.hr" rel="noopener">Juice d.o.o.</a></span></div></div>
    <nav aria-label="Footer">
      <a href="/specification.html">Specification</a>
      <a href="/specification.md">Specification as Markdown</a>
      <a href="/examples/">Examples</a>
      <a href="/reference/">Reference</a>
      <a href="/guides/">Guides</a>
      <a href="/proposals/">Proposals</a>
      <a href="/README.html">Release notes</a>
      <a href="${REPO}" rel="noopener">GitHub</a>
    </nav>
  </div>
</footer>
<script src="/assets/site.js?v=${assetVersion}" defer></script>
</body>
</html>
`;
}

// Breadcrumbs to a file, or to a folder when the path ends in a slash.
function crumbs(target) {
  const parts = target.replace(/\/$/, '').split('/');
  const items = ['<a href="/">Home</a>'];
  let acc = '';
  parts.slice(0, -1).forEach((part) => {
    acc += `${part}/`;
    items.push(`<a href="/${acc}">${esc(part)}</a>`);
  });
  items.push(`<span aria-current="page">${esc(parts[parts.length - 1])}</span>`);
  return `<nav class="crumbs" aria-label="Breadcrumb">${items.join('<span class="sep">/</span>')}</nav>`;
}

function tocOf(headings) {
  const tops = [];
  for (const h of headings) {
    if (h.depth === 2) tops.push({ ...h, children: [] });
    else if (h.depth === 3 && tops.length) tops[tops.length - 1].children.push(h);
  }
  if (!tops.length) return '';
  const items = tops
    .map((h) => {
      const kids = h.children.length
        ? `<ol>${h.children.map((c) => `<li><a href="#${c.id}">${c.html}</a></li>`).join('')}</ol>`
        : '';
      return `<li><a href="#${h.id}">${h.html}</a>${kids}</li>`;
    })
    .join('');
  return `<nav class="toc" aria-label="On this page"><p class="side-title">On this page</p><ol>${items}</ol></nav>`;
}

const sourceLinks = (file) =>
  `<p class="source-links"><a href="/${file}">Raw file</a><a href="${REPO}/blob/${BRANCH}/${file}" rel="noopener">On GitHub</a></p>`;

function docLayout({ file, title, description, url, content, side, wide = false, tools = '', trail }) {
  const body = `<div class="doc${side ? '' : ' doc-single'}${wide ? ' doc-wide' : ''}">
${side ? `<aside class="side"><details class="side-fold" open><summary>Contents</summary>${side}</details></aside>` : ''}
<article class="page">
${crumbs(trail || file)}
${content}
${tools}
</article>
</div>`;
  return shell({ title, description, url, body, bodyClass: 'is-doc' });
}

/* ---------- gather ---------- */

fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(out, { recursive: true });

const files = listFiles();
published = new Set(files);
publishedDirs = new Set();
for (const f of files) {
  let d = dirOf(f);
  while (d) {
    publishedDirs.add(d);
    d = dirOf(d);
  }
}

if (!published.has('specification.md')) fail('specification.md is missing');
const specSource = read('specification.md');
specVersion = (specSource.match(/^# .*?\bv(\d+(?:\.\d+)*)/m) || [])[1];
if (!specVersion) fail('the first heading of specification.md names no version');

for (const f of files) {
  fs.mkdirSync(path.join(out, dirOf(f)), { recursive: true });
  fs.copyFileSync(path.join(root, f), path.join(out, f));
}
for (const asset of fs.readdirSync(path.join(here, 'assets'))) {
  if (asset.startsWith('.')) continue;
  fs.mkdirSync(path.join(out, 'assets'), { recursive: true });
  fs.copyFileSync(path.join(here, 'assets', asset), path.join(out, 'assets', asset));
}
assetVersion = hashOf(path.join(here, 'assets', 'site.css')) + hashOf(path.join(here, 'assets', 'site.js')).slice(0, 4);

const aims = new Map();
for (const f of files) if (f.endsWith('.aim')) aims.set(f, parseAim(f, read(f)));
const resolveAddress = makeResolver(aims);

/* ---------- examples ---------- */

const FACET_PLURAL = { Process: 'Processes', Capability: 'Capabilities', Knowledge: 'Knowledge', Software: 'Software' };
const facetTypes = new Set(['Contract', 'Flow']);
for (const m of specSource.matchAll(/^### 4\.\d+ (\w+)$/gm)) facetTypes.add(m[1]);

function countsOf(infos) {
  const counts = new Map();
  let rows = 0;
  for (const info of infos) {
    if (info.kind === 'entries') {
      rows += info.rows;
      continue;
    }
    if (info.kind !== 'intent') continue;
    for (const node of info.nodes) {
      if (node.name && facetTypes.has(node.type)) counts.set(node.type, (counts.get(node.type) || 0) + 1);
    }
  }
  const parts = [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([type, n]) => `${n} ${n === 1 ? type : FACET_PLURAL[type] || `${type}s`}`);
  if (rows) parts.push(`${rows} ${rows === 1 ? 'entry' : 'entries'}`);
  return parts;
}

function rootIntent(infos) {
  const intents = infos.filter((i) => i.kind === 'intent');
  const score = (i) => intents.filter((o) => o.intent === i.intent || o.intent.startsWith(`${i.intent}.`)).length;
  return [...intents].sort((a, b) => score(b) - score(a) || a.intent.length - b.intent.length || natural(a.file, b.file))[0];
}

const cleanTitle = (t) =>
  capitalise(
    t
      .replace(/^Example:\s*/i, '')
      .replace(/\s*\((?:AIM|multi-file)[^)]*\)\s*$/i, '')
      .replace(/^AIM\s+/, '')
      .replace(/\s+example$/i, '')
      .trim(),
  );

const examples = [];
for (const dir of [...publishedDirs].filter((d) => /^examples\/[^/]+$/.test(d)).sort(natural)) {
  const own = files.filter((f) => f.startsWith(`${dir}/`));
  const kindOrder = { intent: 0, mapping: 1, entries: 2 };
  const inTree = (f) => f.startsWith(`${dir}/aim/`);
  const infos = own
    .filter((f) => f.endsWith('.aim'))
    .map((f) => aims.get(f))
    .sort(
      (a, b) =>
        inTree(b.file) - inTree(a.file) ||
        natural(a.intent, b.intent) ||
        (kindOrder[a.kind] ?? 3) - (kindOrder[b.kind] ?? 3) ||
        natural(a.file, b.file),
    );
  if (!infos.length) continue;
  const readmeFile = `${dir}/README.md`;
  const readme = published.has(readmeFile) ? read(readmeFile) : '';
  const h1 = (readme.match(/^# (.+)$/m) || [])[1] || baseOf(dir);
  const agents = published.has(`${dir}/AGENTS.md`) ? read(`${dir}/AGENTS.md`) : '';
  const version =
    frontmatter(agents).data.aim_version ||
    (h1.match(/\(AIM ([^)]+)\)/) || [])[1] ||
    (agents.match(/\*\*AIM ([^*]+)\*\*/) || [])[1] ||
    '';
  const rootInfo = rootIntent(infos);
  examples.push({
    dir,
    name: baseOf(dir),
    title: cleanTitle(h1),
    version,
    current: version.split('.')[0] === specVersion.split('.')[0],
    readme,
    files: own,
    infos,
    root: rootInfo,
    summary: rootInfo ? rootInfo.summary : '',
    counts: countsOf(infos),
  });
}
for (const f of files.filter((x) => /^examples\/[^/]+\.aim$/.test(x))) {
  const info = aims.get(f);
  examples.push({
    dir: '',
    file: f,
    name: baseOf(f),
    title: info.title || baseOf(f),
    version: '',
    current: false,
    single: true,
    readme: '',
    files: [f],
    infos: [info],
    root: info,
    summary: info.summary,
    counts: countsOf([info]),
  });
}
const exampleOf = (file) => examples.find((e) => (e.dir ? file.startsWith(`${e.dir}/`) : e.file === file));

// The name a model file is listed under: its own name inside the aim/ tree, its path elsewhere.
const fileLabel = (example, f) => (f.startsWith(`${example.dir}/aim/`) ? baseOf(f) : f.slice(example.dir.length + 1));
const breakable = (label) => esc(label).replace(/([./])/g, '$1<wbr>');

/* ---------- pictures ---------- */

const declaredVerbs = new Set([...specSource.matchAll(/^\| `([a-z-]+)` \|.*\| declared \|$/gm)].map((m) => m[1]));
if (!declaredVerbs.size) warn('the specification lists no declared verbs, so the pictures show no edges');

const pictures = new Map(); // .aim file -> { graph, states }
for (const info of aims.values()) {
  if (info.kind !== 'intent') continue;
  const hrefFor = (address) => {
    const hit = resolveAddress(address, info.file);
    return hit ? `/${hit.file}.html${hit.line ? `#L${hit.line}` : ''}` : null;
  };
  const graph = await relationGraph(info, { verbs: declaredVerbs, facetTypes, hrefFor, base: `/${info.file}.html` });
  const states = [];
  for (const state of info.states) {
    const svg = await stateDiagram(state);
    if (svg) states.push({ name: state.name, line: state.line, svg });
  }
  pictures.set(info.file, { graph, states });
}

const LEGEND =
  '<span class="legend"><span><i class="lg lg-edge"></i>a declared edge and its verb</span><span><i class="lg lg-data"></i>refs or holds, from a Schema</span><span><i class="lg lg-ext"></i>in another intent</span><span>✓ a requirement it satisfies</span></span>';

function graphFigure(info, { intro = '' } = {}) {
  const pic = pictures.get(info.file);
  if (!pic || !pic.graph) return '';
  const g = pic.graph;
  return `<figure class="picture-figure">
<div class="picture-scroll" tabindex="0">${g.svg}</div>
<figcaption>${intro}${g.nodes} facets and ${g.edges} edges${g.outside ? `, reaching ${g.outside} ${g.outside === 1 ? 'node' : 'nodes'} outside this intent` : ''}, drawn from what the file declares. Each box leads to its lines. ${LEGEND}</figcaption>
</figure>`;
}

function stateFigures(info) {
  const pic = pictures.get(info.file);
  if (!pic || !pic.states.length) return '';
  return pic.states
    .map(
      (st) => `<figure class="picture-figure picture-small">
<div class="picture-scroll" tabindex="0">${st.svg}</div>
<figcaption><a href="/${info.file}.html#L${st.line}">State ${esc(st.name)}</a>: how its value may move, and the operation behind each move. A dot marks the initial state, a double line a final one.</figcaption>
</figure>`,
    )
    .join('');
}

function treeFigure(example, { intro = 'The tree of this model: ' } = {}) {
  const intents = example.infos
    .filter((i) => i.kind === 'intent' && i.file.startsWith(`${example.dir}/aim/`))
    .map((i) => ({ intent: i.intent, title: i.title, nature: i.nature, parent: i.parent, children: i.children, href: `/${i.file}.html` }));
  const svg = intentTree(intents);
  if (!svg) return '';
  return `<figure class="picture-figure">
<div class="picture-scroll" tabindex="0">${svg}</div>
<figcaption>${intro}${intents.length} intents, each a file of its own. A child extends its parent's namespace by one segment. Each box leads to its file.</figcaption>
</figure>`;
}

const kindBadge = (kind) => (kind && kind !== 'intent' ? `<span class="badge">${esc(kind)}</span>` : '');

function exampleNav(example, currentFile) {
  if (example.single) return '';
  const link = (f, label, extra = '') =>
    `<li><a href="/${viewUrl(f)}"${f === currentFile ? ' aria-current="page"' : ''} title="${attr(f.slice(example.dir.length + 1))}">${breakable(label)}${extra}</a></li>`;
  const aimFiles = example.infos.map((i) => i.file);
  const others = example.files.filter((f) => !f.endsWith('.aim') && baseOf(f) !== 'README.md');
  return `<nav class="files" aria-label="Files of this example">
<p class="side-title">${esc(example.title)}</p>
<ol>
<li><a href="/${example.dir}/"${currentFile === `${example.dir}/README.md` ? ' aria-current="page"' : ''}>Overview</a></li>
</ol>
<p class="side-title">The model</p>
<ol>${aimFiles.map((f) => link(f, fileLabel(example, f), kindBadge(aims.get(f).kind))).join('')}</ol>
${others.length ? `<p class="side-title">Beside it</p><ol>${others.map((f) => link(f, f.slice(example.dir.length + 1))).join('')}</ol>` : ''}
</nav>`;
}

// Where a published file is looked at: its page if it has one, else the file.
function viewUrl(f) {
  if (/(^|\/)README\.md$/.test(f) && dirOf(f)) return `${dirOf(f)}/`;
  if (f.endsWith('.md')) return f.replace(/\.md$/, '.html');
  if (f.endsWith('.aim') || TEXT_VIEW.has(path.extname(f))) return `${f}.html`;
  return f;
}

function exampleCard(e) {
  const href = e.single ? `/${viewUrl(e.file)}` : `/${e.dir}/`;
  const fileCount = e.infos.length;
  return `<a class="card example-card" href="${href}">
<span class="card-meta">${e.version ? `<span class="tag${e.current ? ' tag-current' : ''}">AIM ${esc(e.version)}</span>` : '<span class="tag">single file</span>'}<span>${fileCount} ${fileCount === 1 ? 'file' : 'files'}</span></span>
<h3>${esc(e.title)}</h3>
<p>${e.summary ? renderInline(e.summary, e.root.file) : ''}</p>
<p class="card-foot">${e.counts.map(esc).join(' · ')}</p>
</a>`;
}

/* ---------- pages for .md files ---------- */

const afterTitle = (html, insert) => {
  const at = html.indexOf('</h1>');
  return at < 0 ? insert + html : html.slice(0, at + 5) + '\n' + insert + html.slice(at + 5);
};

const docTitles = new Map();
const docLeads = new Map();

function buildDoc(file) {
  const src = read(file);
  const fm = frontmatter(src);
  const rendered = renderMarkdown(fm.body, file);
  let html = rendered.html;
  const h1 = rendered.headings.find((h) => h.depth === 1);
  const title = h1 ? h1.text : baseOf(file);
  const firstPara = (html.match(/<p>([\s\S]*?)<\/p>/) || [])[1] || '';
  const description = firstSentence(stripTags(firstPara)).slice(0, 300);
  docTitles.set(file, title);
  docLeads.set(file, description);
  if (fm.head) {
    html = afterTitle(html, `<details class="frontmatter"><summary>File header</summary><pre class="code aim"><code>${fm.head.split('\n').map(yamlLine).join('\n')}</code></pre></details>\n`);
  }
  return { file, title, description, html, headings: rendered.headings };
}

const docs = files.filter((f) => f.endsWith('.md')).map(buildDoc);

// The numbers of the current specification, for § references.
const specDoc = docs.find((d) => d.file === 'specification.md');
for (const h of specDoc.headings) {
  const m = h.depth === 2 ? h.text.match(/^(\d+)\. /) : h.depth === 3 ? h.text.match(/^(\d+\.\d+) /) : null;
  if (m) sectionIds.set(m[1], h.id);
}

for (const doc of docs) {
  const { file } = doc;
  const example = exampleOf(file);
  const isReadme = baseOf(file) === 'README.md' && dirOf(file);
  if (example && isReadme && dirOf(file) === example.dir) continue; // the example page shows it
  const outFile = isReadme ? `${dirOf(file)}/index.html` : file.replace(/\.md$/, '.html');
  let html = doc.html;
  if (CURRENT_SECTION_DOCS.has(file)) html = linkSections(html, file === 'specification.md' ? '' : '/specification.html');
  const isSpec = file === 'specification.md';
  const intro = isSpec
    ? `<div class="doc-banner"><p><strong>For an agent:</strong> read the specification as Markdown at its canonical address.</p><p class="copy-row"><code>${ORIGIN}/specification.md</code><button type="button" class="copy" data-copy="${ORIGIN}/specification.md">Copy</button></p></div>`
    : '';
  if (intro) html = afterTitle(html, intro);
  const side = example ? exampleNav(example, file) : tocOf(doc.headings);
  emit(
    outFile,
    docLayout({
      file,
      title: doc.title,
      description: doc.description,
      url: `/${isReadme ? `${dirOf(file)}/` : outFile}`,
      content: `<div class="prose${isSpec ? ' spec' : ''}">${html}</div>`,
      side,
      tools: sourceLinks(file),
    }),
    { title: doc.title },
  );
}

/* ---------- pages for .aim files and other text ---------- */

function outlineOf(info) {
  const items = info.nodes
    .map((n) =>
      n.name
        ? `<li><a href="#L${n.line}"><span class="o-type">${esc(n.type)}</span> ${esc(n.name)}</a></li>`
        : `<li><a href="#L${n.line}">${esc(n.type)}</a></li>`,
    )
    .join('');
  return items ? `<nav class="toc outline" aria-label="In this file"><p class="side-title">In this file</p><ol>${items}</ol></nav>` : '';
}

for (const info of aims.values()) {
  const { file } = info;
  const text = read(file);
  const example = exampleOf(file);
  const resolve = (address) => {
    const hit = resolveAddress(address, file);
    if (!hit) return null;
    return `${relUrl(file, `${hit.file}.html`)}${hit.line ? `#L${hit.line}` : ''}`;
  };
  const code = highlightAim(text, { numbered: true, resolve });
  const title = `${baseOf(file)}`;
  const facts = [info.intent ? `intent <code>${esc(info.intent)}</code>` : '', info.kind ? `kind <code>${esc(info.kind)}</code>` : '']
    .filter(Boolean)
    .join(' · ');
  const content = `<header class="file-head">
<h1>${esc(info.title || baseOf(file))}</h1>
<p class="file-facts"><code>${esc(baseOf(file))}</code>${facts ? ` · ${facts}` : ''}</p>
</header>
${info.kind === 'intent' ? graphFigure(info) + stateFigures(info) : ''}
<pre class="code aim numbered"><code>${code}</code></pre>`;
  const side = (example && !example.single ? exampleNav(example, file) : '') + outlineOf(info);
  emit(
    `${file}.html`,
    docLayout({
      file,
      title: `${info.title || title} (${baseOf(file)})`,
      description: info.summary || `${baseOf(file)}, an AIM file.`,
      url: `/${file}.html`,
      content,
      side,
      wide: true,
      tools: sourceLinks(file),
    }),
    { title },
  );
}

for (const file of files.filter((f) => TEXT_VIEW.has(path.extname(f)))) {
  const text = read(file).replace(/\n$/, '');
  const example = exampleOf(file);
  const code = text
    .split('\n')
    .map((line, i) => `<span class="line" id="L${i + 1}">${esc(line)}</span>`)
    .join('');
  emit(
    `${file}.html`,
    docLayout({
      file,
      title: baseOf(file),
      description: `${baseOf(file)}, a file beside the model.`,
      url: `/${file}.html`,
      content: `<header class="file-head"><h1>${esc(baseOf(file))}</h1></header><pre class="code numbered plain"><code>${code}</code></pre>`,
      side: example && !example.single ? exampleNav(example, file) : '',
      wide: true,
      tools: sourceLinks(file),
    }),
    { title: baseOf(file) },
  );
}

/* ---------- example pages and the gallery ---------- */

for (const e of examples.filter((x) => !x.single)) {
  const readmeFile = `${e.dir}/README.md`;
  const doc = docs.find((d) => d.file === readmeFile);
  const fileRows = e.infos
    .map(
      (info) => `<li><a href="/${viewUrl(info.file)}"><span class="file-name">${breakable(fileLabel(e, info.file))}</span>${kindBadge(info.kind)}<span class="file-note">${
        info.kind === 'entries'
          ? `${info.rows} ${info.rows === 1 ? 'entry' : 'entries'}`
          : esc(countsOf([info]).slice(0, 4).join(' · '))
      }</span></a></li>`,
    )
    .join('');
  const glance = e.root
    ? `<section class="glance">${treeFigure(e)}${graphFigure(e.root, { intro: `<a href="/${viewUrl(e.root.file)}"><code>${esc(baseOf(e.root.file))}</code></a>: ` })}${stateFigures(e.root)}</section>`
    : '';
  let readmeHtml = doc ? doc.html : `<h1>${esc(e.title)}</h1>`;
  const h1End = readmeHtml.indexOf('</h1>');
  const leadEnd = h1End < 0 ? -1 : readmeHtml.indexOf('</p>', h1End);
  const nextBlock = h1End < 0 ? '' : readmeHtml.slice(h1End + 5).trimStart();
  if (glance && leadEnd > 0 && nextBlock.startsWith('<p>')) readmeHtml = `${readmeHtml.slice(0, leadEnd + 4)}\n</div>${glance}<div class="prose">${readmeHtml.slice(leadEnd + 4)}`;
  else if (glance) readmeHtml = afterTitle(readmeHtml, `</div>${glance}<div class="prose">`);
  const content = `<div class="example-head">
<p class="eyebrow">${e.version ? `Example · written for AIM ${esc(e.version)}` : 'Example'}</p>
</div>
<div class="prose">${readmeHtml}</div>
<section class="model-files">
<h2>The model</h2>
<ul class="file-list">${fileRows}</ul>
</section>`;
  emit(
    `${e.dir}/index.html`,
    docLayout({
      file: readmeFile,
      title: `${e.title} — example`,
      description: e.summary ? stripTags(renderInline(e.summary, e.root.file)) : doc ? doc.description : '',
      url: `/${e.dir}/`,
      content,
      side: exampleNav(e, readmeFile),
      tools: published.has(readmeFile) ? sourceLinks(readmeFile) : '',
      trail: `${e.dir}/`,
    }),
    { title: e.title },
  );
}

const chapterOrder = [...specSource.matchAll(/^`aim\/([^`/]+)\/[^`]+\.aim`$/gm)].map((m) => m[1]);
const orderOf = (e) => {
  const at = chapterOrder.findIndex((name) => published.has(`${e.dir}/aim/${name}/${name}.aim`));
  return at < 0 ? chapterOrder.length : at;
};
const firstVersion = (e) => (e.version.match(/\d+(\.\d+)?/) || ['0'])[0];
const currentExamples = examples.filter((e) => e.current).sort((a, b) => orderOf(a) - orderOf(b));
const earlierExamples = examples
  .filter((e) => !e.current)
  .sort((a, b) => natural(firstVersion(b), firstVersion(a)) || natural(a.name, b.name));
const specChapter2 = sectionIds.get('2');

emit(
  'examples/index.html',
  shell({
    title: 'Examples',
    description: 'Whole AIM models to read: the five the specification prints, and the examples kept from earlier versions.',
    url: '/examples/',
    bodyClass: 'is-index',
    body: `<div class="wrap section first">
<p class="eyebrow">Examples</p>
<h1>Whole models to read</h1>
<p class="lede">Every example is a complete model, shown file by file with its edges linked. The files are served as they are in the repository, so an agent can read them too.</p>
<h2 class="group-title">Written for AIM ${esc(specVersion.split('.')[0])}</h2>
<p class="group-note">The five whole models that <a href="/specification.html#${specChapter2}">chapter 2 of the specification</a> prints, each beside the words it was made from${published.has('examples/check.py') ? `, checked by <a href="/examples/check.py.html"><code>examples/check.py</code></a>` : ''}.</p>
<div class="cards">${currentExamples.map(exampleCard).join('')}</div>
<h2 class="group-title">From earlier versions</h2>
<p class="group-note">Kept as written for the version each names. They cite that version's section numbers, and a current reader reads their older spellings as the current forms.</p>
<div class="cards">${earlierExamples.map(exampleCard).join('')}</div>
</div>`,
  }),
  { title: 'Examples' },
);

/* ---------- folder indexes ---------- */

const versionOf = (name) => (name.match(/^(\d+)\.(\d+)/) || []).slice(1).map(Number);
function folderIndex(dir) {
  const entries = [];
  const subdirs = [...publishedDirs].filter((d) => dirOf(d) === dir).sort(natural);
  for (const d of subdirs) entries.push({ href: `/${d}/`, name: `${baseOf(d)}/`, title: '', lead: '' });
  let own = files.filter((f) => dirOf(f) === dir);
  if (dir === 'proposals') {
    own = own.sort((a, b) => {
      const x = versionOf(baseOf(a));
      const y = versionOf(baseOf(b));
      if (!x.length || !y.length) return y.length - x.length || natural(a, b);
      return y[0] - x[0] || y[1] - x[1] || natural(a, b);
    });
  }
  for (const f of own) {
    const info = aims.get(f);
    entries.push({
      href: `/${viewUrl(f)}`,
      name: baseOf(f),
      title: docTitles.get(f) || (info ? info.title : ''),
      lead: docLeads.get(f) || (info ? info.summary : ''),
    });
  }
  const heading = { reference: 'Reference', guides: 'Guides', proposals: 'Proposals' }[dir] || dir;
  const notes = {
    reference: 'Kept beside the specification and not needed to write or read a model.',
    guides: 'Habits for shaping a model that have worked. Advice, not rules: no checker enforces it.',
    proposals: 'The proposal behind each version, with its decisions and reviews. Each cites the section numbers of its own version.',
  };
  const list = entries
    .map(
      (e) => `<li><a href="${e.href}"><span class="entry-title">${esc(e.title || e.name)}</span>${e.title ? `<span class="entry-name">${esc(e.name)}</span>` : ''}${e.lead ? `<span class="entry-lead">${esc(e.lead)}</span>` : ''}</a></li>`,
    )
    .join('');
  return shell({
    title: capitalise(heading),
    description: notes[dir] || `The files under ${dir}/ of the AIM repository.`,
    url: `/${dir}/`,
    bodyClass: 'is-index',
    body: `<div class="wrap narrow section first">
${crumbs(`${dir}/`)}
<h1>${esc(capitalise(heading))}</h1>
${notes[dir] ? `<p class="lede">${esc(notes[dir])}</p>` : ''}
<ul class="entries">${list}</ul>
</div>`,
  });
}

for (const dir of [...publishedDirs].sort(natural)) {
  if (!written.has(`${dir}/index.html`)) emit(`${dir}/index.html`, folderIndex(dir), { title: dir });
}

/* ---------- the landing page ---------- */

// A small picture of the graph for the landing page, drawn from the edges of a
// real example: one Operation, who invokes it, and what it changes and announces.
function heroGraph() {
  for (const e of currentExamples) {
    for (const info of e.infos.filter((i) => i.kind === 'intent')) {
      const edgesOf = (node) => info.edges.filter((x) => x.from === node);
      for (const op of info.nodes.filter((n) => n.type === 'Operation' && n.name)) {
        const address = `${info.intent}#Operation:${op.name}`;
        const out = edgesOf(op);
        const mutates = out.find((x) => x.verb === 'mutates');
        const emits = out.find((x) => x.verb === 'emits');
        const satisfies = out.find((x) => x.verb === 'satisfies');
        const invoker = info.edges.find((x) => x.verb === 'invokes' && x.to === address && x.from.type === 'Persona');
        if (!mutates || !emits || !satisfies || !invoker) continue;
        const label = (to) => {
          const m = to.match(/#(\w+)(?::([\w-]+)|\[([^\]]+)\])/);
          return m ? { type: m[1] === 'Requirements' ? 'Requirement' : m[1], name: m[2] || m[3] } : null;
        };
        const nodes = [
          { ...{ type: 'Persona', name: invoker.from.name }, x: 8, y: 14 },
          { ...label(mutates.to), x: 262, y: 14 },
          { type: 'Operation', name: op.name, x: 125, y: 137, main: true },
          { ...label(satisfies.to), x: 8, y: 264 },
          { ...label(emits.to), x: 262, y: 264 },
        ];
        if (nodes.some((n) => !n.name)) continue;
        const box = (n) => {
          const w = n.main ? 210 : 190;
          return `<g class="g-node${n.main ? ' g-main' : ''}"><rect x="${n.x}" y="${n.y}" width="${w}" height="56" rx="12"/><text class="g-type" x="${n.x + 16}" y="${n.y + 23}">${esc(n.type.toUpperCase())}</text><text class="g-name" x="${n.x + 16}" y="${n.y + 42}">${esc(n.name)}</text></g>`;
        };
        const edge = (d, verb, x, y) =>
          `<path class="g-edge" d="${d}" marker-end="url(#g-arrow)"/><rect class="g-verb-bg" x="${x - verb.length * 3.7 - 7}" y="${y - 11}" width="${verb.length * 7.4 + 14}" height="20" rx="10"/><text class="g-verb" x="${x}" y="${y + 3.5}" text-anchor="middle">${verb}</text>`;
        return `<figure class="hero-graph">
<svg viewBox="0 0 460 334" role="img" aria-label="${attr(`${nodes[0].name} invokes ${op.name}, which mutates ${nodes[1].name}, emits ${nodes[4].name} and satisfies ${nodes[3].name}.`)}">
<defs><marker id="g-arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M1 1.5 9 5 1 8.500Z"/></marker></defs>
${edge('M103 70 L186 135', 'invokes', 140, 103)}
${edge('M274 137 L357 72', 'mutates', 320, 103)}
${edge('M186 193 L103 262', 'satisfies', 140, 229)}
${edge('M274 193 L357 262', 'emits', 320, 229)}
${nodes.map(box).join('')}
</svg>
<figcaption>Nodes and typed edges, as written in the <a href="/${e.dir}/">${esc(e.title.toLowerCase())}</a> example.</figcaption>
</figure>`;
      }
    }
  }
  return '';
}

function landing() {
  const readme = read('README.md');
  const sections = sectionsOf(readme);
  const { md } = markdown(readme, 'README.md');
  const parse = (tokens) => {
    const copy = [...tokens];
    copy.links = {};
    return md.parser(copy);
  };
  const need = (name) => {
    const s = sections.get(name);
    if (!s) warn(`README.md has no section "${name}"; the landing page leaves it out`);
    return s;
  };

  // Hero: the paragraph of the README that says what AIM is.
  const what = md.lexer(readme).find((t) => t.type === 'paragraph' && /^AIM is /.test(t.text));
  if (!what) fail('README.md has no paragraph starting "AIM is " to open the landing page with');
  const whatFirst = firstSentence(what.text);
  const whatRest = what.text.slice(whatFirst.length).trim();

  // Words and the model made from them: chapter 2 of the specification.
  const specTokens = markdown(specSource, 'specification.md').md.lexer(specSource);
  const chapter = (title) => {
    const found = [];
    let on = false;
    for (const t of specTokens) {
      if (t.type === 'heading' && t.depth === 2) on = title.test(t.text);
      else if (on) found.push(t);
    }
    return found;
  };
  const specInline = (text) => linkSections(renderInline(text, 'specification.md'), '/specification.html');
  const models = [];
  let inChapter = false;
  let chapterLead = '';
  let model = null;
  let pendingPath = null;
  for (const t of specTokens) {
    if (t.type === 'heading' && t.depth === 2) {
      inChapter = /^2\. /.test(t.text);
      continue;
    }
    if (!inChapter) continue;
    if (t.type === 'heading' && t.depth === 3) {
      model = { title: t.text, words: '', files: [], note: '' };
      models.push(model);
      continue;
    }
    if (!model) {
      if (t.type === 'paragraph' && !chapterLead) chapterLead = firstSentence(t.text);
      continue;
    }
    if (t.type === 'paragraph') {
      const made = t.text.match(/^Made from:\s*"([\s\S]*)"\s*$/);
      const only = t.tokens.length === 1 && t.tokens[0].type === 'codespan' ? t.tokens[0].text : null;
      if (made) model.words = made[1];
      else if (only) pendingPath = only;
      else if (!model.note) model.note = t.text;
    } else if (t.type === 'code' && pendingPath) {
      model.files.push({ path: pendingPath, text: t.text });
      pendingPath = null;
    }
  }
  const shown = models
    .filter((m) => m.words && m.files.length)
    .map((m) => {
      const example = examples.find((e) => e.dir && published.has(`${e.dir}/${m.files[0].path}`));
      return { ...m, example };
    });
  if (!shown.length) warn('chapter 2 of the specification yielded no models; the landing page shows none');

  const tabs = shown
    .map(
      (m, i) => `<button type="button" role="tab" id="tab-${i}" aria-controls="panel-${i}" aria-selected="${i === 0}" ${i === 0 ? '' : 'tabindex="-1"'}>${esc(m.title)}</button>`,
    )
    .join('');
  const panels = shown
    .map((m, i) => {
      const first = m.files[0];
      const href = m.example ? `/${m.example.dir}/` : '';
      const fileHref = m.example ? `/${m.example.dir}/${first.path}.html` : '';
      const more = m.files.length - 1;
      return `<div class="model-panel" role="tabpanel" id="panel-${i}" aria-labelledby="tab-${i}"${i === 0 ? '' : ' hidden'}>
<div class="words">
<p class="eyebrow">The words</p>
<blockquote>${renderInline(m.words, 'specification.md')}</blockquote>
<p class="words-note">${renderInline(firstSentence(m.note), 'specification.md')}</p>
${href ? `<p class="words-links"><a class="text-link" href="${href}">Read the whole model</a>${more > 0 ? `<span>${more + 1} files</span>` : ''}</p>` : ''}
</div>
<figure class="window">
<figcaption><span class="dots" aria-hidden="true"><i></i><i></i><i></i></span><span class="window-title">${esc(first.path)}</span>${fileHref ? `<a href="${fileHref}">Open</a>` : ''}</figcaption>
<pre class="code aim" tabindex="0"><code>${highlightAim(first.text)}</code></pre>
</figure>
</div>`;
    })
    .join('');

  // Shared knowledge: who said each line, and the context of a node. Every
  // sentence here is the specification's own, taken from chapters 1, 6 and 10.
  const chapterId = (title) => (specDoc.headings.find((h) => h.depth === 2 && title.test(h.text)) || {}).id || '';
  const paragraphs = (tokens) => tokens.filter((t) => t.type === 'paragraph');
  const beforeFirstH3 = (tokens) => {
    const at = tokens.findIndex((t) => t.type === 'heading' && t.depth === 3);
    return at < 0 ? tokens : tokens.slice(0, at);
  };
  let sharedHtml = '';
  {
    const pictureCh = chapter(/^\d+\. The picture$/);
    const entriesCh = chapter(/^\d+\. Entries$/);
    const contextCh = chapter(/^\d+\. Context$/);
    const statement = firstSentence((paragraphs(pictureCh)[0] || { text: '' }).text);

    // Who said each line
    const answers = pictureCh.find((t) => t.type === 'table');
    const question = answers ? (answers.rows.find((r) => r[1] && r[1].text.trim() === 'Entries') || [])[0] : null;
    const apart = paragraphs(beforeFirstH3(entriesCh)).find((t) => /^An entry keeps/.test(t.text)) || paragraphs(beforeFirstH3(entriesCh))[1];
    const whoAt = entriesCh.findIndex((t) => t.type === 'heading' && t.depth === 3 && /^Who said each line$/.test(t.text));
    const whoRest = whoAt < 0 ? [] : entriesCh.slice(whoAt + 1);
    const ownLine = firstSentence((paragraphs(whoRest)[0] || { text: '' }).text);
    const trailers = whoRest.find((t) => t.type === 'table');
    const proposed = trailers ? trailers.rows[0] : null;
    let entry = null;
    for (const m of shown) {
      for (const f of m.files) {
        if (entry || !/— from: proposed by/.test(f.text)) continue;
        const blocks = f.text.split(/^(?=## )/m).filter((b) => b.startsWith('## '));
        const block = blocks.find((b) => /— from: proposed by/.test(b) && /^### Text/m.test(b)) || blocks.find((b) => /— from: proposed by/.test(b));
        if (block) entry = { model: m, file: f, text: block.trimEnd() };
      }
    }
    const entryNote = entry ? (entry.model.note.split(/(?<=[.!?])\s+/).find((x) => /proposed/.test(x)) || '') : '';
    const entriesHtml =
      apart && entry
        ? `<div class="split shared-entries">
<div>
<h3>${question ? specInline(question.text) : 'Who said each line'}</h3>
<p>${specInline(apart.text)}</p>
<ul class="marks">
${ownLine ? `<li><span class="origin origin-own">no mark</span><span>${specInline(ownLine)}</span></li>` : ''}
${proposed ? `<li><span class="origin origin-proposed">${specInline(proposed[0].text)}</span><span>${specInline(firstSentence(proposed[1].text))}</span></li>` : ''}
</ul>
<p><a class="text-link" href="/specification.html#${chapterId(/^\d+\. Entries$/)}">Entries, in the specification</a></p>
</div>
<figure class="window">
<figcaption><span class="dots" aria-hidden="true"><i></i><i></i><i></i></span><span class="window-title">${esc(entry.file.path)}</span>${entry.model.example ? `<a href="/${entry.model.example.dir}/${entry.file.path}.html">Open</a>` : ''}</figcaption>
<pre class="code aim" tabindex="0"><code>${highlightAim(entry.text, { kind: 'entries' })}</code></pre>
${entryNote ? `<p class="window-note">${specInline(entryNote)}</p>` : ''}
</figure>
</div>`
        : '';

    // The context of a node
    const lead = (paragraphs(contextCh)[0] || { text: '' }).text;
    const leadFirst = firstSentence(lead);
    const tables = contextCh.filter((t) => t.type === 'table');
    const parts = tables.find((t) => t.header.length === 3 && /^Part$/i.test(t.header[0].text.trim()));
    const forAt = contextCh.findIndex((t) => t.type === 'paragraph' && /^For `[^`]+`/.test(t.text));
    const worked = forAt < 0 ? null : contextCh.slice(forAt + 1).find((t) => t.type === 'table');
    const subject = forAt < 0 ? '' : contextCh[forAt].text.match(/^For `([^`]+)`/)[1];
    let contextHtml = '';
    if (lead && parts && worked && parts.rows.length === 5) {
      const held = new Map(worked.rows.map((r) => [r[0].text.trim(), r[1].text]));
      const places = ['node', 'names', 'from', 'said', 'above'];
      const subjectInfo = [...aims.values()].find((i) => i.kind === 'intent' && i.intent === subject.split('#')[0] && (exampleOf(i.file) || {}).current);
      const hit = subjectInfo ? resolveAddress(subject, subjectInfo.file) : null;
      const subjectHtml = hit ? `<a href="/${hit.file}.html${hit.line ? `#L${hit.line}` : ''}"><code>${esc(subject)}</code></a>` : `<code>${esc(subject)}</code>`;
      const cells = parts.rows
        .map((r, i) => {
          const name = r[0].text.trim();
          const holds = held.get(name);
          const body = `<p class="ctx-name">${specInline(name)}</p>${i === 0 ? `<p class="ctx-addr">${subjectHtml}</p>` : ''}${holds ? `<p class="ctx-holds">${specInline(holds)}</p>` : ''}<p class="ctx-def">${specInline(r[1].text)}</p>`;
          return `<div class="${i === 0 ? 'ctx-node' : 'ctx-part'} ctx-${places[i]}">${body}</div>`;
        })
        .join('');
      const list = contextCh.find((t) => t.type === 'list');
      const wanted = ['Derived, never authored', 'One step', 'Context informs'];
      const items = (list ? list.items : []).map((item) => leadAndRest(item.text)).filter(Boolean);
      const chosen = wanted.map((w) => items.find((x) => x.lead === w)).filter(Boolean);
      const points = (chosen.length === wanted.length ? chosen : items.slice(0, 3))
        .map((x) => `<div class="card"><h3>${specInline(x.lead)}</h3><p>${specInline(x.rest)}</p></div>`)
        .join('');
      contextHtml = `<div class="shared-context">
<h3>${specInline(leadFirst)}</h3>
<p class="lede">${specInline(lead.slice(leadFirst.length).trim())}</p>
<figure class="context-figure">
<div class="context">${cells}</div>
<figcaption>The context of one operation of the ${subjectInfo ? `<a href="/${exampleOf(subjectInfo.file).dir}/">${esc(exampleOf(subjectInfo.file).title.toLowerCase())}</a>` : ''} example, as the specification derives it. The upper line of each part is what it holds here, the lower line what it holds for any node.</figcaption>
</figure>
<div class="cards cards-3">${points}</div>
<p class="section-links"><a class="text-link" href="/specification.html#${chapterId(/^\d+\. Context$/)}">Context, in the specification</a></p>
</div>`;
    } else {
      warn('the Context chapter of the specification no longer has its five-part table and worked example; the landing page leaves the picture out');
    }
    if (statement && (entriesHtml || contextHtml)) {
      sharedHtml = `<section class="section tinted shared"><div class="wrap">
<p class="eyebrow">Shared between people and AI</p>
<h2>${specInline(statement)}</h2>
${entriesHtml}
${contextHtml}
</div></section>`;
    } else {
      warn('the specification no longer opens the way the landing page expects; the section on shared knowledge is left out');
    }
  }

  // Why AIM
  const why = need('Why AIM');
  let whyHtml = '';
  if (why) {
    const list = why.find((t) => t.type === 'list');
    const after = why.filter((t) => t.type === 'paragraph');
    const cards = (list ? list.items : [])
      .map((item) => {
        const parts = leadAndRest(item.text);
        return parts
          ? `<div class="card"><h3>${renderInline(parts.lead, 'README.md')}</h3><p>${renderInline(capitalise(parts.rest), 'README.md')}</p></div>`
          : `<div class="card"><p>${renderInline(item.text, 'README.md')}</p></div>`;
      })
      .join('');
    whyHtml = `<section class="section tinted"><div class="wrap">
<p class="eyebrow">Why AIM</p>
<h2>Intent that is written down, versioned and checked</h2>
<div class="cards cards-2">${cards}</div>
${after.length ? `<p class="aside">${renderInline(after[after.length - 1].text, 'README.md')}</p>` : ''}
</div></section>`;
  }

  // A model is a graph
  const format = need('File format at a glance');
  let formatHtml = '';
  if (format) {
    const code = format.find((t) => t.type === 'code');
    const para = format.find((t) => t.type === 'paragraph');
    if (code && para) {
      const graphOf = (e) => (pictures.get(e.root && e.root.file) || {}).graph;
      const graphExample = [...currentExamples].filter(graphOf).sort((a, b) => graphOf(b).edges - graphOf(a).edges)[0];
      const treeExample = [...examples].filter((e) => !e.single).sort((a, b) => b.infos.length - a.infos.length)[0];
      const treeLine = (chapter(/^\d+\. Graph identity and derivation$/).find((t) => t.type === 'paragraph') || { text: '' }).text.match(/Tree position[^.]*\./);
      const drawn = `${
        graphExample
          ? `<div class="drawn"><h3>One model, drawn whole</h3>${graphFigure(graphExample.root, { intro: `<a href="/${graphExample.dir}/">${esc(graphExample.title)}</a>: ` })}${stateFigures(graphExample.root)}</div>`
          : ''
      }${
        treeExample && treeFigure(treeExample)
          ? `<div class="drawn"><h3>And a tree of intents</h3>${treeLine ? `<p class="drawn-lead">${specInline(treeLine[0])}</p>` : ''}${treeFigure(treeExample, { intro: `<a href="/${treeExample.dir}/">${esc(treeExample.title)}</a>: ` })}</div>`
          : ''
      }`;
      formatHtml = `<section class="section"><div class="wrap"><div class="split">
<div>
<p class="eyebrow">The file format</p>
<h2>A model is a graph, written as Markdown</h2>
<p>${renderInline(para.text, 'README.md')}</p>
<p><a class="text-link" href="/specification.html#${sectionIds.get('5') || ''}">The edges of the language</a></p>
</div>
<figure class="window">
<figcaption><span class="dots" aria-hidden="true"><i></i><i></i><i></i></span><span class="window-title">${esc((code.text.match(/^aim:\s*(\S+)/m) || [])[1] || 'model')}.aim</span></figcaption>
<pre class="code aim" tabindex="0"><code>${highlightAim(code.text)}</code></pre>
</figure>
</div>${drawn}</div></section>`;
    }
  }

  // What's new
  const newsName = [...sections.keys()].find((k) => k.startsWith("What's new in"));
  let newsHtml = '';
  if (newsName) {
    const paras = sections.get(newsName).filter((t) => t.type === 'paragraph').map((t) => leadAndRest(t.text)).filter(Boolean);
    const status = paras.find((p) => p.lead === 'Status');
    const cards = paras
      .filter((p) => p !== status)
      .map((p) => `<div class="card"><h3>${renderInline(p.lead, 'README.md')}</h3><p>${renderInline(p.rest, 'README.md')}</p></div>`)
      .join('');
    newsHtml = `<section class="section"><div class="wrap">
<p class="eyebrow">Release</p>
<h2>${esc(newsName)}</h2>
${status ? `<p class="status"><strong>Status.</strong> ${renderInline(status.rest, 'README.md')}</p>` : ''}
<div class="cards cards-3 cards-text">${newsName.endsWith(` ${specVersion}`) ? linkSections(cards, '/specification.html') : cards}</div>
<p class="section-links"><a class="text-link" href="/README.html">Notes on every release</a><a class="text-link" href="/reference/versions.html">What each version added</a></p>
</div></section>`;
  } else {
    warn('README.md has no "What\'s new in" section; the landing page leaves it out');
  }

  // Examples
  const examplesHtml = `<section class="section tinted"><div class="wrap">
<p class="eyebrow">Examples</p>
<h2>Whole models, file by file</h2>
<div class="cards">${currentExamples.map(exampleCard).join('')}</div>
<p class="section-links"><a class="text-link" href="/examples/">All ${examples.length} examples</a></p>
</div></section>`;

  // Roles
  const roles = need('The roles');
  let rolesHtml = '';
  if (roles) {
    const list = roles.find((t) => t.type === 'list');
    const cards = (list ? list.items : [])
      .map((item, i) => {
        const parts = leadAndRest(item.text);
        return parts
          ? `<div class="card role"><span class="role-n">${i + 1}</span><h3>${renderInline(parts.lead, 'README.md')}</h3><p>${renderInline(capitalise(parts.rest), 'README.md')}</p></div>`
          : '';
      })
      .join('');
    rolesHtml = `<section class="section"><div class="wrap">
<p class="eyebrow">The roles</p>
<h2>Who writes what</h2>
<div class="cards cards-3">${cards}</div>
</div></section>`;
  }

  // Meet Amy
  const amy = need('Meet Amy');
  const amyHtml = amy
    ? `<section class="section tinted"><div class="wrap narrow">
<p class="eyebrow">With your agent</p>
<h2>Meet Amy</h2>
<div class="prose amy">${parse(amy)}</div>
</div></section>`
    : '';

  const picture = heroGraph();
  const body = `<section class="hero"><div class="wrap${picture ? ' hero-grid' : ''}"><div>
<p class="eyebrow">Specification · version ${esc(specVersion)}</p>
<h1>Agentic Intent Model</h1>
<p class="hero-lead">${renderInline(whatFirst, 'README.md')}</p>
<p class="hero-text">${renderInline(whatRest, 'README.md')}</p>
<p class="actions"><a class="button" href="/specification.html">Read the specification</a><a class="button button-quiet" href="/examples/">See the examples</a></p>
<p class="agent-line"><span>For an agent</span><code>${ORIGIN}/specification.md</code><button type="button" class="copy" data-copy="${ORIGIN}/specification.md">Copy</button></p>
</div>${picture}</div></section>
${
  shown.length
    ? `<section class="section models"><div class="wrap">
<p class="eyebrow">From words to a model</p>
<h2>${renderInline(chapterLead || 'Whole models, beside the words they were made from.', 'specification.md')}</h2>
<div class="tabs" role="tablist" aria-label="The models of chapter 2">${tabs}</div>
${panels}
</div></section>`
    : ''
}
${sharedHtml}
${formatHtml}
${whyHtml}
${newsHtml}
${examplesHtml}
${rolesHtml}
${amyHtml}`;

  return shell({
    title: `Agentic Intent Model (AIM) v${specVersion}`,
    description: stripTags(renderInline(what.text, 'README.md')).slice(0, 300),
    url: '/',
    body,
    bodyClass: 'is-home',
  });
}

emit('index.html', landing(), { title: 'Home' });

emit(
  '404.html',
  shell({
    title: 'Not found',
    description: 'There is nothing at this address.',
    url: '/404.html',
    bodyClass: 'is-index',
    body: `<div class="wrap narrow section first"><p class="eyebrow">404</p><h1>There is nothing at this address</h1><p class="lede">The specification is at <a href="/specification.html">/specification.html</a>, and as Markdown at <a href="/specification.md">/specification.md</a>. The examples are under <a href="/examples/">/examples/</a>.</p></div>`,
  }),
);

/* ---------- sitemap, robots, checks ---------- */

const urls = [...written.keys()]
  .filter((f) => f !== '404.html')
  .map((f) => `${ORIGIN}/${f.replace(/(^|\/)index\.html$/, '$1')}`)
  .sort();
emit('sitemap.xml', `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.map((u) => `  <url><loc>${esc(u)}</loc></url>`).join('\n')}\n</urlset>\n`);
if (!published.has('robots.txt')) emit('robots.txt', `User-agent: *\nAllow: /\nSitemap: ${ORIGIN}/sitemap.xml\n`);

// The canonical address must serve the specification byte for byte.
if (!fs.readFileSync(path.join(out, 'specification.md')).equals(fs.readFileSync(path.join(root, 'specification.md')))) {
  fail('_site/specification.md differs from specification.md');
}

// Every link between pages must lead somewhere.
let broken = 0;
for (const [file] of written) {
  const html = fs.readFileSync(path.join(out, file), 'utf8');
  for (const m of html.matchAll(/(?:href|src)="([^"]+)"/g)) {
    const href = unesc(m[1]);
    if (/^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith('#') || href.startsWith('//')) continue;
    const clean = href.replace(/[#?].*$/, '');
    let target = clean.startsWith('/') ? clean.slice(1) : posix(path.posix.normalize(path.posix.join(dirOf(file), clean)));
    if (target === '' || target === '.' || target.endsWith('/')) target = `${target === '.' ? '' : target}index.html`;
    if (!fs.existsSync(path.join(out, decodeURIComponent(target)))) {
      const asDir = path.join(out, decodeURIComponent(target), 'index.html');
      if (fs.existsSync(asDir)) continue;
      broken++;
      warn(`${file}: ${href} leads nowhere`);
    }
  }
}

for (const w of warnings) console.warn(`warning: ${w}`);
console.log(
  `site: ${files.length} files copied, ${written.size} pages written (${docs.length} documents, ${aims.size} .aim files, ${examples.length} examples), AIM v${specVersion}${broken ? `, ${broken} broken links` : ''}`,
);
