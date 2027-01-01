// ACC-T3 [sev:high] Save: the stop is saved first in the register, then on the tickets, then told.
// Proves:
//   a  `save` writes one LS-*.json, mode 600, keys only of PLAN 6, state saved, gate.codeHash null (C5),
//      account.slot = the cc-account current name, session row with pane, dir starting `~/`, branch, ticket, line.
//   b  call order: at the first ticket write the register file exists and the message file does not yet.
//   c  a failed ticket write (stub 500) is written to record.log and does not stop the next ticket.
//   d  the ticket fields read back from the desk equal the record (id, session, kind).
//   e  C4 `save --text-file <p> --session <n>` saves an agent-result stop under that session name.
//   Later rules:
//   f  zoned, undated line (P02 = the limit-panes fixture): `save` at T, `watch` at
//      T + 26 h -> 2 record files; the new record has resetsAt above the clock and state told.
//   g  guard: dated P01 line: `save`, `tell`, `watch` at P01 resetsAt + 1 h -> still 1 file, same id,
//      told.passes + 1.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, existsSync, statSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { makeWorld, NOW, P01, P01_RESETS_AT, P02 } from './helpers.mjs';

const TOP = ['v', 'id', 'machine', 'state', 'key', 'kind', 'scope', 'detectedAt', 'resetText', 'resetTz', 'resetsAt',
  'usage', 'account', 'sessions', 'told', 'gate', 'switch', 'resume', 'log'];

test('ACC-T3 a+b+d save: register first, valid record, ticket fields read back', { timeout: 150_000 }, async () => {
  let order = null;
  const w = await makeWorld({ sessions: [{ name: 'demo-a', text: P01, branch: 'feature/demo-docs', ticket: 'KIT-241' }] });
  try {
    w.stub.set({ onRequest: (c) => {
      if (c.method !== 'PATCH' || order) return;
      const names = existsSync(w.dir) ? readdirSync(w.dir) : [];
      order = { record: names.some((n) => /^LS-.*\.json$/.test(n)), message: names.some((n) => n.endsWith('.message.md')) };
    } });
    const r = await w.run(['save']);
    assert.equal(r.code, 0, `exit ${r.code}: ${r.stderr}`);
    const files = w.recordFiles();
    assert.equal(files.length, 1);
    assert.equal(statSync(files[0]).mode & 0o777, 0o600, 'record mode 600');
    const rec = w.records()[0];
    for (const k of Object.keys(rec)) assert.ok(TOP.includes(k), `unknown record key ${k}`);
    assert.equal(rec.v, 1);
    assert.match(rec.id, /^LS-\d{8}-\d{4}-[0-9a-z]{4,}$/);
    assert.equal(rec.state, 'saved');
    assert.equal(rec.kind, 'usage-limit');
    assert.equal(rec.scope, 'model:Fable');
    assert.equal(rec.gate?.codeHash ?? null, null, 'no code before tell (C5)');
    assert.equal(rec.account?.slot, 'slotA');
    assert.equal(rec.sessions.length, 1);
    const s = rec.sessions[0];
    assert.equal(s.session, 'demo-a');
    assert.equal(s.pane, w.paneOf('demo-a'));
    assert.ok(s.dir.startsWith('~/'), `dir with ~ : ${s.dir}`);
    assert.ok(!JSON.stringify(rec).includes(w.home), 'no home path literal in the record');
    assert.equal(s.branch, 'feature/demo-docs');
    assert.equal(s.ticket, 'KIT-241');
    assert.ok(String(s.line).includes('hit your Fable limit'));
    // b
    assert.ok(order, 'a ticket write happened');
    assert.equal(order.record, true, 'register file before the ticket write');
    assert.equal(order.message, false, 'message after the ticket write');
    // d
    const t = w.stub.tickets.get('KIT-241');
    assert.equal(t.fields.limitStop?.id, rec.id);
    assert.equal(t.fields.limitStop?.session, 'demo-a');
    assert.equal(t.fields.limitStop?.kind, 'usage-limit');
  } finally { await w.cleanup(); }
});

test('ACC-T3 c a failed ticket write is logged and does not stop the other ticket', { timeout: 150_000 }, async () => {
  const w = await makeWorld({
    sessions: [
      { name: 'demo-a', text: P01, branch: 'feature/demo-docs', ticket: 'KIT-241' },
      { name: 'demo-b', text: P02, branch: 'feature/demo-stops', ticket: 'KIT-242' },
    ],
    stub: { failPatch: ['KIT-241'] },
  });
  try {
    const r = await w.run(['save']);
    assert.equal(r.code, 0, `exit ${r.code}: ${r.stderr}`);
    const rec = w.records()[0];
    assert.ok(rec, 'record written');
    assert.equal(rec.sessions.length, 2);
    assert.ok(w.stub.tickets.get('KIT-242').fields.limitStop, 'second ticket still written');
    assert.ok(rec.log.some((e) => /KIT-241/.test(e.note ?? '') || /fail|error|500/i.test(e.note ?? '')), `failure in log: ${JSON.stringify(rec.log)}`);
  } finally { await w.cleanup(); }
});

test('ACC-T3 e save --text-file --session saves an agent-result stop under that name (C4)', { timeout: 150_000 }, async () => {
  const w = await makeWorld();
  try {
    const f = join(w.root, 'agent.txt');
    writeFileSync(f, P01);
    const r = await w.run(['save', '--text-file', f, '--session', 'agentX']);
    assert.equal(r.code, 0, `exit ${r.code}: ${r.stderr}`);
    const rec = w.records()[0];
    assert.ok(rec, 'record written');
    assert.equal(rec.sessions[0].session, 'agentX');
    assert.equal(rec.scope, 'model:Fable');
  } finally { await w.cleanup(); }
});

const H = 3600_000;

test('ACC-T3 f (N8) zoned undated stop: watch 26 h later opens a new record, not the stale one', { timeout: 150_000 }, async () => {
  const w = await makeWorld({ sessions: [{ name: 'demo-a', text: P02 }] });
  try {
    const s = await w.run(['save']);
    assert.equal(s.code, 0, `save exit ${s.code}: ${s.stderr}`);
    assert.equal(w.recordFiles().length, 1, 'save wrote 1 record');
    const old = w.records()[0];
    assert.ok(Number.isFinite(old.resetsAt) && old.resetsAt > NOW, `old resetsAt after T: ${old.resetsAt}`);
    const later = NOW + 26 * H;
    assert.ok(old.resetsAt < later, 'old reset has passed at T + 26 h');
    const r = await w.run(['watch'], { env: { LIMIT_NOW: String(later) } });
    assert.equal(r.code, 0, `watch exit ${r.code}: ${r.stderr}`);
    const recs = w.records();
    assert.equal(recs.length, 2, `2 record files after watch at T + 26 h (stdout: ${r.stdout.trim()})`);
    const neu = recs.find((x) => x.id !== old.id);
    assert.ok(neu, 'a new record id');
    assert.ok(Number.isFinite(neu.resetsAt) && neu.resetsAt > later, `new resetsAt above the clock: ${neu.resetsAt}`);
    assert.equal(neu.state, 'told', 'new record state told');
  } finally { await w.cleanup(); }
});

test('ACC-T3 g (N8 guard) dated stop: watch 1 h after its reset keeps the one record', { timeout: 150_000 }, async () => {
  const w = await makeWorld({ sessions: [{ name: 'demo-a', text: P01 }] });
  try {
    const s = await w.run(['save']);
    assert.equal(s.code, 0, `save exit ${s.code}: ${s.stderr}`);
    const id = w.records()[0].id;
    assert.equal(w.records()[0].resetsAt, P01_RESETS_AT);
    const t = await w.run(['tell', '--stop', id]);
    assert.equal(t.code, 0, `tell exit ${t.code}: ${t.stderr}`);
    const passes = w.records()[0].told?.passes;
    assert.ok(Number.isFinite(passes), `told.passes after tell: ${passes}`);
    const r = await w.run(['watch'], { env: { LIMIT_NOW: String(P01_RESETS_AT + H) } });
    assert.equal(r.code, 0, `watch exit ${r.code}: ${r.stderr}`);
    assert.equal(w.recordFiles().length, 1, `still 1 record file (stdout: ${r.stdout.trim()})`);
    const rec = w.records()[0];
    assert.equal(rec.id, id, 'same record');
    assert.equal(rec.told?.passes, passes + 1, 'told.passes + 1');
  } finally { await w.cleanup(); }
});
