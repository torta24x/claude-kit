#!/usr/bin/env node
// skill hem-account-switch CLI: the 5-step usage-limit process (Detect, Tell, Save, Switch, Resume).
// and "We just want the process to be built ... from dev desk or from here via skill".
//
// Commands (exit 0 ok, 3 refused with { error, fix }, 1 error):
//   check [--json] [--text-file <path> | --text -] [--session <name>] [--save]
//   watch                     cron-safe pass, no LLM; calls cc-account list only
//   save  [--text-file <path> | --text -] [--session <name>]
//   tell  --stop <id>
//   switch --stop <id> --to <slot> --owner-word "switch account <slot> <code>" --relayed-by <session>
//   resume --stop <id> [--dry-run]
//   status [--json]
//   doctor
//
// Hard rules: this file never reads, prints, copies or moves a sign-in file or a slot file. It runs the
// cc-account switch verb at ONE call site (ccSwitchTo), reached only after gateCheck answers ok, and only while
// POLICY.skillSwitch is true (default false: the skill door answers desk_only). The gate is a process rule and
// an audit trail, not a lock (check-r1 section 3).
//
// Test seams (env): LIMIT_TMUX_BIN, CC_ACCOUNT_BIN, LIMIT_CLAUDE_BIN, LIMIT_CRONTAB_CMD, DESK_URL, DESK_USER,
// LIMIT_DIR, LIMIT_DESK_SRC, LIMIT_NOW, LIMIT_LEAF_DIR, LIMIT_MACHINE, LIMIT_USAGE_WAIT_MS,
// LIMIT_RESUME_WAITS_MS, LIMIT_KIT_DIR, LIMIT_WATCHDOG_BIN.
import { execFile } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SKILL = path.dirname(HERE);
const env = process.env;
const HOME = env.HOME || os.homedir();
const expand = (p) => (typeof p === 'string' && (p === '~' || p.startsWith('~/')) ? path.join(HOME, p.slice(1)) : p);
const tilde = (p) => (typeof p === 'string' && HOME && (p === HOME || p.startsWith(`${HOME}/`)) ? `~${p.slice(HOME.length)}` : p);

function readJson(file) { try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return null; } }
const CFG = readJson(path.join(SKILL, 'config.json')) ?? {};

// ---- output -------------------------------------------------------------------------------------------
const EMAIL = /([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})/g;
const mask = (s) => String(s).replace(EMAIL, '$1***@$2');
const print = (v) => process.stdout.write(`${mask(typeof v === 'string' ? v : JSON.stringify(v, null, 1))}\n`);
class Exit extends Error { constructor(code) { super(`exit ${code}`); this.exitCode = code; } }
function refuse(error, fix) { print({ error, fix }); throw new Exit(3); }
function fail(message) { process.stderr.write(`${mask(message)}\n`); throw new Exit(1); }

// ---- leaf (byte copies of the desk files, made by the lead; never written here) ------------------------
const LEAF_DIR = env.LIMIT_LEAF_DIR ? path.resolve(env.LIMIT_LEAF_DIR) : HERE;
let D, P;
try {
  D = await import(pathToFileURL(path.join(LEAF_DIR, 'limit-detect.mjs')).href);
  P = await import(pathToFileURL(path.join(LEAF_DIR, 'limit-process.mjs')).href);
} catch (e) {
  process.stderr.write(`leaf missing in ${tilde(LEAF_DIR)}: the lead copies limit-detect.mjs and limit-process.mjs `
    + `from the desk worktree into the skill bin (${String(e?.message ?? e).slice(0, 120)})\n`);
  process.exit(1);
}

// ---- settings and seams -------------------------------------------------------------------------------
const nowMs = () => { const n = Number(env.LIMIT_NOW); return Number.isFinite(n) && n > 0 ? n : Date.now(); };
const BIN = {
  tmux: env.LIMIT_TMUX_BIN || 'tmux',
  cc: env.CC_ACCOUNT_BIN || 'cc-account',
  claude: env.LIMIT_CLAUDE_BIN || 'claude',
  crontab: env.LIMIT_CRONTAB_CMD || 'crontab',
};
const DESK_URL = env.DESK_URL || CFG.deskUrl || 'http://127.0.0.1:4780';
const DESK_USER = env.DESK_USER || CFG.deskUser || 'manager';
const LIMIT_DIR = path.resolve(expand(env.LIMIT_DIR || CFG.dir || '~/.claude/limit-stops'));
const DESK_SRC = expand(env.LIMIT_DESK_SRC || CFG.deskSrc || '~/code/dev-ai-desk/src');
const KIT_DIR = expand(env.LIMIT_KIT_DIR || CFG.kitDir || '~/code/claude-kit/skills/hem-account-switch');
const WATCHDOG = expand(env.LIMIT_WATCHDOG_BIN || CFG.watchdogBin || '~/.local/bin/cc-watchdog');
const MACHINE = env.LIMIT_MACHINE || CFG.machine || os.hostname();
const USAGE_MACHINE = CFG.usageMachine ?? null;
const numEnv = (v, d) => { const n = Number(v); return v != null && v !== '' && Number.isFinite(n) && n >= 0 ? n : d; };
const USAGE_WAIT_MS = numEnv(env.LIMIT_USAGE_WAIT_MS, numEnv(CFG.usageWaitMs, 60_000));
const RESUME_WAITS_MS = (env.LIMIT_RESUME_WAITS_MS != null
  ? String(env.LIMIT_RESUME_WAITS_MS).split(',').map(Number)
  : Array.isArray(CFG.resumeWaitsMs) ? CFG.resumeWaitsMs : [20_000, 60_000]).filter((n) => Number.isFinite(n) && n >= 0);
const OPEN = ['saved', 'told', 'switch_asked'];
const ID_RE = /^LS-\d{8}-\d{4}-[0-9a-f]{4}$/;
const REAL_LINE = "You've hit your Fable limit · resets Dec 25, 2:30pm (Asia/Kolkata). /model to switch models.";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---- commands run with a fixed argv, never a shell ----------------------------------------------------
function run(cmd, args, { input = null, timeout = 15_000 } = {}) {
  return new Promise((resolve) => {
    try {
      const child = execFile(cmd, args, { timeout, maxBuffer: 8 * 1024 * 1024, shell: false }, (e, stdout, stderr) => {
        if (!e) return resolve({ code: 0, stdout: String(stdout), stderr: String(stderr) });
        const code = typeof e.code === 'number' ? e.code : (e.code === 'ENOENT' ? 127 : 1);
        resolve({ code, stdout: String(stdout ?? ''), stderr: String(stderr || e.message) });
      });
      if (input != null) child.stdin?.end(input); else child.stdin?.end();
    } catch (e) { resolve({ code: 127, stdout: '', stderr: String(e?.message ?? e) }); }
  });
}

// cc-account: list and save only, plus the one switch call site below.
async function ccList() {
  const r = await run(BIN.cc, ['list']);
  if (r.code !== 0) return { ok: false, slots: [], current: null, code: r.code };
  const slots = []; let current = null;
  for (const line of r.stdout.split('\n')) {
    const m = /^\s*(\*)?\s*([A-Za-z0-9_-]{1,40})\s*$/.exec(line);
    if (!m) continue;
    slots.push(m[2]); if (m[1]) current = m[2];
  }
  return { ok: true, slots, current };
}
const ccSave = (name) => run(BIN.cc, ['save', name]);
// check-r1 C10: the ONE call site of the cc-account switch verb in all new files. Called only by cmdSwitch,
// after gateCheck answered ok and the desk pre-check passed.
const ccSwitchTo = (name) => run(BIN.cc, ['use', name]);

async function crontabText() { const r = await run(BIN.crontab, ['-l']); return r.code === 0 ? r.stdout : ''; }

// ---- desk (loopback only) -----------------------------------------------------------------------------
function deskLoopback() {
  try { const u = new URL(DESK_URL); return ['127.0.0.1', 'localhost', '[::1]', '::1'].includes(u.hostname); } catch { return false; }
}
async function desk(method, p, body) {
  if (!deskLoopback()) return { ok: false, down: true, status: 0, body: null, why: 'desk url is not loopback' };
  try {
    const res = await fetch(new URL(p, DESK_URL), {
      method, headers: { 'content-type': 'application/json', 'x-desk-user': DESK_USER },
      body: body == null ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(5000),
    });
    let b = null; try { b = await res.json(); } catch { b = null; }
    return { ok: res.ok, down: false, status: res.status, body: b };
  } catch (e) { return { ok: false, down: true, status: 0, body: null, why: String(e?.message ?? e).slice(0, 80) }; }
}
// Only two fields of the live answer are ever read; the rest (an email for an owner) is dropped here.
async function liveAccount() {
  const r = await desk('GET', '/api/accounts/live');
  if (r.down || !r.ok || !r.body) return { down: true, verified: false, slot: null };
  return { down: false, verified: r.body.verified === true, slot: typeof r.body.slot === 'string' ? r.body.slot : null };
}
async function usageView() { const r = await desk('GET', '/api/system/usage'); return r.ok ? r.body : null; }

// ---- args ---------------------------------------------------------------------------------------------
const BOOL = new Set(['json', 'dry-run', 'save']);
function parseArgs(argv) {
  const o = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith('--')) { o._.push(a); continue; }
    const k = a.slice(2);
    if (BOOL.has(k)) o[k] = true; else { o[k] = argv[i + 1] ?? null; i++; }
  }
  return o;
}

// ---- register (one JSON file per stop, temp name then rename, mode 600) --------------------------------
const recFile = (id) => path.join(LIMIT_DIR, `${id}.json`);
function readRecord(id) {
  if (typeof id !== 'string' || !ID_RE.test(id)) return null;
  return readJson(recFile(id));
}
function allRecords() {
  let names = []; try { names = fs.readdirSync(LIMIT_DIR); } catch { return []; }
  return names.filter((n) => /^LS-.*\.json$/.test(n)).map((n) => readJson(path.join(LIMIT_DIR, n)))
    .filter((r) => r && typeof r === 'object' && ID_RE.test(String(r.id)))
    .sort((a, b) => (b.detectedAt ?? 0) - (a.detectedAt ?? 0));
}
function writeAtomic(file, text) {
  fs.mkdirSync(LIMIT_DIR, { recursive: true, mode: 0o700 });
  const tmp = path.join(path.dirname(file), `.${path.basename(file)}.tmp-${process.pid}`);
  fs.writeFileSync(tmp, text, { mode: 0o600 });
  fs.renameSync(tmp, file);
}
function writeRecord(rec) {
  const errs = P.validateRecord(rec);
  if (errs.length) fail(`record ${rec?.id} refused: ${errs.slice(0, 5).join('; ')}`);
  writeAtomic(recFile(rec.id), `${JSON.stringify(rec, null, 1)}\n`);
}
const addLog = (rec, step, note) => { rec.log.push({ at: nowMs(), step, note: String(note).slice(0, 200) }); };

// ---- step 1: detect -----------------------------------------------------------------------------------
async function scanPanes() {
  const r = await run(BIN.tmux, ['list-sessions', '-F', '#{session_name}']);
  if (r.code !== 0) return [];
  const out = [];
  for (const s of r.stdout.split('\n').map((x) => x.trim()).filter(Boolean)) {
    const t = `=${s}:`; // tmux 3.0a: option and pane targets need the trailing colon (cc-run)
    const dir = (await run(BIN.tmux, ['show-options', '-t', t, '-qv', '@cc_dir'])).stdout.trim();
    if (!dir) continue; // only cc-run sessions, as cc-watchdog
    const [pane = '', paneCommand = ''] = (await run(BIN.tmux, ['display-message', '-p', '-t', t, '#{pane_id}|#{pane_current_command}'])).stdout.trim().split('|');
    const text = (await run(BIN.tmux, ['capture-pane', '-p', '-t', pane || t, '-S', '-60'])).stdout;
    out.push({ session: s, pane: pane || null, paneCommand: paneCommand || null, dir, text });
  }
  return out;
}
function readTextSource(args) {
  if (args['text-file']) {
    try { return fs.readFileSync(path.resolve(args['text-file']), 'utf8'); } catch (e) { fail(`text file not readable: ${e.code ?? e.message}`); }
  }
  if (args.text === '-') { try { return fs.readFileSync(0, 'utf8'); } catch { return ''; } }
  if (args.text != null) fail('use --text - for stdin, or --text-file <path>');
  return null;
}
async function detect(args) {
  const now = nowMs();
  const text = readTextSource(args);
  let hits;
  if (text != null) {
    // Agent-result source (C4): the text of a sub-agent or a workflow result, not a pane.
    hits = [{ ...D.classify(text, { now }), session: args.session || 'agent-result', pane: null, paneCommand: null, dir: null }];
  } else {
    hits = (await scanPanes()).map((p) => ({ ...D.classify(p.text, { now }), session: p.session, pane: p.pane, paneCommand: p.paneCommand, dir: p.dir }));
  }
  const view = text != null ? null : await usageView();
  const usage = view ? D.usageFigures(view, USAGE_MACHINE) : null;
  const usageHit = view ? D.fromUsage(view, { machine: USAGE_MACHINE }) : null;
  return { now, hits, usage, usageHit, fromText: text != null };
}
const hitView = (h) => ({ session: h.session, pane: h.pane, kind: h.kind, strong: h.strong, scope: h.scope, stopped: h.stopped,
  busy: h.busy, line: h.line, resetText: h.resetText, resetTz: h.resetTz, resetsAt: h.resetsAt });

async function cmdCheck(args) {
  if (args.save) return cmdSave(args);
  const d = await detect(args);
  const stopped = d.hits.filter((h) => h.stopped);
  if (args.json) return print({ now: d.now, machine: MACHINE, hits: d.hits.map(hitView), stopped: stopped.length, usage: d.usage, usageHit: d.usageHit });
  const lines = [`check: ${d.hits.length} session(s), ${stopped.length} stopped${d.usageHit ? `, usage ${d.usageHit.window} at ${d.usageHit.pct}%` : ''}`];
  for (const h of d.hits) lines.push(`${h.stopped ? 'STOP' : '    '} ${h.session} ${h.kind}${h.scope ? ` ${h.scope}` : ''}${h.resetText ? ` resets ${h.resetText}` : ''}${h.line ? ` | ${h.line.slice(0, 80)}` : ''}`);
  print(lines.join('\n'));
}

// ---- step 3: save (register first, then tickets, then the message) -------------------------------------
async function gitFacts(dir) {
  const d = expand(dir);
  if (!d) return { branch: null, head: null, dirty: null };
  const b = await run('git', ['-C', d, 'rev-parse', '--abbrev-ref', 'HEAD']);
  if (b.code !== 0) return { branch: null, head: null, dirty: null };
  const h = await run('git', ['-C', d, 'rev-parse', '--short', 'HEAD']);
  const s = await run('git', ['-C', d, 'status', '--porcelain']);
  return { branch: b.stdout.trim() || null, head: h.stdout.trim() || null, dirty: s.code === 0 ? s.stdout.split('\n').filter(Boolean).length : null };
}
async function ticketsByBranch() {
  const r = await desk('GET', '/api/board');
  const map = new Map();
  for (const t of (r.ok && Array.isArray(r.body?.tickets) ? r.body.tickets : [])) {
    if (['building', 'testing', 'review'].includes(t.status) && t.branch) map.set(t.branch, t.key);
  }
  return map;
}
const pointer = (rec, s, state = rec.state) => ({ id: rec.id, session: s.session, kind: rec.kind, scope: rec.scope, resetsAt: rec.resetsAt, state, at: nowMs() });

function renderMessage(m) {
  const cell = (s) => String(s ?? '').replace(/\|/g, '/').replace(/\n/g, ' ');
  const r = m.row;
  const out = [m.lead, '', '| # | Item | Branch | Who | State | Note |', '|---|---|---|---|---|---|',
    `| ${r['#']} | ${cell(r.item)} | ${cell(r.branch)} | ${r.who} | ${r.state} | ${cell(r.note)} |`];
  for (const n of r.notes ?? []) if (n) out.push(`|  |  |  |  |  | ${cell(n)} |`);
  out.push('', '| Option | What happens | Say |', '|---|---|---|');
  for (const o of m.options) out.push(`| ${o.option}${o.star ? ' ★' : ''} | ${cell(o.what)} | ${cell(o.say)} |`);
  out.push('', `Steps for row ${r['#']}`, '', '| Step | Do |', '|---|---|');
  for (const s of m.steps) out.push(`| ${s.step} | ${cell(s.do)} |`);
  return out.join('\n');
}
// Two legs (as the desk save): the key holds no date, so a record is stale only when its reset has passed AND this stop
// names another reset. A null resetsAt never goes stale. A stale record is skipped, so the caller writes a new one.
function findOpenByKey(key, resetsAt, now) {
  const stale = (r) => Number.isFinite(r.resetsAt) && r.resetsAt <= now && resetsAt !== r.resetsAt;
  return allRecords().find((r) => r.key === key && [...OPEN, 'switched'].includes(r.state) && !stale(r)) ?? null;
}

async function saveHits(stops, { usage, via = null }) {
  const now = nowMs();
  const list = [];
  const tickets = await ticketsByBranch();
  for (const h of stops) {
    const g = h.dir ? await gitFacts(h.dir) : { branch: null, head: null, dirty: null };
    list.push({ ...h, ...g, ticket: g.branch ? tickets.get(g.branch) ?? null : null, sessionId: null, agents: [] });
  }
  const key = P.stopKey(list);
  const open = findOpenByKey(key, P.buildRecord({ machine: MACHINE, hits: list }).resetsAt, now);
  if (open) return { rec: open, created: false };
  const slot = (await ccList()).current;
  let rec = P.buildRecord({ machine: MACHINE, slot, hits: list, usage, now, codeHash: null, home: HOME });
  if (fs.existsSync(recFile(rec.id))) rec = P.buildRecord({ machine: MACHINE, slot, hits: list, usage, now, codeHash: null, home: HOME, id: `${rec.id.slice(0, -4)}${crypto.randomBytes(2).toString('hex')}` });
  if (via) { rec.state = 'told'; rec.told = { at: now, via, passes: 1 }; }
  writeRecord(rec); // 1. register file first
  for (const s of rec.sessions) { // 2. tickets; a failed write is logged and does not stop the others
    if (!s.ticket) continue;
    const r = await desk('PATCH', `/api/tickets/${encodeURIComponent(s.ticket)}`, { fields: { limitStop: pointer(rec, s), blocker: P.ticketBlocker(rec, s) } });
    addLog(rec, 3, r.ok ? `ticket ${s.ticket} blocker set` : `ticket ${s.ticket} not written (${r.status || 'desk down'})`);
  }
  if (rec.sessions.some((s) => s.ticket)) writeRecord(rec);
  // 3. the message file: no code in it, ever (C5).
  writeAtomic(path.join(LIMIT_DIR, `${rec.id}.message.md`), `${renderMessage(P.ownerMessage(rec, null))}\n`);
  return { rec, created: true };
}
function stopsOf(d) {
  const stops = d.hits.filter((h) => h.stopped);
  if (!stops.length && d.usageHit) {
    // Third source: the usage figures say full and no pane shows a line.
    stops.push({ kind: 'usage-limit', strong: true, scope: 'account', stopped: true, busy: false, session: 'usage-api', pane: null,
      paneCommand: null, dir: null, line: `usage ${d.usageHit.window} at ${d.usageHit.pct}%`, resetText: null, resetTz: null, resetsAt: d.usageHit.resetsAt ?? null });
  }
  return stops;
}
async function cmdSave(args) {
  const d = await detect(args);
  const stops = stopsOf(d);
  if (!stops.length) return print({ saved: false, why: 'no stopped session found' });
  const { rec, created } = await saveHits(stops, { usage: d.usage });
  print({ saved: created, id: rec.id, state: rec.state, sessions: rec.sessions.map((s) => s.session), next: created ? `tell --stop ${rec.id}` : 'record for this stop already open' });
  if (created) print(renderMessage(P.ownerMessage(rec, null)));
}

// ---- watch: cron-safe pass, no LLM --------------------------------------------------------------------
async function cmdWatch() {
  const d = await detect({});
  const passFile = path.join(LIMIT_DIR, '.passes.json');
  const before = readJson(passFile) ?? {};
  const passes = {};
  for (const h of d.hits) {
    if (!h.stopped) continue;
    const hash = crypto.createHash('sha256').update(`${h.kind}|${h.line}|${h.resetText}`).digest('hex');
    passes[h.session] = { hash, passes: before[h.session]?.hash === hash ? (before[h.session].passes ?? 0) + 1 : 1 };
  }
  writeAtomic(passFile, `${JSON.stringify(passes)}\n`);
  const tellable = stopsOf(d).filter((h) => P.shouldTell(h, passes[h.session]?.passes ?? 1));
  let said = 'no stop';
  if (tellable.length) {
    const open = findOpenByKey(P.stopKey(tellable), P.buildRecord({ machine: MACHINE, hits: tellable }).resetsAt, nowMs());
    if (open) {
      if (open.told) open.told.passes = (open.told.passes ?? 1) + 1;
      writeRecord(open); said = `open ${open.id}`;
    } else {
      const { rec } = await saveHits(tellable, { usage: d.usage, via: ['ticket', 'desk'] });
      said = `saved ${rec.id}`;
    }
  }
  // Close records whose panes run again (the limit reset by itself). A record with no pane is left alone.
  const live = new Map(d.hits.map((h) => [h.pane, h]));
  for (const rec of allRecords()) {
    if (!OPEN.includes(rec.state)) continue;
    const panes = rec.sessions.filter((s) => s.pane);
    if (!panes.length || !panes.every((s) => live.has(s.pane) && !live.get(s.pane).stopped)) continue;
    rec.state = 'closed'; addLog(rec, 1, 'no stop line on any session: closed'); writeRecord(rec);
    said += `, closed ${rec.id}`;
  }
  print(`watch: ${said}`);
}

// ---- step 2: tell (the code is issued here, printed once, written to no file: C5) ----------------------
async function cmdTell(args) {
  const rec = readRecord(args.stop);
  if (!rec || !OPEN.includes(rec.state)) refuse('no_stop', P.FIXES.no_stop);
  const now = nowMs();
  let code = null;
  if (P.POLICY.skillSwitch === true) {
    const c = P.issueCode();
    code = c.code;
    rec.gate = { codeHash: c.hash, issuedAt: now, expiresAt: now + P.POLICY.codeTtlMs, usedAt: null, door: null, relayedBy: null };
  }
  const via = new Set([...(rec.told?.via ?? []), 'chat']);
  rec.told = { at: now, via: [...via], passes: rec.told?.passes ?? 1 };
  if (rec.state === 'saved') rec.state = 'told';
  addLog(rec, 2, code ? 'told in chat, new code issued' : 'told in chat (switch on Dev Desk only)');
  writeRecord(rec);
  print(renderMessage(P.ownerMessage(rec, code)));
}

// ---- step 4: switch (skill door; off while POLICY.skillSwitch is false) -------------------------------
const LOCAL_FIX = {
  current_mismatch: 'The live sign-in is not the current slot: the owner switches in the Dev Desk accounts dialog (profile-checked)',
  desk_down: 'Dev Desk does not answer: start it, or the owner switches in the Dev Desk accounts dialog',
  cc_missing: 'cc-account is not on this machine (Mac): the owner signs in himself with /login',
};
function authSummary(r) {
  if (r.code !== 0 && !r.stdout) return { signedIn: 'not readable', plan: null };
  const text = r.stdout;
  try {
    const j = JSON.parse(text);
    const yes = j.loggedIn ?? j.signedIn ?? j.authenticated;
    const plan = [j.subscriptionType, j.plan, j.subscription].find((x) => typeof x === 'string') ?? null;
    if (typeof yes === 'boolean') return { signedIn: yes ? 'yes' : 'no', plan: plan && /^[A-Za-z_ -]{1,20}$/.test(plan) ? plan : null };
  } catch { /* text form */ }
  const plan = (/\b(max|pro|team|enterprise|free)\b/i.exec(text) ?? [])[1]?.toLowerCase() ?? null;
  if (/\bnot (?:logged|signed) in\b/i.test(text)) return { signedIn: 'no', plan: null };
  if (/\b(?:logged|signed) in\b/i.test(text)) return { signedIn: 'yes', plan };
  return { signedIn: 'not readable', plan: null };
}
async function cmdSwitch(args) {
  const rec = readRecord(args.stop);
  const now = nowMs();
  // Gate first: with POLICY.skillSwitch false it answers desk_only before any command runs.
  if (P.POLICY.skillSwitch !== true) { const g = P.gateCheck(rec, { door: 'skill', now }); refuse(g.code, g.fix); }
  const cc = await ccList();
  if (!cc.ok) refuse('cc_missing', LOCAL_FIX.cc_missing);
  const g = P.gateCheck(rec, { door: 'skill', word: args['owner-word'] ?? null, slot: args.to ?? null, now, slots: cc.slots,
    current: cc.current, env: { CC_WATCHDOG_ROTATE: env.CC_WATCHDOG_ROTATE }, crontab: await crontabText() });
  if (!g.ok) refuse(g.code, g.fix);
  // Pre-check (PLAN FINDING 5): cc-account saves the live sign-in back under .current with no check.
  const pre = await liveAccount();
  if (pre.down) refuse('desk_down', LOCAL_FIX.desk_down);
  if (!pre.verified || pre.slot !== cc.current) refuse('current_mismatch', LOCAL_FIX.current_mismatch);
  const from = cc.current, to = g.slot;
  rec.gate = { ...rec.gate, usedAt: now, door: 'skill', relayedBy: args['relayed-by'] ? String(args['relayed-by']).slice(0, 60) : null };
  rec.state = 'switch_asked';
  addLog(rec, 4, `switch asked ${from} to ${to} (skill door)`);
  writeRecord(rec);
  const done = (verified, problem) => {
    rec.switch = { from, to, at: nowMs(), door: 'skill', verified, problem };
    if (!problem) rec.state = 'switched';
    addLog(rec, 4, problem ? `switch problem: ${problem}` : `switched to ${to}, verified ${verified}`);
    writeRecord(rec);
  };
  const s = await ccSave(from);
  if (s.code !== 0) { done(false, 'cc-account save failed'); fail('cc-account save failed; nothing switched'); }
  const u = await ccSwitchTo(to);
  if (u.code !== 0) { done(false, 'cc-account switch failed'); fail('cc-account switch failed'); }
  // Confirm: no sign-in file is touched; three outside views must agree.
  const after = await ccList();
  const auth = authSummary(await run(BIN.claude, ['auth', 'status']));
  const live = await liveAccount();
  if (USAGE_WAIT_MS > 0) await sleep(USAGE_WAIT_MS);
  const fig = D.usageFigures(await usageView(), USAGE_MACHINE);
  const usageOk = (Number.isFinite(fig.fiveHourPct) || Number.isFinite(fig.weekPct)) && fig.note !== 'sign-in expired';
  const verified = after.current === to && live.verified && live.slot === to;
  done(verified, null);
  print({ switched: true, id: rec.id, from, to, verified, list: after.current === to ? `* ${to}` : `current ${after.current ?? 'none'}`,
    signedIn: auth.signedIn, plan: auth.plan, live: live.down ? 'desk down' : `${live.verified ? 'verified' : 'not verified'} ${live.slot ?? '-'}`,
    usage: usageOk ? 'numbers read' : `not confirmed (${fig.note ?? 'no row'})`, next: `resume --stop ${rec.id}` });
  if (!verified) throw new Exit(1);
}

// ---- step 5: resume the SAME sessions -----------------------------------------------------------------
async function loadRestarter() {
  try {
    const m = await import(pathToFileURL(path.join(DESK_SRC, 'sessions.mjs')).href);
    const exec = (cmd, a) => run(cmd === 'tmux' ? BIN.tmux : cmd, a, { timeout: 10_000 });
    return m.openRestarter({ exec, projectsDir: path.join(HOME, '.claude', 'projects'), sessionsDir: path.join(HOME, '.claude', 'sessions') });
  } catch { return null; }
}
const LINE_OK = /^[A-Za-z0-9 -]{1,80}$/;
async function typeFixed(pane, line) {
  if (!pane || !LINE_OK.test(line)) return { result: 'failed', why: 'line or pane refused' };
  // send-keys into copy mode ends the tmux 3.0a server (src/chat-pane.mjs): check first.
  const st = (await run(BIN.tmux, ['display-message', '-p', '-t', pane, '#{pane_dead}|#{pane_in_mode}'])).stdout.trim();
  if (st !== '0|0') return { result: 'failed', why: st ? `pane not ready (${st})` : 'pane not found' };
  const screen = (await run(BIN.tmux, ['capture-pane', '-p', '-t', pane, '-S', '-40'])).stdout;
  if (D.BUSY.test(screen)) return { result: 'skipped_busy', why: 'busy' };
  const a = await run(BIN.tmux, ['send-keys', '-t', pane, '-l', line]);
  const b = a.code === 0 ? await run(BIN.tmux, ['send-keys', '-t', pane, 'Enter']) : a;
  return b.code === 0 ? { result: 'typed', why: line } : { result: 'failed', why: 'send-keys failed' };
}
async function cmdResume(args) {
  const rec = readRecord(args.stop);
  const now = nowMs();
  if (!rec || !['switched', ...OPEN].includes(rec.state)) refuse('no_stop', P.FIXES.no_stop);
  const switched = Boolean(rec.switch && !rec.switch.problem);
  const resetPassed = Number.isFinite(rec.resetsAt) && now >= rec.resetsAt;
  if (!switched && !resetPassed) refuse('not_ready', 'Wait for the reset time, or the owner switches the account first');
  const plan = P.resumePlan(rec);
  const dry = args['dry-run'] === true;
  const restartPanes = switched ? plan.filter((e) => e.how === 'restart' && e.pane).map((e) => e.pane) : [];
  const restarter = restartPanes.length ? await loadRestarter() : null;
  const results = new Map();
  if (restartPanes.length && restarter) {
    const r = await restarter.restart({ panes: restartPanes, force: false, dryRun: dry });
    for (const s of r.sessions ?? []) results.set(s.pane, { result: s.result === 'restarted' ? 'typed' : s.result, why: s.why ?? null });
  }
  const rows = [];
  for (const e of plan) {
    let r;
    if (!e.pane) r = { result: 'manual', why: 'no pane: SendMessage to the same agent ids of this record' };
    else if (e.how === 'manual') r = { result: 'manual', why: 'no fixed resume line: reopen by hand' };
    else if (e.how === 'restart' && switched) r = results.get(e.pane) ?? { result: 'manual', why: restarter ? 'not in restart answer' : `desk sessions.mjs missing: run ${e.line} by hand` };
    else {
      const line = e.how === 'restart' ? 'continue' : e.line; // reset passed, Claude still open: plain continue
      r = dry ? { result: 'manual', why: `dry run: would type ${line}` } : await typeFixed(e.pane, line);
    }
    rows.push({ session: e.session, pane: e.pane, how: e.how, ...r });
  }
  if (dry) return print({ dryRun: true, id: rec.id, rows });
  const typed = rows.filter((x) => x.result === 'typed');
  const verdict = new Map();
  for (const w of RESUME_WAITS_MS) {
    if (!typed.length) break;
    await sleep(w);
    for (const x of typed) verdict.set(x.pane, P.judgeResume((await run(BIN.tmux, ['capture-pane', '-p', '-t', x.pane, '-S', '-40'])).stdout));
  }
  for (const x of rows) {
    if (x.result !== 'typed') continue;
    const v = verdict.get(x.pane) ?? 'unknown';
    if (v === 'running') { x.result = 'running'; x.why = null; }
    else if (v === 'still_stopped') { x.result = 'still_stopped'; x.why = 'stop line still on screen'; }
    else { x.result = 'manual'; x.why = 'screen not clear: look at the pane'; }
  }
  rec.resume = { at: nowMs(), results: rows.map((x) => ({ session: x.session, pane: x.pane, result: x.result, why: x.why ?? null })) };
  rec.sessions.forEach((s, i) => { s.resume = rows[i]?.result ?? null; s.state = rows[i]?.result === 'running' ? 'running' : 'stopped'; });
  if (rows.length && rows.every((x) => x.result === 'running')) rec.state = 'resumed';
  addLog(rec, 5, `resume: ${rows.filter((x) => x.result === 'running').length} of ${rows.length} running`);
  writeRecord(rec);
  for (const s of rec.sessions) {
    if (!s.ticket || s.resume !== 'running') continue;
    const r = await desk('PATCH', `/api/tickets/${encodeURIComponent(s.ticket)}`, { fields: { blocker: null, limitStop: pointer(rec, s, 'resumed') } });
    if (!r.ok) { addLog(rec, 5, `ticket ${s.ticket} not cleared`); writeRecord(rec); }
  }
  const table = ['| Session | Pane | Ticket | Result | Why |', '|---|---|---|---|---|',
    ...rows.map((x, i) => `| ${x.session ?? '-'} | ${x.pane ?? '-'} | ${rec.sessions[i]?.ticket ?? '-'} | ${x.result} | ${x.why ?? '-'} |`)];
  print(table.join('\n'));
  if (rows.some((x) => ['failed', 'still_stopped'].includes(x.result))) throw new Exit(1);
}

// ---- status and doctor (read-only) --------------------------------------------------------------------
async function cmdStatus(args) {
  const now = nowMs();
  const recs = allRecords().map((r) => ({ id: r.id, state: r.state, kind: r.kind, scope: r.scope, sessions: r.sessions.map((s) => s.session),
    resetsAt: r.resetsAt, resetText: r.resetText, next: P.nextStep(r, [], now).label }));
  if (args.json) return print({ dir: tilde(LIMIT_DIR), records: recs });
  if (!recs.length) return print(`status: no stop records in ${tilde(LIMIT_DIR)}`);
  print(['| Id | State | Kind | Sessions | Reset | Next |', '|---|---|---|---|---|---|',
    ...recs.map((r) => `| ${r.id} | ${r.state} | ${r.kind}${r.scope ? ` ${r.scope}` : ''} | ${r.sessions.join(', ')} | ${r.resetText ?? '-'} | ${r.next} |`)].join('\n'));
}
const sha = (file) => { try { return crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex'); } catch { return null; } };
function kitState() {
  const files = ['SKILL.md', 'config.json', 'bin/limit.mjs', 'bin/limit-detect.mjs', 'bin/limit-process.mjs'];
  if (!fs.existsSync(KIT_DIR)) return 'missing (run bash ~/code/claude-kit/sync.sh)';
  const diff = files.filter((f) => sha(path.join(SKILL, f)) !== sha(path.join(KIT_DIR, f)));
  return diff.length ? `differs: ${diff.join(', ')}` : 'equal';
}
function watchdogSeesRealLine() {
  let text; try { text = fs.readFileSync(WATCHDOG, 'utf8'); } catch { return 'unknown (cc-watchdog not found)'; }
  const m = /STOP_RE=['"]([^'"]+)['"]/.exec(text);
  if (!m) return 'unknown (STOP_RE not found)';
  try { return new RegExp(m[1], 'i').test(REAL_LINE) ? 'yes (STOP_RE)' : 'no (STOP_RE)'; } catch { return 'unknown (STOP_RE not readable)'; }
}
async function cmdDoctor() {
  const cron = await crontabText();
  const cronRotate = cron.split('\n').some((l) => !/^\s*#/.test(l) && /cc-watchdog/.test(l) && /\bCC_WATCHDOG_ROTATE=["']?1\b/.test(l));
  const envRotate = String(env.CC_WATCHDOG_ROTATE ?? '') === '1';
  const cc = await ccList();
  const u = await desk('GET', '/api/system/usage');
  let mode = 'missing'; try { mode = (fs.statSync(LIMIT_DIR).mode & 0o777).toString(8); } catch { /* not made yet */ }
  const leaf = ['limit-detect.mjs', 'limit-process.mjs'].map((f) => `${f} ${sha(path.join(LEAF_DIR, f))?.slice(0, 8) ?? 'missing'}`).join(', ');
  const ticket = CFG.loopbackTicket ? `ticket ${CFG.loopbackTicket}` : 'ticket not filed yet';
  print([
    `rotate: ${envRotate || cronRotate ? `ON (${[envRotate && 'env', cronRotate && 'crontab'].filter(Boolean).join(', ')})` : 'off'}`,
    `cc-account: ${cc.ok ? `present, ${cc.slots.length} slot(s), current ${cc.current ?? 'none'}` : 'missing'}`,
    `desk: ${deskLoopback() ? '' : 'url not loopback, '}${u.ok ? 'reachable' : `not reachable (${u.status || 'down'})`} ${DESK_URL}`,
    `register folder: ${tilde(LIMIT_DIR)} mode ${mode}`,
    `kit copy: ${kitState()}`,
    `leaf: ${tilde(LEAF_DIR)}${env.LIMIT_LEAF_DIR ? ' (override by LIMIT_LEAF_DIR)' : ''}: ${leaf}`,
    `desk restarter: ${fs.existsSync(path.join(DESK_SRC, 'sessions.mjs')) ? 'present' : 'missing'} ${tilde(DESK_SRC)}`,
    `skill switch: ${P.POLICY.skillSwitch === true ? 'on' : 'off'} (POLICY.skillSwitch)`,
    `loopback owner header: open (known, ${ticket})`,
    `watchdog sees the real limit line: ${watchdogSeesRealLine()}`,
  ].join('\n'));
}

// ---- main ---------------------------------------------------------------------------------------------
const COMMANDS = { check: cmdCheck, watch: cmdWatch, save: cmdSave, tell: cmdTell, switch: cmdSwitch, resume: cmdResume, status: cmdStatus, doctor: cmdDoctor };
const args = parseArgs(process.argv.slice(2));
const name = args._[0];
try {
  if (!COMMANDS[name]) { process.stderr.write('usage: limit.mjs check|watch|save|tell|switch|resume|status|doctor (see the top of this file)\n'); process.exitCode = 1; }
  else { await COMMANDS[name](args); process.exitCode = 0; }
} catch (e) {
  if (e instanceof Exit) process.exitCode = e.exitCode;
  else { process.stderr.write(`${mask(String(e?.stack ?? e).slice(0, 400))}\n`); process.exitCode = 1; }
}
