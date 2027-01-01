"""Tests for bin/hooks-wire.py (SET-T28, T50) on a temp settings file that holds an Agent guard group."""
import copy
import glob
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get("HOOKS_WIRE_BIN") or os.path.join(HERE, "..", "bin", "hooks-wire.py")
CMD = 'python3 "$HOME/.claude/hooks/reply-check.py"'

ORIGINAL = {
    "permissions": {"allow": ["Bash(ls:*)"]},
    "autoMode": {"soft_deny": ["example rule"]},
    "hooks": {
        "PreToolUse": [
            {"matcher": "Agent",
             "hooks": [{"type": "command", "command": "python3 guard.py", "timeout": 5}]}
        ],
        "UserPromptSubmit": [],
        "Stop": [],
    },
}


class WireBase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="hw-test-")
        self.path = os.path.join(self.dir, "settings.json")
        self.write(ORIGINAL)

    def write(self, obj):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=2)

    def load(self):
        with open(self.path, encoding="utf-8") as f:
            return json.load(f)

    def raw(self):
        with open(self.path, "rb") as f:
            return f.read()

    def wire(self, *args, path=None):
        p = subprocess.run([sys.executable, BIN, path or self.path] + list(args),
                           capture_output=True, text=True, timeout=30)
        return p.returncode, p.stdout.strip(), p.stderr

    def baks(self):
        return glob.glob(self.path + ".bak-*")


class TestHooksWire(WireBase):
    def test_SET_T28_stop_gains_one_group_agent_guard_unchanged(self):
        rc, out, err = self.wire("Stop", CMD, "--timeout", "10", "--key", "reply-check.py")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out, "added")
        s = self.load()
        self.assertEqual(s["hooks"]["PreToolUse"], ORIGINAL["hooks"]["PreToolUse"])
        self.assertEqual(s["hooks"]["UserPromptSubmit"], [])
        self.assertEqual(s["permissions"], ORIGINAL["permissions"])
        self.assertEqual(s["autoMode"], ORIGINAL["autoMode"])
        self.assertEqual(s["hooks"]["Stop"],
                         [{"hooks": [{"type": "command", "command": CMD, "timeout": 10}]}])

    def test_SET_T28_second_run_is_no_change(self):
        self.wire("Stop", CMD, "--timeout", "10", "--key", "reply-check.py")
        before = self.raw()
        nbak = len(self.baks())
        rc, out, err = self.wire("Stop", CMD, "--timeout", "10", "--key", "reply-check.py")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out, "present")
        self.assertEqual(self.raw(), before)
        self.assertEqual(len(self.baks()), nbak, "a no-change run must not write a backup")

    def test_SET_T28_remove_restores_original_content(self):
        self.wire("Stop", CMD, "--timeout", "10", "--key", "reply-check.py")
        rc, out, err = self.wire("Stop", CMD, "--key", "reply-check.py", "--remove")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out, "removed")
        self.assertEqual(self.load(), ORIGINAL)

    def test_SET_T28_remove_takes_only_matching_groups(self):
        other = {"hooks": [{"type": "command", "command": "python3 desk-sync.py", "timeout": 20}]}
        s = copy.deepcopy(ORIGINAL)
        s["hooks"]["Stop"] = [other]
        self.write(s)
        self.wire("Stop", CMD, "--key", "reply-check.py")
        got = self.load()["hooks"]["Stop"]
        self.assertEqual(len(got), 2)
        self.assertEqual(got[0], other, "existing group must stay first and unchanged")
        self.assertIn("reply-check.py", got[1]["hooks"][0]["command"], "new group goes at the end")
        self.wire("Stop", CMD, "--key", "reply-check.py", "--remove")
        self.assertEqual(self.load()["hooks"]["Stop"], [other])

    def test_SET_T28_key_defaults_to_the_command(self):
        rc, out, err = self.wire("Stop", "python3 x.py")
        self.assertEqual((rc, out), (0, "added"), err)
        rc, out, err = self.wire("Stop", "python3 x.py")
        self.assertEqual((rc, out), (0, "present"), err)

    def test_SET_T28_default_timeout_is_written(self):
        self.wire("Stop", "python3 x.py")
        h = self.load()["hooks"]["Stop"][0]["hooks"][0]
        self.assertEqual(h["type"], "command")
        self.assertIsInstance(h.get("timeout"), int)

    def test_SET_T28_event_missing_is_created(self):
        self.wire("SessionStart", "python3 y.py")
        self.assertEqual(len(self.load()["hooks"]["SessionStart"]), 1)

    def test_SET_T28_backup_is_made_before_write(self):
        self.wire("Stop", CMD, "--key", "reply-check.py")
        baks = self.baks()
        self.assertEqual(len(baks), 1, baks)
        with open(baks[0], encoding="utf-8") as f:
            self.assertEqual(json.load(f), ORIGINAL)
        left = [n for n in os.listdir(self.dir) if not n.startswith("settings.json")]
        self.assertEqual(left, [], "temp files left behind: %s" % left)

    def test_SET_T28_missing_file_exits_2_no_write(self):
        missing = os.path.join(self.dir, "nope.json")
        rc, out, err = self.wire("Stop", CMD, path=missing)
        self.assertEqual(rc, 2)
        self.assertNotIn("can't open file", err, "tool missing, not a tool refusal")
        self.assertFalse(os.path.exists(missing))

    def test_SET_T28_bad_json_exits_2_no_write(self):
        with open(self.path, "w") as f:
            f.write("{ not json")
        rc, out, err = self.wire("Stop", CMD)
        self.assertEqual(rc, 2)
        self.assertNotIn("can't open file", err, "tool missing, not a tool refusal")
        with open(self.path) as f:
            self.assertEqual(f.read(), "{ not json")
        self.assertEqual(self.baks(), [])

    def test_SET_T28_output_is_indent_2_json(self):
        self.wire("Stop", CMD, "--key", "reply-check.py")
        text = self.raw().decode("utf-8")
        self.assertIn('\n  "hooks": {', text)
        json.loads(text)


# SET-T50: add then --remove in one process with a frozen clock (same second, same pid).
FROZEN_RUN = r"""
import importlib.util, io, contextlib, sys, time
bin_path, settings, cmd = sys.argv[1], sys.argv[2], sys.argv[3]
time.time = lambda: 1700000000.0
time.time_ns = lambda: 1700000000000000000
spec = importlib.util.spec_from_file_location("hooks_wire", bin_path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
out = []
for extra in ([], ["--remove"]):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = mod.main([settings, "Stop", cmd, "--key", "reply-check.py"] + extra)
    out.append("%s:%s" % (rc, buf.getvalue().strip()))
print(" ".join(out))
"""


class TestBackupName(WireBase):
    def test_SET_T50_two_writes_in_one_second_keep_two_backups(self):
        before = self.raw()
        p = subprocess.run([sys.executable, "-c", FROZEN_RUN, BIN, self.path, CMD],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(p.stdout.strip(), "0:added 0:removed", p.stderr)
        baks = self.baks()
        self.assertEqual(len(baks), 2, "one backup overwrote the other: %s" % baks)
        blobs = []
        for b in baks:
            with open(b, "rb") as f:
                blobs.append(f.read())
        self.assertIn(before, blobs, "no backup holds the pre-add file")
        post_add = [b for b in blobs if b != before]
        self.assertEqual(len(post_add), 1)
        self.assertIn(b"reply-check.py", post_add[0], "second backup must hold the post-add file")


if __name__ == "__main__":
    unittest.main(verbosity=2)
