// ACC-T6 [sev:critical] Resume the SAME sessions, with the copy-mode guard.
// Why critical: send-keys into a pane in copy mode ends the tmux 3.0a server (src/chat-pane.mjs), so every
// session on the machine would die.
// The fake tmux puts a running screen in a pane on Enter; the fake restarter does the same for its panes.
// World A "reset passed, no switch" (exited1, copymode1, open1; default leaf) proves:
//   a  a pane where Claude has exited (bash, not in a mode) gets exactly one fixed line
//      `claude --resume <uuid>` or `claude --continue`, typed with send-keys -l, then Enter; result running.
//   b  a pane in copy mode (pane_in_mode 1) gets NO send-keys at all; result failed 'pane not ready (0|1)';
//      so resume exits 1 (a pane left unresumed is a real fail).
//   c  a pane where Claude is still open gets exactly `continue` by send-keys -l, then Enter (PLAN 9: the
//      restarter is used only after a switch); result running; the restarter is not called.
//   d  nothing but the fixed lines and Enter is ever typed; the report names every session;
//      record.resume.results has one row per session.
// World B "after a switch" (exited1, open1; flipped leaf for save, tell, switch slotB with the code) proves:
//   f  switch exit 0; resume exit 0; open1 gets no send-keys and goes to the desk restarter (panes a subset of
//      the record panes, open1 inside, force not true, dryRun false); exited1 gets one fixed line + Enter;
//      both running; record state resumed.
//   e  --dry-run types nothing and restarts nothing for real.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeWorld, leafWithSwitchOn, P01, NOW, WORD_CODE_RE } from './helpers.mjs';

const AFTER_RESET = String(NOW + 16 * 3600_000); // P01 resets 2026-12-25T09:00Z = NOW + 15 h
const FIXED = /^claude (?:--resume [0-9a-f-]{36}|--continue)$/;
const EXITED1 = { name: 'exited1', text: `${P01}\n$ `, command: 'bash' };
const COPYMODE1 = { name: 'copymode1', text: `${P01}\n$ `, command: 'bash', inMode: 1 };
const OPEN1 = { name: 'open1', text: `${P01}\n> `, command: 'claude' };
const SESS = [EXITED1, COPYMODE1, OPEN1];

function targetOf(argv) { const k = argv.indexOf('-t'); return k >= 0 ? argv[k + 1] : null; }
function keysFor(w, name) {
  const pane = w.paneOf(name);
  return w.logOf('tmux').filter((e) => e.argv.includes('send-keys')).filter((e) => {
    const t = targetOf(e.argv) ?? '';
    return t === pane || t.replace(/^=/, '').split(':')[0] === name;
  });
}
const typed = (e) => e.argv.slice(e.argv.indexOf('send-keys') + 1).filter((a, i, arr) => !a.startsWith('-') && arr[i - 1] !== '-t');
const isEnter = (k) => k === 'Enter' || k === 'C-m';
const linesOf = (ks) => ks.flatMap(typed).filter((k) => !isEnter(k));
const resultOf = (rec, name) => (rec.resume?.results ?? []).find((x) => x.session === name);

function assertLineThenEnter(ks, want, label) {
  const lines = linesOf(ks);
  assert.equal(lines.length, 1, `${label}: one line typed: ${JSON.stringify(ks)}`);
  if (want instanceof RegExp) assert.match(lines[0], want, label); else assert.equal(lines[0], want, label);
  const k = ks.findIndex((e) => e.argv.includes('-l') && typed(e).includes(lines[0]));
  assert.ok(k >= 0, `${label}: line sent with send-keys -l`);
  assert.ok(ks.slice(k + 1).some((e) => !e.argv.includes('-l') && typed(e).some(isEnter)), `${label}: then Enter`);
}

test('ACC-T6 A reset passed, no switch: fixed line, continue for the open pane, nothing into copy mode (exit 1)', { timeout: 300_000 }, async () => {
  const w = await makeWorld({ sessions: SESS });
  try {
    const s = await w.run(['save']);
    assert.equal(s.code, 0, `save exit ${s.code}: ${s.stderr}`);
    const rec0 = w.records()[0];
    assert.equal(rec0.sessions.length, 3, 'all three stopped sessions in the record');
    const r = await w.run(['resume', '--stop', rec0.id], { env: { LIMIT_NOW: AFTER_RESET } });
    assert.equal(r.code, 1, `resume exit ${r.code} (want 1: copymode1 left unresumed): ${r.stdout} ${r.stderr}`);

    // a
    assertLineThenEnter(keysFor(w, 'exited1'), FIXED, 'exited1');
    // b
    assert.deepEqual(keysFor(w, 'copymode1'), [], 'no keys into a pane in copy mode');
    // c
    assertLineThenEnter(keysFor(w, 'open1'), 'continue', 'open1');
    assert.deepEqual(w.logOf('restarter'), [], 'no restarter without a switch');

    // d
    for (const e of w.logOf('tmux').filter((x) => x.argv.includes('send-keys'))) {
      for (const k of typed(e)) assert.ok(FIXED.test(k) || k === 'continue' || isEnter(k), `only fixed text typed: ${k}`);
    }
    for (const n of ['exited1', 'copymode1', 'open1']) assert.ok(r.stdout.includes(n), `report names ${n}`);
    const rec = w.records()[0];
    assert.equal((rec.resume?.results ?? []).length, 3, 'one result per session');
    assert.equal(resultOf(rec, 'exited1')?.result, 'running', 'exited1 running');
    assert.equal(resultOf(rec, 'open1')?.result, 'running', 'open1 running');
    const cm = resultOf(rec, 'copymode1');
    assert.equal(cm?.result, 'failed', `copymode1 failed: ${JSON.stringify(cm)}`);
    assert.match(cm.why ?? '', /^pane not ready \(0\|1\)$/);
    assert.notEqual(rec.state, 'resumed', 'not all sessions running: record not resumed');
  } finally { await w.cleanup(); }
});

test('ACC-T6 B after a switch: restarter for the open pane, fixed line for the exited pane (exit 0)', { timeout: 300_000 }, async () => {
  const w = await makeWorld({ sessions: [EXITED1, OPEN1] });
  try {
    const env = { LIMIT_LEAF_DIR: leafWithSwitchOn(w.root) };
    const s = await w.run(['save'], { env });
    assert.equal(s.code, 0, `save exit ${s.code}: ${s.stderr}`);
    const rec0 = w.records()[0];
    assert.equal(rec0.sessions.length, 2, 'both stopped sessions in the record');
    const t = await w.run(['tell', '--stop', rec0.id], { env });
    assert.equal(t.code, 0, `tell exit ${t.code}: ${t.stderr}`);
    const code = WORD_CODE_RE.exec(t.stdout)?.[1];
    assert.ok(code, 'flipped leaf: tell printed a code');
    const sw = await w.run(['switch', '--stop', rec0.id, '--to', 'slotB', '--owner-word', `switch account slotB ${code}`,
      '--relayed-by', 'demo-a'], { env });
    assert.equal(sw.code, 0, `switch exit ${sw.code}: ${sw.stdout} ${sw.stderr}`);

    const r = await w.run(['resume', '--stop', rec0.id], { env });
    assert.equal(r.code, 0, `resume exit ${r.code}: ${r.stdout} ${r.stderr}`);

    assert.deepEqual(keysFor(w, 'open1'), [], 'no keys typed into an open Claude pane');
    const rs = w.logOf('restarter');
    assert.ok(rs.length >= 1, 'desk restarter called for the open pane');
    const recPanes = rec0.sessions.map((x) => x.pane);
    for (const e of rs) {
      assert.ok(Array.isArray(e.opts.panes), 'restart limited to a pane list');
      for (const p of e.opts.panes) assert.ok(recPanes.includes(p), `pane ${p} is a record pane`);
      assert.notEqual(e.opts.force, true, 'never forced');
      assert.equal(e.opts.dryRun, false, 'a real restart');
    }
    assert.ok(rs.some((e) => e.opts.panes.includes(w.paneOf('open1'))), 'open pane restarted');

    assertLineThenEnter(keysFor(w, 'exited1'), FIXED, 'exited1');
    for (const e of w.logOf('tmux').filter((x) => x.argv.includes('send-keys'))) {
      for (const k of typed(e)) assert.ok(FIXED.test(k) || isEnter(k), `only fixed text typed: ${k}`);
    }
    for (const n of ['exited1', 'open1']) assert.ok(r.stdout.includes(n), `report names ${n}`);
    const rec = w.records()[0];
    assert.equal(resultOf(rec, 'exited1')?.result, 'running', 'exited1 running');
    assert.equal(resultOf(rec, 'open1')?.result, 'running', 'open1 running');
    assert.equal(rec.state, 'resumed', 'record resumed');
  } finally { await w.cleanup(); }
});

test('ACC-T6 e resume --dry-run types nothing and restarts nothing for real', { timeout: 300_000 }, async () => {
  const w = await makeWorld({ sessions: SESS });
  try {
    const s = await w.run(['save']);
    assert.equal(s.code, 0, `save exit ${s.code}: ${s.stderr}`);
    const id = w.records()[0].id;
    const r = await w.run(['resume', '--stop', id, '--dry-run'], { env: { LIMIT_NOW: AFTER_RESET } });
    assert.equal(r.code, 0, `exit ${r.code}: ${r.stderr}`);
    assert.deepEqual(w.logOf('tmux').filter((e) => e.argv.includes('send-keys')), []);
    for (const e of w.logOf('restarter')) assert.equal(e.opts.dryRun, true, 'restarter only in dry run');
    for (const n of ['exited1', 'copymode1', 'open1']) assert.ok(r.stdout.includes(n), `plan names ${n}`);
  } finally { await w.cleanup(); }
});
