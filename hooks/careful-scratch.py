#!/usr/bin/env python3
# EDIT RULE: change this file only on top of the live copy, never from a .bak; afterwards run the careful-* tests
#   in hooks/tests (test_careful_scratch, test_careful_prompt_text, ...) - all must pass.
# careful-scratch. Wraps a destructive-command guard (default: the gstack guard; env CAREFUL_GUARD names another
# program that reads the hook JSON on stdin). The guard stays on; these false alarms pass:
#  1. text inside a heredoc body that is written to a file (cat/tee ... <<TAG) is data,
#     not a command, so it is masked before the guard reads the command;
#  2. an rm whose every target is a plain literal path inside a scratch root
#     (/tmp, /private/tmp, /var/tmp, __OPS_DIR__/scratch), relative ones resolved
#     from the session cwd and any literal cd before them.
#  3. a forced worktree removal whose single target is a literal path (or a NAME=literal set earlier in the
#     command) inside a scratch root.
#  4. a script written by a heredoc into a scratch root and run in the same command, when every delete, cd and
#     destructive VCS call in it stays in scratch (probe_safe).
#  5. a file pick - checkout <ref|--theirs|--ours> -- <paths> or restore <paths> - run inside a ship-* worktree
#     (__OPS_DIR__/worktrees/ship-<name>), its folder known from the session cwd and literal cd's.
#     Tests: tests/test_careful_ship_picks.py (SWP-T1..T10).
#  6. the same file pick inside a desk<n>-* worktree (__OPS_DIR__/worktrees/desk12-name). Tests: tests/test_careful_desk_picks.py (DWP-T1..T6).
#  7. a DROP DATABASE whose every target is zz_*, in a command whose every Postgres address is localhost:4917 or
#     127.0.0.1:4917 (a throwaway test server), with no -h, --host, PGHOST, PGPORT or $-variable address.
#     Tests: tests/test_careful_scratch_dbs.py (SDB-T1..T9).
# Anything else, or anything this script cannot parse, goes to the guard unchanged.
# A value of __OPS_DIR__ that is not rendered (still starts with two underscores) counts as empty: only the
# /tmp roots pass and no worktree pick passes.
import json, os, re, subprocess, sys

GUARD = os.environ.get('CAREFUL_GUARD') or os.path.expanduser('~/.claude/skills/gstack/hosts/claude/hooks/destructive-guard-hook')
HOME = os.path.expanduser('~')
OPS = os.path.expanduser('__OPS_DIR__')
if OPS.startswith('__'):
    OPS = ''
ROOTS = ['/tmp', '/private/tmp', '/var/tmp'] + ([OPS + '/scratch'] if OPS else [])
RAW = sys.stdin.read()
VCS = 'git'


def run_guard(text):
    env = dict(os.environ)
    env['PATH'] = HOME + '/.bun/bin:' + env.get('PATH', '')
    r = subprocess.run([GUARD], input=text, capture_output=True, text=True, env=env)
    sys.stdout.write(r.stdout)
    sys.stderr.write(r.stderr)
    sys.exit(r.returncode)


def in_root(path):
    rp = os.path.realpath(path)
    for r in ROOTS:
        rr = os.path.realpath(r)
        if rp.startswith(rr + '/') and rp != rr:
            return True
    return False


# an interpreter is a WORD (bash, sh, python3, node ...),
# never the tail of a file name such as probe.sh, which used to unmask every *.sh heredoc.
# Same meaning as the old risky test, minus the false hit on a name like probe.sh: a heredoc piped into an
# interpreter, or fed to ssh/eval/source/bash/sh/zsh. A bare python3 heredoc stays CPT's case.
RISKY = r"\|\s*(?:sudo\s+)?\w*sh\b|\|\s*python|\|\s*node|(?<![\w./-])(?:ssh|eval|source|bash|sh|zsh)\b"
SEP = r"&&|\|\||[;|\n]"
READONLY_GIT = ('show', 'log', 'diff', 'status', 'rev-parse', 'ls-files', 'cat-file', 'blame', 'grep', 'describe', 'archive')


def cwd_after(prefix, cwd):
    """cwd after the literal cd's in prefix; None once a cd cannot be resolved."""
    for seg in re.split(SEP, prefix):
        w = seg.strip().lstrip('(').strip().split()
        if not w or w[0] != 'cd' or cwd is None:
            continue
        if len(w) != 2 or re.search(r"[$*?`]", w[1]):
            return None
        t = w[1].strip('"\'')
        t = HOME + t[1:] if t.startswith('~/') else t
        cwd = os.path.normpath(os.path.join(cwd, t))
    return cwd


def probe_safe(body, cwd):
    """A script written to a scratch folder and run there: every delete in it must stay in scratch."""
    if not cwd or not in_root(cwd):
        return False
    # banned as a COMMAND (start of a line or after ; & | ( {), so an option like --source stays fine
    if re.search(r"(?:^|[;&|({]|\$\()\s*(?:\w+=\S*\s+)*(eval|source|\.|sudo|ssh|xargs|dd|mkfs\w*|chown|crontab|systemctl|kill|pkill|pushd)(?=\s|$)"
                 r"|\b(GIT_DIR|GIT_WORK_TREE)\b|<<|\b(ba|z)?sh\s+-c\b", body, re.M):
        return False
    if re.search(r"\bgit\b[^\n]*\b(push|remote)\b|-delete\b|`", body):
        return False
    known = {'HOME': HOME, 'PWD': cwd}
    gitvars, funcs = set(), {}

    def ev(s):
        s = s.strip('"\'')
        s = HOME + s[1:] if s.startswith('~/') else s
        return re.sub(r"\$\{?([A-Za-z_]\w*)\}?", lambda m: known.get(m.group(1), m.group(0)), s)

    def assign(name, val):
        val = val.strip()
        mt = re.fullmatch(r"\$\(mktemp(?:\s+-[a-z]+)*\s+([^\s()]+)\)", val)
        fn = re.fullmatch(r"\$\((\w+)\)", val)
        if mt:
            v = ev(mt.group(1))
        elif fn and fn.group(1) in funcs:
            v = funcs[fn.group(1)]
        else:
            v = ev(val)
        if v.startswith('git ') or v == 'git':
            gitvars.add(name)
        if '$' in v or '`' in v or '..' in v.split('/') or not in_root(v):
            known.pop(name, None)  # unknown or outside scratch: a delete through it fails closed
        else:
            known[name] = v

    for seg in re.split(SEP, body):
        seg = seg.strip()
        fdef = re.match(r"(\w+)\(\)\s*\{\s*", seg)
        if fdef:
            seg = seg[fdef.end():]
            funcs[fdef.group(1)] = None
        seg = seg.strip()
        while seg[:1] in ('(', '{') and seg.count(seg[0]) > seg.count(')' if seg[0] == '(' else '}'):
            seg = seg[1:].strip()
        while seg[-1:] in (')', '}') and seg.count(seg[-1]) > seg.count('(' if seg[-1] == ')' else '{'):
            seg = seg[:-1].strip()
        a = re.fullmatch(r"([A-Za-z_]\w*)=(\$\([^()]*\)|\"[^\"]*\"|'[^']*'|\S*)", seg)
        if a:
            assign(a.group(1), a.group(2))
            continue
        e = re.fullmatch(r"echo\s+\"?\$\{?(\w+)\}?\"?", seg)
        if e and funcs:
            last = list(funcs)[-1]
            if funcs[last] is None and e.group(1) in known and known[e.group(1)] != HOME:
                funcs[last] = known[e.group(1)]
            continue
        words = [w.strip('"\'') for w in seg.split()]
        words = ['git' if re.fullmatch(r"\$\{?(\w+)\}?", w) and re.sub(r"\W", '', w) in gitvars else w for w in words]
        if words and words[0] == 'cd':
            t = ev(words[1]) if len(words) == 2 else '$'
            if '$' in t or '..' in t.split('/') or (t.startswith('/') and not in_root(t)):
                return False
        for k, w in enumerate(words):
            if w == 'rm':
                for t in [x for x in words[k + 1:] if not x.startswith('-')]:
                    t = ev(t)
                    if '$' in t or t in ('.', './', '*', '/') or '*' in t or '..' in t.split('/'):
                        return False
                    if t.startswith('/') and not in_root(t):
                        return False
            if w == 'git':
                rest, away = words[k + 1:], False
                while len(rest) >= 2 and rest[0] in ('-c', '-C'):
                    if rest[0] == '-C':
                        p = ev(rest[1])
                        away = away or '$' in p or not in_root(p)
                    rest = rest[2:]
                if rest and rest[0].startswith('--'):
                    return False  # --git-dir, --work-tree: points git somewhere else
                if away and (not rest or rest[0] not in READONLY_GIT):
                    return False
    return True


def mask_heredocs(cmd, cwd=None):
    lines = cmd.split('\n')
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        m = re.search(r"<<-?\s*(['\"]?)([A-Za-z_]\w*)\1", line)
        if not m:
            out.append(line)
            i += 1
            continue
        tag = m.group(2)
        j = i + 1
        while j < len(lines) and lines[j].strip() != tag:
            j += 1
        head = line[:m.start()] + line[m.end():]
        risky = re.search(RISKY, line)
        to_file = (re.search(r"\b(cat|tee)\b", line)
                   and (re.search(r">|\btee\b", head) or group_to_file(lines, i))
                   and not risky)
        if to_file and j < len(lines):
            # a file written here and RUN later in the same
            # command is code, not data. It stays masked only when it sits in a scratch root and every
            # delete in it stays in scratch (probe_safe); otherwise the guard reads the body.
            f = re.search(r"(?:>>?|\btee\s+(?:-a\s+)?)\s*([^\s;&|<>()]+)", head)
            if not f:
                for k in range(j + 1, len(lines)):
                    if lines[k].strip().startswith('}'):
                        f = re.search(r">>?\s*([^\s;&|<>()]+)", lines[k])
                        break
            name = os.path.basename(f.group(1).strip('"\'')) if f else ''
            rest = '\n'.join(lines[j + 1:])
            runs = name and re.search(r"(?<![\w.-])(?:(?:ba|z|da)?sh|python\w*|node|source|\.)\s+(?:\S*/)?"
                                      + re.escape(name) + r"\b|\./" + re.escape(name) + r"\b|chmod\b[^\n]*"
                                      + re.escape(name), rest)
            if runs:
                here = cwd_after('\n'.join(lines[:i]) + '\n' + line[:m.start()], cwd)
                fpath = os.path.join(here, f.group(1).strip('"\'')) if here else ''
                to_file = bool(here) and in_root(fpath) and probe_safe('\n'.join(lines[i + 1:j]), here)
        py = re.match(r"\s*(?:cd\s+\S+\s*&&\s*)?python3?\s+(?:-\s*)?<<", line) and not risky
        out.append(line)
        if to_file and j < len(lines):
            out.append(tag)
        elif py and j < len(lines):
            out.extend(mask_py_strings(lines[i + 1:j]))
            out.append(lines[j])
        else:
            out.extend(lines[i + 1:j + 1])
        i = j + 1
    return '\n'.join(out)


def group_to_file(lines, i):
    """True when line i sits inside a `{ ... }` group closed by `} > file` (or >>) with nothing piped after."""
    k = i
    while k >= 0 and not lines[k].lstrip().startswith('{'):
        if lines[k].lstrip().startswith('}'):
            return False
        k -= 1
    if k < 0:
        return False
    for m in range(i + 1, len(lines)):
        st = lines[m].strip()
        if st.startswith('}'):
            return bool(re.match(r"\}\s*>>?\s*[^\s|&;]+\s*(?:;|&&|$)", st)) and '|' not in st.split('>', 1)[1].split(';')[0]
    return False


SHELL_PY = re.compile(r"\b(subprocess|os\.system|os\.popen|os\.exec\w*|os\.spawn\w*|pty|exec|eval|__import__)\b")


def mask_py_strings(body):
    """Blank the string literals of a python heredoc body that runs no shell; anything else is left unchanged."""
    import io, tokenize
    src = '\n'.join(body)
    if SHELL_PY.search(src):
        return body
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(src + '\n').readline))
    except Exception:
        return body
    out, last = [], (1, 0)
    lines = (src + '\n').split('\n')

    def take(a, b):
        (r1, c1), (r2, c2) = a, b
        if r1 == r2:
            return lines[r1 - 1][c1:c2]
        return '\n'.join([lines[r1 - 1][c1:]] + lines[r1:r2 - 1] + [lines[r2 - 1][:c2]])

    for t in toks:
        out.append(take(last, t.start))
        out.append('""' if t.type == tokenize.STRING else take(t.start, t.end))
        last = t.end
    return ''.join(out).rstrip('\n').split('\n')


def rm_targets_ok(cmd, cwd):
    if not cwd or '$(' in cmd or '`' in cmd:
        return False
    found = False
    names = {}
    for seg in re.split(r"&&|\|\||[;|\n]", cmd):
        seg = seg.strip().lstrip('(').strip()
        words = seg.split()
        if not words:
            continue
        # a plain NAME=literal before the rm is resolved.
        if words[0] == 'export' and len(words) == 2:
            words = words[1:]
        # several NAME=value on one line, a value may use a name set before it.
        asg = [re.fullmatch(r"([A-Za-z_]\w*)=(['\"]?)([^'\"`]*)\2", w) for w in words]
        if all(asg):
            for a in asg:
                v = re.sub(r"\$\{?([A-Za-z_]\w*)\}?", lambda m: names.get(m.group(1), m.group(0)), a.group(3))
                v = os.path.expanduser(v) if a.group(2) != "'" and v.startswith('~/') else v
                if '$' in v or '~' in v:
                    names.pop(a.group(1), None)
                else:
                    names[a.group(1)] = v
            continue
        words = [re.sub(r"\$\{?([A-Za-z_]\w*)\}?", lambda v: names.get(v.group(1), v.group(0)), w) for w in words]
        # an unquoted leading ~/ is the shell's home, resolved literally.
        words = [HOME + w[1:] if w.startswith('~/') else w for w in words]
        if words[0] == 'cd':
            if len(words) != 2 or re.search(r"[$~*?]", words[1]):
                return False
            cwd = os.path.normpath(os.path.join(cwd, words[1].strip('"\'')))
            continue
        if words[0] != 'rm':
            continue
        found = True
        targets = [w.strip('"\'') for w in words[1:] if not w.startswith('-')]
        if not targets:
            return False
        for t in targets:
            if re.search(r"[$~*?{}]", t) or t in ('.', './') or '..' in t.split('/'):
                return False
            if not in_root(os.path.join(cwd, t)):
                return False
    return found


def scratch_worktrees(cmd):
    """Replace each worktree-remove segment whose target sits in a scratch root with `true`."""
    if '$(' in cmd or '`' in cmd:
        return cmd
    names = {}
    for seg in re.split(r"&&|\|\||[;|\n]", cmd):
        w = seg.strip().lstrip('(').strip().split()
        if w and w[0] == 'export' and len(w) == 2:
            w = w[1:]
        if len(w) == 1:
            a = re.fullmatch(r"([A-Za-z_]\w*)=(['\"]?)([^'\"$`]*)\2", w[0])
            if a:
                names[a.group(1)] = os.path.expanduser(a.group(3))

    def ok(seg):
        words = [re.sub(r"\$\{?([A-Za-z_]\w*)\}?", lambda v: names.get(v.group(1), v.group(0)), x) for x in seg.split()]
        if not words or words[0] != VCS:
            return False
        i = 1
        while i < len(words) and words[i] == '-C':
            i += 2
        if words[i:i + 2] != ['worktree', 'remove']:
            return False
        targets = [x.strip('"\'') for x in words[i + 2:] if not x.startswith('-')]
        if len(targets) != 1:
            return False
        t = os.path.expanduser(targets[0])
        if not t.startswith('/') or re.search(r"[$*?{}]", t) or '..' in t.split('/'):
            return False
        return in_root(t)

    pat = r"(^|&&|\|\||[;|\n(])(\s*)(" + VCS + r"\b[^;&|\n)]*\bworktree\s+remove\b[^;&|\n)]*)"
    return re.sub(pat, lambda m: m.group(1) + m.group(2) + ('true ' if ok(m.group(3)) else m.group(3)), cmd)


# Conflict picks inside the ship-* and desk<n>-* worktrees under the ops folder.
SHIP_WT = OPS + '/worktrees' if OPS else ''


def in_ship_worktree(path):
    if not SHIP_WT:
        return False
    rp = os.path.realpath(path)
    base = os.path.realpath(SHIP_WT)
    if not rp.startswith(base + '/'):
        return False
    # desk<n>-* worktrees too (DWP-T1..T6).
    return re.fullmatch(r"(?:ship|desk[0-9]*)-[a-z0-9][a-z0-9-]*", rp[len(base) + 1:].split('/')[0]) is not None


def strip_subst(text):
    """Drop $( ... ) bodies (no nesting left): a cd inside one never moves the shell."""
    prev = None
    while prev != text:
        prev = text
        text = re.sub(r"\$\([^()`]*\)", "X", text)
    return text


def ship_picks(cmd, cwd):
    """Replace each file-pick segment whose folder is a ship-* worktree with `true`."""
    if not cwd or '`' in cmd or re.search(r"GIT_DIR|GIT_WORK_TREE|--git-dir|--work-tree", cmd):
        return cmd
    pat = (r"(^|&&|[;\n])(\s*(?:do\s+)?)(" + VCS +
           r"\s+(checkout|restore)\b[^;&|\n()`<>]*)")

    def rep(m):
        seg = m.group(3)
        prefix = strip_subst(cmd[:m.start(3)])
        if re.search(r"[()]|\|\||(?<![\w-])(?:if|then|else|elif|case|while|until|pushd|popd)(?![\w-])", prefix):
            return m.group(0)
        words = seg.split()
        if m.group(4) == 'checkout' and '--' not in words[2:]:
            return m.group(0)
        here = cwd_after(prefix, cwd)
        if here is None or not in_ship_worktree(here):
            return m.group(0)
        return m.group(1) + m.group(2) + 'true '

    return re.sub(pat, rep, cmd)


# zz_* throwaway databases on the test pg 4917.
DROP_DB = re.compile(r"drop\s+database\s+(?:if\s+exists\s+)?[\"']?([A-Za-z0-9_]+)", re.I)
PG_URL = re.compile(r"postgres(?:ql)?://[^\s'\"]*", re.I)
PG_OK = re.compile(r"postgres(?:ql)?://[^@/\s'\"]*@(?:localhost|127\.0\.0\.1):4917/[A-Za-z0-9_]+$", re.I)


def scratch_dbs(cmd):
    """Mask DROP DATABASE zz_* when every Postgres address in the command is the test server."""
    names = DROP_DB.findall(cmd)
    if not names or not all(n.lower().startswith('zz_') for n in names):
        return cmd
    if re.search(r"(?<![\w-])(-h|--host|-p|--port)(?![\w-])|PGHOST|PGPORT|PGSERVICE|\$\{?\w*(URL|DSN|CONN)", cmd, re.I):
        return cmd
    if re.search(r"DATABASE_URL(?!=postgres)", cmd):
        return cmd
    urls = PG_URL.findall(cmd)
    if not urls or not all(PG_OK.match(u) for u in urls):
        return cmd
    return DROP_DB.sub('zz_scratch_db_reset', cmd)


try:
    payload = json.loads(RAW)
except Exception:
    run_guard(RAW)
if payload.get('tool_name') != 'Bash':
    run_guard(RAW)
cmd = (payload.get('tool_input') or {}).get('command') or ''
masked = scratch_worktrees(mask_heredocs(cmd, payload.get('cwd') or None))
masked = ship_picks(masked, payload.get('cwd') or '')
masked = scratch_dbs(masked)
if rm_targets_ok(masked, payload.get('cwd') or ''):
    masked = re.sub(r"(^|&&|\|\||[;|\n(])(\s*)rm\s+[^;&|\n)]*", r"\1\2true ", masked)
payload['tool_input']['command'] = masked
run_guard(json.dumps(payload))
