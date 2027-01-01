// ACC-T8 [sev:medium] Skill: the SKILL.md is the structured process the owner asked for, and doctor
// tells the plain truth about the gate (C11).
// Proves:
//   a  SKILL.md has front matter name hem-account-switch; one heading for each of the 5 steps (Detect, Tell,
//      Save, Switch, Resume); a build server and a Mac section; a confirm step; "Not run on a Mac yet"; a Mermaid
//      flow; the three detect sources (pane, agent result, usage); the gate said plainly (audit trail, not a
//      lock); POLICY.skillSwitch named; the defaults F1a, F2a, F3a, G1, G2.
//   b  ASD-STE100 house rules: no word ensure, leverage, utilize; no prose line over 100 characters (code
//      fences and table rows excepted); no emoji.
//   c  config.json is valid JSON.
//   d  doctor (read-only) prints `skill switch: off`, `loopback owner header: open`, `watchdog sees the real
//      limit line: yes`, and the rotate state; it types nothing and changes no account.
//   d2 doctor says `watchdog sees the real limit line: no` for a cc-watchdog that still has the old line 14.
//   Later rules:
//   e  (N2) the gate section names cc-account, the loopback header, LIMIT_LEAF_DIR and LIMIT_NOW, and says
//      "three paths" (no "two paths").
//   f  (N5) Switch-on puts the watch cron line (or one `limit save`) before `limits.on` true, and says the
//      Switch button stays disabled with no record.
//   g  (N6) config.json loopbackTicket is KIT-LOOPBACK, SKILL.md names KIT-LOOPBACK; d also wants the doctor line
//      `loopback owner header: open (known, ticket KIT-LOOPBACK)`.
//   h  (N7) SKILL.md says 'in no file this skill writes' (not 'The code is in no file.'); the Step 3 tickets
//      line reads 'building, testing or review'.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { makeWorld, SKILL_DIR } from './helpers.mjs';

const MD = join(SKILL_DIR, 'SKILL.md');
const read = () => { assert.ok(existsSync(MD), 'SKILL.md exists'); return readFileSync(MD, 'utf8'); };

test('ACC-T8 a SKILL.md holds the 5 steps, both machines, the confirm step and the honest gate', () => {
  const md = read();
  assert.match(md, /^---\n[\s\S]*?\bname:\s*hem-account-switch\b[\s\S]*?\n---/);
  const heads = md.split('\n').filter((l) => /^#{1,4}\s/.test(l));
  for (const step of ['Detect', 'Tell', 'Save', 'Switch', 'Resume']) {
    assert.ok(heads.some((h) => new RegExp(`\\b${step}\\b`, 'i').test(h)), `heading for step ${step}`);
  }
  assert.ok(heads.some((h) => /build server/i.test(h)), 'build server section');
  assert.ok(heads.some((h) => /\bMac\b/.test(h)), 'Mac section');
  assert.match(md, /\bconfirm/i, 'confirm step');
  assert.ok(md.includes('Not run on a Mac yet'), 'Mac marked as not run');
  assert.match(md, /```mermaid\n/, 'Mermaid flow');
  assert.match(md, /\bpane/i, 'source: pane');
  assert.match(md, /agent result|--text-file/i, 'source: agent result');
  assert.match(md, /\busage\b/i, 'source: usage');
  assert.match(md, /audit trail/i, 'gate = audit trail');
  assert.match(md, /not a lock/i, 'gate is not a lock');
  assert.ok(md.includes('POLICY.skillSwitch') || /skillSwitch/.test(md), 'POLICY.skillSwitch named');
  for (const d of ['F1a', 'F2a', 'F3a', 'G1', 'G2']) assert.ok(md.includes(d), `default ${d} named`);
});

test('ACC-T8 b SKILL.md style: no ensure/leverage/utilize, prose lines <= 100, no emoji', () => {
  const md = read();
  assert.ok(!/\b(ensure|ensures|ensured|leverage|leverages|utilize|utilizes|utilise)\b/i.test(md), 'banned word');
  let fence = false;
  const long = [];
  for (const line of md.split('\n')) {
    if (/^\s*```/.test(line)) { fence = !fence; continue; }
    if (fence || line.trim().startsWith('|') || /^---$/.test(line)) continue;
    if (line.length > 100) long.push(line.slice(0, 60));
  }
  assert.deepEqual(long, [], 'prose lines over 100 characters');
  assert.ok(!/\p{Extended_Pictographic}/u.test(md.replace(/[\u{1F477}\u{1F6AB}]/gu, '')), 'no emoji except the two owner-format icons');
});

test('ACC-T8 c config.json is valid JSON', () => {
  const p = join(SKILL_DIR, 'config.json');
  assert.ok(existsSync(p), 'config.json exists');
  const cfg = JSON.parse(readFileSync(p, 'utf8'));
  assert.equal(typeof cfg, 'object');
});

test('ACC-T8 d doctor prints the three C11 lines and the rotate state, read-only', { timeout: 150_000 }, async () => {
  const w = await makeWorld();
  try {
    const r = await w.run(['doctor']);
    assert.equal(r.code, 0, `exit ${r.code}: ${r.stderr}`);
    assert.match(r.stdout, /skill switch: off\b/);
    assert.match(r.stdout, /loopback owner header: open\b/);
    assert.match(r.stdout, /loopback owner header: open \(known, ticket KIT-LOOPBACK\)/, 'N6: doctor names KIT-LOOPBACK');
    assert.match(r.stdout, /watchdog sees the real limit line: yes\b/);
    assert.match(r.stdout, /rotate\W+off\b/i);
    assert.deepEqual(w.logOf('tmux').filter((e) => e.argv.includes('send-keys')), []);
    assert.deepEqual(w.logOf('cc-account').filter((e) => e.argv[0] !== 'list' && e.argv.length > 0), []);
    assert.deepEqual(w.stub.calls.filter((c) => c.method !== 'GET'), []);
  } finally { await w.cleanup(); }
});

// Later rules: the "no" path, for a cc-watchdog that still has the old STOP_RE line 14.
const OLD_STOP_RE_LINE = "STOP_RE='usage limit|limit reached|hit your limit|limit will reset|session expired|run /login|please log in|api error|overloaded|rate.limit|connection error|internal server error'";
test('ACC-T8 d2 doctor says no for a watchdog with the old line', { timeout: 150_000 }, async () => {
  const w = await makeWorld();
  try {
    const old = join(w.root, 'cc-watchdog-old');
    writeFileSync(old, [...Array.from({ length: 13 }, (_, i) => (i === 0 ? '#!/usr/bin/env bash' : '#')), OLD_STOP_RE_LINE, ''].join('\n'));
    const r = await w.run(['doctor'], { env: { LIMIT_WATCHDOG_BIN: old } });
    assert.equal(r.code, 0, `exit ${r.code}: ${r.stderr}`);
    assert.match(r.stdout, /watchdog sees the real limit line: no\b/);
  } finally { await w.cleanup(); }
});

// Later rules: cases e-h. section() = the text from a "## " heading to the next "## ".
const section = (md, head) => {
  const lines = md.split('\n');
  const at = lines.findIndex((l) => /^##\s/.test(l) && head.test(l));
  assert.ok(at >= 0, `section ${head} exists`);
  const end = lines.findIndex((l, i) => i > at && /^##\s/.test(l));
  return lines.slice(at, end < 0 ? lines.length : end).join('\n');
};

test('ACC-T8 e (N2) the gate section names three bypass paths: cc-account, loopback header, leaf seams', () => {
  const gate = section(read(), /The gate, said plainly/);
  assert.match(gate, /cc-account/, 'path 1: cc-account');
  assert.match(gate, /loopback header/i, 'path 2: loopback header');
  assert.ok(gate.includes('LIMIT_LEAF_DIR'), 'path 3: LIMIT_LEAF_DIR named in the gate section');
  assert.ok(gate.includes('LIMIT_NOW'), 'path 3: LIMIT_NOW named in the gate section');
  assert.match(gate, /\bthree paths\b/i, 'says three paths');
  assert.doesNotMatch(gate, /\btwo paths\b/i, 'no "two paths" left');
});

test('ACC-T8 f (N5) Switch-on: the watch cron line or one limit save comes before limits.on true', () => {
  const on = section(read(), /Switch-on/);
  const rec = on.search(/limit\.mjs watch|`limit save`/);
  const flag = on.search(/`limits\.on`\s+true/);
  assert.ok(rec >= 0, 'Switch-on names the watch cron line or one `limit save`');
  assert.ok(flag >= 0, 'Switch-on names `limits.on` true');
  assert.ok(rec < flag, 'record step comes before `limits.on` true');
  assert.match(on, /Switch button stays disabled/i, 'says the Switch button stays disabled');
  assert.match(on, /no (stop )?record/i, '... when there is no record');
});

test('ACC-T8 g (N6) the loopback ticket is KIT-LOOPBACK in config.json and SKILL.md', () => {
  const cfg = JSON.parse(readFileSync(join(SKILL_DIR, 'config.json'), 'utf8'));
  assert.equal(cfg.loopbackTicket, 'KIT-LOOPBACK', 'config.json loopbackTicket');
  const md = read();
  assert.ok(md.includes('KIT-LOOPBACK'), 'SKILL.md names KIT-LOOPBACK');
  assert.match(section(md, /The gate, said plainly/), /loopback ticket KIT-LOOPBACK/, 'gate names the loopback ticket KIT-LOOPBACK');
});

test('ACC-T8 h (N7) code wording and the Step 3 ticket states', () => {
  const md = read();
  assert.ok(md.includes('in no file this skill writes'), "says 'in no file this skill writes'");
  assert.ok(!md.includes('The code is in no file.'), "old 'The code is in no file.' is gone");
  assert.ok(section(md, /Step 3: Save/).includes('building, testing or review'), 'Step 3 states include testing');
});
