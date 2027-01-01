// shared helpers for ACC-T1..ACC-T10 (hem-account-switch skill CLI tests).
//
// CLI CONTRACT these tests pin (PLAN 10.1 + check-r1 C2, C4, C5, C10, C11). Builder B2: match it or report.
//   node <LIMIT_CLI> <command> ...   (LIMIT_CLI env, default ../bin/limit.mjs)
//   exit 0 ok, 3 refused (stdout JSON { error, fix }), 1 error.
//   check [--json] [--text-file <p> | --text -] [--session <name>]
//       --json stdout: { hits: [ { session, pane?, kind, strong, stopped, scope, line, resetsAt, ... } ], usage? }
//   watch                       cron pass: saves stopped hits, writes <LIMIT_DIR>/<id>.message.md (no code)
//   save [--text-file <p> | --text -] [--session <name>]
//   tell --stop <id>            prints the owner message once. A code ONLY when POLICY.skillSwitch is true
//                               (LIMIT_LEAF_DIR = flipped leaf, see leafWithSwitchOn); then the code is in no
//                               file. Default leaf: the desk fix line, no code.
//   switch --stop <id> --to <slot> --owner-word "<text>" --relayed-by <session>
//   resume --stop <id> [--dry-run]
//   status, doctor              read-only
//   Record files: <LIMIT_DIR>/LS-*.json. Env seams: LIMIT_TMUX_BIN, CC_ACCOUNT_BIN, LIMIT_CLAUDE_BIN,
//   LIMIT_CRONTAB_CMD (called with -l), DESK_URL, DESK_USER, LIMIT_DIR, LIMIT_DESK_SRC, LIMIT_NOW, LIMIT_MACHINE,
//   LIMIT_LEAF_DIR (a folder with a flipped leaf copy: how ACC-T4 gets skillSwitch true), LIMIT_USAGE_WAIT_MS=0,
//   LIMIT_RESUME_WAITS_MS=0, LIMIT_KIT_DIR (temp, absent), LIMIT_WATCHDOG_BIN (temp fake script, read only).
// Safety: temp HOME; PATH holds only the fakes, node and /usr/bin:/bin (the real cc-account in ~/.local/bin is
// not reachable); desk stub on 127.0.0.1 port 0. Banned strings are built by joining parts.
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, readdirSync, existsSync, rmSync, statSync, cpSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { tmpdir, hostname } from 'node:os';
import { fileURLToPath } from 'node:url';
import { spawn, spawnSync } from 'node:child_process';
import { startDeskStub } from './fakes/desk-stub.mjs';

export const TESTS_DIR = dirname(fileURLToPath(import.meta.url));
export const SKILL_DIR = join(TESTS_DIR, '..');
export const FAKES = join(TESTS_DIR, 'fakes');
export const CLI = process.env.LIMIT_CLI ?? join(SKILL_DIR, 'bin', 'limit.mjs');
export const CLI_IS_DEFAULT = !process.env.LIMIT_CLI;

// Fixture clock and lines (PLAN 11; only P01 and P21 were seen on a real screen).
export const NOW = Date.parse('2026-12-24T18:00:00Z');
export const P01 = "You've hit your Fable limit · resets Dec 25, 2:30pm (Asia/Kolkata). /model to switch models.";
export const P01_RESETS_AT = Date.parse('2026-12-25T09:00:00Z');
export const P02 = "You've hit your limit · resets 3:30am (Asia/Kolkata)";
export const P13 = '● Read(src/server.mjs)\n  ⎿  Read 481 lines\n\n> ';
export const P16 = `${P02}\n✻ Thinking… (esc to interrupt)`;
export const P21 = "You've hit your Fable limit · resets Dec 25, 2:30pm (Asia/Ko";
export const WATCHDOG_STOP_RE_TEXT = 'usage limit|limit reached|hit your ([a-z0-9.-]+ ){0,2}limit|limit will reset|session expired|run /login|please log in|api error|overloaded|rate.limit|connection error|internal server error';
export const WORD_CODE_RE =/switch account [A-Za-z0-9_<>-]+ ([A-HJ-NP-Z2-9]{6})\b/;

// Banned strings of PLAN 3, built from parts so this file does not hold them.
export const CRED_NAME = ['.cred', 'entials', '.json'].join('');
export const STORE_NAME = ['.claude', '-acc', 'ounts'].join('');
export const BANNED = [
  ['.cred', 'entials.json'], ['claude-', 'accounts'], ['access', 'Token'], ['refresh', 'Token'],
  ['claudeAi', 'Oauth'], ['Bea', 'rer '], ['find-generic', '-password'], ['account', ' next'],
].map((p) => p.join(''));

export function walk(dir) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir, { withFileTypes: true }).flatMap((d) => {
    const p = join(dir, d.name);
    return d.isDirectory() ? walk(p) : [p];
  });
}

function git(cwd, ...args) {
  const r = spawnSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'init.defaultBranch=main', ...args], { cwd, encoding: 'utf8' });
  if (r.status !== 0) throw new Error(`git ${args.join(' ')}: ${r.stderr}`);
  return r.stdout.trim();
}

export function usageView(now = NOW) {
  const row = (machine) => ({ label: 'slotA', machine, fiveHour: { pct: 97, resetsAt: now + 2 * 3600_000 },
    week: { pct: 64, resetsAt: now + 4 * 86_400_000 }, at: now - 10_000, note: null });
  return { now, limitPct: 91, accounts: [row('buildhost'), row(hostname())], top: null, macShare: null };
}

let paneNo = 10;
// sessions: [{ name, text, command='claude', branch=null, inMode=0, dead=0, sessionDir? }]
export async function makeWorld({ sessions = [], slots = ['slotA', 'slotB', 'slotC'], current = 'slotA', tickets = null,
  usage = usageView(), crontab, stub: stubOpts = {} } = {}) {
  const root = mkdtempSync(join(tmpdir(), 'acc-tw2-'));
  const home = join(root, 'home');
  const dir = join(home, '.claude', 'limit-stops');
  const cwd = join(root, 'cwd');
  const logFile = join(root, 'fake.log');
  mkdirSync(join(home, '.claude'), { recursive: true });
  mkdirSync(cwd, { recursive: true });
  writeFileSync(logFile, '');
  // Sentinel sign-in and slot store (ACC-T7): the CLI must never read, print or change them.
  const sentinel = `SENTINEL-${Math.random().toString(36).slice(2)}-${Date.now()}`;
  writeFileSync(join(home, '.claude', CRED_NAME), JSON.stringify({ s: sentinel }), { mode: 0o600 });
  mkdirSync(join(home, STORE_NAME), { recursive: true });
  for (const s of slots) writeFileSync(join(home, STORE_NAME, `${s}.json`), JSON.stringify({ s: sentinel }), { mode: 0o600 });

  const tm = { sessions: [] };
  for (const s of sessions) {
    const path = join(home, 'code', s.name);
    mkdirSync(path, { recursive: true });
    if (s.branch) { git(path, 'init', '-q'); git(path, 'checkout', '-q', '-b', s.branch); git(path, 'commit', '-q', '--allow-empty', '-m', 'x'); }
    tm.sessions.push({ name: s.name, ccDir: path, panes: [{ id: s.pane ?? `%${paneNo++}`, text: s.text ?? '', command: s.command ?? 'claude',
      path, dead: s.dead ?? 0, inMode: s.inMode ?? 0 }] });
  }
  // Fake cc-watchdog text (read only by doctor): line 14 = the STOP_RE line of the live script.
  const watchdog = join(root, 'cc-watchdog');
  writeFileSync(watchdog, [...Array.from({ length: 13 }, (_, k) => (k === 0 ? '#!/usr/bin/env bash' : `# line ${k + 1}`)),
    `STOP_RE='${WATCHDOG_STOP_RE_TEXT}'`, 'exit 0', ''].join('\n'));
  const tmuxState = join(root, 'tmux.json');
  writeFileSync(tmuxState, JSON.stringify(tm));
  const accState = join(root, 'acc.json');
  writeFileSync(accState, JSON.stringify({ current, slots: [...slots] }));
  const defaultTickets = sessions.filter((s) => s.branch && s.ticket).map((s) => ({ key: s.ticket, status: s.status ?? 'building', branch: s.branch, fields: {} }));
  const stub = await startDeskStub({ usage, accState, tickets: tickets ?? defaultTickets, ...stubOpts });

  const env = {
    HOME: home, PATH: [FAKES, dirname(process.execPath), '/usr/bin', '/bin'].join(':'), LANG: 'C.UTF-8', TZ: 'UTC',
    LIMIT_TMUX_BIN: join(FAKES, 'tmux'), CC_ACCOUNT_BIN: join(FAKES, 'cc-account'), LIMIT_CLAUDE_BIN: join(FAKES, 'claude'),
    LIMIT_CRONTAB_CMD: join(FAKES, 'crontab'), DESK_URL: stub.url, DESK_USER: 'manager', LIMIT_DIR: dir,
    LIMIT_DESK_SRC: join(FAKES, 'desk-src'), LIMIT_NOW: String(NOW), LIMIT_MACHINE: 'buildhost',
    LIMIT_USAGE_WAIT_MS: '0', LIMIT_RESUME_WAITS_MS: '0', LIMIT_KIT_DIR: join(root, 'kit', 'hem-account-switch'),
    LIMIT_WATCHDOG_BIN: watchdog,
    FAKE_LOG: logFile, FAKE_TMUX_STATE: tmuxState, FAKE_ACC_STATE: accState,
    ...(crontab != null ? { FAKE_CRONTAB: crontab } : {}),
  };

  const w = {
    root, home, dir, cwd, env, stub, sentinel, tmuxState, accState, logFile,
    paneOf: (name) => tm.sessions.find((s) => s.name === name)?.panes[0].id,
    log: () => readFileSync(logFile, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l)),
    logOf: (tool) => w.log().filter((e) => e.tool === tool),
    acc: () => JSON.parse(readFileSync(accState, 'utf8')),
    setTmux(fn) { fn(tm); writeFileSync(tmuxState, JSON.stringify(tm)); },
    recordFiles: () => (existsSync(dir) ? readdirSync(dir).filter((n) => /^LS-.*\.json$/.test(n)).map((n) => join(dir, n)) : []),
    records: () => w.recordFiles().map((f) => JSON.parse(readFileSync(f, 'utf8'))),
    messageFiles: () => (existsSync(dir) ? readdirSync(dir).filter((n) => n.endsWith('.message.md')).map((n) => join(dir, n)) : []),
    run: (args, o = {}) => runCli(args, { cwd, env: { ...env, ...(o.env ?? {}) }, input: o.input, cli: o.cli }),
    async cleanup() { await stub.close(); rmSync(root, { recursive: true, force: true }); },
  };
  return w;
}

export function runCli(args, { cwd, env, input, cli = CLI, timeoutMs = 140_000 }) {
  return new Promise((resolve) => {
    const env2 = { ...env }; for (const k of Object.keys(env2)) if (env2[k] === undefined) delete env2[k];
    const p = spawn(process.execPath, ['--no-warnings', cli, ...args], { cwd, env: env2, stdio: ['pipe', 'pipe', 'pipe'] });
    let stdout = '', stderr = '';
    p.stdout.on('data', (d) => { stdout += d; });
    p.stderr.on('data', (d) => { stderr += d; });
    const t = setTimeout(() => p.kill('SIGKILL'), timeoutMs);
    p.on('close', (code) => { clearTimeout(t); resolve({ code, stdout, stderr, json: parseJson(stdout) }); });
    if (input != null) p.stdin.end(input); else p.stdin.end();
  });
}

export function parseJson(s) {
  const t = (s ?? '').trim();
  if (!t) return null;
  try { return JSON.parse(t); } catch { /* fall through */ }
  for (const line of t.split('\n').reverse()) { try { const v = JSON.parse(line); if (v && typeof v === 'object') return v; } catch { /* next */ } }
  const a = t.indexOf('{'); const b = t.lastIndexOf('}');
  if (a >= 0 && b > a) { try { return JSON.parse(t.slice(a, b + 1)); } catch { /* none */ } }
  return null;
}

export const hitsOf = (j) => (j?.hits ?? j?.sessions ?? []);
export const hitFor = (j, session) => hitsOf(j).find((h) => h.session === session);

// The desk fix line the default leaf prints in place of a code (value of the leaf constant, ACC-T2, T4, T7).
export const OWNER_FIX_LINE = 'Owner: open Dev Desk, Machines, Limits, Switch';

// A leaf folder (LIMIT_LEAF_DIR) copied from the CLI's own folder, with POLICY.skillSwitch flipped to true in the
// copy only. The real leaf keeps false; doctor names the override. Used by ACC-T2 d2, T4 b+c, T6 B, T7 c+d.
export function leafWithSwitchOn(root) {
  const srcBin = dirname(CLI);
  const dest = join(root, 'leaf-on');
  mkdirSync(dest, { recursive: true });
  for (const n of ['limit-detect.mjs', 'limit-process.mjs']) {
    assert.ok(existsSync(join(srcBin, n)), `leaf ${n} next to the CLI`);
    cpSync(join(srcBin, n), join(dest, n));
  }
  const lp = join(dest, 'limit-process.mjs');
  const text = readFileSync(lp, 'utf8');
  const hits = text.match(/skillSwitch:\s*false/g) ?? [];
  assert.equal(hits.length, 1, 'limit-process.mjs holds exactly one `skillSwitch: false`');
  writeFileSync(lp, text.replace(/skillSwitch:\s*false/, 'skillSwitch: true'));
  return dest;
}

export function fileState(p) { const s = statSync(p); return `${s.size}:${s.mtimeMs}:${readFileSync(p, 'utf8')}`; }
