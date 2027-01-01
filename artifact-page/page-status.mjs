#!/usr/bin/env node
// page-status.mjs: print the page db documents that tell a question page what happened to each answer.
// Pure: no network, no dependencies. It prints one JSON object; the session passes each {path, data}
// to its page db tool (set) and each path in "deletes" to delete. Doc: PAGE-STATUS.md (same folder).
//   ack    --round R --by <session> [--q Q1,Q2]      meta/ack (+ status/<qid> received for each --q)
//   set    <qid> <state> --round R [--note ..] [--commit ..]   status/<qid>
//   done   --round R --session S --ticket T          meta/done written from the chat (via: 'chat')
//   reopen                                           deletes meta/archived
// Every command takes --now <ISO> to fix the clock. Each option also takes --key=value. round is always an integer number.
const STATES = ['received', 'building', 'done', 'kept'];
const QID = /^[A-Za-z][\w-]*$/;

function fail(msg) { process.stderr.write(`page-status: ${msg}\n`); process.exit(2); }

function parse(argv) {
  const pos = [], opt = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a.startsWith('--') && a.includes('=')) {
      const e = a.indexOf('=');
      opt[a.slice(2, e)] = a.slice(e + 1);
    } else if (a.startsWith('--')) {
      const k = a.slice(2), v = argv[i + 1];
      if (v === undefined || v.startsWith('--')) fail(`--${k} needs a value (use --${k}=value for a value that starts with --)`);
      opt[k] = v; i++;
    } else pos.push(a);
  }
  return { pos, opt };
}

function round(opt) {
  if (opt.round === undefined) fail('--round is required');
  const s = String(opt.round).trim();
  if (!/^-?\d+$/.test(s)) fail(`--round must be an integer, got "${opt.round}"`);
  return Number(s);
}

function nowIso(opt) {
  if (opt.now === undefined) return new Date().toISOString();
  const t = Date.parse(opt.now);
  if (Number.isNaN(t)) fail(`--now is not a date: "${opt.now}"`);
  return String(opt.now);
}

function qid(q) { if (!QID.test(String(q ?? ''))) fail(`bad question id "${q}"`); return String(q); }

function note(opt) {
  const n = opt.note === undefined ? '' : String(opt.note);
  if (n.length > 200) fail(`--note is ${n.length} characters, the maximum is 200`);
  return n;
}

function statusDoc(q, state, R, at, n = '', commit = '') {
  return { path: `status/${q}`, data: { q, round: R, state, note: n, commit, at } };
}

const { pos, opt } = parse(process.argv.slice(2));
const cmd = pos[0];
const out = { writes: [], deletes: [] };

if (cmd === 'ack') {
  const R = round(opt), at = nowIso(opt);
  if (!opt.by) fail('--by <session> is required');
  out.writes.push({ path: 'meta/ack', data: { kind: 'ack', round: R, receivedAt: at, by: String(opt.by) } });
  const qs = opt.q === undefined ? [] : String(opt.q).split(',').map((x) => x.trim()).filter(Boolean);
  for (const q of qs) out.writes.push(statusDoc(qid(q), 'received', R, at));
} else if (cmd === 'set') {
  const q = qid(pos[1]);
  const state = String(pos[2] ?? '').trim().toLowerCase();
  if (!STATES.includes(state)) fail(`state must be one of ${STATES.join(', ')}, got "${pos[2] ?? ''}"`);
  const R = round(opt), n = note(opt), at = nowIso(opt);
  out.writes.push(statusDoc(q, state, R, at, n, opt.commit === undefined ? '' : String(opt.commit)));
} else if (cmd === 'done') {
  const R = round(opt), at = nowIso(opt);
  if (!opt.session) fail('--session is required');
  if (!opt.ticket) fail('--ticket is required');
  out.writes.push({ path: 'meta/done', data: { kind: 'done', at, round: R, session: String(opt.session), ticket: String(opt.ticket), via: 'chat' } });
} else if (cmd === 'reopen') {
  out.deletes.push('meta/archived');
} else {
  fail(`unknown command "${cmd ?? ''}" (use ack, set, done or reopen)`);
}

process.stdout.write(JSON.stringify(out) + '\n');
