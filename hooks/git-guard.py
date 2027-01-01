#!/usr/bin/env python3
"""PreToolUse Bash guard: turns the written git rules into hard blocks.

Δ 2026-11-02: the project copy of ~/.claude/hooks/git-guard.py, so a session on any
machine gets the same blocks; this file is the rule, CLAUDE.md no longer repeats it.

Δ 2026-11-03 (review §22-§29, third adversarial review): an allowlist, not a blocklist. Three review rounds found
a new way around each blocklist, so the guard now accepts only what it can read completely:

  0. A command with none of the WATCH words (git, push, stash, add, checkout, restore, reset, switch, clean,
     send-pack, http-push, receive-pack) anywhere, quotes and backslashes removed, is allowed.
  1. Otherwise it is parsed the way bash reads it: words, quotes, escapes, $'...', heredocs, pipes, lists,
     subshells, $(...) and backtick bodies, shell -c strings, eval strings and heredocs fed to a shell. Every
     command found, nested ones included, must be one the guard can read: a known program with literal words.
     Anything else (a function, alias or trap body, env -S, exec -a, xargs feeding git or a shell, a script the
     same command wrote or read from /dev, an interpreter or unknown program handed the word git, a git alias, a
     -c key outside the safe list, a variable whose value the command does not set) is refused with
     "cannot resolve this command, so it is refused".
  2. Each git call is judged by its verb (RULES below). Unknown verbs are looked up as aliases and judged as
     what they expand to.
  3. A push needs the owner's latest own message to say push as an instruction (consents_to_push).

A shell reading its script from a pipe, a redirect or /dev is refused even with no WATCH word.
"""
import json
import os
import re
import shlex
import subprocess
import sys

MAX_DEPTH = 8
MARK = "\x00"  # stands where the shell would put text the guard cannot see
WATCH = re.compile(r"\b(git|send-pack|http-push|receive-pack|push|stash|add|checkout|restore|reset|switch|clean)\b",
                   re.I)
# The word git as a program name anywhere in a text handed to another program.
GIT_TEXT = re.compile(r"(?<![\w.-])(?:git|hub)(?:-[a-z][a-z-]*)?(?![\w.-])", re.I)
UNRESOLVED_REASON = "cannot resolve this command, so it is refused; write it as plain git calls"
SWEEP = "git add -A / . / -u sweeps in other sessions' work. Stage explicit paths: git add <file> <file>."
FORCE = "A force, delete or mirror push is denied. Push plain, or report and wait."
REMOTE = ("git remote add / set-url takes only https://github.com/... or git@github.com:..., and rename is denied: "
          "the pre-push gate must see where a push goes.")
NO_VERIFY ="A push runs with the pre-push hook or not at all: --no-verify is denied."


class Unresolved(Exception):
    def __init__(self, detail, always=False):
        super().__init__(detail)
        self.always = always


# ---------------------------------------------------------------------------------------------------------------
# Words. A word is a list of parts: ("lit", text, quoted), ("var", name, quoted) or ("unres", None, quoted).

class Word:
    def __init__(self, parts=None):
        self.parts = parts or []
        self.glob = False      # an unquoted * ? [ : the shell may expand it to several file names
        self.brace = False     # an unquoted {a,b} or {a..b}: the shell expands it to several words
        self.procsub = False   # <(...) or >(...): a /dev/fd path

    @staticmethod
    def of(text):
        return Word([("lit", text, True)])

    def add(self, kind, value, quoted):
        if kind == "lit" and self.parts and self.parts[-1][0] == "lit" and self.parts[-1][2] == quoted:
            self.parts[-1] = ("lit", self.parts[-1][1] + value, quoted)
        else:
            self.parts.append((kind, value, quoted))

    def plain(self):
        """The text when the word is one unquoted literal (a keyword or an assignment name), else None."""
        if len(self.parts) == 1 and self.parts[0][0] == "lit" and not self.parts[0][2]:
            return self.parts[0][1]
        return None

    def assignment(self):
        """(name, value word, appends) when the word is NAME=value, else None."""
        if not self.parts or self.parts[0][0] != "lit" or self.parts[0][2]:
            return None
        m = re.match(r"^([A-Za-z_]\w*)(\+?)=", self.parts[0][1])
        if not m:
            return None
        rest = self.parts[0][1][m.end():]
        value = Word(([("lit", rest, False)] if rest else []) + self.parts[1:])
        return m.group(1), value, bool(m.group(2))


SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish", "mksh", "tcsh", "csh"}
GIT_PROGRAMS = {"git", "hub"}
INTERPRETER = re.compile(r"^(python[\d.]*|node|nodejs|perl|ruby|deno|bun|php|osascript|tsx|ts-node|awk|gawk|mawk|"
                         r"nawk|lua|tclsh|expect|rscript|swift|pwsh|jshell)$")
# Programs that never run their arguments or their input as commands.
DATA = {"echo", "printf", "cat", "head", "tail", "wc", "ls", "grep", "egrep", "fgrep", "rg", "sort", "uniq", "cut",
        "tr", "tee", "test", "[", "[[", "]]", "jq", "diff", "cmp", "true", "false", ":", "basename", "dirname",
        "realpath", "readlink", "stat", "file", "column", "touch", "mkdir", "rmdir", "rm", "cp", "mv", "ln", "chmod",
        "sed", "pwd", "which", "type", "wait", "sleep", "date", "seq", "nl", "paste", "comm", "od", "xxd", "base64",
        "shasum", "md5", "sha256sum", "mktemp", "du", "df", "ps", "pgrep", "lsof", "kill", "shopt", "set", "shift",
        "exit", "return", "break", "continue", "unset", "unalias", "read", "printenv", "whoami", "hostname", "uname",
        "id", "tput", "clear", "sum", "fold", "rev", "tac"}
ASSIGN_BUILTINS = {"export", "declare", "local", "readonly", "typeset"}
# A body the guard would have to execute to read: refused whenever a WATCH word is present.
OPAQUE_BUILTINS = {"function", "alias", "trap", "fc", "coproc", "bind", "enable", "complete", "compgen", "case",
                   "esac", "select", "source_if_exists"}
# Env names that change which program git runs, or what it runs on the way.
EXEC_ENV = re.compile(r"^(PATH|IFS|BASH_ENV|ENV|ZDOTDIR|PROMPT_COMMAND|EDITOR|VISUAL|PAGER|SHELLOPTS|BASHOPTS|"
                      r"LD_\w+|DYLD_\w+|GIT_(CONFIG\w*|EXEC_PATH|SSH\w*|PAGER|EDITOR|SEQUENCE_EDITOR|ASKPASS|"
                      r"EXTERNAL_DIFF|PROXY_COMMAND|TEMPLATE_DIR|ALLOW_PROTOCOL|PROTOCOL_FROM_USER)|SSH_ASKPASS)$")
ENV_SEED = {k: os.environ[k] for k in ("HOME", "USER", "PATH") if k in os.environ}
# A PATH may only hold folders the session's PATH already has, the system folders and nvm's node folders.
TRUSTED_PATH = set(os.environ.get("PATH", "").split(":")) | {"/opt/homebrew/bin", "/opt/homebrew/sbin",
                                                             "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"}

# Wrappers: the program they run is the next word. Value options consume one more word.
WRAPPERS = {"command": set(), "builtin": set(), "nohup": set(), "nice": {"-n"}, "time": set(),
            "timeout": {"-k", "-s", "--kill-after", "--signal"}, "caffeinate": {"-t", "-w"},
            "sudo": {"-u", "-g", "-h", "-p", "-U", "-C", "-D", "-r", "-t", "-T"},
            "env": {"-u", "-P", "-C", "--unset", "--chdir"}, "stdbuf": {"-i", "-o", "-e"},
            "xargs": {"-I", "-J", "-L", "-n", "-P", "-s", "-d", "-E", "-a", "-R", "-S"}, "exec": set(),
            "noglob": set(), "nocorrect": set()}
DURATION = re.compile(r"^\d+(\.\d+)?[smhd]?$")
WRITE_REDIRECTS = {">", ">>", ">|", "&>", "&>>", "<>"}


# ---------------------------------------------------------------------------------------------------------------
# Lexer: reads a command the way bash does, into tokens. $(...), backtick and <(...) bodies and unquoted heredoc
# bodies become nested programs, judged like the top level.

ANSI = re.compile(r"\\(x[0-9A-Fa-f]{1,2}|u[0-9A-Fa-f]{1,4}|U[0-9A-Fa-f]{1,8}|[0-7]{1,3}|c.|.)", re.S)
ANSI_SIMPLE = {"a": "\a", "b": "\b", "e": "\x1b", "E": "\x1b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v"}


def ansi_decode(body):
    def one(m):
        e = m.group(1)
        if e[0] in "xuU":
            return chr(int(e[1:], 16))
        if e[0].isdigit():
            return chr(int(e, 8) & 0xFF)
        if e[0] == "c":
            return chr(ord(e[1]) & 0x1F)
        return ANSI_SIMPLE.get(e, e)
    return ANSI.sub(one, body)


class Program:
    def __init__(self, cmds, nested):
        self.cmds, self.nested = cmds, nested


class Cmd:
    def __init__(self):
        self.words, self.redirs, self.stdin_text = [], [], None
        self.piped_in = self.piped_out = self.cond = self.bg = self.loop_header = False
        self.chain = 0  # commands joined only by && share a chain: when a later one runs, every earlier one ran


class Lexer:
    def __init__(self, s, i=0):
        self.s, self.i, self.nested, self.pending = s, i, [], []

    def fail(self, detail):
        raise Unresolved(detail)

    def tokens(self, close=False):
        """Tokens up to the end, or up to the ) that closes a $( when close is set."""
        s, toks, paren = self.s, [], 0
        while self.i < len(s):
            c = s[self.i]
            if c in " \t":
                self.i += 1
            elif c == "\\" and s.startswith("\\\n", self.i):
                self.i += 2
            elif c == "#":
                j = s.find("\n", self.i)
                self.i = len(s) if j < 0 else j
            elif c == "\n":
                self.i += 1
                toks.append(("op", "\n"))
                self.read_heredocs()
            elif c in "<>" and s.startswith("(", self.i + 1):
                toks.append(("w", self.word()))
            elif c in "<>" or s.startswith("&>", self.i):
                toks.append(self.redirect(None))
            elif c in ";&|()":
                op = next((o for o in ("&&", "||", ";;", "|&", ";&") if s.startswith(o, self.i)), c)
                if op in (";;", ";&"):
                    self.fail("case statement")
                self.i += len(op)
                if op == "(":
                    paren += 1
                elif op == ")":
                    if paren == 0 and close:
                        return toks
                    paren -= 1
                toks.append(("op", op))
            else:
                w = self.word()
                fd = w.plain()
                if fd is not None and fd.isdigit() and self.i < len(s) and s[self.i] in "<>":
                    toks.append(self.redirect(fd))
                else:
                    toks.append(("w", w))
        if close:
            self.fail("unclosed $(")
        self.read_heredocs()
        return toks

    def redirect(self, fd):
        s = self.s
        op = next(o for o in ("<<<", "<<-", "<<", "<>", "<&", ">>", ">|", ">&", "&>>", "&>", "<", ">")
                  if s.startswith(o, self.i))
        self.i += len(op)
        if op in ("<&", ">&"):
            m = re.compile(r"\s*(\d+|-)(?=[\s;&|()<>]|$)").match(s, self.i)
            if m:
                self.i = m.end()
                return ("redir", op, None, fd)
        while self.i < len(s) and s[self.i] in " \t":
            self.i += 1
        # Δ 2026-11-03 (review §30): `< <(cmd)` reads a process substitution; its word is judged like $(...).
        if op in ("<", ">", ">>") and s.startswith(("<(", ">("), self.i):
            return ("redir", op, self.word(), fd)
        if self.i >= len(s) or s[self.i] in "\n;&|()<>":
            self.fail("redirect without a target")
        if op in ("<<", "<<-"):
            start = self.i
            target = self.word(heredoc_tag=True)
            raw = s[start:self.i]
            tag = "".join(p[1] for p in target.parts if p[0] == "lit")
            holder = {"word": Word(), "quoted": any(q in raw for q in "'\"\\")}
            self.pending.append((tag, op == "<<-", holder))
            return ("heredoc", holder)
        return ("redir", op, self.word(), fd)

    def read_heredocs(self):
        s = self.s
        for tag, strip_tabs, holder in self.pending:
            lines = []
            while self.i < len(s):
                j = s.find("\n", self.i)
                j = len(s) if j < 0 else j
                line, self.i = s[self.i:j], min(j + 1, len(s))
                if strip_tabs:
                    line = line.lstrip("\t")
                if line == tag:
                    break
                lines.append(line)
            body = "\n".join(lines) + ("\n" if lines else "")
            holder["word"] = Word.of(body) if holder["quoted"] else self.expand(body)
        self.pending = []

    def expand(self, text):
        """An unquoted heredoc body: like the inside of double quotes, with no closing quote."""
        sub = Lexer(text)
        w = Word()
        while sub.i < len(text):
            sub.dquote_char(w)
        self.nested.extend(sub.nested)
        return w

    def word(self, heredoc_tag=False):
        s, w, start = self.s, Word(), self.i
        while self.i < len(s):
            c = s[self.i]
            if c in "<>" and self.i == start and s.startswith("(", self.i + 1):
                self.i += 2
                self.nested.append(self.sub_program())
                w.add("unres", None, False)
                w.procsub = True
                continue
            if c in " \t\n;&|()<>":
                break
            if c == "\\":
                if s.startswith("\\\n", self.i):
                    self.i += 2
                    continue
                w.add("lit", s[self.i + 1:self.i + 2], True)
                self.i += 2
            elif c == "'":
                j = s.find("'", self.i + 1)
                if j < 0:
                    self.fail("unterminated quote")
                w.add("lit", s[self.i + 1:j], True)
                self.i = j + 1
            elif c == '"':
                self.i += 1
                while True:
                    if self.i >= len(s):
                        self.fail("unterminated quote")
                    if s[self.i] == '"':
                        self.i += 1
                        break
                    self.dquote_char(w)
            elif c == "`" and not heredoc_tag:
                self.backtick(w, False)
            elif c == "$" and not heredoc_tag:
                self.dollar(w, False)
            else:
                if c == "~" and self.i == start and (self.i + 1 >= len(s) or s[self.i + 1] in "/ \t\n;&|()<>"):
                    if "HOME" not in ENV_SEED:
                        self.fail("~ with no HOME")
                    w.add("lit", ENV_SEED["HOME"], False)
                else:
                    w.add("lit", c, False)
                self.i += 1
        unquoted = "".join(p[1] for p in w.parts if p[0] == "lit" and not p[2])
        w.brace = bool(re.search(r"\{[^{}\s]*(,|\.\.)[^{}\s]*\}", unquoted))
        w.glob = bool(re.search(r"[*?]|\[[^\]]*\]", unquoted))
        return w

    def dquote_char(self, w):
        s, c = self.s, self.s[self.i]
        if c == "\\" and self.i + 1 < len(s):
            nxt = s[self.i + 1]
            if nxt != "\n":
                w.add("lit", nxt if nxt in '$`"\\' else "\\" + nxt, True)
            self.i += 2
        elif c == "$":
            self.dollar(w, True)
        elif c == "`":
            self.backtick(w, True)
        else:
            w.add("lit", c, True)
            self.i += 1

    def sub_program(self):
        """The program of a $( or <( body; self.i sits just after the opening parenthesis."""
        sub = Lexer(self.s, self.i)
        toks = sub.tokens(close=True)
        self.i = sub.i
        return build(toks, sub.nested)

    def backtick(self, w, quoted):
        s, j, body = self.s, self.i + 1, []
        while j < len(s) and s[j] != "`":
            if s[j] == "\\" and j + 1 < len(s) and s[j + 1] in "`$\\":
                j += 1
            body.append(s[j])
            j += 1
        if j >= len(s):
            self.fail("unterminated backtick")
        self.i = j + 1
        sub = Lexer("".join(body))
        self.nested.append(build(sub.tokens(), sub.nested))
        w.add("unres", None, quoted)

    def dollar(self, w, quoted):
        s, i = self.s, self.i
        if s.startswith("$((", i):
            depth, j = 0, i + 1
            while j < len(s):
                depth += {"(": 1, ")": -1}.get(s[j], 0)
                j += 1
                if depth == 0:
                    break
            if "$(" in s[i + 3:j] or "`" in s[i + 3:j]:
                self.fail("command inside arithmetic")
            self.i = j
            w.add("unres", None, quoted)
        elif s.startswith("$(", i):
            self.i = i + 2
            prog = self.sub_program()
            self.nested.append(prog)
            body = cat_heredoc(prog)
            if body is None:
                w.add("unres", None, quoted)
            else:
                w.add("lit", body.rstrip("\n"), True)
        elif s.startswith("${", i):
            depth, j = 0, i + 1
            while j < len(s):
                depth += {"{": 1, "}": -1}.get(s[j], 0)
                j += 1
                if depth == 0:
                    break
            inner = s[i + 2:j - 1]
            if "$(" in inner or "`" in inner or "<(" in inner:
                self.fail("command inside ${...}")
            self.i = j
            if re.fullmatch(r"[A-Za-z_]\w*", inner):
                w.add("var", inner, quoted)
            else:
                w.add("unres", None, quoted)
        elif s.startswith("$'", i) and not quoted:
            j = i + 2
            while j < len(s) and s[j] != "'":
                j += 2 if s[j] == "\\" else 1
            if j >= len(s):
                self.fail("unterminated $'")
            w.add("lit", ansi_decode(s[i + 2:j]), True)
            self.i = j + 1
        elif s.startswith('$"', i) and not quoted:
            self.i = i + 1
        else:
            m = re.compile(r"\$([A-Za-z_]\w*|[0-9@*#?$!-])").match(s, i)
            if not m:
                w.add("lit", "$", quoted)
                self.i = i + 1
                return
            self.i = m.end()
            if m.group(1)[0].isalpha() or m.group(1)[0] == "_":
                w.add("var", m.group(1), quoted)
            else:
                w.add("unres", None, quoted)


def cat_heredoc(prog):
    """The body when a $( ... ) is exactly `cat <<'TAG'` (a quoted heredoc): its output is that literal text."""
    if prog.nested or len(prog.cmds) != 1:
        return None
    cmd = prog.cmds[0]
    if len(cmd.words) != 1 or cmd.words[0].plain() != "cat" or cmd.redirs or cmd.stdin_text is None:
        return None
    word = cmd.stdin_text
    if len(word.parts) > 1 or (word.parts and word.parts[0][0] != "lit"):
        return None
    return word.parts[0][1] if word.parts else ""


KEYWORDS_PEEL = {"if", "then", "else", "elif", "fi", "do", "done", "while", "until", "!", "{", "}", "time"}


def build(toks, nested):
    """Tokens into simple commands, each marked with how it is reached (pipe, &&/||, inside a block)."""
    cmds, cur, paren, block, cond_next, piped, chain = [], Cmd(), 0, 0, False, False, 0

    def finish(op):
        nonlocal cur, cond_next, piped, chain
        if cur.words or cur.redirs or cur.stdin_text is not None:
            cur.piped_out = op in ("|", "|&")
            cur.bg = op == "&"
            cmds.append(cur)
        cur = Cmd()
        chain += op != "&&"
        cur.chain = chain
        piped = op in ("|", "|&")
        cond_next = op in ("&&", "||")
        cur.piped_in = piped
        cur.cond = cond_next or paren > 0 or block > 0

    cur.cond = False
    for n, tok in enumerate(toks):
        kind = tok[0]
        if kind == "op":
            op = tok[1]
            if op == "(":
                if len(cur.words) == 1 and n + 1 < len(toks) and toks[n + 1] == ("op", ")"):
                    raise Unresolved("function definition")
                finish(";")
                paren += 1
                cur.cond = True
            elif op == ")":
                finish(";")
                paren = max(0, paren - 1)
                cur.cond = paren > 0 or block > 0
            else:
                finish(op)
        elif kind == "w":
            word = tok[1]
            key = word.plain() if not cur.words else None
            if key in KEYWORDS_PEEL:
                if key in ("if", "while", "until"):
                    block += 1
                elif key in ("fi", "done"):
                    block = max(0, block - 1)
                cur.cond = cur.cond or block > 0
                continue
            if key in ("for", "select"):
                cur.loop_header = True
                block += 1
            cur.words.append(word)
        elif kind == "heredoc":
            cur.stdin_text = tok[1]
        else:
            cur.redirs.append(tok[1:])
    finish(";")
    for cmd in cmds:
        if isinstance(cmd.stdin_text, dict):
            cmd.stdin_text = cmd.stdin_text["word"]
    return Program(cmds, nested)


def parse(text):
    lexer = Lexer(text)
    return build(lexer.tokens(), lexer.nested)


# ---------------------------------------------------------------------------------------------------------------
# Judge: every command of a program, then every nested program.

def option_split(args, value_opts=()):
    """(options, positionals, saw --) of an argument text list; a value option takes the next word."""
    opts, pos, dd, i = [], [], False, 0
    while i < len(args):
        a = args[i]
        if dd:
            pos.append(a)
        elif a == "--":
            dd = True
        elif a.startswith("-") and a != "-":
            opts.append(a)
            if a in value_opts and i + 1 < len(args):
                i += 1
        else:
            pos.append(a)
        i += 1
    return opts, pos, dd


def has_long(opts, *names, least=3):
    """An option is a long option of names, or a unique-looking prefix of one (git accepts prefixes)."""
    for o in opts:
        o = o.split("=", 1)[0]
        if o.startswith("--") and len(o) >= least and any(n.startswith(o) for n in names):
            return True
    return False


def has_short(opts, letters):
    return any(re.match(r"^-[A-Za-z0-9]+$", o) and set(o[1:]) & set(letters) for o in opts)


SAFE_CONFIG = re.compile(
    r"^(user\.(name|email|signingkey)|color\.[\w.]+|advice\.\w+|core\.(quotepath|abbrev|autocrlf|safecrlf|filemode|"
    r"ignorecase|precomposeunicode)|commit\.(gpgsign|verbose|cleanup|status)|tag\.gpgsign|init\.defaultbranch|"
    r"log\.\w+|format\.pretty|status\.\w+|diff\.(renames|noprefix|mnemonicprefix|algorithm|colormoved|relative|"
    r"context|interhunkcontext)|merge\.(conflictstyle|stat|log)|rerere\.enabled|gc\.auto\w*|maintenance\.auto|"
    r"safe\.directory|i18n\.\w+|column\.\w+|grep\.(linenumber|patterntype|fullname)|pull\.(rebase|ff)|"
    r"fetch\.(prune|prunetags|parallel)|index\.\w+|pack\.\w+|checkout\.workers)$", re.I)


def safe_config(key, value):
    """A config key that never runs a command or redirects a push; core.hooksPath only as the repo's .githooks."""
    return bool(SAFE_CONFIG.match(key)) or (key.lower() == "core.hookspath" and value == ".githooks")


GIT_FLAGS = {"--no-pager", "--paginate", "-p", "-P", "--bare", "--no-replace-objects", "--no-lazy-fetch",
             "--literal-pathspecs", "--glob-pathspecs", "--noglob-pathspecs", "--icase-pathspecs",
             "--no-optional-locks", "--no-advice", "--version", "-v", "--help", "-h", "--exec-path", "--html-path",
             "--man-path", "--info-path"}
GIT_PATH_OPTIONS = {"-C", "--git-dir", "--work-tree", "--namespace"}
# Builtins whose arguments never run a command or touch the working tree: a variable among them is harmless.
TOLERANT = set("commit commit-tree log diff show status rev-parse rev-list merge-base ls-files ls-tree cat-file "
               "write-tree hash-object for-each-ref describe shortlog blame annotate name-rev symbolic-ref update-ref "
               "show-ref show-branch branch tag notes reflog diff-tree diff-index diff-files format-patch range-diff "
               "cherry whatchanged count-objects fsck var version help check-ignore check-attr check-mailmap "
               "check-ref-format verify-commit verify-tag mktree mktag interpret-trailers stripspace column "
               "fmt-merge-msg patch-id merge-tree worktree".split())
KNOWN = TOLERANT | set(
    "add am apply archive bisect bundle checkout checkout-index cherry-pick clean clone commit-graph config "
    "fetch fetch-pack filter-branch for-each-repo gc grep hook http-push index-pack init init-db maintenance merge "
    "merge-file merge-tree mergetool difftool mv multi-pack-index pack-objects pack-redundant pack-refs prune "
    "prune-packed pull push read-tree rebase receive-pack remote repack replace request-pull rerere reset restore "
    "revert rm send-pack sparse-checkout stage stash submodule subtree lfs switch unpack-file unpack-objects "
    "update-index update-server-info upload-pack upload-archive verify-pack show-index get-tar-commit-id "
    "fsck-objects mailinfo mailsplit fast-export fast-import credential bugreport diagnose ls-remote".split())
PUSHES = {"push", "send-pack", "http-push"}
# Verbs whose file arguments decide what in the working tree or the index is overwritten: a glob there is refused.
TREE_VERBS = {"checkout", "restore", "reset", "stash", "rm", "mv", "checkout-index", "read-tree", "clean"}


def risky_env(name, value, exact):
    """An env name that changes which program git or a shell runs, unless its value is a known harmless one."""
    if not EXEC_ENV.match(name):
        return False
    if name in ("PAGER", "GIT_PAGER") and exact and value in ("cat", ""):
        return False
    if name == "PATH" and exact and all(d in TRUSTED_PATH or d.startswith(ENV_SEED.get("HOME", "/-") + "/.nvm/")
                                        for d in value.split(":")):
        return False
    if name == "GIT_SSH_COMMAND" and exact and re.fullmatch(r"ssh(\s+-o\s*[\w=.-]+|\s+-[46vqT]+)*", value):
        return False
    return True


class Judge:
    def __init__(self, transcript_path, cwd):
        self.transcript_path = transcript_path
        self.dir = cwd
        self.exported = set()  # risky env names a standalone assignment or export set for every later command
        self.env = set()       # risky env names in force for the command being judged

    # -- programs ------------------------------------------------------------------------------------------------

    def check_text(self, text, depth):
        if depth > MAX_DEPTH:
            raise Unresolved("nested too deep")
        return self.check_program(parse(text), depth)

    def check_program(self, prog, depth):
        scope = Scope(prog)
        start_dir = self.dir
        for k, cmd in enumerate(prog.cmds):
            reason = self.check_cmd(cmd, k, scope, depth)
            if reason:
                return reason
        end_dir, self.dir = self.dir, start_dir
        for sub in prog.nested:
            reason = self.check_program(sub, depth + 1)
            if reason:
                return reason
        self.dir = end_dir
        return None

    def check_cmd(self, cmd, k, scope, depth):
        ev = scope.evaluator(k)
        if cmd.loop_header:
            return None
        stdin = None
        if cmd.stdin_text is not None:
            stdin = ("text", cmd.stdin_text)
        for op, target, fd in cmd.redirs:
            if op == "<<<":
                stdin = ("text", target)
            elif op in ("<", "<>") and fd in (None, "0"):
                stdin = ("file", target)
        if stdin is None and cmd.piped_in:
            stdin = ("pipe", None)
        words, risky = list(cmd.words), set()
        while words and words[0].assignment():
            name, value, _ = words[0].assignment()
            if risky_env(name, *ev(value)[:2]):
                risky.add(name)
            words.pop(0)
        if not words:
            self.exported |= risky
            return None
        self.env = risky | self.exported
        return self.check_argv(words, ev, stdin, scope, False, depth)

    def check_argv(self, words, ev, stdin, scope, xargs, depth):
        head, exact, _ = ev(words[0])
        if not exact or words[0].glob or words[0].brace:
            raise Unresolved("the program name is not literal")
        name = os.path.basename(head[1:] if head.startswith("=") else head).lower()  # zsh =cmd is a path lookup
        rest = words[1:]
        texts = [ev(w)[0] for w in rest]
        if name in WRAPPERS:
            return self.check_wrapper(name, rest, texts, ev, stdin, scope, xargs, depth)
        if (name in GIT_PROGRAMS or name in SHELLS or name == "eval") and self.env:
            raise Unresolved("runs %s with %s set" % (name, ", ".join(sorted(self.env))))
        if name in GIT_PROGRAMS or re.fullmatch(r"git-[a-z][a-z-]*", name):
            if xargs:
                raise Unresolved("xargs feeds git")
            if name.startswith("git-"):
                rest = [Word.of(name[4:])] + rest
            return self.check_git(rest, ev, depth)
        if name in SHELLS:
            return self.check_shell(rest, ev, stdin, scope, xargs, depth)
        if name == "eval":
            if xargs:
                raise Unresolved("xargs feeds eval")
            parts = [ev(w) for w in rest]
            if not all(p[1] for p in parts):
                raise Unresolved("eval of text the command does not set")
            return self.check_text(" ".join(p[0] for p in parts), depth + 1)
        if name in ("source", "."):
            if xargs:
                raise Unresolved("xargs feeds source")
            return self.check_script(rest[0] if rest else None, ev, scope, stdin)
        if name in OPAQUE_BUILTINS:
            raise Unresolved(name + " body")
        if name == "hash" and any(t.startswith("-") and "p" in t for t in texts):
            raise Unresolved("hash -p")
        if name == "cd":
            self.dir = self.change_dir(rest, ev)
            return None
        if name in ("pushd", "popd"):
            self.dir = None
            return None
        if name in ASSIGN_BUILTINS:
            for w in rest:
                a = w.assignment()
                if a and risky_env(a[0], *ev(a[1])[:2]):
                    self.exported.add(a[0])
            return None
        if name == "find":
            return self.check_find(rest, ev, scope, depth)
        if name in DATA:
            return None
        # An interpreter or a program the guard does not know: it must not be handed git or a shell.
        if xargs:
            raise Unresolved("xargs feeds " + name)
        handed = list(texts)
        if stdin and stdin[0] == "text":
            handed.append(ev(stdin[1])[0])
        if any(GIT_TEXT.search(t) for t in handed):
            raise Unresolved(name + " is handed the word git")
        if any(os.path.basename(t).lower() in SHELLS | {"eval"} for t in texts):
            raise Unresolved(name + " runs a shell")
        if INTERPRETER.match(name):
            operands = [t for t in texts if not t.startswith("-")]
            if stdin and stdin[0] in ("pipe", "file") and (not operands or operands[0] == "-"):
                raise Unresolved(name + " reads its program from stdin")
        targets = scope.write_targets()
        if os.path.basename(head) in targets:
            raise Unresolved(name + " was written by this command")
        return None

    def check_wrapper(self, name, rest, texts, ev, stdin, scope, xargs, depth):
        values = WRAPPERS[name]
        if name == "command" and texts[:1] and texts[0] in ("-v", "-V"):
            return None
        if name == "exec":
            if texts[:1] and texts[0].startswith("-"):
                raise Unresolved("exec with options")
        if name == "env" and any(re.match(r"^-[A-Za-z0-9]*S", t) or t.startswith("--split-string") for t in texts
                                 if t.startswith("-") and not t.startswith("--u")):
            raise Unresolved("env -S")
        i = 0
        while i < len(rest):
            t = texts[i]
            if not ev(rest[i])[1]:
                raise Unresolved(name + " option is not literal")
            if name == "env" and rest[i].assignment():
                a = rest[i].assignment()
                if risky_env(a[0], *ev(a[1])[:2]):
                    self.env.add(a[0])
                i += 1
                continue
            if t == "--":
                i += 1
                break
            if not t.startswith("-") or t == "-":
                break
            i += 2 if t in values else 1
        if name == "timeout" and i < len(rest) and DURATION.match(texts[i]):
            i += 1
        if i >= len(rest):
            return None
        return self.check_argv(rest[i:], ev, stdin, scope, xargs or name == "xargs", depth)

    def check_shell(self, rest, ev, stdin, scope, xargs, depth):
        texts = [ev(w) for w in rest]
        short, i = "", 0
        while i < len(rest):
            t, exact, _ = texts[i]
            if not exact:
                raise Unresolved("shell option is not literal")
            if t in ("--rcfile", "--init-file") or t.startswith(("--rcfile=", "--init-file=")):
                raise Unresolved("shell rc file")
            if t == "--":
                i += 1
                break
            if t in ("-o", "+o", "-O", "+O"):
                i += 2
                continue
            if not t.startswith(("-", "+")) or t in ("-", "+"):
                break
            if not t.startswith("--"):
                short += t[1:]
            i += 1
        if xargs:
            raise Unresolved("xargs feeds a shell")
        if "c" in short:
            if i >= len(rest):
                raise Unresolved("shell -c with no string")
            script, exact, _ = texts[i]
            if not exact:
                raise Unresolved("shell -c string is not literal")
            return self.check_text(script, depth + 1)
        if i < len(rest) and "s" not in short:
            return self.check_script(rest[i], ev, scope, stdin)
        if stdin is None:
            return None
        if stdin[0] == "text":
            script, exact, _ = ev(stdin[1])
            if not exact:
                raise Unresolved("shell script is not literal")
            return self.check_text(script, depth + 1)
        raise Unresolved("a shell reads its script from a pipe or a file", always=True)

    def check_script(self, word, ev, scope, stdin):
        """A script path handed to a shell or to source: allowed when it is a literal path this command did not
        write and not a /dev or /proc path."""
        if word is None:
            return None
        path, exact, _ = ev(word)
        if word.procsub or path.startswith(("/dev/", "/proc/")):
            raise Unresolved("a shell reads its script from a pipe or a file", always=True)
        if not exact or word.glob:
            raise Unresolved("script path is not literal")
        targets = scope.write_targets()
        if os.path.basename(path) in targets:
            raise Unresolved("the command writes the script it runs")
        return None

    def check_find(self, rest, ev, scope, depth):
        i = 0
        while i < len(rest):
            if ev(rest[i])[0] in ("-exec", "-execdir", "-ok", "-okdir"):
                j = i + 1
                while j < len(rest) and ev(rest[j])[0] not in (";", "+"):
                    j += 1
                sub = [Word([("unres", None, True)]) if ev(w)[0] == "{}" else w for w in rest[i + 1:j]]
                if sub:
                    reason = self.check_argv(sub, ev, None, scope, False, depth + 1)
                    if reason:
                        return reason
                i = j
            i += 1
        return None

    def change_dir(self, rest, ev):
        texts = [v for v in (ev(w) for w in rest) if not v[0].startswith("-") or v[0] == "-"]
        if not texts:
            return ENV_SEED.get("HOME")
        target, exact, _ = texts[0]
        if not exact or target == "-":
            return None
        if os.path.isabs(target):
            return os.path.normpath(target)
        return os.path.normpath(os.path.join(self.dir, target)) if self.dir else None

    # -- git -------------------------------------------------------------------------------------------------------

    def check_git(self, args, ev, depth, config_used=False):
        git_dir = self.dir
        i = 0
        while i < len(args):
            t, exact, splits = ev(args[i])
            opt = t.split("=", 1)[0]
            if opt in GIT_PATH_OPTIONS or (opt in ("--git-dir", "--work-tree", "--namespace") and "=" in t):
                if "=" in t:
                    value, vexact, vsplits = t.split("=", 1)[1], exact, splits
                else:
                    i += 1
                    if i >= len(args):
                        return None
                    value, vexact, vsplits = ev(args[i])
                if vsplits:
                    raise Unresolved("git " + opt + " value may split")
                if opt == "-C":
                    git_dir = (os.path.normpath(os.path.join(git_dir, value)) if git_dir else
                               (value if os.path.isabs(value) else None)) if vexact else None
                i += 1
                continue
            if not exact:
                raise Unresolved("git verb or option is not literal")
            if not t.startswith("-"):
                break
            if t == "-c" or (t.startswith("-c") and len(t) > 2):
                if t == "-c":
                    i += 1
                    if i >= len(args):
                        return None
                    t, exact, _ = ev(args[i])
                    if not exact:
                        raise Unresolved("git -c value is not literal")
                    kv = t
                else:
                    kv = t[2:]
                if not safe_config(*(kv.split("=", 1) + [""])[:2]):
                    raise Unresolved("git -c " + kv.split("=", 1)[0])
                config_used = True
            elif t not in GIT_FLAGS:
                raise Unresolved("git option " + opt)
            i += 1
        if i >= len(args):
            return None
        if args[i].glob or args[i].brace:
            raise Unresolved("git verb is a glob")
        verb = ev(args[i])[0].lower()
        return self.check_verb(verb, args[i + 1:], ev, git_dir, config_used, depth)

    def check_verb(self, verb, rest, ev, git_dir, config_used, depth):
        if verb == "stage":
            verb = "add"
        if verb not in KNOWN:
            expansion = git_alias(verb, git_dir)
            if expansion is None:
                raise Unresolved("git " + verb + " is not a git command the guard knows")
            if depth > MAX_DEPTH:
                raise Unresolved("alias loop")
            if expansion.startswith("!"):
                tail = [ev(w) for w in rest]
                if not all(p[1] for p in tail):
                    raise Unresolved("alias arguments are not literal")
                return self.check_text(expansion[1:] + " " + " ".join(shlex.quote(p[0]) for p in tail), depth + 1)
            try:
                words = [Word.of(w) for w in shlex.split(expansion)]
            except ValueError:
                raise Unresolved("alias does not parse")
            if not words:
                return None
            return self.check_verb(ev(words[0])[0].lower(), words[1:] + rest, ev, git_dir, config_used, depth + 1)
        values, globs = [], set()
        for w in rest:
            if w.brace and all(p[0] == "lit" for p in w.parts):
                expanded = [(t, True, False) for t in expand_braces("".join(p[1] for p in w.parts))]
            else:
                expanded = [ev(w)]
            values += expanded
            globs |= {t for t, _, _ in expanded} if w.glob else set()
        if verb not in TOLERANT and not all(v[1] for v in values):
            raise Unresolved("git " + verb + " argument is not literal")
        texts = [v[0] for v in values]
        if verb not in TOLERANT and globs and verb in TREE_VERBS:
            raise Unresolved("git " + verb + " argument is a glob")
        rule = getattr(self, "git_" + verb.replace("-", "_"), None)
        if rule is None:
            return None
        return rule(texts, rest=rest, ev=ev, git_dir=git_dir, config_used=config_used, depth=depth, globs=globs)

    def nested_values(self, texts, shorts, longs):
        """Values of the options that hold a shell command (rebase -x, grep -O, --upload-pack, ...)."""
        out, i = [], 0
        while i < len(texts):
            t = texts[i]
            if t == "--":
                break
            name = t.split("=", 1)[0]
            if name.startswith("--") and len(name) >= 4 and any(n.startswith(name) for n in longs):
                if "=" in t:
                    out.append(t.split("=", 1)[1])
                elif i + 1 < len(texts):
                    i += 1
                    out.append(texts[i])
            elif any(t == s for s in shorts) and i + 1 < len(texts):
                i += 1
                out.append(texts[i])
            elif any(t.startswith(s) and len(t) > 2 for s in shorts):
                out.append(t[2:])
            i += 1
        return out

    def check_commands(self, commands, depth):
        for text in commands:
            reason = self.check_text(text, depth + 1)
            if reason:
                return reason
        return None

    def git_push(self, texts, config_used, git_dir=None, **_):
        opts, pos, _ = option_split(texts, {"-o", "--push-option", "--repo", "--receive-pack", "--exec"})
        if (has_short(opts, "fd") or has_long(opts, "--force", "--force-with-lease", "--force-if-includes",
                                              "--mirror", "--delete", "--prune")
                or any(p.startswith(("+", ":")) or ":+" in p for p in pos)):
            return FORCE
        # Δ 2026-11-03 (review §31): .githooks/pre-push is the only refusal for dev and main; it is never skipped.
        if has_long(opts, "--no-verify", least=6):
            return NO_VERIFY
        if config_used:
            raise Unresolved("git -c on a push")
        if has_short(opts, "n") or has_long(opts, "--dry-run"):
            return None
        return push_reason(self.transcript_path, git_dir or self.dir)

    git_send_pack = git_http_push = git_push

    def git_subtree(self, texts, **kw):
        _, pos, _ = option_split(texts, {"-P", "--prefix", "-m", "--message", "-b", "--branch"})
        if pos[:1] != ["push"]:
            return None
        at = texts.index("push")
        return self.git_push(texts[:at] + texts[at + 1:], **kw)

    git_lfs = git_subtree

    def git_add(self, texts, git_dir, globs, **_):
        opts, pos, _ = option_split(texts)
        if has_short(opts, "Au") or has_long(opts, "--all", "--update", "--no-ignore-removal") or \
                has_long(opts, "--pathspec-from-file", least=12):
            return SWEEP
        if any(self.is_root(p, p in globs, git_dir) for p in pos):
            return SWEEP
        return None

    def is_root(self, path, glob, git_dir):
        if path.startswith(":"):
            return True
        stripped = re.sub(r"^(\./)+", "", path).rstrip("/")
        if stripped in ("", ".") or stripped.startswith("*") or os.path.normpath(path) == ".":
            return True
        upward = os.path.normpath(path).startswith("..")
        if not (upward or os.path.isabs(path)):
            return False
        if upward and not git_dir:
            return True
        top = git_toplevel(git_dir or os.path.dirname(path))
        if top is None:
            return upward
        return os.path.realpath(os.path.join(git_dir or "/", path)) == os.path.realpath(top)

    def git_stash(self, texts, **_):
        if texts[:1] in (["list"], ["show"]):
            return None
        return "git stash takes other sessions' work with it. Leave the tree alone; commit explicit paths instead."

    def git_checkout(self, texts, git_dir, **_):
        wipe = "git checkout of paths, or with -f / -p, wipes uncommitted work across sessions. Undo by an inverse Edit."
        opts, pos, dd = option_split(texts, {"-b", "-B", "--orphan", "--conflict"})
        if dd or "." in pos or has_short(opts, "fp") or has_long(opts, "--force", "--patch", "--ours", "--theirs",
                                                                  "--pathspec-from-file", "--overlay"):
            return wipe
        new_branch = any(o in ("-b", "-B", "--orphan") or o.startswith("--orphan=") for o in opts)
        if len(pos) >= 2:
            return wipe
        if len(pos) == 1 and not new_branch:
            if not git_dir:
                raise Unresolved("checkout from a folder the guard cannot place")
            if pos[0] != "-" and os.path.lexists(os.path.join(git_dir, pos[0])):
                return wipe
        return None

    def git_restore(self, texts, **_):
        opts, _, _ = option_split(texts, {"-s", "--source"})
        staged = has_short(opts, "S") or any(o.startswith("--st") and "--staged".startswith(o) for o in opts)
        if staged and not (has_short(opts, "W") or has_long(opts, "--worktree")):
            return None
        return "git restore wipes uncommitted work across sessions. Undo by an inverse Edit."

    def git_reset(self, texts, git_dir, globs, **_):
        opts, pos, _ = option_split(texts)
        if has_long(opts, "--hard", "--merge") or has_long(opts, "--pathspec-from-file", least=12):
            return "git reset --hard / --merge wipes uncommitted work across sessions. Undo by an inverse Edit."
        if any(self.is_root(p, p in globs, git_dir) for p in pos):
            return "git reset of the whole tree unstages other sessions' work. Name the paths."
        return None

    def git_switch(self, texts, **_):
        opts, _, _ = option_split(texts, {"-c", "-C", "--orphan"})
        if has_short(opts, "f") or has_long(opts, "--force") or has_long(opts, "--discard-changes", least=4):
            return "git switch --discard-changes / -f wipes uncommitted work across sessions."
        return None

    def git_clean(self, texts, git_dir, globs, **_):
        opts, pos, _ = option_split(texts, {"-e", "--exclude"})
        if has_short(opts, "n") or has_long(opts, "--dry-run"):
            return None
        if not pos or any(self.is_root(p, p in globs, git_dir) for p in pos):
            return "git clean of the whole tree deletes other sessions' new files. Name the folder."
        return None

    def git_read_tree(self, texts, **_):
        opts, _, _ = option_split(texts)
        return "git read-tree -u overwrites the working tree." if has_short(opts, "u") else None

    def git_checkout_index(self, texts, **_):
        opts, _, _ = option_split(texts)
        return "git checkout-index -f overwrites the working tree." if has_short(opts, "f") or \
            has_long(opts, "--force") else None

    def git_config(self, texts, **_):
        opts, pos, _ = option_split(texts, {"--file", "-f", "--blob", "--type", "--default", "--comment"})
        if has_long(opts, "--get", "--get-all", "--get-regexp", "--get-urlmatch", "--get-color",
                    "--get-colorbool", "--list", least=5) or "-l" in opts or pos[:1] in (["get"], ["list"]):
            return None
        writes = has_long(opts, "--unset", "--unset-all", "--add", "--replace-all", "--rename-section",
                          "--remove-section", "--edit", least=4) or "-e" in opts
        if len(pos) == 1 and not writes:
            return None
        if pos[:1] in (["set"], ["unset"], ["rename-section"], ["remove-section"]):
            pos = pos[1:]
        if pos and not safe_config(pos[0], pos[1] if len(pos) > 1 else ""):
            raise Unresolved("git config " + pos[0])
        return None

    def git_remote(self, texts, **_):
        """Δ 2026-11-03 (review §33): pre-push gates every remote that is not a local path, so a remote may point
        only at GitHub's own URL; an alias or a rename could carry a push to GitHub under another name."""
        _, pos, _ = option_split(texts, {"-t", "-m"})
        if pos[:1] == ["rename"] or (pos[:1] in (["add"], ["set-url"]) and not (
                len(pos) > 2 and pos[2].startswith(("https://github.com/", "git@github.com:")))):
            return REMOTE
        return None

    def git_rebase(self, texts, depth, **_):
        return self.check_commands(self.nested_values(texts, ["-x"], ["--exec"]), depth)

    def git_difftool(self, texts, depth, **_):
        return self.check_commands(self.nested_values(texts, ["-x"], ["--extcmd"]), depth)

    def git_grep(self, texts, depth, **_):
        return self.check_commands(self.nested_values(texts, ["-O"], ["--open-files-in-pager"]), depth)

    def git_fetch(self, texts, depth, **_):
        return self.check_commands(self.nested_values(texts, [], ["--upload-pack", "--exec"]), depth)

    git_pull = git_archive = git_fetch

    def git_clone(self, texts, depth, **_):
        return self.check_commands(self.nested_values(texts, ["-u"], ["--upload-pack"]), depth)

    git_ls_remote = git_clone

    def git_submodule(self, texts, depth, **_):
        _, pos, _ = option_split(texts)
        if pos[:1] == ["foreach"]:
            at = texts.index("foreach")
            body = [t for t in texts[at + 1:] if t not in ("--recursive", "-q", "--quiet")]
            return self.check_text(" ".join(body), depth + 1)
        return None

    def git_filter_branch(self, texts, depth, **_):
        return self.check_commands(self.nested_values(texts, [], [
            "--setup", "--env-filter", "--tree-filter", "--index-filter", "--parent-filter", "--msg-filter",
            "--commit-filter", "--tag-name-filter"]), depth)

    def git_bisect(self, texts, rest, ev, depth, **_):
        if texts[:1] == ["run"] and len(rest) > 1:
            return self.check_argv(rest[1:], ev, None, Scope(Program([], [])), False, depth + 1)
        return None

    def git_for_each_repo(self, texts, rest, ev, depth, **_):
        i = 0
        while i < len(texts) and texts[i].startswith("--config"):
            i += 1 if "=" in texts[i] else 2
        return self.check_git(rest[i:], ev, depth + 1) if i < len(rest) else None


def git_toplevel(where):
    try:
        r = subprocess.run(["git", "-C", where, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return (r.stdout.strip() or None) if r.returncode == 0 else None


def git_alias(verb, where):
    if not re.fullmatch(r"[\w.-]+", verb):
        return None
    cmd = ["git"] + (["-C", where] if where else []) + ["config", "--get", "alias." + verb]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def expand_braces(text, budget=256):
    """bash brace expansion of comma lists, so `git add docs/{a,b}.md` is judged as the two paths it names."""
    m = re.search(r"\{([^{}]*,[^{}]*)\}", text)
    if not m:
        if re.search(r"\{[^{}\s]*\.\.[^{}\s]*\}", text):
            raise Unresolved("brace range")
        return [text]
    out = []
    for alt in m.group(1).split(","):
        out += expand_braces(text[:m.start()] + alt + text[m.end():], budget)
        if len(out) > budget:
            raise Unresolved("brace expansion too large")
    return out


def written_name(path):
    name = os.path.basename(path)
    return "?" if MARK in name or not name else name


class Scope:
    """The shell variables a program sets. A $NAME resolves only when every assignment to NAME in the program
    gives the same literal value and one of them runs, unconditionally, before the use. HOME and USER come from
    the environment when the program never assigns them."""

    def __init__(self, prog):
        self.prog, self.assigned, self.visiting = prog, {}, set()
        for k, cmd in enumerate(prog.cmds):
            uncond = not (cmd.cond or cmd.piped_in or cmd.piped_out or cmd.bg)
            if cmd.loop_header:
                if len(cmd.words) > 1 and cmd.words[1].plain():
                    self.note(cmd.words[1].plain(), k, None, False)
                continue
            if cmd.piped_in or cmd.piped_out or cmd.bg:
                continue
            words = cmd.words
            head = words[0].plain() if words else None
            if words and all(w.assignment() for w in words):
                for w in words:
                    name, value, appends = w.assignment()
                    self.note(name, k, None if appends else value, uncond)
            elif head in ASSIGN_BUILTINS:
                for w in words[1:]:
                    a = w.assignment()
                    if a:
                        self.note(a[0], k, None if a[2] else a[1], uncond)
            elif head in ("read", "mapfile", "readarray", "getopts", "printf", "unset"):
                for w in words[1:]:
                    if w.plain() and re.fullmatch(r"[A-Za-z_]\w*", w.plain()):
                        self.note(w.plain(), k, None, False)

    def note(self, name, k, value, uncond):
        if name == "IFS":
            raise Unresolved("sets IFS", always=True)
        self.assigned.setdefault(name, []).append((k, value, uncond))

    def resolve(self, name, k):
        # An assignment after the use matters only inside a loop or block, where it can run before a later pass.
        entries = [e for e in self.assigned.get(name, []) if e[0] < k or self.prog.cmds[e[0]].cond]
        if not any(j < k for j, _, _ in entries):
            return None if entries else ENV_SEED.get(name)
        if (name, k) in self.visiting or any(v is None for _, v, _ in entries):
            return None
        chain = self.prog.cmds[k].chain if k < len(self.prog.cmds) else -1
        if not any(j < k and (uncond or self.prog.cmds[j].chain == chain) for j, _, uncond in entries):
            return None
        self.visiting.add((name, k))
        try:
            values = set()
            for j, value, _ in entries:
                text, exact, _ = self.evaluator(j)(value)
                if not exact:
                    return None
                values.add(text)
            return values.pop() if len(values) == 1 else None
        finally:
            self.visiting.discard((name, k))

    def evaluator(self, k):
        def ev(word):
            """(text, exact, may split): exact when every part is known; may split when an unknown or spaced
            value is unquoted."""
            text, exact, splits = [], not (word.brace or word.procsub), word.brace
            for kind, value, quoted in word.parts:
                if kind == "lit":
                    text.append(value)
                    continue
                known = self.resolve(value, k) if kind == "var" else None
                if known is None:
                    text.append(MARK)
                    exact = False
                    splits = splits or not quoted
                elif not quoted and re.search(r"[\s*?\[]", known):
                    text.append(known)
                    exact, splits = False, True
                else:
                    text.append(known)
            return "".join(text), exact, splits
        return ev

    def write_targets(self):
        """Base names of every file the program writes by redirect, tee, cp, mv, ln or install; "?" stands for a
        name that is not literal."""
        names = set()
        for k, cmd in enumerate(self.prog.cmds):
            ev = self.evaluator(k)
            for op, target, _ in cmd.redirs:
                if target is not None and (op in WRITE_REDIRECTS or op == ">&"):
                    names.add(written_name(ev(target)[0]))
            words = [ev(w) for w in cmd.words if not w.assignment()]
            head = os.path.basename(words[0][0]) if words else ""
            args = [w for w in words[1:] if not w[0].startswith("-")]
            outs = args if head == "tee" else args[-1:] if head in ("cp", "mv", "ln", "install") else []
            for text, _, _ in outs:
                names.add(written_name(text.rstrip("/")))
        return names


# ---------------------------------------------------------------------------------------------------------------
# Consent: the owner's latest own words.

# Δ 2026-11-03 (review §11): the harness wraps what it adds to a typed message in <system-reminder>,
# <ide_selection>, <pasted_content> and similar tagged blocks. Those are cut out of every text block and
# only the owner's own words remain; a message that was only such blocks is not an owner message.
HARNESS_BLOCK = re.compile(r"<([\w-]+)(?:\s[^>]*)?>.*?</\1\s*>", re.S)
# Δ 2026-11-03 (review §17): a row carrying a tool_result, or whose text begins with [ or < once harness blocks
# and attachment markers are cut, is a harness or workflow relay, not the owner.
ATTACHMENT_REF = re.compile(r"\[(?:Image|Pasted text) #\d+[^\]]*\]")


def owner_words(row):
    """The owner's own text in a transcript row, or None when the row is not an owner message."""
    if row.get("type") != "user" or row.get("isMeta") or row.get("isSidechain"):
        return None
    content = (row.get("message") or {}).get("content")
    if isinstance(content, str):
        blocks = [content]
    elif isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return None
        blocks = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
    else:
        return None
    if any("<task-notification" in b for b in blocks):
        return None
    words = [ATTACHMENT_REF.sub("", HARNESS_BLOCK.sub("", b)).strip() for b in blocks]
    words = [w for w in words if w and not w.startswith("<")]
    text = "\n".join(words)
    return text if text and text[0] not in "[<" else None


# Δ 2026-11-03 (review §13): the transcript is read from its end in 64 KB chunks and the scan stops at the
# first owner message met, so a 300 MB session decides in milliseconds instead of past the hook timeout.
# Only lines that can be a user row are parsed.
USER_ROW = re.compile(rb'"type"\s*:\s*"user"')
CHUNK = 64 * 1024


def lines_from_end(path):
    with open(path, "rb") as f:
        f.seek(0, 2)
        pos = f.tell()
        carry = b""
        while pos > 0:
            step = min(CHUNK, pos)
            pos -= step
            f.seek(pos)
            parts = (f.read(step) + carry).split(b"\n")
            carry = parts[0]
            for line in reversed(parts[1:]):
                yield line
        yield carry


def latest_owner_words(transcript_path):
    for line in lines_from_end(transcript_path):
        if not USER_ROW.search(line):
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        words = owner_words(row)
        if words is not None:
            return words
    return None


def owner_said_push(transcript_path, cwd=None):
    last = latest_owner_words(transcript_path)
    return last is not None and consents_to_push(last, cwd)


# Δ 2026-11-03 (review §16, §28): consent is an imperative sentence. Quoted text is a mention and is dropped. The
# message is split into clauses on , ; : . ! ? and newlines. A clause consents when push is its verb: it starts
# with push after polite or sequencing words ("ok", "please", "go ahead and", "commit and", "then"), the word after
# push is an object or a time ("it", "now", "the branch", "after tests", "and wait for ci"), and it is not a
# question. Questions and statements never consent. After the push, a negation word anywhere voids it, and so does
# a deferral (tomorrow, once I say so, when I confirm). A halt word (wait, stop, hold, cancel, never mind, on
# second thought) in any later clause voids it, except "wait for" ("push. wait for ci"); in the push clause itself
# a halt counts only after but or actually ("push but wait"), so "push then stop the stack" still consents.
QUOTED_MENTION = re.compile("\"[^\"\\n]*\"|\u201c[^\u201d\\n]*\u201d|`[^`\\n]*`")
CLAUSE = re.compile(r"([^,;:.!?\n]*)([,;:.!?\n]*)")
LEAD = (r"(?:(?:ok|okay|yes|yeah|yep|sure|please|now|then|and|so|also|just|alright|fine|great|good|cool|perfect"
        r"|go ahead and|go ahead|commit and then|commit and|commit then)\s+)*")
IMPERATIVE = re.compile(r"^" + LEAD + r"push\b(.*)$", re.I)
FOLLOW = {"it", "now", "them", "this", "that", "these", "those", "the", "everything", "all", "after", "and", "then",
          "once", "when", "to", "origin", "upstream", "please", "again", "up", "both", "my", "your", "our", "branch",
          "commits", "changes", "today", "too", "away", "ahead", "here", "right"}
NEGATION = re.compile(r"\b(no|not|never|without|later|nor|neither|dont|cant|wont|hold off)\b|n['\u2019]t\b", re.I)
DEFER = re.compile(r"\b(tomorrow|later|(when|once|after|until|till|before) i|first|confirm\w*|approv\w*|review\w*|"
                   r"say so|tell you|let you know|next time|not yet)\b", re.I)
HALT = re.compile(r"\b(wait(?!\s+for\b)|stop|hold|cancel|scratch that|never ?mind|on second thought)\b", re.I)
BUT_HALT = re.compile(r"\b(?:but|actually)\s+(?:wait|stop|hold)\b", re.I)


def names_ref(word, cwd):
    """Δ 2026-11-03 (review §32): "push feature/x", "push 17", "push harness" name what to push, so they consent."""
    if re.search(r"[/\d-]", word):
        return True
    try:
        r = subprocess.run(["git", "rev-parse", "-q", "--verify", word], cwd=cwd or None, capture_output=True,
                           timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0


def consents_to_push(words, cwd=None):
    clauses = [(m.group(1).strip(), "?" in m.group(2)) for m in CLAUSE.finditer(QUOTED_MENTION.sub(" ", words))]
    clauses = [c for c in clauses if c[0]]
    for k, (clause, question) in enumerate(clauses):
        m = IMPERATIVE.match(clause)
        if not m or question:
            continue
        rest = m.group(1).strip()
        follow = re.match(r"[\w']+", rest.lower())
        if follow and follow.group(0) not in FOLLOW:
            ref = re.match(r"\w[\w./-]*", rest)
            if not (ref and names_ref(ref.group(0), cwd)):
                continue
        after = [rest] + [c for c, _ in clauses[k + 1:]]
        if any(NEGATION.search(a) or DEFER.search(a) for a in after) or BUT_HALT.search(" ".join(after)):
            continue
        if any(HALT.search(a) for a in after[1:]):
            continue
        return True
    return False


# Δ 2026-11-03 (review §10): a push fails closed. A missing path, an unreadable file or any error while
# deciding blocks with the reason.
def push_reason(transcript_path, cwd=None):
    try:
        with open(transcript_path, encoding="utf-8"):
            pass
    except (OSError, TypeError):
        return "cannot read the owner's transcript, so no push"
    try:
        if owner_said_push(transcript_path, cwd):
            return None
    except Exception as e:  # noqa: BLE001
        return "cannot decide the push from the owner's transcript (%s: %s), so no push" % (type(e).__name__, e)
    return "Push needs the owner's own word \"push\" in their latest message. Report the commits and wait."


def watched(command):
    """Rule 0: a WATCH word anywhere, with quotes and backslashes removed and $'...' decoded."""
    flat = re.sub(r"\$'((?:[^'\\]|\\.)*)'", lambda m: ansi_decode(m.group(1)), command)
    return bool(WATCH.search(re.sub(r"[\\'\"]", "", flat)))


def first_refusal(command, transcript_path, cwd=None):
    watch = watched(command)
    try:
        return Judge(transcript_path, cwd or os.getcwd()).check_text(command, 0)
    except Unresolved as e:
        if watch or e.always:
            return "%s (%s)" % (UNRESOLVED_REASON, e)
        return None
    except RecursionError:
        return UNRESOLVED_REASON if watch else None


def main():
    try:
        event = json.load(sys.stdin)
        command = event["tool_input"]["command"]
    except (ValueError, KeyError, TypeError):
        return 0
    if not isinstance(command, str):
        return 0
    try:
        reason = first_refusal(command, event.get("transcript_path"), event.get("cwd"))
    except Exception as e:  # noqa: BLE001
        reason = "%s (%s)" % (UNRESOLVED_REASON, type(e).__name__) if watched(command) else None
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
