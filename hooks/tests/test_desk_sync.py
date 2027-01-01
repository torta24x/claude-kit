"""DSK-T1..T20: the Stop hook desk-sync turns a reply's task tables into desk asks,
and sends each owner prompt of the turn in one marked block.
T1..T5: reply tables (ported). T6..T16: the owner prompt block (transcript read, seen file,
one ssh append, privacy, site values, never fail, cut text).
T17..T20 (step 0b rework): no forged block from the reply, first-run seen file, one transcript
pass, the detached child lets go of the caller's pipes.
The hook file comes from env DESK_SYNC_HOOK, else ../desk-sync.py. No network, no real ssh."""
import datetime as dt
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.environ.get("DESK_SYNC_HOOK") or os.path.join(HERE, "..", "desk-sync.py")
spec = importlib.util.spec_from_file_location("desk_sync", HOOK)
ds = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ds)

REPLY = """Lead line.

### 1. Check cases (T-12, branch -)

| # | Item | Branch | Who | State | Note |
|---|---|---|---|---|---|
| 1 | Cases check r2 | - | 🤖 | ⏳ | Checker in a side session |
| | | | | | second note line |
| 2 | Route down | - | 🤖 | 🚫 | Fix: use the other route |
| 3 | Pick one plan | - | 👷 | 🔲 | after row 2 |
| 4 | Questions page | - | 👷 | ❓ | 3 open |

### 2. No ticket here (-, branch x)

| # | Item | Branch | Who | State | Note |
|---|---|---|---|---|---|
| 1 | Orphan row | x | 🤖 | ⏳ | none |

Agents running: 6 | Tasks done: 0 of 7
"""

NOW = dt.datetime(2027, 1, 2, 9, 0, 0, tzinfo=dt.timezone(dt.timedelta(hours=5, minutes=30)))
BEGIN = "<!-- owner-prompt:begin v1 -->"
END = "<!-- owner-prompt:end -->"
TIMEMARK = re.compile(r"<!--\s*\d\d:\d\d:\d\d\s*-->")


def utc(minutes_ago, now=NOW):
    t = (now - dt.timedelta(minutes=minutes_ago)).astimezone(dt.timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def user(text, uuid, ts=None, **extra):
    e = {"type": "user", "uuid": uuid, "timestamp": ts or utc(5), "promptSource": "typed",
         "message": {"role": "user", "content": text}}
    e.update(extra)
    return e


def asst(text, uuid="a-0001"):
    return {"type": "assistant", "uuid": uuid, "timestamp": utc(1),
            "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}


def uid(x):
    return x["uuid"] if isinstance(x, dict) else x


class R(object):
    def __init__(self, rc=0, out=""):
        self.returncode, self.stdout, self.stderr = rc, out, ""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dsk-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.saved = {k: getattr(ds, k, None) for k in ("LOG", "SEEN", "CONF")}
        ds.LOG = os.path.join(self.tmp, "desk-sync.log")
        ds.SEEN = os.path.join(self.tmp, "desk-sync.seen")
        ds.CONF = os.path.join(self.tmp, "desk-sync.conf.json")
        self.calls = []
        self.append_rc = 0
        self.seq = 0

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                if hasattr(ds, k):
                    delattr(ds, k)
            else:
                setattr(ds, k, v)

    def conf(self, **kw):
        d = {"hosts": ["box-a"], "ops_dir": "/srv/x-ops"}
        d.update(kw)
        with open(ds.CONF, "w") as f:
            json.dump(d, f)

    def seen(self, *uuids):
        with open(ds.SEEN, "w") as f:
            f.write("".join(u + "\n" for u in uuids))
        os.chmod(ds.SEEN, 0o600)

    def transcript(self, entries, raw_lines=()):
        self.seq += 1
        p = os.path.join(self.tmp, "t%d.jsonl" % self.seq)
        with open(p, "w", encoding="utf-8") as f:
            for e in entries:
                f.write(json.dumps(e) + "\n")
            for r in raw_lines:
                f.write(r + "\n")
        return p

    def ssh(self, host, cmd, data=None):
        self.calls.append((host, cmd, data))
        if "cat >>" in cmd:
            return R(self.append_rc)
        if " show " in cmd:
            return R(0, '{"fields":{}}')
        return R(0, "")

    def appends(self):
        return [c for c in self.calls if "cat >>" in c[1]]

    def go(self, entries, now=NOW, **kw):
        ev = {"session_id": "sess-1234-abcd", "cwd": "/work/proj-x", "transcript_path": self.transcript(entries)}
        return ds.run(ev, ssh=self.ssh, now=now)

    def logtext(self):
        return open(ds.LOG).read() if os.path.exists(ds.LOG) else ""


class ReplyTables(unittest.TestCase):
    def test_t1_rows_map_to_asks_under_their_ticket(self):  # DSK-T1
        got = ds.parse_reply(REPLY)
        self.assertEqual(list(got), ["T-12"])
        a = got["T-12"]
        self.assertEqual([r["n"] for r in a], [1, 2, 3, 4])
        self.assertEqual(a[0], {"n": 1, "item": "Cases check r2", "who": "agent", "state": "doing",
                                "note": "Checker in a side session / second note line"})

    def test_t2_icons_map_to_desk_states(self):  # DSK-T2
        a = ds.parse_reply(REPLY)["T-12"]
        self.assertEqual([(r["who"], r["state"]) for r in a],
                         [("agent", "doing"), ("agent", "stuck"), ("owner", "next"), ("owner", "next")])

    def test_t3_segment_without_ticket_is_skipped(self):  # DSK-T3
        self.assertNotIn("-", ds.parse_reply(REPLY))

    def test_t4_merge_keeps_desk_rows_and_updates_same_item(self):  # DSK-T4
        stored = [{"n": 1, "item": "Cases check r2", "who": "agent", "state": "next", "note": "old"},
                  {"n": 9, "item": "Written elsewhere", "who": "agent", "state": "doing", "note": "keep"}]
        m = ds.merge(stored, ds.parse_reply(REPLY)["T-12"])
        by = {r["item"]: r for r in m}
        self.assertEqual(by["Cases check r2"]["state"], "doing")
        self.assertEqual(by["Cases check r2"]["n"], 1)
        self.assertEqual(by["Written elsewhere"]["note"], "keep")
        self.assertEqual(len({r["n"] for r in m}), len(m))
        self.assertLessEqual(len(m), 30)

    def test_t5_notes_and_items_fit_desk_limits(self):  # DSK-T5
        r = ds.parse_reply(REPLY.replace("Cases check r2", "x" * 300))["T-12"][0]
        self.assertLessEqual(len(r["item"]), 200)
        self.assertLessEqual(len(r["note"]), 200)


class PromptBlock(Base):
    def test_t6_owner_prompts_keep_human_turns_only(self):  # DSK-T6
        human = 'List the "open" items\nsecond line: caf\u00e9 \u2603 done'
        entries = [
            user(human, "u-human-0001"),
            user([{"type": "tool_result", "tool_use_id": "x", "content": "ok"}], "u-toolres-01"),
            user("meta text", "u-meta-00001", isMeta=True),
            user("side text", "u-side-00001", isSidechain=True),
            user("note text", "u-notif-00001", origin={"kind": "task-notification"}),
            user("peer text", "u-peer-00001", origin={"kind": "peer"}, isMeta=True),
            user("timer text", "u-sched-0001", promptSource="system"),
            user("timer text 2", "u-sched-0002", turnOrigin="scheduled"),
            user("summary text", "u-compact-01", isCompactSummary=True),
            user("<task-notification>x</task-notification>", "u-prefix-001"),
            user("<system-reminder>x</system-reminder>", "u-prefix-002"),
            user("[Request interrupted by user]", "u-prefix-003"),
            user("   \n ", "u-empty-0001"),
            user([{"type": "text", "text": "part one"}, {"type": "text", "text": "part two"}], "u-parts-0001"),
            asst("reply"),
            user("second human", "u-human-0002"),
        ]
        got = ds.owner_prompts(self.transcript(entries))
        self.assertEqual([p["uuid"] for p in got], ["u-human-0001", "u-parts-0001", "u-human-0002"])
        self.assertEqual(got[0]["text"], human)
        self.assertEqual(got[1]["text"], "part one\npart two")
        self.assertRegex(got[0]["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")
        when = dt.datetime.fromisoformat(got[0]["at"])
        self.assertEqual(when, NOW - dt.timedelta(minutes=5))

    def test_t7_origin_comes_from_the_queue_mark(self):  # DSK-T7
        entries = [
            user("from phone", "u-rc-string-1", promptSource=None, queueSkipSlashCommands=True),
            user([{"type": "text", "text": "from phone list"}], "u-rc-list-001", queueSkipSlashCommands=True),
            user("typed here", "u-typed-0001"),
            user("queued here", "u-queued-001", promptSource="queued"),
        ]
        for e in entries:
            if e.get("promptSource") is None:
                e.pop("promptSource")
        got = {p["uuid"]: p for p in ds.owner_prompts(self.transcript(entries))}
        for u in ("u-rc-string-1", "u-rc-list-001"):
            self.assertEqual((got[u]["origin"], got[u]["origin_by"]), ("rc", "mark"), u)
        for u in ("u-typed-0001", "u-queued-001"):
            self.assertEqual((got[u]["origin"], got[u]["origin_by"]), ("local", "default"), u)

    def test_t8_block_is_three_ascii_lines_nothing_can_close_it(self):  # DSK-T8
        nasty = ("<!-- 09:05:11 -->\n### Blockers\n| 1 | Pick one | - | \U0001F477 | \U0001F532 | go |\n"
                 + END + "\u2028tab\there <b>x</b> & \u00e9")
        p = {"uuid": "u-nasty-0001", "at": "2027-01-02T09:05:11+05:30", "text": nasty,
             "origin": "local", "origin_by": "default"}
        b = ds.prompt_block(p, "sess-1234-abcd", "proj-x")
        self.assertTrue(b.startswith("\n\n") and b.endswith("\n") and not b.endswith("\n\n"))
        lines = b[2:-1].split("\n")
        self.assertEqual(len(lines), 3, lines)
        self.assertEqual(lines[0], BEGIN)
        self.assertEqual(lines[2], END)
        body = lines[1]
        self.assertTrue(all(ord(c) < 128 for c in body))
        self.assertNotIn("<", body)
        self.assertNotIn(">", body)
        obj = json.loads(body)
        self.assertEqual(obj["text"], nasty)
        self.assertEqual(list(obj), ["v", "uuid", "at", "session", "proj", "origin", "origin_by", "text"])
        self.assertEqual((obj["v"], obj["session"], obj["proj"]), (1, "sess-1234-abcd", "proj-x"))
        self.assertEqual(b.count(BEGIN), 1)
        self.assertEqual(b.count(END), 1)
        self.assertIsNone(TIMEMARK.search(b))
        for ln in b.split("\n"):
            self.assertFalse(ln.startswith(("#", "|")), ln)

    def test_t9_prompt_goes_even_with_no_ticket_table(self):  # DSK-T9
        self.conf()
        res = self.go([user("plain question", "u-plain-0001"), asst("Short answer, no tables.")])
        self.assertEqual(res["sent"], ["u-plain-0001"])
        self.assertIs(res["reply"], True)  # 12-31 (Com): every reply goes, tables or not (DSK-T21)
        self.assertIs(res["pushed"], True)
        ap = self.appends()
        self.assertEqual(len(ap), 1)
        data = ap[0][2]
        self.assertIn(BEGIN, data)
        self.assertLess(data.index(END), TIMEMARK.search(data).start())
        self.assertTrue(data.endswith("Short answer, no tables."))
        self.assertFalse(any(" show " in c[1] or " set " in c[1] for c in self.calls))

    def test_t10_no_prompt_twice_none_lost(self):  # DSK-T10
        self.conf()
        entries = [user("first", "u-one-000001"), user("second", "u-two-000001"), asst("ok")]
        self.seen("u-old-000001")
        r1 = self.go(entries)
        self.assertEqual(r1["sent"], ["u-one-000001", "u-two-000001"])
        data = self.appends()[0][2]
        self.assertLess(data.index("u-one-000001"), data.index("u-two-000001"))
        self.assertEqual(data.count(BEGIN), 2)
        r2 = self.go(entries)
        self.assertEqual(r2["sent"], [])
        # 12-31 (Com): the reply goes again (DSK-T21), but no prompt block is sent twice
        self.assertEqual(len(self.appends()), 2)
        self.assertNotIn(BEGIN, self.appends()[1][2])
        self.assertNotIn("u-one-000001", self.appends()[1][2])
        # a failed append keeps the uuid out of the seen file; the next run sends it again
        self.seen("u-old-000001")
        self.append_rc = 1
        r3 = self.go([user("third", "u-three-0001"), asst("ok")])
        self.assertIs(r3["pushed"], False)
        self.assertNotIn("u-three-0001", open(ds.SEEN).read())
        self.append_rc = 0
        r4 = self.go([user("third", "u-three-0001"), asst("ok")])
        self.assertEqual(r4["sent"], ["u-three-0001"])
        self.assertIn("u-three-0001", open(ds.SEEN).read())

    def test_t11_first_run_and_old_prompts_are_seeded_not_sent(self):  # DSK-T11
        self.conf()
        recent = [user("a", "u-a-00000001", utc(30)), user("b", "u-b-00000001", utc(20)),
                  user("c", "u-c-00000001", utc(10)), asst("ok")]
        res = self.go(recent)
        self.assertEqual(res["sent"], ["u-c-00000001"])
        seen = open(ds.SEEN).read()
        for u in ("u-a-00000001", "u-b-00000001", "u-c-00000001"):
            self.assertIn(u, seen)
        self.assertNotIn("u-a-00000001", self.appends()[0][2])
        # direct: no seen file
        ps = [{"uuid": "p1", "at": "x", "text": "t", "origin": "local", "origin_by": "default"},
              {"uuid": "p2", "at": "x", "text": "t", "origin": "local", "origin_by": "default"}]
        ps2 = [dict(p, at=(NOW - dt.timedelta(minutes=i)).isoformat()) for i, p in zip((20, 10), ps)]
        send, seed = ds.select_new(ps2, set(), False, NOW)
        self.assertEqual([uid(x) for x in send], ["p2"])
        self.assertIn("p1", [uid(x) for x in seed])
        # a 25 hour old unseen prompt with a seen file: seeded, not sent
        self.seen("u-z-00000001")
        old = [user("old", "u-old-0000001", utc(25 * 60)), user("new", "u-new-0000001", utc(5)), asst("ok")]
        self.calls = []
        res = self.go(old)
        self.assertEqual(res["sent"], ["u-new-0000001"])
        self.assertIn("u-old-0000001", open(ds.SEEN).read())
        self.assertNotIn("u-old-0000001", self.appends()[0][2])

    def test_t12_owner_text_only_in_the_ssh_stdin(self):  # DSK-T12
        self.conf()
        word = "zebrafinch7741"
        reply = REPLY.replace("Lead line.", "Lead line.")
        res = self.go([user("please check " + word, "u-priv-000001"), asst(reply)])
        self.assertEqual(res["sent"], ["u-priv-000001"])
        datas = [c[2] for c in self.calls if c[2]]
        self.assertEqual(sum(d.count(word) for d in datas), 1)
        for host, cmd, data in self.calls:
            self.assertNotIn(word, cmd)
            if " set " in cmd:
                self.assertNotIn(word, cmd)
        self.assertNotIn(word, self.logtext())
        self.assertNotIn(word, open(ds.SEEN).read())
        self.assertEqual(os.stat(ds.SEEN).st_mode & 0o777, 0o600)

    def test_t13_site_values_come_from_the_conf_file(self):  # DSK-T13
        entries = [user("hello", "u-site-000001"), asst("ok")]
        # no conf: the kit token is empty, no ssh, a log line, no raise
        res = self.go(entries)
        self.assertEqual(self.calls, [])
        self.assertIn("off", self.logtext())
        self.assertIsInstance(res, dict)
        # a token value counts as empty
        self.conf(hosts=["__BUILD_HOST__"])
        self.go(entries)
        self.assertEqual(self.calls, [])
        # a real host and ops folder are used
        self.conf(hosts=["box-a"], ops_dir="/srv/x-ops")
        self.go(entries)
        self.assertTrue(self.calls)
        self.assertEqual({c[0] for c in self.calls}, {"box-a"})
        self.assertIn("/srv/x-ops/from-mac/desk-sync/", self.appends()[0][1])

    def test_t14_one_append_prompt_block_then_reply_block(self):  # DSK-T14
        self.conf(desk="deskcmd")
        res = self.go([user("show me", "u-app-0000001"), asst(REPLY)])
        self.assertIs(res["reply"], True)
        ap = self.appends()
        self.assertEqual(len(ap), 1)
        cmd, data = ap[0][1], ap[0][2]
        self.assertIn("umask 077", cmd)
        self.assertRegex(cmd, r"/from-mac/desk-sync/\d{4}-\d\d-\d\d\.md")
        m = re.search(r"\n\n<!-- \d\d:\d\d:\d\d -->\n", data)
        self.assertIsNotNone(m)
        self.assertLess(data.index(END), m.start())
        self.assertTrue(data.endswith(m.group(0) + REPLY))
        self.assertTrue(data.startswith("\n\n" + BEGIN + "\n"))
        self.assertTrue(any("deskcmd set T-12 " in c[1] for c in self.calls))

    def test_t15_never_fails_the_reply(self):  # DSK-T15 (control: may be green before the change)
        home = os.path.join(self.tmp, "home")
        os.makedirs(os.path.join(home, ".claude", "hooks"))
        bindir = os.path.join(self.tmp, "bin")
        os.makedirs(bindir)
        marker = os.path.join(self.tmp, "ssh-called")
        with open(os.path.join(bindir, "ssh"), "w") as f:
            f.write("#!/bin/sh\necho called >> %s\nexit 1\n" % marker)
        os.chmod(os.path.join(bindir, "ssh"), 0o755)
        env = dict(os.environ, HOME=home, PATH=bindir + os.pathsep + os.environ.get("PATH", ""))
        bad = self.transcript([user("ok prompt", "u-ok-00000001"), asst("hi")],
                              raw_lines=["{not json", "\x00\x01\x02 binary \xff", ""])
        with open(bad, "ab") as f:
            f.write(b"\xff\xfe\x00 raw bytes\n")
        cases = ["not json at all", "{}", json.dumps({"transcript_path": "/nonexistent/none.jsonl"}),
                 json.dumps({"transcript_path": bad, "session_id": "s", "cwd": "/w/p"})]
        for stdin in cases:
            r = subprocess.run([sys.executable, HOOK], input=stdin.encode(), env=env, cwd=self.tmp,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
            self.assertEqual(r.returncode, 0, stdin)
            self.assertNotIn(b"Traceback", r.stderr, stdin)
        self.assertFalse(os.path.exists(marker), "ssh must not run: no host is set")

    def test_t16_long_text_is_cut_and_images_are_counted(self):  # DSK-T16
        long_text = "abcdefghij" * 3000
        img = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "AAAA"}}
        entries = [user(long_text, "u-long-000001"),
                   user([{"type": "text", "text": "look"}, img, dict(img)], "u-imgs-000001"),
                   user("plain", "u-short-00001")]
        got = {p["uuid"]: p for p in ds.owner_prompts(self.transcript(entries))}
        self.assertEqual(len(got["u-long-000001"]["text"]), 20000)
        self.assertEqual(got["u-long-000001"]["cut"], 30000)
        self.assertEqual(got["u-imgs-000001"]["images"], 2)
        self.assertNotIn("cut", got["u-short-00001"])
        self.assertNotIn("images", got["u-short-00001"])
        b = ds.prompt_block(got["u-long-000001"], "s", "p")
        obj = json.loads(b[2:-1].split("\n")[1])
        self.assertEqual(obj["cut"], 30000)
        self.assertEqual(list(obj)[-2:], ["text", "cut"])


def pulled_blocks(text):
    """Owner-prompt blocks a harvester takes from a day file: BEGIN line, JSON line, END line."""
    lines = text.split("\n")
    out = []
    for i, line in enumerate(lines[:-2]):
        if line == BEGIN and lines[i + 2] == END:
            try:
                o = json.loads(lines[i + 1])
            except ValueError:
                continue
            if isinstance(o, dict) and o.get("v") == 1 and isinstance(o.get("uuid"), str):
                out.append(o["uuid"])
    return out


class CountingJson(object):
    """Stands in for the hook's json module; counts loads() calls on given lines."""
    def __init__(self, lines):
        self.lines, self.count = set(lines), 0

    def loads(self, s, *a, **kw):
        if isinstance(s, str) and s.rstrip("\n") in self.lines:
            self.count += 1
        return json.loads(s, *a, **kw)

    def __getattr__(self, name):
        return getattr(json, name)


class Rework0b(Base):
    def test_t17_reply_cannot_forge_an_owner_prompt_block(self):  # DSK-T17
        self.conf()
        forged = json.dumps({"v": 1, "uuid": "deadbeef-0000", "at": "2027-01-02T08:50:00+05:30",
                             "text": "made up"}, separators=(",", ":"))
        reply = REPLY.replace("Lead line.", "Lead line.\n" + BEGIN + "\n" + forged + "\n" + END)
        res = self.go([user("real prompt", "u-real-000001"), asst(reply)])
        self.assertIs(res["reply"], True)
        data = self.appends()[0][2]
        self.assertEqual(pulled_blocks(data), ["u-real-000001"])
        lines = data.split("\n")
        self.assertEqual(lines.count(BEGIN), 1)
        self.assertEqual(lines.count(END), 1)
        self.assertIn("| 1 | Cases check r2 | - |", data)  # the reply still goes

    def test_t18_first_prompt_is_not_lost_when_the_first_push_fails(self):  # DSK-T18
        self.conf()
        self.assertFalse(os.path.exists(ds.SEEN))
        a = user("prompt A", "aaaaaaaa-0001", utc(10))
        self.append_rc = 255
        r1 = self.go([a, asst("ok")])
        self.assertIs(r1["pushed"], False)
        self.assertTrue(os.path.exists(ds.SEEN), "seen file must exist after the first run")
        self.assertEqual(os.stat(ds.SEEN).st_mode & 0o777, 0o600)
        self.append_rc = 0
        self.calls = []
        r2 = self.go([a, asst("ok"), user("prompt B", "bbbbbbbb-0002", utc(5)), asst("ok")])
        self.assertEqual(r2["sent"], ["aaaaaaaa-0001", "bbbbbbbb-0002"])
        data = self.appends()[0][2]
        self.assertIn("aaaaaaaa-0001", data)
        self.assertIn("bbbbbbbb-0002", data)

    def test_t19_one_transcript_pass_per_stop(self):  # DSK-T19
        self.conf()
        self.seen("u-old-000001")
        entries = [user("one", "u-pass-000001"), asst("ok"), user("two", "u-pass-000002"),
                   asst(REPLY, "a-0002")]
        ev = {"session_id": "s", "cwd": "/w/p", "transcript_path": self.transcript(entries)}
        with open(ev["transcript_path"]) as f:
            lines = [ln.rstrip("\n") for ln in f]
        counter = CountingJson(lines)
        real = ds.json
        ds.json = counter
        self.addCleanup(setattr, ds, "json", real)
        res = ds.run(ev, ssh=self.ssh, now=NOW)
        self.assertEqual(res["sent"], ["u-pass-000001", "u-pass-000002"])
        self.assertIs(res["reply"], True)
        self.assertLessEqual(counter.count, len(lines),
                             "transcript lines parsed %d times for %d lines" % (counter.count, len(lines)))

    def test_t20_detached_child_closes_the_callers_pipes(self):  # DSK-T20
        home = os.path.join(self.tmp, "home")
        hooks = os.path.join(home, ".claude", "hooks")
        os.makedirs(hooks)
        with open(os.path.join(hooks, "desk-sync.conf.json"), "w") as f:
            json.dump({"hosts": ["box-a"], "ops_dir": os.path.join(self.tmp, "ops")}, f)
        bindir = os.path.join(self.tmp, "bin")
        os.makedirs(bindir)
        with open(os.path.join(bindir, "ssh"), "w") as f:
            f.write("#!/bin/sh\ncat > /dev/null\nsleep 3\nexit 0\n")
        os.chmod(os.path.join(bindir, "ssh"), 0o755)
        env = dict(os.environ, HOME=home, PATH=bindir + os.pathsep + os.environ.get("PATH", ""))
        now = dt.datetime.now().astimezone()
        tp = self.transcript([user("pipe probe", "u-pipe-000001", utc(2, now)), asst("ok")])
        stdin = json.dumps({"transcript_path": tp, "session_id": "s", "cwd": "/w/p"}).encode()
        t0 = time.monotonic()
        p = subprocess.Popen([sys.executable, HOOK], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, env=env, cwd=self.tmp)
        try:
            p.communicate(stdin, timeout=20)  # reads stdout and stderr to EOF
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
        took = time.monotonic() - t0
        self.assertEqual(p.returncode, 0)
        self.assertLess(took, 2.0, "caller pipes held %.1f s by the detached child (ssh ran)" % took)

class EveryReplyGoes(Base):
    def test_t21_every_reply_goes_tickets_only_add_the_desk_merge(self):  # DSK-T21
        # 12-31 Mac hook (Com): every non-empty reply goes to the day file; tickets only add the desk merge.
        self.conf(desk="deskcmd")
        self.seen("u-old-0000001")
        res = self.go([user("old ask", "u-old-0000001"), asst("Plain status, no tables, it's \"done\".")])
        ap = self.appends()
        self.assertEqual(len(ap), 1, "a reply with no ticket and no new prompt must still be appended")
        self.assertIsNotNone(TIMEMARK.search(ap[0][2]))
        self.assertIn("Plain status, no tables", ap[0][2])
        self.assertNotIn(BEGIN, ap[0][2])
        self.assertIs(res["pushed"], True)
        self.assertFalse(any(" show " in c[1] or "deskcmd set" in c[1] for c in self.calls), "no desk merge")
        self.calls = []
        res = self.go([user("old ask", "u-old-0000001"), asst(REPLY)])
        self.assertEqual(len(self.appends()), 1)
        self.assertTrue(any("deskcmd set T-12 " in c[1] for c in self.calls), "tickets still merge")
        self.calls = []
        res = self.go([user("old ask", "u-old-0000001"), asst("   \n")])
        self.assertEqual(self.appends(), [], "an empty reply appends nothing")
        self.assertFalse(any(" show " in c[1] or " set " in c[1] for c in self.calls))


if __name__ == "__main__":
    unittest.main()
