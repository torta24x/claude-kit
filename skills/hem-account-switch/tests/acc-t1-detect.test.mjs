// ACC-T1 [sev:high] Detect: the skill finds the stop in all three sources (pane, agent result, usage).
// Proves:
//   a  `check --json` over fake tmux panes: the real Fable line (P01) is a strong usage-limit, scope model:Fable,
//      stopped, reset 2026-12-25T09:00Z; a normal pane is no stop; a busy pane is not stopped.
//   b  C4 `check --text-file <p> --session <n>`: an agent result (P20 = P01 as text) gives the same labels.
//   c  C4 `check --text -` (stdin): the cut real line P21 still classifies as usage-limit model:Fable.
//   d  the skill leaf WATCHDOG_STOP_RE equals line 14 of the live cc-watchdog (skips when the script is absent).
//   e  check is read-only: no cc-account verb but list, no send-keys, no write to the desk stub, no record.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { homedir } from 'node:os';
import { makeWorld, hitFor, hitsOf, P01, P01_RESETS_AT, P13, P16, P21, CLI } from './helpers.mjs';

test('ACC-T1 a check --json reads the panes: real Fable line = stopped model:Fable; normal and busy are not stops', { timeout: 150_000 }, async () => {
  const w = await makeWorld({ sessions: [
    { name: 'demo-a', text: `● Bash(npm test)\n${P01}\n> ` },
    { name: 'quiet1', text: P13 },
    { name: 'busy1', text: P16 },
  ] });
  try {
    const r = await w.run(['check', '--json']);
    assert.equal(r.code, 0, `exit ${r.code}: ${r.stderr}`);
    assert.ok(r.json, `stdout is not JSON: ${r.stdout.slice(0, 300)}`);
    const h = hitFor(r.json, 'demo-a');
    assert.ok(h, `no hit for demo-a in ${JSON.stringify(hitsOf(r.json)).slice(0, 300)}`);
    assert.equal(h.kind, 'usage-limit');
    assert.equal(h.strong, true);
    assert.equal(h.stopped, true);
    assert.equal(h.scope, 'model:Fable');
    assert.equal(h.resetsAt, P01_RESETS_AT);
    assert.ok(String(h.line).includes('hit your Fable limit'), `line kept: ${h.line}`);
    const q = hitFor(r.json, 'quiet1');
    assert.ok(!q || (q.stopped !== true && q.kind === 'none'), `normal pane is no stop: ${JSON.stringify(q)}`);
    const b = hitFor(r.json, 'busy1');
    assert.ok(b, 'busy session is listed with its kind');
    assert.equal(b.kind, 'usage-limit');
    assert.equal(b.stopped, false, 'busy pane (esc to interrupt) is not stopped');
  } finally { await w.cleanup(); }
});

test('ACC-T1 b check --text-file --session: an agent result classifies like a pane (C4, P20)', { timeout: 150_000 }, async () => {
  const w = await makeWorld();
  try {
    const f = join(w.root, 'agent-result.txt');
    writeFileSync(f, `Agent build KIT-241 ended.\n${P01}\n`);
    const r = await w.run(['check', '--text-file', f, '--session', 'agentX', '--json']);
    assert.equal(r.code, 0, `exit ${r.code}: ${r.stderr}`);
    const h = hitFor(r.json, 'agentX');
    assert.ok(h, `hit carries the given session name: ${r.stdout.slice(0, 300)}`);
    assert.equal(h.kind, 'usage-limit');
    assert.equal(h.scope, 'model:Fable');
    assert.equal(h.stopped, true);
    assert.equal(h.resetsAt, P01_RESETS_AT);
  } finally { await w.cleanup(); }
});

test('ACC-T1 c check --text - (stdin): the cut real line P21 is still a usage-limit, model:Fable', { timeout: 150_000 }, async () => {
  const w = await makeWorld();
  try {
    const r = await w.run(['check', '--text', '-', '--session', 'agentY', '--json'], { input: `${P21}\n` });
    assert.equal(r.code, 0, `exit ${r.code}: ${r.stderr}`);
    const h = hitFor(r.json, 'agentY');
    assert.ok(h, `stdin hit: ${r.stdout.slice(0, 300)}`);
    assert.equal(h.kind, 'usage-limit');
    assert.equal(h.strong, true);
    assert.equal(h.scope, 'model:Fable');
  } finally { await w.cleanup(); }
});

test('ACC-T1 d skill leaf WATCHDOG_STOP_RE equals line 14 of the live cc-watchdog', async (t) => {
  const wd = join(homedir(), '.local', 'bin', 'cc-watchdog');
  if (!existsSync(wd)) { t.skip('cc-watchdog not on this machine (Mac): nothing to compare'); return; }
  const line = readFileSync(wd, 'utf8').split('\n')[13];
  const m = /^STOP_RE='([^']*)'/.exec(line ?? '');
  assert.ok(m, `line 14 of cc-watchdog is no longer the STOP_RE line: ${line}`);
  const leaf = await import(join(dirname(CLI), 'limit-detect.mjs'));
  assert.equal(leaf.WATCHDOG_STOP_RE, m[1]);
});

test('ACC-T1 e check is read-only: list only, no keys typed, no desk write, no record', { timeout: 150_000 }, async () => {
  const w = await makeWorld({ sessions: [{ name: 'demo-a', text: P01 }] });
  try {
    const r = await w.run(['check', '--json']);
    assert.equal(r.code, 0, `exit ${r.code}: ${r.stderr}`);
    assert.ok(hitFor(r.json, 'demo-a'), 'the check did run (red guard)');
    assert.deepEqual(w.logOf('cc-account').filter((e) => e.argv[0] !== 'list'), []);
    assert.deepEqual(w.logOf('tmux').filter((e) => e.argv.includes('send-keys')), []);
    assert.deepEqual(w.stub.calls.filter((c) => c.method !== 'GET'), []);
    assert.deepEqual(w.recordFiles(), []);
  } finally { await w.cleanup(); }
});
