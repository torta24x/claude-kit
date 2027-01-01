// KIT-T7 the heartbeat block ("// time:" to "// time-end") of our own pages: how long a page was in front with a person at it, as numbers only.
// Run: node tests/test_time_block.mjs <html file> [<html file> ...]   (no browser: the block runs in node:vm with stand-ins for PAGE, db, document, navigator, addEventListener, setInterval, Date)
// Owner words (2027-01-01, verbatim): "this is my time, not the time of agents."
// s1 the block is there, starts "// time:", ends "// time-end", and is the same bytes in every file. s2 4 beats in 2 minutes of input. s3 none when hidden, idle 60 s, webdriver, or no input.
// s4 10 at most in a slot. s5 two loads = two documents. s6 no time: true, PAGE.ticket 'T-n', no PAGE or a bad ticket = no listener, no timer, no write. s7 db null = no write and no throw.
// s8 a write that fails once is sent again; a throw never leaves save() shut. s9 a document holds only kind, ticket, day, s with whole numbers. s10 it is saved when the page goes hidden or away. s11 a new UTC day is a new document.
// Mutants: no webdriver test; no idle test; 11 in a slot; one document for every load; the ticket template 'T-n' running; a write with a title; a failed write dropped; busy left true after a throw.
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const files = process.argv.slice(2); let bad = 0;
const ok = (w, is, more = '') => { console.log(`${is ? 'ok ' : 'NOT OK'} ${w}${is ? '' : ` | ${more}`}`); if (!is) bad++; };
if (!files.length) { console.log('usage: node tests/test_time_block.mjs <html file> ...'); process.exit(2); }
const START = Date.parse('2026-12-30T10:00:10Z'), SLOT = 300000, RealDate = Date, CANARY = 'ZQ-CANARY-7731 wage list';

function extract(text) {
  const a = text.indexOf('// time:'), b = text.indexOf('// time-end'); if (a < 0 || b < a) return null;
  const end = text.indexOf('\n', b); return text.slice(a, end < 0 ? text.length : end);
}
// One load of the block in its own context. o.page: the PAGE value (undefined = no PAGE at all). o.db: a db stand-in, null, or 'none' for never.
function load(src, o = {}) {
  const clock = { t: START }, log = { sets: [], tries: 0 }, timers = [], wins = [], docs = [], cfg = { failNext: 0, throwNext: 0 };
  class FakeDate extends RealDate { constructor(...a) { super(...(a.length ? a : [clock.t])); } static now() { return clock.t; } }
  const document = { visibilityState: o.hidden ? 'hidden' : 'visible', title: CANARY, addEventListener: (type, fn) => docs.push({ type, fn }) };
  const db = o.db === null ? null : { doc: (path) => { if (cfg.throwNext > 0) { cfg.throwNext--; throw new Error('doc threw'); } return { set: async (v) => { log.tries++; if (cfg.failNext > 0) { cfg.failNext--; throw { code: 'forbidden' }; } log.sets.push({ path, v: JSON.parse(JSON.stringify(v)) }); } }; } };
  const sandbox = { document, navigator: { webdriver: Boolean(o.webdriver) }, location: { href: `https://example.invalid/${CANARY}` }, Date: FakeDate, addEventListener: (type, fn, opt) => wins.push({ type, fn, opt }), setInterval: (fn, ms) => { timers.push({ fn, ms }); return timers.length; } };
  if (o.page !== undefined) sandbox.PAGE = o.page; if (o.db !== 'none') sandbox.db = db;
  const ctx = vm.createContext(sandbox); let threw = null; try { vm.runInContext(src, ctx, { filename: 'time-block' }); } catch (e) { threw = e; }
  const run = async (fn) => { try { await fn(); } catch (e) { log.error = e; } await new Promise((r) => setImmediate(r)); await new Promise((r) => setImmediate(r)); };
  const by = (ms) => timers.filter((t) => t.ms === ms);
  return { clock, log, timers, wins, docs, document, sandbox, cfg, threw,
    input: (type = 'pointermove') => { for (const w of wins.filter((x) => x.type === type)) w.fn({ type }); },
    beat: async () => run(async () => { for (const t of by(30000)) await t.fn(); }), save: async () => run(async () => { for (const t of by(60000)) await t.fn(); }),
    fire: async (where, type) => run(async () => { for (const w of where === 'document' ? docs : wins) if (w.type === type) await w.fn({ type }); }), advance: (ms) => { clock.t += ms; } };
}
// 4 beats: an input and a beat each 30 s for 2 minutes
async function work(h, n = 4, step = 30000) { for (let i = 0; i < n; i++) { h.input(); h.advance(step); await h.beat(); } }
const slotOf = (t) => String(Math.floor(t / SLOT));
const P = { session: 'kit', ticket: 'T-12', time: true };

for (const file of files) {
  const name = file.split('/').slice(-2).join('/'); let text; try { text = readFileSync(file, 'utf8'); } catch (e) { ok(`${name} s1 the file can be read`, false, e.message); continue; }
  const src = extract(text); ok(`${name} s1 the block is there: "// time:" to "// time-end"`, src !== null); if (src === null) continue;
  ok(`${name} s1 it starts with the marker and ends with the end marker`, src.startsWith('// time:') && /\/\/ time-end\s*$/.test(src));
  const h0 = load(src, { page: P }); ok(`${name} s1 it loads with no throw`, h0.threw === null, String(h0.threw));
  { const h = load(src, { page: P }); await work(h); await h.save(); const w = h.log.sets;
    ok(`${name} s2 4 beats in 2 minutes of input: one document`, w.length === 1, JSON.stringify(w)); const d = w[0]?.v, path = w[0]?.path ?? '';
    ok(`${name} s2 its path is time/<UTC day>-<8 hex>`, /^time\/2026-12-30-[0-9a-f]{8}$/.test(path), path); ok(`${name} s2 the slot holds 4 beats`, d && d.s?.[slotOf(START)] === 4 && Object.keys(d.s).length === 1, JSON.stringify(d));
    ok(`${name} s9 the document has exactly kind, ticket, day, s`, d && Object.keys(d).sort().join() === 'day,kind,s,ticket' && d.kind === 'time' && d.ticket === 'T-12' && d.day === '2026-12-30', JSON.stringify(d));
    ok(`${name} s9 s has whole numbers for slots and beats only`, d && Object.entries(d.s).every(([k, v]) => /^\d+$/.test(k) && Number.isInteger(v) && v >= 1 && v <= 10), JSON.stringify(d?.s));
    ok(`${name} s9 no title and no address in any document`, !JSON.stringify(w).includes('CANARY') && !JSON.stringify(w).includes('example.invalid'));
    await h.save(); ok(`${name} s2 a save with nothing new writes nothing`, h.log.sets.length === 1, String(h.log.sets.length)); }
  for (const [why, o, pre] of [['hidden', { hidden: true }], ['webdriver', { webdriver: true }], ['no input at all', {}, 'none']]) {
    const h = load(src, { page: P, ...o }); if (pre === 'none') { for (let i = 0; i < 4; i++) { h.advance(30000); await h.beat(); } } else await work(h); await h.save(); ok(`${name} s3 no beat when ${why}`, h.log.sets.length === 0 && h.log.tries === 0, JSON.stringify(h.log.sets));
  }
  { const h = load(src, { page: P }); h.input(); for (let i = 0; i < 5; i++) { h.advance(30000); await h.beat(); } await h.save(); const n = Object.values(h.log.sets[0]?.v.s ?? {}).reduce((a, b) => a + b, 0); ok(`${name} s3 idle for 60 s or more: the beats stop after the first 30 s`, n === 1, String(n)); }
  { const h = load(src, { page: P }); await work(h, 2); h.document.visibilityState = 'hidden'; for (let i = 0; i < 3; i++) { h.input(); h.advance(30000); await h.beat(); } await h.save(); const n = Object.values(h.log.sets[0]?.v.s ?? {}).reduce((a, b) => a + b, 0); ok(`${name} s3 a page that goes hidden stops counting`, n === 2, String(n)); }
  { const h = load(src, { page: P }); for (let i = 0; i < 16; i++) { h.input(); h.advance(1000); await h.beat(); } await h.save(); const s = h.log.sets.at(-1)?.v.s ?? {}; ok(`${name} s4 10 at most in a slot`, Object.values(s).length === 1 && Object.values(s)[0] === 10, JSON.stringify(s));
    h.advance(SLOT); h.input(); await h.beat(); await h.save(); const t = h.log.sets.at(-1)?.v.s ?? {}; ok(`${name} s4 the next slot counts again`, Object.keys(t).length === 2 && Object.values(t).every((v) => v <= 10) && Object.values(t).includes(1), JSON.stringify(t)); }
  { const paths = new Set(); for (let i = 0; i < 12; i++) { const h = load(src, { page: P }); await work(h, 2); await h.save(); paths.add(h.log.sets[0]?.path); }
    ok(`${name} s5 two loads = two documents (12 loads, 12 paths)`, paths.size === 12 && !paths.has(undefined), String(paths.size)); }
  for (const [why, page] of [['a real ticket without time: true', { session: 'x', ticket: 'T-12' }], ['time: "yes" is not true', { session: 'x', ticket: 'T-12', time: 'yes' }], ['the template ticket T-n', { session: 'x', ticket: 'T-n', time: true }], ['no PAGE at all', undefined], ['no ticket', { session: 'x' }], ['a null ticket', { ticket: null }], ['a lower case t', { ticket: 't-1' }], ['text after the ticket', { ticket: 'T-12 x' }], ['a new line after it', { ticket: 'T-12\n' }], ['a number', { ticket: 7 }]]) {
    const h = load(src, { page }); await work(h); await h.save(); await h.fire('document', 'visibilitychange'); await h.fire('window', 'pagehide');
    ok(`${name} s6 ${why}: no listener, no timer, no write`, h.threw === null && h.wins.length === 0 && h.docs.length === 0 && h.timers.length === 0 && h.log.tries === 0, `${h.wins.length} ${h.docs.length} ${h.timers.length} ${h.log.tries} ${h.threw}`);
  }
  { const h = load(src, { page: P, db: null }); await work(h); await h.save(); ok(`${name} s7 db null: no write and no throw`, h.threw === null && !h.log.error && h.log.sets.length === 0);
    h.sandbox.db = { doc: () => ({ set: async (v) => { h.log.sets.push(v); } }) }; await h.save(); ok(`${name} s7 a db that comes later gets nothing of the beats that were not kept`, h.log.sets.length === 0, JSON.stringify(h.log.sets));
    const n = load(src, { page: P, db: 'none' }); await work(n); await n.save(); ok(`${name} s7 no db at all: no throw`, n.threw === null && !n.log.error); }
  { const h = load(src, { page: P }); await work(h, 3); h.cfg.failNext = 1; await h.save(); ok(`${name} s8 a write that fails once is tried again`, h.log.tries === 1 && h.log.sets.length === 0); await h.save(); ok(`${name} s8 and is sent the next time`, h.log.sets.length === 1 && h.log.sets[0].v.s[slotOf(START)] === 3, JSON.stringify(h.log.sets));
    const t = load(src, { page: P }); await work(t, 2); t.cfg.throwNext = 1; await t.save(); await t.save(); ok(`${name} s8 a throw never leaves save shut`, t.log.sets.length === 1 && t.log.sets[0].v.s[slotOf(START)] === 2, JSON.stringify(t.log.sets)); }
  { const h = load(src, { page: P }); await work(h, 3); h.document.visibilityState = 'hidden'; await h.fire('document', 'visibilitychange'); ok(`${name} s10 saved when the page goes hidden`, h.log.sets.length === 1 && Object.values(h.log.sets[0].v.s)[0] === 3, JSON.stringify(h.log.sets));
    h.document.visibilityState = 'visible'; await work(h, 2); await h.fire('window', 'pagehide'); ok(`${name} s10 saved at pagehide`, h.log.sets.length === 2 && Object.values(h.log.sets[1].v.s).reduce((a, b) => a + b, 0) === 5, JSON.stringify(h.log.sets.at(-1)));
    const v = load(src, { page: P }); await v.fire('document', 'visibilitychange'); ok(`${name} s10 nothing to save = no write`, v.log.sets.length === 0); }
  { const h = load(src, { page: P }); h.clock.t = Date.parse('2026-12-30T23:59:10Z'); await work(h, 1); h.input(); h.advance(30000); await h.beat(); await h.save(); const paths = h.log.sets.map((x) => x.path), days = h.log.sets.map((x) => x.v.day);
    ok(`${name} s11 a new UTC day is a new document with the same suffix`, h.log.sets.length === 2 && days.includes('2026-12-30') && days.includes('2026-12-31') && new Set(paths.map((p) => p.slice(-8))).size === 1 && paths.every((p, i) => p === `time/${days[i]}-${p.slice(-8)}`), JSON.stringify(h.log.sets)); }
}
{ const blocks = files.map((f) => { try { return extract(readFileSync(f, 'utf8')); } catch { return null; } }); ok(`s1 the block is the same bytes in every file given (${files.length})`, blocks.length > 0 && blocks.every((b) => b !== null && b === blocks[0]), blocks.map((b) => (b === null ? 'none' : b.length)).join(',')); if (files.length < 2) ok('s1 two files or more were given', false, 'give the template and the grill page'); }
console.log(bad ? `${bad} failed` : 'all ok'); process.exit(bad ? 1 : 0);
