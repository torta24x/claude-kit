// ACC-T2 [sev:high] Tell: one owner message per stop, with the facts the owner needs to act.
// Proves:
//   a  `watch` on a stopped pane writes <id>.message.md with the session, the exact line, the reset time and
//      the 5 h and 7 d figures; no table cell and no plain line is over 100 characters.
//   b  the ticket of the session (branch match, status building) gets fields.blocker {what, evidence,
//      solution, word} and fields.limitStop {id, session, kind, scope, resetsAt, state, at} as DESK_USER manager.
//   c  a second `watch` with the same stop makes no second record, no second message, no second blocker write.
//   d1 default leaf (POLICY.skillSwitch false): `tell --stop <id>` exit 0, lead line says the same account is
//      kept, NO code printed; stdout holds the desk fix line; record gate.codeHash null; blocker.word = that line.
//   d2 flipped leaf (LIMIT_LEAF_DIR on save and tell): the word `switch account <slot> <code>` is printed and
//      the code is in no non-GET desk call body (PLAN 6).
//   e  every desk call went to the stub on 127.0.0.1 (no other host was asked).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { makeWorld, leafWithSwitchOn, P01, WORD_CODE_RE, OWNER_FIX_LINE } from './helpers.mjs';

const SESS = [{ name: 'demo-a', text: `● Bash(npm test)\n${P01}\n> `, branch: 'feature/demo-docs', ticket: 'KIT-241' }];
const blockerPatches = (w) => w.stub.calls.filter((c) => c.method === 'PATCH' && c.body?.fields?.blocker);

test('ACC-T2 a+b+c watch: one message with the facts, one ticket blocker, told once', { timeout: 150_000 }, async () => {
  const w = await makeWorld({ sessions: SESS });
  try {
    const r1 = await w.run(['watch']);
    assert.equal(r1.code, 0, `exit ${r1.code}: ${r1.stderr}`);
    assert.equal(w.recordFiles().length, 1, 'one record');
    const msgs = w.messageFiles();
    assert.equal(msgs.length, 1, 'one message file');
    const text = readFileSync(msgs[0], 'utf8');
    assert.ok(text.includes('demo-a'), 'message names the session');
    assert.ok(text.includes("You've hit your Fable limit"), 'message holds the exact line');
    assert.match(text, /2:30\s?pm|14:30/i, 'message holds the reset time');
    assert.match(text, /5 h\D{0,3}97\s?%/, 'message holds the 5 h figure');
    assert.match(text, /7 d\D{0,3}64\s?%/, 'message holds the 7 d figure');
    for (const line of text.split('\n')) {
      if (/^\s*```/.test(line)) continue;
      const cells = line.trim().startsWith('|') ? line.split('|').map((c) => c.trim()) : [line];
      for (const c of cells) assert.ok(c.length <= 100, `over 100 chars: ${c}`);
    }

    // b: ticket blocker and pointer
    const patches = blockerPatches(w);
    assert.equal(patches.length, 1, `one blocker write, got ${patches.length}`);
    const p = patches[0];
    assert.equal(p.path, '/api/tickets/KIT-241');
    assert.equal(p.user, 'manager');
    const b = p.body.fields.blocker;
    for (const k of ['what', 'evidence', 'solution', 'word']) assert.equal(typeof b[k], 'string', `blocker.${k}`);
    for (const k of ['what', 'evidence', 'solution', 'word']) assert.ok(b[k].length <= 300, `blocker.${k} <= 300`);
    const ls = w.stub.tickets.get('KIT-241').fields.limitStop;
    const rec = w.records()[0];
    assert.ok(ls, 'fields.limitStop written');
    assert.equal(ls.id, rec.id);
    assert.equal(ls.session, 'demo-a');
    assert.equal(ls.kind, 'usage-limit');
    assert.equal(ls.scope, 'model:Fable');

    // c: same stop again
    const before = readFileSync(msgs[0], 'utf8');
    const r2 = await w.run(['watch']);
    assert.equal(r2.code, 0, `exit ${r2.code}: ${r2.stderr}`);
    assert.equal(w.recordFiles().length, 1, 'still one record');
    assert.equal(w.messageFiles().length, 1, 'still one message');
    assert.equal(readFileSync(msgs[0], 'utf8'), before, 'message not rewritten');
    assert.equal(blockerPatches(w).length, 1, 'no second blocker write');
    assert.ok(!/Usage limit hit/i.test(r2.stdout), 'second pass prints no message');
  } finally { await w.cleanup(); }
});

test('ACC-T2 d1 default leaf: tell prints the desk fix line and no code; same account kept', { timeout: 150_000 }, async () => {
  const w = await makeWorld({ sessions: SESS });
  try {
    const s = await w.run(['save']);
    assert.equal(s.code, 0, `save exit ${s.code}: ${s.stderr}`);
    const id = w.records()[0]?.id;
    assert.ok(id, 'record saved');
    const t = await w.run(['tell', '--stop', id]);
    assert.equal(t.code, 0, `tell exit ${t.code}: ${t.stderr}`);
    assert.match(t.stdout, /Usage limit hit: 1 session\(?s?\)? stopped on \S+\. Same account kept\./);
    assert.equal(WORD_CODE_RE.exec(t.stdout), null, 'no code printed with the default leaf');
    assert.ok(t.stdout.includes(OWNER_FIX_LINE), 'desk fix line printed');
    assert.ok(t.stdout.includes('demo-a'));
    const rec = w.records()[0];
    assert.equal(rec.gate?.codeHash ?? null, null, 'no code hash in the record');
    const patches = blockerPatches(w);
    assert.ok(patches.length >= 1, 'a blocker was written');
    assert.equal(patches.at(-1).body.fields.blocker.word, OWNER_FIX_LINE, 'blocker word = the desk fix line');
  } finally { await w.cleanup(); }
});

test('ACC-T2 d2 flipped leaf: tell prints the word with a code; the code never goes to the desk', { timeout: 150_000 }, async () => {
  const w = await makeWorld({ sessions: SESS });
  try {
    const env = { LIMIT_LEAF_DIR: leafWithSwitchOn(w.root) };
    const s = await w.run(['save'], { env });
    assert.equal(s.code, 0, `save exit ${s.code}: ${s.stderr}`);
    const id = w.records()[0]?.id;
    assert.ok(id, 'record saved');
    const t = await w.run(['tell', '--stop', id], { env });
    assert.equal(t.code, 0, `tell exit ${t.code}: ${t.stderr}`);
    assert.match(t.stdout, /Same account kept\./);
    const m = WORD_CODE_RE.exec(t.stdout);
    assert.ok(m, 'word with a 6-character code printed');
    const blob = JSON.stringify(w.stub.calls.filter((c) => c.method !== 'GET').map((c) => c.body));
    assert.ok(!blob.includes(m[1]), 'the code never goes to the ticket');
  } finally { await w.cleanup(); }
});

test('ACC-T2 e every desk call is to 127.0.0.1 (the stub)', { timeout: 150_000 }, async () => {
  const w = await makeWorld({ sessions: SESS });
  try {
    const r = await w.run(['watch']);
    assert.equal(r.code, 0, `exit ${r.code}: ${r.stderr}`);
    assert.ok(w.stub.calls.length > 0, 'the stub was asked (red guard)');
    for (const c of w.stub.calls) assert.equal(c.host, `127.0.0.1:${w.stub.port}`);
  } finally { await w.cleanup(); }
});
