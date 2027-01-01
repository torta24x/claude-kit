// ACC-T10 [sev:high] No change outside the temp HOME.
// Proves: after every CLI command (check, watch, save, tell, status, doctor, resume --dry-run, resume, switch)
//   a  every new file in the temp root sits under the temp HOME (the register) or is the fakes' own log;
//      the working folder stays empty;
//   b  the skill folder (SKILL.md, bin, config.json, tests, fakes) is byte-equal;
//   c  the real HOME gets no limit-stops folder change; the real slot store folder (stat only, never listed or
//      read) keeps its mtime;
//   d  the desk worktree (LIMIT_DESK_WT, when set) keeps its git status; no new LS-*/limit* entry in os.tmpdir();
//   e  the fakes saw no crontab write and no cc-account verb but list.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, existsSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { homedir, tmpdir } from 'node:os';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { makeWorld, walk, SKILL_DIR, STORE_NAME, P01, NOW } from './helpers.mjs';

const hashTree = (dir) => walk(dir).sort().map((f) => `${f}:${createHash('sha256').update(readFileSync(f)).digest('hex')}`);
const realStops = join(homedir(), '.claude', 'limit-stops');
const realStore = join(homedir(), STORE_NAME);
const stopsState = () => (existsSync(realStops) ? readdirSync(realStops).sort().join(',') + `@${statSync(realStops).mtimeMs}` : 'absent');
const storeState = () => (existsSync(realStore) ? String(statSync(realStore).mtimeMs) : 'absent');
const tmpEntries = () => readdirSync(tmpdir()).filter((n) => /^(LS-|limit)/i.test(n)).sort();
const wtStatus = () => (process.env.LIMIT_DESK_WT ? spawnSync('git', ['-C', process.env.LIMIT_DESK_WT, 'status', '--porcelain'], { encoding: 'utf8' }).stdout : null);

test('ACC-T10 the CLI changes nothing outside the temp HOME', { timeout: 600_000 }, async () => {
  const skillBefore = hashTree(SKILL_DIR);
  const stopsBefore = stopsState(); const storeBefore = storeState(); const tmpBefore = tmpEntries(); const wtBefore = wtStatus();
  const w = await makeWorld({ sessions: [
    { name: 'demo-a', text: P01, branch: 'feature/demo-docs', ticket: 'KIT-241' },
    { name: 'exited1', text: `${P01}\n$ `, command: 'bash' },
  ] });
  try {
    const rootBefore = new Set(walk(w.root));
    const runs = [];
    const go = async (args, env) => { const r = await w.run(args, { env }); runs.push([args.join(' '), r.code]); return r; };
    await go(['check', '--json']);
    await go(['watch']);
    await go(['save']);
    const id = w.records()[0]?.id;
    assert.ok(id, 'a record exists (red guard)');
    await go(['tell', '--stop', id]);
    await go(['status']);
    await go(['doctor']);
    await go(['resume', '--stop', id, '--dry-run'], { LIMIT_NOW: String(NOW + 16 * 3600_000) });
    await go(['switch', '--stop', id, '--to', 'slotB', '--owner-word', 'switch account slotB ABCDEF', '--relayed-by', 'demo-a']);
    await go(['resume', '--stop', id], { LIMIT_NOW: String(NOW + 16 * 3600_000) });
    for (const [name, code] of runs) assert.ok(code === 0 || code === 3, `${name}: exit ${code}`);

    // a
    const added = walk(w.root).filter((f) => !rootBefore.has(f));
    const outside = added.filter((f) => !f.startsWith(w.home + '/') && f !== w.logFile);
    assert.deepEqual(outside, [], 'new files outside the temp HOME');
    assert.deepEqual(readdirSync(w.cwd), [], 'working folder stays empty');
    // e
    assert.ok(w.logOf('crontab').every((e) => e.argv.length === 1 && e.argv[0] === '-l'), 'crontab read only');
    assert.deepEqual(w.logOf('cc-account').filter((e) => e.argv[0] !== 'list' && e.argv.length > 0), []);
  } finally { await w.cleanup(); }
  // b, c, d
  assert.deepEqual(hashTree(SKILL_DIR), skillBefore, 'skill folder changed');
  assert.equal(stopsState(), stopsBefore, 'real ~/.claude/limit-stops changed');
  assert.equal(storeState(), storeBefore, 'real slot store folder changed');
  assert.deepEqual(tmpEntries(), tmpBefore, 'new LS-/limit entry in the system temp folder');
  assert.equal(wtStatus(), wtBefore, 'desk worktree status changed');
});
