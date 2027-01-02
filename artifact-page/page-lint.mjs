#!/usr/bin/env node
// page-lint.mjs: read-only checks for artifact and question pages.
// Usage: node page-lint.mjs <page.html> [more]
// Exit 0 clean, 1 faults, 2 cannot read a file or cannot parse the card array.
// Rules: L1 double escape, L2 cut text, L3 option key twice, L4 star, L5 code token repeated, L6 card order.
// Waiver: a line "lint-ok: <rule> <card id> <reason>" in the page (in a comment).
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const HELP = `page-lint.mjs: checks an artifact or question page before publish.
Usage: node page-lint.mjs <page.html> [more]
Exit: 0 clean, 1 faults, 2 cannot read a file or cannot parse "const Q = [...]".
Output: one line per fault: <file> <card id or static> <rule> <short text>.
Rules:
  L1 double escape: an entity inside a card string (t, mod, q, ex, why, o[].t),
     "&amp;quot;" style in o[].m, or "&amp;" + entity in static text. Script text is not read.
  L2 cut text (card strings t, q, ex, why, o[].t; static blocks of 40+ characters):
     ends in "..." or the ellipsis sign; or no end mark and the last word is a strict prefix
     of a longer word on the page and stands nowhere else whole; or length exactly
     80, 100, 120, 160 or 200 and the last character is a letter.
     Limit: L2 cannot see a cut that lands on a whole word, a word of 3 letters or fewer,
     or a word plus an ending (step, steps).
  L3 one option key twice in a card.
  L4 star: rec missing, empty or not an option key; a typed star in t, q or o[].t;
     static: a star inside .opt[data-k=X] of a card with data-rec=Y.
  L5 one code token (Q6, M1, T-12) 3 or more times in one title t.
  L6 card order: each question card markup (an element with class "q", in the page
     or in a script template) holds, in this order: the question, a closed "More details" fold,
     the options (class "opts"), a Remark box (a textarea that names "Remark"), Confirm.
Waiver: "lint-ok: <rule> <card id> <reason>" anywhere in the page; the fault prints WAIVED.`;

const ENT_Q = /&(?:quot|amp|lt|gt|#39|nbsp);/;
const ENT_M = /&amp;(?:quot|amp|lt|gt|#39|nbsp);/;
const ENT_STATIC = /&amp;(?:[a-zA-Z][a-zA-Z0-9]*|#[0-9]+|#x[0-9a-fA-F]+);/;
const INFLECT = new Set(['s', 'es', 'd', 'ed', 'ing', 'er', 'ers', 'ly', 'ment', 'ments', 'ness']);
const CUT_LENGTHS = new Set([80, 100, 120, 160, 200]);
const INLINE = new Set(['a', 'abbr', 'b', 'bdi', 'bdo', 'cite', 'code', 'data', 'dfn', 'em', 'i', 'kbd',
  'mark', 'q', 's', 'samp', 'small', 'span', 'strong', 'sub', 'sup', 'time', 'u', 'var', 'wbr', 'br']);
const VOID = new Set(['area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta',
  'param', 'source', 'track', 'wbr']);
const RAW = new Set(['script', 'style']);

function decode(s) {
  const named = { quot: '"', amp: '&', lt: '<', gt: '>', nbsp: ' ', apos: "'", hellip: '…', star: '★' };
  return s.replace(/&(#x[0-9a-fA-F]+|#[0-9]+|[a-zA-Z]+);/g, (m, e) => {
    if (e[0] === '#') {
      const n = e[1] === 'x' || e[1] === 'X' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
      return Number.isFinite(n) ? String.fromCodePoint(n) : m;
    }
    return Object.prototype.hasOwnProperty.call(named, e) ? named[e] : m;
  });
}

function parseAttrs(s) {
  const out = {};
  const re = /([^\s=\/>]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g;
  let m;
  while ((m = re.exec(s))) out[m[1].toLowerCase()] = decode(m[2] ?? m[3] ?? m[4] ?? '');
  return out;
}

// Tokenize HTML: comments and script/style bodies are dropped from text.
function tokenize(html) {
  const toks = [];
  let i = 0;
  while (i < html.length) {
    const lt = html.indexOf('<', i);
    if (lt < 0) { toks.push({ type: 'text', raw: html.slice(i) }); break; }
    if (lt > i) toks.push({ type: 'text', raw: html.slice(i, lt) });
    if (html.startsWith('<!--', lt)) {
      const e = html.indexOf('-->', lt + 4);
      i = e < 0 ? html.length : e + 3;
      continue;
    }
    if (html[lt + 1] === '!' || html[lt + 1] === '?') {
      const e = html.indexOf('>', lt);
      i = e < 0 ? html.length : e + 1;
      continue;
    }
    const m = /^<(\/?)([a-zA-Z][a-zA-Z0-9-]*)((?:[^>"']|"[^"]*"|'[^']*')*?)(\/?)>/.exec(html.slice(lt));
    if (!m) { toks.push({ type: 'text', raw: '<' }); i = lt + 1; continue; }
    const name = m[2].toLowerCase();
    const close = m[1] === '/';
    toks.push({ type: close ? 'close' : 'open', name, attrs: close ? {} : parseAttrs(m[3]), self: m[4] === '/' });
    i = lt + m[0].length;
    if (!close && RAW.has(name)) {
      const e = html.toLowerCase().indexOf(`</${name}`, i);
      const end = e < 0 ? html.length : e;
      toks.push({ type: 'raw', name, raw: html.slice(i, end) });
      i = end;
    }
  }
  return toks;
}

// Static text blocks, static option checks (L3, L4) on the element tree.
function staticPass(toks) {
  const blocks = [];
  const rawTexts = [];
  const faults = [];
  let cur = '';
  const flush = () => { const t = cur.replace(/\s+/g, ' ').trim(); if (t) blocks.push(t); cur = ''; };
  const stack = [];
  const cards = [];
  for (const t of toks) {
    if (t.type === 'raw') continue;
    if (t.type === 'text') {
      rawTexts.push(t.raw);
      cur += decode(t.raw);
      for (const el of stack) if (el.opt) el.text += decode(t.raw);
      continue;
    }
    if (!INLINE.has(t.name)) flush();
    if (t.type === 'open') {
      if (VOID.has(t.name) || t.self) continue;
      const cls = (t.attrs.class || '').split(/\s+/);
      const el = { name: t.name, attrs: t.attrs, opt: false, text: '' };
      if ('data-q' in t.attrs) { el.card = { id: t.attrs['data-q'] || 'static', keys: [], rec: null }; cards.push(el.card); }
      let card = null, rec = null;
      for (let k = stack.length - 1; k >= 0; k--) {
        if (!card && stack[k].card) card = stack[k].card;
        if (rec === null && 'data-rec' in stack[k].attrs) rec = stack[k].attrs['data-rec'];
      }
      if (el.card) { card = el.card; if ('data-rec' in t.attrs) rec = t.attrs['data-rec']; }
      if (cls.includes('opt') && 'data-k' in t.attrs) {
        el.opt = true; el.k = t.attrs['data-k']; el.rec = rec; el.cardId = card ? card.id : 'static';
        if (card) card.keys.push(el.k);
      }
      stack.push(el);
    } else {
      let k = stack.length - 1;
      while (k >= 0 && stack[k].name !== t.name) k--;
      if (k < 0) continue;
      while (stack.length > k) {
        const el = stack.pop();
        if (el.opt && el.text.includes('★') && el.rec !== null && el.rec !== el.k) {
          faults.push({ id: el.cardId, rule: 'L4', text: `star on option ${el.k}, rec is ${el.rec}` });
        }
      }
    }
  }
  flush();
  for (const el of stack) {
    if (el.opt && el.text.includes('★') && el.rec !== null && el.rec !== el.k) {
      faults.push({ id: el.cardId, rule: 'L4', text: `star on option ${el.k}, rec is ${el.rec}` });
    }
  }
  for (const c of cards) {
    const seen = new Set();
    for (const k of c.keys) {
      if (seen.has(k)) faults.push({ id: c.id, rule: 'L3', text: `option key ${k} twice` });
      seen.add(k);
    }
  }
  return { blocks, rawTexts, faults };
}

// Find "const Q = [" and its matching "]" outside strings and comments.
function extractQ(src) {
  const m = /const\s+Q\s*=\s*\[/.exec(src);
  if (!m) return null;
  const start = m.index + m[0].length - 1;
  let depth = 0;
  const tpl = [];
  for (let i = start; i < src.length; i++) {
    const c = src[i];
    if (c === '"' || c === "'") {
      for (i++; i < src.length && src[i] !== c; i++) if (src[i] === '\\') i++;
      continue;
    }
    if (c === '`') {
      for (i++; i < src.length && src[i] !== '`'; i++) {
        if (src[i] === '\\') i++;
        else if (src[i] === '$' && src[i + 1] === '{') { tpl.push(depth); depth++; i++; }
      }
      continue;
    }
    if (c === '/' && src[i + 1] === '/') { const e = src.indexOf('\n', i); i = e < 0 ? src.length : e; continue; }
    if (c === '/' && src[i + 1] === '*') { const e = src.indexOf('*/', i + 2); i = e < 0 ? src.length : e + 1; continue; }
    if (c === '[' || c === '{' || c === '(') depth++;
    else if (c === ']' || c === '}' || c === ')') {
      depth--;
      if (depth === 0) return src.slice(start, i + 1);
    }
  }
  throw new Error('no matching "];" for const Q');
}

// Empty context first. A card array that calls a markup helper of the page (m: row(...))
// gets a second run where each unknown name is a stub that returns '' (o[].m is markup only).
function evalQ(text) {
  const run = ctx => vm.runInContext(`(${text})`, ctx, { timeout: 1000 });
  let v;
  try {
    v = run(vm.createContext(Object.create(null)));
  } catch (e) {
    if (!(e && e.name === 'ReferenceError')) throw e;
    // the stub is made inside the sandbox realm: stub.constructor is the sandbox Function,
    // never the host one, so card code cannot reach host process or require through it
    let stub;
    // never stubbed: a card array that reaches for these is refused (exit 2)
    const keep = new Set(['undefined', 'NaN', 'Infinity', 'require', 'process', 'module', 'globalThis',
      'global', 'eval', 'Function', 'import', 'fetch', 'window', 'document', 'self']);
    const sandbox = new Proxy(Object.create(null), {
      has: (t, k) => typeof k === 'string' && !keep.has(k),
      // returns only the sandbox-made stub or undefined; no host value
      get: (t, k) => (typeof k === 'string' && !keep.has(k) && stub ? stub : undefined),
    });
    const ctx = vm.createContext(sandbox);
    stub = vm.runInContext("(() => '')", ctx);
    v = run(ctx);
  }
  if (!Array.isArray(v)) throw new Error('const Q is not an array');
  return v;
}


// L6: the card markup from class="q" to its Confirm button, in page text or script text.
const CARD_START = /<(?:section|div)\b[^>]*\bclass\s*=\s*["'](?:[^"']*\s)?q(?:\s[^"']*)?["']/g;
function cardOrder(text) {
  const out = [];
  let m;
  CARD_START.lastIndex = 0;
  while ((m = CARD_START.exec(text))) {
    const rest = text.slice(m.index);
    const end = rest.search(/Confirm/);
    const seg = end < 0 ? rest.slice(0, 4000) : rest.slice(0, end + 7);
    const at = (re) => { const i = seg.search(re); return i < 0 ? -1 : i; };
    const iQ = at(/Question|\$\{\s*(?:esc\()?q\.q\b/);
    const iMore = at(/<details\b(?![^>]*\bopen\b)[^>]*>\s*<summary[^>]*>\s*More details/i);
    const iOpts = at(/class\s*=\s*["'](?:[^"']*\s)?opts\b/);
    const iRem = at(/<textarea\b[^>]*Remark/i);
    const iConf = end < 0 ? -1 : seg.length - 7;
    if (iMore < 0) out.push('no closed More details fold');
    if (iRem < 0) out.push('no Remark box');
    if (iConf < 0) out.push('no Confirm');
    const order = [iQ, iMore, iOpts, iRem, iConf];
    if (!out.length && order.every((i) => i >= 0) && !order.every((v, i) => i === 0 || v > order[i - 1])) out.push('order is not question, More details, options, Remark, Confirm');
    if (!out.length && (iQ < 0 || iOpts < 0)) out.push('no question or no options');
    if (out.length) break;
  }
  return out;
}

const words = s => (String(s).toLowerCase().match(/[a-z]+/g) || []);

// min: 40 for a static block; card strings have no minimum
function endsCut(s, allWords, counts, min = 0) {
  const t = s.trim();
  if (!t || t.length < min) return null;
  if (t.endsWith('...') || t.endsWith('…')) return 'ends in ...';
  if (CUT_LENGTHS.has(t.length) && /\p{L}$/u.test(t)) return `length ${t.length}, ends in a letter`;
  if (/[.?!:)"'\d’”]$/.test(t)) return null;
  // the last word = the last space-separated token, letters only (a URL or code is no word)
  const m = /(?:^|\s)[("'‘“\[]*([A-Za-z]+)$/.exec(t);
  if (!m) return null;
  const w = m[1].toLowerCase();
  // a word of 3 letters or fewer (now, set, add) is taken as whole: too many real words start so
  if (w.length <= 3 || (counts.get(w) || 0) > 1) return null;
  // a longer word that is only w + an inflection (steps, stepped) is no proof of a cut:
  // w is then a whole word too (the stated limit of L2)
  for (const o of allWords) if (o.length > w.length && o.startsWith(w) && !INFLECT.has(o.slice(w.length))) return `last word "${m[1]}" looks cut ("${o}")`;
  return null;
}

function lintFile(file) {
  let html;
  try { html = readFileSync(file, 'utf8'); } catch (e) { return { code: 2, lines: [`${file} static ERROR cannot read: ${e.code || e.message}`] }; }
  const toks = tokenize(html);
  const st = staticPass(toks);
  const faults = [...st.faults];
  let Q = [];
  const scripts = toks.filter(t => t.type === 'raw' && t.name === 'script').map(t => t.raw);
  try {
    for (const s of scripts) {
      const qt = extractQ(s);
      if (qt !== null) { Q = evalQ(qt); break; }
    }
  } catch (e) {
    return { code: 2, lines: [`${file} static ERROR cannot parse const Q: ${e.message}`] };
  }

  // word counts over the whole page (static text and card strings)
  const qStrings = [];
  for (const q of Q) {
    if (!q || typeof q !== 'object') continue;
    for (const f of ['t', 'mod', 'q', 'ex', 'why']) if (typeof q[f] === 'string') qStrings.push(q[f]);
    for (const o of Array.isArray(q.o) ? q.o : []) if (o && typeof o.t === 'string') qStrings.push(o.t);
  }
  const counts = new Map();
  for (const w of [...st.blocks, ...qStrings].flatMap(words)) counts.set(w, (counts.get(w) || 0) + 1);
  const allWords = [...counts.keys()];

  // static rules
  for (const raw of st.rawTexts) {
    const m = ENT_STATIC.exec(raw);
    if (m) faults.push({ id: 'static', rule: 'L1', text: `double escape ${m[0]}` });
  }
  for (const b of st.blocks) {
    const why = endsCut(b, allWords, counts, 40);
    if (why) faults.push({ id: 'static', rule: 'L2', text: `${why}: "${b.slice(-40)}"` });
  }

  // card rules
  for (const q of Q) {
    if (!q || typeof q !== 'object') continue;
    const id = String(q.id ?? '?');
    const opts = Array.isArray(q.o) ? q.o.filter(o => o && typeof o === 'object') : [];
    for (const f of ['t', 'mod', 'q', 'ex', 'why']) {
      if (typeof q[f] === 'string') { const m = ENT_Q.exec(q[f]); if (m) faults.push({ id, rule: 'L1', text: `entity ${m[0]} in ${f}` }); }
    }
    opts.forEach((o, i) => {
      if (typeof o.t === 'string') { const m = ENT_Q.exec(o.t); if (m) faults.push({ id, rule: 'L1', text: `entity ${m[0]} in o[${i}].t` }); }
      if (typeof o.m === 'string') { const m = ENT_M.exec(o.m); if (m) faults.push({ id, rule: 'L1', text: `double escape ${m[0]} in o[${i}].m` }); }
    });
    const cutFields = [['t', q.t], ['q', q.q], ['ex', q.ex], ['why', q.why], ...opts.map((o, i) => [`o[${i}].t`, o.t])];
    for (const [f, v] of cutFields) {
      if (typeof v !== 'string') continue;
      const why = endsCut(v, allWords, counts);
      if (why) faults.push({ id, rule: 'L2', text: `${f} ${why}` });
    }
    const seen = new Set();
    for (const o of opts) {
      if (seen.has(o.k)) faults.push({ id, rule: 'L3', text: `option key ${o.k} twice` });
      seen.add(o.k);
    }
    if (q.rec === undefined || q.rec === null || q.rec === '') faults.push({ id, rule: 'L4', text: 'rec missing or empty' });
    else if (!opts.some(o => o.k === q.rec)) faults.push({ id, rule: 'L4', text: `rec ${q.rec} is not an option key` });
    for (const [f, v] of [['t', q.t], ['q', q.q], ...opts.map((o, i) => [`o[${i}].t`, o.t])]) {
      if (typeof v === 'string' && v.includes('★')) faults.push({ id, rule: 'L4', text: `typed star in ${f}` });
    }
    if (typeof q.t === 'string') {
      const c = new Map();
      for (const tok of q.t.match(/\b(?:[A-Z]\d+|[A-Za-z]-\d+)\b/g) || []) c.set(tok, (c.get(tok) || 0) + 1);
      for (const [tok, n] of c) if (n >= 3) faults.push({ id, rule: 'L5', text: `code ${tok} ${n} times in t` });
    }
  }

  // L6 card order: once per page (the card template is one for all cards)
  for (const why of cardOrder(html)) faults.push({ id: 'cards', rule: 'L6', text: why });

  // waivers
  const waivers = [];
  const wre = /lint-ok:\s*(L[1-6])\s+(\S+)/g;
  let wm;
  while ((wm = wre.exec(html))) waivers.push({ rule: wm[1], id: wm[2] });
  const lines = [];
  let count = 0;
  for (const f of faults) {
    const waived = waivers.some(w => w.rule === f.rule && w.id === f.id);
    if (waived) lines.push(`${file} ${f.id} WAIVED ${f.rule} ${f.text}`);
    else { lines.push(`${file} ${f.id} ${f.rule} ${f.text}`); count++; }
  }
  return { code: count ? 1 : 0, lines };
}

function main(argv) {
  if (argv.includes('--help') || argv.includes('-h')) { console.log(HELP); return 0; }
  if (!argv.length) { console.error('usage: node page-lint.mjs <page.html> [more]'); return 2; }
  let code = 0;
  for (const f of argv) {
    const r = lintFile(f);
    for (const l of r.lines) console.log(l);
    code = Math.max(code, r.code);
  }
  return code;
}

process.exitCode = main(process.argv.slice(2));
