// ACC-T5 [sev:critical] A4: the cron pass and every other command never change the account.
// Proves:
//   a  `watch` calls cc-account with `list` only, writes no code (record gate.codeHash null, the message file
//      holds no `switch account <slot> <6 chars>` code), and never writes the crontab.
//   b  check, save, tell, status, doctor and resume --dry-run also run no cc-account verb but list
//      (only `switch` may reach save/use; C10).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { makeWorld, P01, NOW } from './helpers.mjs';

const SESS = [{ name: 'demo-a', text: P01, branch: 'feature/demo-docs', ticket: 'KIT-241' }];
const CODE_IN = /switch account \S+ [A-HJ-NP-Z2-9]{6}\b/;

test('ACC-T5 a watch: cc-account list only, no code written, crontab only read', { timeout: 150_000 }, async () => {
  const w = await makeWorld({ sessions: SESS });
  try {
    const r = await w.run(['watch']);
    assert.equal(r.code, 0, `exit ${r.code}: ${r.stderr}`);
    assert.equal(w.recordFiles().length, 1, 'watch saved the stop (red guard)');
    const acc = w.logOf('cc-account');
    assert.ok(acc.every((e) => e.argv[0] === 'list' || e.argv.length === 0), `only list: ${JSON.stringify(acc)}`);
    assert.equal(w.records()[0].gate?.codeHash ?? null, null, 'no code hash at watch (C5)');
    for (const f of w.messageFiles()) assert.ok(!CODE_IN.test(readFileSync(f, 'utf8')), 'message file holds no code');
    assert.ok(!CODE_IN.test(r.stdout), 'watch prints no code');
    assert.ok(w.logOf('crontab').every((e) => e.argv.length === 1 && e.argv[0] === '-l'), 'crontab read only');
    assert.equal(w.acc().current, 'slotA');
  } finally { await w.cleanup(); }
});

test('ACC-T5 b no command but switch reaches cc-account save/use', { timeout: 300_000 }, async () => {
  const w = await makeWorld({ sessions: SESS });
  try {
    const runs = [['check', '--json'], ['save'], ['status'], ['doctor']];
    const res = [];
    for (const a of runs) res.push([a.join(' '), await w.run(a)]);
    const id = w.records()[0]?.id;
    assert.ok(id, 'save wrote a record (red guard)');
    res.push(['tell', await w.run(['tell', '--stop', id])]);
    res.push(['resume --dry-run', await w.run(['resume', '--stop', id, '--dry-run'], { env: { LIMIT_NOW: String(NOW + 16 * 3600_000) } })]);
    for (const [name, r] of res) assert.ok(r.code === 0 || r.code === 3, `${name}: exit ${r.code} ${r.stderr}`);
    const acc = w.logOf('cc-account').filter((e) => !(e.argv[0] === 'list' || e.argv.length === 0));
    assert.deepEqual(acc, [], 'no save/use/other verb');
    assert.equal(w.acc().current, 'slotA');
  } finally { await w.cleanup(); }
});
