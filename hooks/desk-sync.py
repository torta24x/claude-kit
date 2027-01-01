#!/usr/bin/env python3
"""desk-sync: laptop Stop hook. It sends each new owner prompt and the reply to the build server.

After each reply:
- Each new owner prompt of the transcript goes as one marked block (owner-prompt v1):
  one JSON line, ASCII only, with no "<" and no ">", between a begin and an end mark.
- When the reply has ticket task tables (### n. Name (T-n, branch) + | # | Item | Branch | Who | State | Note |),
  the reply goes too, after a time mark, and each segment's rows merge into that ticket's desk asks.
- All text goes in one ssh append to <ops dir>/from-mac/desk-sync/<day>.md, on stdin only.
- The seen file (desk-sync.seen) holds the uuids already sent, so no prompt goes twice.
- Site values come from desk-sync.conf.json next to this file (hosts, ops_dir, desk), else the
  rendered placeholders. A value that still starts with "__" is empty: the hook is then off.
Runs detached; never blocks or fails the reply. Tests: tests/test_desk_sync.py."""
import datetime as dt
import json, os, re, shlex, subprocess, sys, time

HOSTS = ['__BUILD_HOST__']
OPS_DIR = '__OPS_DIR__'
DESK = 'DESK_USER=manager ~/.local/bin/desk'
HOOK_DIR = os.path.expanduser('~/.claude/hooks')
LOG = os.path.join(HOOK_DIR, 'desk-sync.log')
SEEN = os.path.join(HOOK_DIR, 'desk-sync.seen')
CONF = os.path.join(HOOK_DIR, 'desk-sync.conf.json')
SEEN_KEEP = 2000
TEXT_MAX = 20000
MAX_AGE = dt.timedelta(hours=24)
BEGIN = '<!-- owner-prompt:begin v1 -->'
END = '<!-- owner-prompt:end -->'
SKIP_PREFIXES = ('<task-notification>', '<local-command-', '<system-reminder>', '<cross-session-message',
                 'Another Claude session sent a message', '[Request interrupted')
PROMPT_SOURCES = (None, 'typed', 'queued', 'suggestion_accepted')
WHO = {'🤖': 'agent', '👷': 'owner'}
STATE = {'⏳': 'doing', '🚫': 'stuck', '🔲': 'next', '❓': 'next', '✅': 'done'}
HEAD = re.compile(r'^###\s+\d+\.\s+.*?\((T-\d+)\b')
CLEAN = re.compile(r'[\x00-\x1f\x7f\u2028\u2029\u200b\u200e\u200f\u202a-\u202e\u2060-\u2064\ufeff]')


def _cell(s, n=200):
    return CLEAN.sub(' ', s).strip()[:n]


def parse_reply(text):
    """{ticket: [ask]} from the reply's segment tables; segments with no T-number are skipped."""
    out, ticket, last = {}, None, None
    for line in text.splitlines():
        h = HEAD.match(line)
        if line.startswith('#'):
            ticket, last = (h.group(1) if h else None), None
            continue
        if not ticket or not line.startswith('|'):
            continue
        c = [x.strip() for x in line.strip().strip('|').split('|')]
        if len(c) < 6 or c[0] == '#' or (c[0] and set(c[0]) <= set('-: ')):
            continue
        if c[0].isdigit():
            who, state = WHO.get(c[3]), STATE.get(c[4])
            if not who or not state:
                last = None; continue
            last = {'n': int(c[0]), 'item': _cell(c[1]), 'who': who, 'state': state, 'note': _cell(c[5])}
            out.setdefault(ticket, []).append(last)
        elif not c[0] and last is not None and c[5]:  # merged note line
            last['note'] = _cell(last['note'] + ' / ' + c[5])
    return out


def merge(stored, new):
    """Same item -> updated in place (keeps its n); new item -> next free n; rows only the server wrote are kept."""
    rows = [dict(r) for r in (stored or [])]
    by = {r.get('item'): r for r in rows}
    used = {r['n'] for r in rows}
    for a in new:
        if a['item'] in by:
            by[a['item']].update(who=a['who'], state=a['state'], note=a['note'])
            continue
        n = a['n'] if a['n'] not in used else max(used | {0}) + 1
        if n > 999:
            continue
        r = dict(a, n=n); rows.append(r); by[r['item']] = r; used.add(n)
    if len(rows) > 30:  # desk holds 30: drop oldest done rows first, then oldest
        done = [r for r in rows if r['state'] == 'done']
        for r in done[: len(rows) - 30]:
            rows.remove(r)
        rows = rows[-30:]
    return rows


def _reply_step(e, texts):
    """One entry's part of the last reply: a real user entry starts it again, assistant text adds."""
    m = e.get('message') or {}
    content = m.get('content') if isinstance(m, dict) else None
    if e.get('type') == 'user':
        real = isinstance(content, str) or any(b.get('type') == 'text' for b in content or [] if isinstance(b, dict))
        if real and not e.get('isMeta'):
            return []
    elif e.get('type') == 'assistant' and isinstance(content, list):
        texts += [b.get('text', '') for b in content if isinstance(b, dict) and b.get('type') == 'text']
    return texts


def last_reply(transcript):
    """Text of the assistant entries after the last real owner prompt."""
    return scan(transcript)[1]


# ---------------------------------------------------------------- owner prompts

def _entry_text(content):
    """(text, image count) of a user entry's content."""
    if isinstance(content, str):
        return content, 0
    if not isinstance(content, list):
        return '', 0
    parts, images = [], 0
    for b in content:
        if not isinstance(b, dict):
            continue
        if b.get('type') == 'text' and isinstance(b.get('text'), str):
            parts.append(b['text'])
        elif b.get('type') == 'image':
            images += 1
    return '\n'.join(parts), images


def _is_owner(e, skip):
    """First "no" wins; the rule order follows the contract."""
    if e.get('type') != 'user' or e.get('isSidechain') is True or e.get('isMeta') is True:
        return False
    m = e.get('message')
    content = m.get('content') if isinstance(m, dict) else None
    if isinstance(content, list) and any(isinstance(b, dict) and b.get('type') == 'tool_result' for b in content):
        return False
    if e.get('isCompactSummary') is True:
        return False
    o = e.get('origin')
    if o is not None and not (isinstance(o, dict) and o.get('kind') == 'human'):
        return False
    if e.get('promptSource') not in PROMPT_SOURCES:
        return False
    t = e.get('turnOrigin')
    if isinstance(t, dict):
        t = t.get('kind')
    if t not in (None, 'human'):
        return False
    text, _ = _entry_text(content)
    if not text.strip():
        return False
    return not text.lstrip().startswith(skip)


def _local_iso(stamp):
    """Entry timestamp (UTC) -> local ISO 8601 with offset, seconds; '' when it does not parse."""
    if not isinstance(stamp, str) or not stamp.strip():
        return ''
    s = stamp.strip()
    if s.endswith('Z'):
        s = s[:-1] + '+00:00'
    m = re.match(r'^(.*T\d\d:\d\d:\d\d)\.(\d+)(.*)$', s)
    if m:
        s = m.group(1) + '.' + (m.group(2) + '000000')[:6] + m.group(3)
    try:
        d = dt.datetime.fromisoformat(s)
    except ValueError:
        return ''
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone().replace(microsecond=0).isoformat()


def owner_prompts(transcript_path, skip_prefixes=()):
    """Owner prompt entries of the transcript, file order."""
    return scan(transcript_path, skip_prefixes)[0]


def scan(transcript_path, skip_prefixes=()):
    """One pass over the transcript: (owner prompt entries in file order, last reply text)."""
    skip = SKIP_PREFIXES + tuple(p for p in skip_prefixes if isinstance(p, str) and p)
    out, texts = [], []
    with open(transcript_path, errors='ignore') as f:
        for line in f:
            try: e = json.loads(line)
            except ValueError: continue
            if not isinstance(e, dict):
                continue
            texts = _reply_step(e, texts)
            if not _is_owner(e, skip):
                continue
            uuid = e.get('uuid')
            if not isinstance(uuid, str) or not uuid:
                continue
            text, images = _entry_text(e['message'].get('content'))
            p = {'uuid': uuid, 'at': _local_iso(e.get('timestamp')), 'text': text[:TEXT_MAX]}
            if e.get('queueSkipSlashCommands') is True:
                p['origin'], p['origin_by'] = 'rc', 'mark'
            else:
                p['origin'], p['origin_by'] = 'local', 'default'
            if len(text) > TEXT_MAX:
                p['cut'] = len(text)
            if images:
                p['images'] = images
            out.append(p)
    return out, '\n'.join(texts)


def quote_marks(text):
    """Reply lines equal to a mark are rewritten, so a reply cannot forge an owner prompt block."""
    lines = text.split('\n')
    for i, ln in enumerate(lines):
        if ln.strip() in (BEGIN, END):
            lines[i] = ln.replace('<!-- owner-prompt:', '<!-- quoted owner-prompt:', 1)
    return '\n'.join(lines)


def prompt_block(p, session, proj):
    """The 3-line marked block, with 2 line breaks before it."""
    obj = {'v': 1, 'uuid': p['uuid'], 'at': p.get('at') or '', 'session': session or '', 'proj': proj or '',
           'origin': p.get('origin') or 'local', 'origin_by': p.get('origin_by') or 'default',
           'text': p.get('text') or ''}
    for k in ('cut', 'images'):
        if p.get(k):
            obj[k] = p[k]
    line = json.dumps(obj, ensure_ascii=True, separators=(',', ':'))
    line = line.replace('<', '\\u003c').replace('>', '\\u003e')
    return '\n\n%s\n%s\n%s\n' % (BEGIN, line, END)


def _when(p):
    s = p.get('at') or ''
    try:
        return dt.datetime.fromisoformat(s)
    except ValueError:
        return None


def select_new(prompts, seen, seen_exists, now):
    """(send list, seed uuid list). Seeds go to the seen file without a send."""
    cand = [p for p in prompts if p['uuid'] not in seen]
    send, seed = [], []
    if not seen_exists and cand:
        seed = [p['uuid'] for p in cand[:-1]]
        cand = cand[-1:]
    for p in cand:
        w = _when(p)
        if w is not None and now - w <= MAX_AGE:
            send.append(p)
        else:
            seed.append(p['uuid'])
    return send, seed


def _read_seen():
    try:
        with open(SEEN, encoding='utf-8', errors='ignore') as f:
            return [x.strip() for x in f if x.strip()], True
    except OSError:
        return [], os.path.exists(SEEN)


def _add_seen(uuids):
    if not uuids:
        return
    old, _ = _read_seen()
    have = set(old)
    _write_seen((old + [u for u in uuids if u not in have])[-SEEN_KEEP:])


def _write_seen(rows):
    os.makedirs(os.path.dirname(SEEN) or '.', exist_ok=True)
    tmp = '%s.%d.tmp' % (SEEN, os.getpid())
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(''.join(u + '\n' for u in rows))
    os.chmod(tmp, 0o600)
    os.replace(tmp, SEEN)


# ---------------------------------------------------------------- site values, log, ssh

def load_conf():
    try:
        with open(CONF, encoding='utf-8') as f:
            c = json.load(f)
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError):
        return {}


def _value(v):
    return v if isinstance(v, str) and v.strip() and not v.startswith('__') else ''


def _hosts(conf):
    h = conf.get('hosts')
    if isinstance(h, str):
        h = [h]
    h = [x for x in (h if isinstance(h, list) else []) if _value(x)]
    return h or [x for x in HOSTS if _value(x)]


def _quote_dir(d):
    return '~/' + shlex.quote(d[2:]) if d.startswith('~/') else shlex.quote(d)


def _log(msg):
    try:
        with open(LOG, 'a') as f:
            f.write(time.strftime('%m-%d %H:%M:%S ') + msg + '\n')
    except OSError:
        pass


def _ssh(host, cmd, data=None):
    return subprocess.run(['ssh', '-o', 'ConnectTimeout=6', '-o', 'BatchMode=yes', host, cmd], input=data,
                          capture_output=True, text=True, timeout=60)


# ---------------------------------------------------------------- one turn

def prepare(ev, now=None):
    """Read the transcript (no network). Returns the job, or None when nothing is to go."""
    tp = ev.get('transcript_path') if isinstance(ev, dict) else None
    if not isinstance(tp, str) or not os.path.exists(tp):
        return None
    now = now or dt.datetime.now().astimezone()
    conf = load_conf()
    prompts, reply = scan(tp, tuple(conf.get('skip_prefixes') or ()) if isinstance(conf.get('skip_prefixes'), list) else ())
    seen, seen_exists = _read_seen()
    send, seed = select_new(prompts, set(seen), seen_exists, now)
    _add_seen(seed)
    if not os.path.exists(SEEN):  # first run: from now on an unsent prompt stays a candidate
        _write_seen([])
    # 12-31 (Com): every non-empty reply goes to the server day file; tickets only add the desk merge
    if not isinstance(reply, str) or not reply.strip():
        reply = ''
    tickets = parse_reply(reply) if reply else {}
    if not send and not reply:
        return None
    cwd = ev.get('cwd') if isinstance(ev.get('cwd'), str) else ''
    sid = ev.get('session_id') if isinstance(ev.get('session_id'), str) else ''
    return {'conf': conf, 'now': now, 'send': send, 'reply': reply, 'tickets': tickets,
            'session': sid, 'proj': os.path.basename(cwd.rstrip('/'))}


def deliver(job, ssh=None):
    """Network part: one append, then the desk asks. Returns the run result."""
    ssh = ssh or _ssh
    conf, send, tickets = job['conf'], job['send'], job['tickets']
    res = {'sent': [], 'reply': bool(job['reply']), 'pushed': False}
    hosts = _hosts(conf)
    ops = _value(conf.get('ops_dir')) or _value(OPS_DIR)
    desk = _value(conf.get('desk')) or DESK
    if not hosts:
        _log('off: no host'); return res
    if not ops:
        _log('off: no ops dir'); return res
    host = next((h for h in hosts if ssh(h, 'true').returncode == 0), None)
    if not host:
        _log('no server route'); return res
    now = job['now'].astimezone()
    day = now.strftime('%Y-%m-%d')
    data = ''.join(prompt_block(p, job['session'], job['proj']) for p in send)
    if job['reply']:
        data += f'\n\n<!-- {now.strftime("%H:%M:%S")} -->\n{quote_marks(job["reply"])}'
    d = _quote_dir(ops.rstrip('/') + '/from-mac/desk-sync')
    r = ssh(host, f'umask 077; mkdir -p {d} && cat >> {d}/{day}.md', data)
    res['pushed'] = r.returncode == 0
    if res['pushed'] and send:
        res['sent'] = [p['uuid'] for p in send]
        _add_seen(res['sent'])
    _log('append via %s: prompts %d [%s] reply %s -> %s' % (
        host, len(send), ','.join(p['uuid'][:8] for p in send), 'yes' if job['reply'] else 'no',
        'ok' if res['pushed'] else 'failed rc %s' % r.returncode))
    for t, asks in tickets.items():
        for _try in range(2):  # asksBase is an optimistic lock: reload once if the server wrote in between
            r = ssh(host, f'{desk} show {t}')
            if r.returncode:
                _log(f'{t} show failed: {r.stdout[:200]}{r.stderr[:200]}'); break
            f = json.loads(r.stdout).get('fields') or {}
            body = json.dumps({'asksBase': f.get('asksRev') or 0, 'fields': {'asks': merge(f.get('asks') or [], asks)}},
                              ensure_ascii=False)
            r = ssh(host, f'{desk} set {t} {shlex.quote(body)}')
            if r.returncode == 0 or 'stale_asks' not in r.stdout:
                break
        _log(f'{t} via {host}: {len(asks)} rows -> ' + ('ok' if r.returncode == 0 else f'refused {r.stdout[:300]}'))
    return res


def run(ev, ssh=None, now=None):
    """The whole turn with no fork (tests use this)."""
    job = prepare(ev, now)
    if job is None:
        return {'sent': [], 'reply': False, 'pushed': False}
    return deliver(job, ssh)


def main():
    try:
        ev = json.load(sys.stdin)
        job = prepare(ev) if isinstance(ev, dict) else None
    except Exception as e:
        _log('error %s' % type(e).__name__); return
    if job is None:
        return
    if os.fork():  # detach: the reply never waits on the network
        return
    os.setsid()
    try:  # let go of the caller's stdin, stdout and stderr at once
        null = os.open(os.devnull, os.O_RDWR)
        for fd in (0, 1, 2):
            os.dup2(null, fd)
        if null > 2:
            os.close(null)
    except OSError:
        pass
    try: deliver(job)
    except Exception as e: _log('error %s' % type(e).__name__)
    os._exit(0)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
