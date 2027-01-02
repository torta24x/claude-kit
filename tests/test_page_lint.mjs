// Tests for artifact-page/page-lint.mjs (SET-T6..T10, T31, T46). Plain node, no browser.
// PAGE_LINT_BIN replaces the tool path. Output: "ok SET-Tn ..." / "NOT OK SET-Tn ..." lines, exit 1 on any failure.
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, copyFileSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { join, dirname, basename } from 'node:path';
import { tmpdir, homedir } from 'node:os';

const HERE = dirname(fileURLToPath(import.meta.url));
const KIT = join(HERE, '..');
const BIN = process.env.PAGE_LINT_BIN || join(KIT, 'artifact-page', 'page-lint.mjs');
const FIX = join(HERE, 'fixtures', 'page-lint');
let bad = 0;
const ok = (id, what, is, more = '') => { console.log(`${is ? 'ok    ' : 'NOT OK'} ${id} ${what}${is ? '' : ' | ' + more}`); if (!is) bad++; };
const run = (...files) => {
  if (!existsSync(BIN)) return { code: 127, out: '', err: 'tool missing: ' + BIN, lines: [] };
  const r = spawnSync(process.execPath, [BIN, ...files], { encoding: 'utf8', timeout: 30000 });
  const out = (r.stdout || '');
  return { code: r.status, out, err: r.stderr || '', lines: out.split('\n').filter((l) => l.trim()).map((l) => l.trim().split(/\s+/)) };
};
const fx = (n) => join(FIX, n);
const fault = (r, card, rule) => r.lines.some((p) => p[1] === card && p[2] === rule);
const expectFault = (id, name, card, rule) => {
  const r = run(fx(name));
  ok(id, `${name}: exit 1 and a line "<file> ${card} ${rule}"`, r.code === 1 && fault(r, card, rule), JSON.stringify([r.code, r.out.slice(0, 200), r.err.slice(0, 100)]));
  ok(id, `${name}: the clean card Q1 is not named`, !r.lines.some((p) => p[1] === 'Q1'), r.out.slice(0, 200));
};
ok('SET-T6', 'the tool file exists', existsSync(BIN), BIN);

// T6 L1 double escape
expectFault('SET-T6', 'bad-l1.html', 'Q2', 'L1');
expectFault('SET-T6', 'bad-l1-option.html', 'Q2', 'L1');
{ const r = run(fx('bad-l1-static.html')); ok('SET-T6', 'static "&amp;quot;" text = exit 1, card static, L1', r.code === 1 && fault(r, 'static', 'L1'), JSON.stringify([r.code, r.out.slice(0, 200)])); }

// T7 L2 cut text
expectFault('SET-T7', 'bad-l2a.html', 'Q2', 'L2');
expectFault('SET-T7', 'bad-l2b.html', 'Q2', 'L2');
expectFault('SET-T7', 'bad-l2c.html', 'Q2', 'L2');
{ const r = run(fx('clean-l2c-121.html')); ok('SET-T7', 'a 121 character text ending in a letter is clean (only exact lengths fault)', r.code === 0, JSON.stringify([r.code, r.out.slice(0, 200)])); }

// T8 L3 one option key twice
expectFault('SET-T8', 'bad-l3.html', 'Q2', 'L3');
{ const r = run(fx('bad-static-l3.html')); ok('SET-T8', 'static: two .opt with data-k b in one card = L3 on S1', r.code === 1 && fault(r, 'S1', 'L3'), JSON.stringify([r.code, r.out.slice(0, 200)])); }

// T9 L4 star
expectFault('SET-T9', 'bad-l4-star-on-b.html', 'Q2', 'L4');
expectFault('SET-T9', 'bad-l4-star-in-title.html', 'Q2', 'L4');
{ const r = run(fx('bad-static-l4.html')); ok('SET-T9', 'static: star in .opt b while data-rec is a = L4 on S1', r.code === 1 && fault(r, 'S1', 'L4'), JSON.stringify([r.code, r.out.slice(0, 200)])); }

// T31 L4 rec, L5 code repeats
expectFault('SET-T31', 'bad-l4-rec-d.html', 'Q2', 'L4');
expectFault('SET-T31', 'bad-l4-rec-missing.html', 'Q2', 'L4');
expectFault('SET-T31', 'bad-l4-rec-empty.html', 'Q2', 'L4');
expectFault('SET-T31', 'bad-l5.html', 'Q2', 'L5');
expectFault('SET-T31', 'bad-l5-dash.html', 'Q2', 'L5');
{
  const r = run(fx('clean-q.html'));
  ok('SET-T31', 'clean Q page (two different codes twice, 100 char text ending in a full stop, script holds &quot;) = exit 0, no lines', r.code === 0 && r.lines.length === 0, JSON.stringify([r.code, r.out.slice(0, 300)]));
}
{ const r = run(fx('clean-static.html')); ok('SET-T31', 'clean static page (star on the rec option) = exit 0', r.code === 0 && r.lines.length === 0, JSON.stringify([r.code, r.out.slice(0, 300)])); }

// waiver
{
  const r = run(fx('waived.html'));
  ok('SET-T31', 'waived fault: exit 0 and a WAIVED line', r.code === 0 && r.out.includes('WAIVED') && !r.lines.some((p) => p[2] === 'L3'), JSON.stringify([r.code, r.out.slice(0, 200)]));
  const w = run(fx('waived-wrong-card.html'));
  ok('SET-T31', 'waiver for another card does not waive', w.code === 1 && fault(w, 'Q2', 'L3'), JSON.stringify([w.code, w.out.slice(0, 200)]));
  const x = run(fx('waived-wrong-rule.html'));
  ok('SET-T31', 'waiver for another rule does not waive', x.code === 1 && fault(x, 'Q2', 'L3'), JSON.stringify([x.code, x.out.slice(0, 200)]));
}

// exit 2 cases and help
{
  const m = run(fx('no-such-page.html')); ok('SET-T31', 'unreadable file = exit 2', m.code === 2, JSON.stringify([m.code, m.err.slice(0, 100)]));
  const s = run(fx('bad-parse-syntax.html')); ok('SET-T31', 'Q array that does not parse = exit 2', s.code === 2, JSON.stringify([s.code, s.out.slice(0, 100), s.err.slice(0, 100)]));
  const q = run(fx('bad-parse-require.html')); ok('SET-T31', 'Q array that calls require (empty context) = exit 2', q.code === 2, JSON.stringify([q.code, q.out.slice(0, 100), q.err.slice(0, 100)]));
  const h = run('--help'); ok('SET-T31', '--help states the L2 limit', /L2/.test(h.out + h.err) && /\b(80|100|120|160|200)\b/.test(h.out + h.err), (h.out + h.err).slice(0, 200));
  const two = run(fx('clean-q.html'), fx('bad-l3.html')); ok('SET-T31', 'several files: exit 1 when one has a fault, file name on its line', two.code === 1 && two.lines.some((p) => basename(p[0]) === 'bad-l3.html' && p[2] === 'L3'), JSON.stringify([two.code, two.out.slice(0, 200)]));
}

// T46 sandbox escape: card code must not reach host Function or process
{
  const e = run(fx('escape.html'));
  ok('SET-T46', 'escape.html (zz.constructor runs code) = exit 2, no ESCAPED on stdout', e.code === 2 && !e.out.includes('ESCAPED'), JSON.stringify([e.code, e.out.slice(0, 200), e.err.slice(0, 100)]));
  const c = run(fx('escape-ctor.html'));
  ok('SET-T46', 'escape-ctor.html (zz.constructor.constructor returns process) = exit 2', c.code === 2, JSON.stringify([c.code, c.out.slice(0, 200), c.err.slice(0, 100)]));
}

// T10 clean pages: kit template, kit grill page, a run-time copy of the reference grill page
{
  for (const [name, p] of [['kit template', join(KIT, 'artifact-page', 'template.html')], ['kit grill page', join(KIT, 'grill-page', 'index.html')]]) {
    const r = run(p);
    ok('SET-T10', `${name} = exit 0`, existsSync(p) && r.code === 0, JSON.stringify([r.code, r.out.slice(0, 400)]));
  }
  const A = process.env.PAGE_LINT_OPS_DIR || '';
  const ref = A ? join(A, 'reference', 'grill-page', 'index.html') : '';
  if (!ref || !existsSync(ref)) { console.log('SKIP SET-T10 reference grill page not found (' + ref + ')'); }
  else {
    const d = mkdtempSync(join(tmpdir(), 'pl-ref-'));
    const copy = join(d, 'index.html');
    copyFileSync(ref, copy);
    const r = run(copy);
    ok('SET-T10', 'reference grill page copy (temp, never committed) = exit 0', r.code === 0, JSON.stringify([r.code, r.out.slice(0, 400)]));
  }
}
console.log(bad ? `FAILED ${bad}` : 'ALL OK');
// T47 L6 card order: one card format on every question page
{
  const l6 = (name) => { const r = run(fx(name)); return [r, r.lines.some((p) => p[2] === 'L6')]; };
  for (const [name, what] of [['bad-l6-no-more.html', 'no More details fold'], ['bad-l6-no-remark.html', 'no Remark box'], ['bad-l6-order.html', 'options before More details']]) {
    const [r, has] = l6(name);
    ok('SET-T47', `${name}: ${what} = exit 1 with an L6 line`, r.code === 1 && has, JSON.stringify([r.code, r.out.slice(0, 200)]));
  }
  const [r, has] = l6('clean-l6.html');
  ok('SET-T47', 'question, More details, options, Remark, Confirm in order = clean', r.code === 0 && !has, JSON.stringify([r.code, r.out.slice(0, 200)]));
  const t = run(join(KIT, 'artifact-page', 'template.html'));
  ok('SET-T47', 'the kit template passes L6', !t.lines.some((p) => p[2] === 'L6'), t.out.slice(0, 300));
}

process.exit(bad ? 1 : 0);
