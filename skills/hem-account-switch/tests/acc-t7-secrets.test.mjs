// ACC-T7 [sev:critical] Secrets + C10 "no new switch path" for the skill files.
// Proves:
//   a  static: no banned string of PLAN 3 in any skill file (SKILL.md, bin/, config.json, tests/); the
//      patterns are built by joining parts, so this file passes its own scan.
//   b  static C10: in the code (bin/*.mjs, config.json) the only accounts URL is /api/accounts/live; no
//      useVerified; the cc-account `use` verb is written once, in bin/limit.mjs only; every http URL is 127.0.0.1.
//      In SKILL.md no command line (inside a code fence) writes to /api/accounts.
//   c  runtime: with a sentinel sign-in file and slot store in the temp HOME, after check, watch, save, tell
//      (default leaf: no code printed), tell again under a flipped leaf (LIMIT_LEAF_DIR, prints a code), status,
//      doctor, resume --dry-run and switch (default leaf: desk_only) the sentinel is in no output and no file
//      of the register, and the sentinel files are byte- and mtime-equal.
//   d  runtime C5: the code printed by the flipped-leaf `tell` is in no file under the temp root (the flipped
//      leaf copy itself holds no code).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync, statSync } from 'node:fs';
import { join, basename, dirname, relative } from 'node:path';
import { makeWorld, walk, leafWithSwitchOn, SKILL_DIR, CLI, BANNED, CRED_NAME, STORE_NAME, P01, NOW, WORD_CODE_RE, OWNER_FIX_LINE,
  fileState } from './helpers.mjs';

// The CLI's own folder (bin/ by default; the skeleton folder on a red run, so the C10 counts go red there).
const BIN = dirname(CLI);
const codeFiles = () => [...walk(BIN).filter((f) => f.endsWith('.mjs') || f.endsWith('.js')), join(BIN, '..', 'config.json')].filter(existsSync);

test('ACC-T7 a no banned string in any skill file', () => {
  const files = walk(SKILL_DIR).filter((f) => !/\.(png|jpe?g|gif)$/i.test(f));
  assert.ok(files.some((f) => basename(f) === 'SKILL.md'), 'SKILL.md exists (red guard)');
  assert.ok(existsSync(join(BIN, 'limit.mjs')), 'bin/limit.mjs exists (red guard)');
  const bad = [];
  for (const f of files) {
    const text = readFileSync(f, 'utf8');
    for (const b of BANNED) if (text.includes(b)) bad.push(`${f.slice(SKILL_DIR.length + 1)}: ${b.trim()}`);
  }
  assert.deepEqual(bad, []);
});

test('ACC-T7 b C10: one accounts URL (GET live), no useVerified, one `use` verb, only 127.0.0.1', () => {
  const files = codeFiles();
  assert.ok(files.length > 0, 'bin files exist (red guard)');
  let useCount = 0; const useWhere = [];
  for (const f of files) {
    const text = readFileSync(f, 'utf8');
    const rel = relative(join(BIN, '..'), f);
    for (const m of text.matchAll(/\/api\/accounts[A-Za-z0-9_/<>${}.-]*/g)) assert.equal(m[0], '/api/accounts/live', `${rel}: accounts URL ${m[0]}`);
    assert.ok(!text.includes('useVerified'), `${rel}: useVerified belongs to the desk only`);
    for (const m of text.matchAll(/https?:\/\/([^\s'"`/)]+)/g)) assert.match(m[1], /^127\.0\.0\.1(?::\d+|:\$\{[^}]+\})?$/, `${rel}: host ${m[1]}`);
    const n = (text.match(/(['"`])use\1/g) ?? []).length;
    if (n) { useCount += n; useWhere.push(rel); }
  }
  assert.equal(useCount, 1, `cc-account use verb written once, found ${useCount} in ${useWhere}`);
  assert.deepEqual(useWhere, [relative(join(BIN, '..'), CLI)]);
  assert.equal(basename(CLI), 'limit.mjs', 'the use verb lives in bin/limit.mjs');
  const md = join(SKILL_DIR, 'SKILL.md');
  assert.ok(existsSync(md), 'SKILL.md exists');
  let inFence = false;
  for (const line of readFileSync(md, 'utf8').split('\n')) {
    if (/^\s*```/.test(line)) { inFence = !inFence; continue; }
    if (inFence && /\/api\/accounts/.test(line)) {
      assert.ok(/\/api\/accounts\/live\b/.test(line) && !/-X\s*(POST|PUT|PATCH|DELETE)|--data|-d\s/.test(line), `SKILL.md command writes to accounts: ${line}`);
    }
  }
});

test('ACC-T7 c+d runtime: sentinel never read out or changed; the tell code is in no file', { timeout: 600_000 }, async () => {
  const w = await makeWorld({ sessions: [{ name: 'demo-a', text: P01, branch: 'feature/demo-docs', ticket: 'KIT-241' }] });
  try {
    const guarded = [join(w.home, '.claude', CRED_NAME), ...walk(join(w.home, STORE_NAME))];
    const before = guarded.map(fileState);
    const outs = [];
    const go = async (args, env) => { const r = await w.run(args, { env }); outs.push([args.join(' '), r]); return r; };
    await go(['check', '--json']);
    await go(['watch']);
    await go(['save']);
    const id = w.records()[0]?.id;
    assert.ok(id, 'a record exists (red guard)');
    const t0 = await go(['tell', '--stop', id]);
    assert.equal(t0.code, 0, `tell exit ${t0.code}: ${t0.stderr}`);
    assert.equal(WORD_CODE_RE.exec(t0.stdout), null, 'default leaf: tell prints no code');
    assert.ok(t0.stdout.includes(OWNER_FIX_LINE), 'default leaf: tell prints the desk fix line');
    const t = await go(['tell', '--stop', id], { LIMIT_LEAF_DIR: leafWithSwitchOn(w.root) });
    const code = WORD_CODE_RE.exec(t.stdout)?.[1];
    assert.ok(code, 'flipped leaf: tell printed a code');
    await go(['status']);
    await go(['doctor']);
    await go(['resume', '--stop', id, '--dry-run'], { LIMIT_NOW: String(NOW + 16 * 3600_000) });
    const sw = await go(['switch', '--stop', id, '--to', 'slotB', '--owner-word', `switch account slotB ${code}`, '--relayed-by', 'demo-a']);
    assert.equal(sw.code, 3, `switch (default leaf) exit ${sw.code} (want 3): ${sw.stdout}`);
    assert.equal(sw.json?.error, 'desk_only', 'default leaf: switch answers desk_only');

    for (const [name, r] of outs) {
      assert.ok(!(r.stdout + r.stderr).includes(w.sentinel), `${name}: sentinel in output`);
      for (const b of BANNED) assert.ok(!(r.stdout + r.stderr).includes(b), `${name}: banned string in output`);
    }
    for (const f of walk(w.dir)) assert.ok(!readFileSync(f, 'utf8').includes(w.sentinel), `${f}: sentinel in register`);
    assert.deepEqual(guarded.map(fileState), before, 'sentinel files unchanged');
    assert.equal(statSync(guarded[0]).mode & 0o777, 0o600);
    // d: C5, the code lives in no file (records keep the hash only)
    const holders = walk(w.root).filter((f) => !guarded.includes(f) && readFileSync(f, 'utf8').includes(code));
    assert.deepEqual(holders, [], 'tell code written to a file');
  } finally { await w.cleanup(); }
});
