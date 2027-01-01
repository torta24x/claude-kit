// ACC-T4 [sev:critical] Gate on the skill door, with POLICY.skillSwitch false (built default) and true.
// Proves:
//   a  skillSwitch false (C2): `tell` exit 0 prints no code (the desk fix line); `switch` with a well-formed word
//      answers exit 3 { error: 'desk_only', fix: 'Owner: open Dev Desk, Machines, Limits, Switch' };
//      the fake cc-account log holds only `list` (no save, no use).
//   b  skillSwitch true (LIMIT_LEAF_DIR = a leaf copy with the one constant flipped): each refusal
//      (owner_word_missing incl. a null code hash before tell, bad_word, wrong_code, expired, no_stop,
//      unknown_slot, same_slot, slot_mismatch, rotate_on by env and by the crontab line, current_mismatch,
//      desk_down) answers exit 3 with { error, fix } and cc-account gets no save and no use.
//   c  true, right word: exactly `cc-account save slotA` then `cc-account use slotB`; record.switch
//      { from, to, door: 'skill', verified: true }, gate.usedAt set; the raw email of `claude auth status`
//      is never printed. A second try is refused and runs no second use.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeWorld, leafWithSwitchOn, NOW, P01, WORD_CODE_RE, OWNER_FIX_LINE } from './helpers.mjs';

const ALPHA = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
const EMAIL = 'owner.person@example.org';
const SESS = [{ name: 'demo-a', text: P01, branch: 'feature/demo-docs', ticket: 'KIT-241' }];
const writes = (w) => w.logOf('cc-account').filter((e) => e.argv[0] !== 'list');

async function tellCode(w, id, env) {
  const t = await w.run(['tell', '--stop', id], { env });
  assert.equal(t.code, 0, `tell exit ${t.code}: ${t.stderr}`);
  const m = WORD_CODE_RE.exec(t.stdout);
  assert.ok(m, 'tell printed a code');
  return m[1];
}

function refused(r, code, label) {
  assert.equal(r.code, 3, `${label}: exit ${r.code} (want 3) ${r.stdout} ${r.stderr}`);
  assert.ok(r.json, `${label}: stdout JSON`);
  if (Array.isArray(code)) assert.ok(code.includes(r.json.error), `${label}: error ${r.json.error} not in ${code}`);
  else assert.equal(r.json.error, code, label);
  assert.equal(typeof r.json.fix, 'string', `${label}: fix line`);
  assert.ok(r.json.fix.length > 0, `${label}: fix line not empty`);
}

test('ACC-T4 a skillSwitch false (default): switch answers desk_only, cc-account runs list only', { timeout: 150_000 }, async () => {
  const w = await makeWorld({ sessions: SESS });
  try {
    const s = await w.run(['save']);
    assert.equal(s.code, 0, `save exit ${s.code}: ${s.stderr}`);
    const id = w.records()[0].id;
    const t = await w.run(['tell', '--stop', id]);
    assert.equal(t.code, 0, `tell exit ${t.code}: ${t.stderr}`);
    assert.equal(WORD_CODE_RE.exec(t.stdout), null, 'default leaf: tell prints no code');
    assert.ok(t.stdout.includes(OWNER_FIX_LINE), 'default leaf: tell prints the desk fix line');
    const r = await w.run(['switch', '--stop', id, '--to', 'slotB', '--owner-word', 'switch account slotB ABCDEF', '--relayed-by', 'demo-a']);
    refused(r, 'desk_only', 'desk_only');
    assert.equal(r.json.fix, OWNER_FIX_LINE);
    assert.deepEqual(writes(w), [], 'no cc-account save/use');
    assert.equal(w.acc().current, 'slotA');
    assert.equal(w.records()[0].switch ?? null, null);
  } finally { await w.cleanup(); }
});

test('ACC-T4 b+c skillSwitch true: every refusal runs nothing; the right word runs save then use once', { timeout: 600_000 }, async () => {
  const w = await makeWorld({ sessions: SESS });
  try {
    const leaf = leafWithSwitchOn(w.root);
    const run = (args, env) => w.run(args, { env: { LIMIT_LEAF_DIR: leaf, FAKE_EMAIL: EMAIL, ...(env ?? {}) } });
    const sw = (id, to, word, env) => run(['switch', '--stop', id, '--to', to, ...(word == null ? [] : ['--owner-word', word]), '--relayed-by', 'demo-a'], env);

    const s = await run(['save']);
    assert.equal(s.code, 0, `save exit ${s.code}: ${s.stderr}`);
    const id = w.records()[0].id;

    // null code hash (saved, not told yet) = owner_word_missing (C2)
    refused(await sw(id, 'slotB', 'switch account slotB ABCDEF'), 'owner_word_missing', 'null hash');

    const code = await tellCode(w, id, { LIMIT_LEAF_DIR: leaf });
    const wrong = [...ALPHA].find((c) => c !== code[0]) + code.slice(1);
    const word = `switch account slotB ${code}`;

    refused(await sw(id, 'slotB', null), 'owner_word_missing', 'no word');
    refused(await sw(id, 'slotB', 'please switch now'), 'bad_word', 'bad word');
    refused(await sw(id, 'slotB', `switch account slotB ${wrong}`), 'wrong_code', 'wrong code');
    refused(await sw(id, 'slotB', word, { LIMIT_NOW: String(NOW + 13 * 3600_000) }), 'expired', 'expired');
    refused(await sw('LS-20991231-0000-zzzz', 'slotB', word), 'no_stop', 'no stop');
    refused(await sw(id, 'slotZ', `switch account slotZ ${code}`), 'unknown_slot', 'unknown slot');
    refused(await sw(id, 'slotA', `switch account slotA ${code}`), 'same_slot', 'same slot');
    refused(await sw(id, 'slotB', `switch account slotC ${code}`), 'slot_mismatch', 'slot mismatch');
    refused(await sw(id, 'slotB', word, { CC_WATCHDOG_ROTATE: '1' }), 'rotate_on', 'rotate by env');
    refused(await sw(id, 'slotB', word, { FAKE_CRONTAB: '*/30 * * * * CC_WATCHDOG_ROTATE=1 $HOME/.local/bin/cc-watchdog\n' }), 'rotate_on', 'rotate by crontab');
    w.stub.set({ live: { verified: true, slot: 'slotC', problem: null } });
    refused(await sw(id, 'slotB', word), 'current_mismatch', 'current mismatch');
    w.stub.set({ live: null });
    refused(await sw(id, 'slotB', word, { DESK_URL: 'http://127.0.0.1:9' }), 'desk_down', 'desk down');
    assert.deepEqual(writes(w), [], 'no cc-account save/use on any refusal');
    assert.equal(w.acc().current, 'slotA');

    // c: the right word, once
    const ok = await sw(id, 'slotB', word);
    assert.equal(ok.code, 0, `switch exit ${ok.code}: ${ok.stdout} ${ok.stderr}`);
    assert.deepEqual(writes(w).map((e) => e.argv), [['save', 'slotA'], ['use', 'slotB']]);
    assert.equal(w.acc().current, 'slotB');
    const rec = w.records()[0];
    assert.equal(rec.switch?.from, 'slotA');
    assert.equal(rec.switch?.to, 'slotB');
    assert.equal(rec.switch?.door, 'skill');
    assert.equal(rec.switch?.verified, true);
    assert.ok(rec.gate?.usedAt, 'gate.usedAt set');
    assert.ok(!(ok.stdout + ok.stderr).includes(EMAIL), 'raw email never printed');
    assert.ok(!JSON.stringify(rec).includes(EMAIL), 'raw email not in the record');

    // used: the same word again is refused (used, or no_stop / same_slot by state) and runs no second use
    const again = await sw(id, 'slotB', word);
    refused(again, ['used', 'no_stop', 'same_slot'], 'used');
    assert.equal(writes(w).length, 2, 'no second save/use');
  } finally { await w.cleanup(); }
});
