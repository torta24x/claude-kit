"""Tests for bin/rules-diet.py (SET-T11, T12, T14, T15, T27, T32, T33, T38, T44, T45, T49).
Made-up rules file in fixtures/rules-diet/. Every run uses a temp folder, a fixed clock and fake sync and relay scripts."""
import calendar
import copy
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get("RULES_DIET_BIN") or os.path.join(HERE, "..", "bin", "rules-diet.py")
FIX = os.path.join(HERE, "fixtures", "rules-diet")
DAY = "2027-01-01"
E0 = calendar.timegm((2027, 1, 1, 0, 0, 0))
DAYS = 86400


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def iso(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rd(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def rj(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def wr(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class Base(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp(prefix="rd-test-")
        self.F = os.path.join(self.w, "rules.md")
        self.O = os.path.join(self.w, "ops.json")
        self.A = os.path.join(self.w, "anchors.txt")
        self.LOG = os.path.join(self.w, "rulings-log.md")
        self.S = os.path.join(self.w, "state")
        self.ROW = os.path.join(self.w, "row.json")
        shutil.copy(os.path.join(FIX, "rules.md"), self.F)
        shutil.copy(os.path.join(FIX, "ops.json"), self.O)
        shutil.copy(os.path.join(FIX, "anchors.txt"), self.A)
        wr(self.LOG, "# Rulings log\n\n")
        self.orig = rd(self.F)
        self.orig_log = rd(self.LOG)
        self.lines = self.orig.split("\n")[:-1]
        # fake relay and sync commands
        self.relay_log = os.path.join(self.w, "relay.calls")
        self.sync_log = os.path.join(self.w, "sync.calls")
        self.relay = os.path.join(self.w, "fake-relay.sh")
        self.sync = os.path.join(self.w, "fake-sync.sh")
        wr(self.relay, '#!/bin/bash\necho "$@" >> "%s"\n' % self.relay_log)
        wr(self.sync, '#!/bin/bash\necho sync >> "%s"\n' % self.sync_log)
        for p in (self.relay, self.sync):
            os.chmod(p, os.stat(p).st_mode | stat.S_IXUSR)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("RULES_DIET")}
        self.env.update({"HOME": self.w, "RULES_DIET_RELAY": self.relay, "RULES_DIET_SYNC": self.sync,
                         "RULES_DIET_SESSIONS": "sessA sessB"})

    # helpers
    def run_tool(self, *args):
        p = subprocess.run([sys.executable, BIN] + [str(a) for a in args], capture_output=True, text=True,
                           env=self.env, timeout=60, cwd=self.w)
        return p.returncode, p.stdout, p.stderr

    def ops(self):
        return rj(self.O)

    def set_ops(self, ops):
        with open(self.O, "w", encoding="utf-8") as f:
            json.dump(ops, f, indent=2)

    def op(self, i, kind, line_no=None, **kw):
        d = {"id": "R-%03d" % i, "op": kind, "group": "g", "why": "test"}
        if line_no is not None:
            d["sha"] = sha(self.lines[line_no - 1])
            d["head"] = self.lines[line_no - 1][:60]
        d.update(kw)
        return d

    def calls(self, path):
        return rd(path).splitlines() if os.path.exists(path) else []

    def apply_cmd(self, state=True):
        a = ["apply", "--ops", self.O, "--file", self.F, "--log", self.LOG, "--anchors", self.A, "--date", DAY]
        if state:
            a += ["--state-dir", self.S]
        return self.run_tool(*a)

    def post(self, at=E0):
        return self.run_tool("post", "--state-dir", self.S, "--at", iso(at), "--page", "https://example.com/p",
                             "--ops", self.O, "--file", self.F)

    def tick(self, now, row=True):
        a = ["tick", "--state-dir", self.S, "--ops", self.O, "--file", self.F, "--log", self.LOG,
             "--anchors", self.A, "--now", now, "--date", DAY]
        if row:
            a += ["--row", self.ROW]
        return self.run_tool(*a)

    def first_word(self, out):
        w = out.split()
        return w[0] if w else ""

    def stamp(self, obj, at):
        return self.run_tool("stamp", "--state-dir", self.S, "--object", obj, "--at", iso(at))


class TestApply(Base):
    def test_SET_T11_apply_loses_no_line_and_logs_each_move(self):
        self.assertTrue(os.path.exists(BIN), "tool missing: " + BIN)
        rc, out, err = self.apply_cmd()
        self.assertEqual(rc, 0, out + err)
        new = rd(self.F)
        log = rd(self.LOG)
        lost = [l for l in self.lines if l.strip() and l not in new.split("\n") and l not in log.split("\n")]
        self.assertEqual(lost, [], "lost lines")
        self.assertNotIn(self.lines[12], new.split("\n"))  # Hotel dropped
        self.assertIn(self.lines[12] + "\n", log)
        self.assertIn("## R-001 (moved %s, group old)\n%s\n\n" % (DAY, self.lines[12]), log)
        self.assertIn("## R-002 (moved %s, group long)\n%s\n\n" % (DAY, self.lines[4]), log)
        self.assertIn("- Charlie: one old incident; no action today (log R-002).", new)
        self.assertNotIn(self.lines[4], new.split("\n"))
        self.assertIn("- Echo2: always show the red test first.", new)
        nl = new.split("\n")
        self.assertEqual(nl[nl.index(self.lines[6]) + 1], "- Echo2: always show the red test first.")

    def test_SET_T11_backups_and_state_are_written(self):
        rc, out, err = self.apply_cmd()
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(rd(self.F + ".pre-diet-" + DAY), self.orig)
        self.assertEqual(rd(self.LOG + ".pre-diet-" + DAY), self.orig_log)
        st = rj(os.path.join(self.S, "applied.json"))
        txt = json.dumps(st)
        self.assertIn("applied_sha", st)
        self.assertEqual(st["applied_sha"], hashlib.sha256(rd(self.F).encode("utf-8")).hexdigest())
        for i in ("R-001", "R-002", "R-003", "R-004"):
            self.assertIn(i, txt)

    def test_SET_T11_build_writes_result_and_log_part_only(self):
        new_p, frag_p = os.path.join(self.w, "NEW.md"), os.path.join(self.w, "FRAG.md")
        rc, out, err = self.run_tool("build", "--ops", self.O, "--file", self.F, "--out", new_p,
                                     "--log-out", frag_p, "--date", DAY)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(rd(self.F), self.orig, "build must not touch the file")
        self.assertIn("## R-001", rd(frag_p))
        self.assertNotIn(self.lines[12], rd(new_p).split("\n"))
        rc, out, err = self.apply_cmd()
        self.assertEqual(rd(self.F), rd(new_p), "apply result must equal build result")

    def test_SET_T11_diff_json_lists_every_op_with_bytes(self):
        jp = os.path.join(self.w, "diff.json")
        rc, out, err = self.run_tool("diff", "--ops", self.O, "--file", self.F, "--json", jp)
        self.assertEqual(rc, 0, out + err)
        j = rj(jp)
        rows = None
        stack = [j]
        while stack:
            x = stack.pop()
            if isinstance(x, list) and x and all(isinstance(e, dict) and "id" in e for e in x):
                rows = x
            elif isinstance(x, dict):
                stack.extend(x.values())
        self.assertIsNotNone(rows, "no list of per-op dicts in diff json")
        self.assertEqual([r["id"] for r in rows], ["R-001", "R-002", "R-003", "R-004"])
        for r in rows:
            for k in ("group", "op", "state", "old", "new"):
                self.assertIn(k, r)
            self.assertEqual(r["state"], "match")
        keys = json.dumps(j)
        self.assertRegex(keys, r'"[a-z_]*before[a-z_]*"')
        self.assertRegex(keys, r'"[a-z_]*after[a-z_]*"')


class TestAnchors(Base):
    def test_SET_T12_anchors_hold_after_apply(self):
        rc, out, err = self.apply_cmd()
        self.assertEqual(rc, 0, out + err)
        new = rd(self.F)
        for phrase in ("Alpha: run the checks", "Ask first: what auto mode blocks", "Echo: never skip the review"):
            self.assertIn(phrase, new)
        for keep in (self.lines[2], self.lines[9], self.lines[25], self.lines[26], self.lines[27]):
            self.assertIn(keep, new.split("\n"))

    def test_SET_T12_shortening_a_byte_same_line_is_refused_and_writes_nothing(self):
        ops = self.ops() + [self.op(5, "shorten", 10, new="- Foxtrot: use the script (log R-005).")]
        self.set_ops(ops)
        rc, out, err = self.apply_cmd()
        self.assertEqual(rc, 3, out + err)
        self.assertEqual(rd(self.F), self.orig)
        self.assertFalse(os.path.exists(self.F + ".pre-diet-" + DAY), "no backup when a check fails")
        self.assertEqual(rd(self.LOG), self.orig_log)

    def test_SET_T12_shortening_the_first_byte_same_rule_is_refused(self):
        self.set_ops(self.ops() + [self.op(5, "shorten", 3, new="- Alpha: run checks (log R-005).")])
        rc, out, err = self.apply_cmd()
        self.assertEqual(rc, 3, out + err)
        self.assertEqual(rd(self.F), self.orig)

    def test_SET_T12_a_dropped_anchor_phrase_is_refused(self):
        self.set_ops(self.ops() + [self.op(5, "drop", 30)])
        rc, out, err = self.apply_cmd()
        self.assertEqual(rc, 3, out + err)
        self.assertEqual(rd(self.F), self.orig)

    def test_SET_T27_dropping_the_section_heading_is_refused(self):
        self.set_ops(self.ops() + [self.op(5, "drop", 16)])
        rc, out, err = self.apply_cmd()
        self.assertEqual(rc, 3, out + err)
        self.assertEqual(rd(self.F), self.orig)
        self.assertFalse(os.path.exists(self.F + ".pre-diet-" + DAY))

    def test_SET_T27_section_still_there_after_a_good_apply(self):
        rc, out, err = self.apply_cmd()
        self.assertEqual(rc, 0, out + err)
        new = rd(self.F).split("\n")
        self.assertIn(self.lines[15], new)
        self.assertIn(self.lines[16], new)
        self.assertIn(self.lines[17], new)

    def test_SET_T27_import_lines_must_stay(self):
        self.set_ops(self.ops() + [self.op(5, "drop", 26)])
        rc, out, err = self.apply_cmd()
        self.assertEqual(rc, 3, out + err)
        self.assertEqual(rd(self.F), self.orig)


class TestHeldAndClock(Base):
    def test_SET_T14_held_file_blocks_the_apply(self):
        self.assertEqual(self.post()[0], 0)
        wr(os.path.join(self.S, "HELD"), "")
        rc, out, err = self.tick(E0 + 2 * DAYS)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.first_word(out), "held", out)
        self.assertEqual(rd(self.F), self.orig)

    def test_SET_T14_stamp_object_yes_holds(self):
        self.assertEqual(self.post()[0], 0)
        self.tick(E0 + DAYS)  # waiting-read
        self.assertEqual(self.stamp("yes", E0 + DAYS + 100)[0], 0)
        rc, out, err = self.tick(E0 + DAYS + 200)
        self.assertEqual(self.first_word(out), "held", out + err)
        self.assertEqual(rd(self.F), self.orig)
        self.assertEqual(self.calls(self.sync_log), [])

    def test_SET_T14_a_held_state_does_nothing_later(self):
        self.post()
        wr(os.path.join(self.S, "HELD"), "")
        self.tick(E0 + 2 * DAYS)
        self.stamp("no", E0 + 3 * DAYS)
        rc, out, err = self.tick(E0 + 3 * DAYS + 10)
        self.assertEqual(self.first_word(out), "held", out + err)
        self.assertEqual(rd(self.F), self.orig)

    def test_SET_T15_tick_applies_after_the_window_with_a_fresh_stamp_and_undo_restores(self):
        self.assertEqual(self.post()[0], 0)
        st = rj(os.path.join(self.S, "state.json"))
        self.assertEqual(st["state"], "posted")
        self.assertEqual(st["ops"], 4)
        self.assertEqual(st["skipped"], 0)
        self.assertEqual(st["page_url"], "https://example.com/p")
        self.assertEqual(st["old_sha"], sha(self.orig))
        rc, out, err = self.tick(E0 + DAYS - 1)
        self.assertEqual(self.first_word(out), "posted", out + err)
        rc, out, err = self.tick(E0 + DAYS + 10)
        self.assertEqual(self.first_word(out), "waiting-read", out + err)
        self.assertEqual(self.stamp("no", E0 + DAYS + 100)[0], 0)
        rc, out, err = self.tick(E0 + DAYS + 200)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.first_word(out), "applied", out + err)
        self.assertNotEqual(rd(self.F), self.orig)
        self.assertEqual(len(self.calls(self.sync_log)), 1, "sync command runs once")
        self.assertTrue(any("DIET-APPLIED" in l for l in self.calls(self.relay_log)), self.calls(self.relay_log))
        self.assertIn("## R-001", rd(self.LOG))
        row = rj(self.ROW)
        self.assertEqual(row["state"], "applied")
        for k in ("posted_at", "apply_at", "state", "page_url", "old_sha", "ops", "skipped", "object", "decided", "undo"):
            self.assertIn(k, row)
        # a later tick does nothing
        before = rd(self.F)
        rc, out, err = self.tick(E0 + 5 * DAYS)
        self.assertEqual(self.first_word(out), "applied", out + err)
        self.assertEqual(rd(self.F), before)
        self.assertEqual(len(self.calls(self.sync_log)), 1)
        # undo restores the bytes
        rc, out, err = self.run_tool("undo", "--ops", self.O, "--file", self.F, "--log", self.LOG, "--state-dir", self.S)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(rd(self.F), self.orig)
        self.assertEqual(rd(self.LOG), self.orig_log)

    def test_SET_T15_idle_without_state(self):
        rc, out, err = self.tick(E0)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.first_word(out), "idle")

    def test_SET_T33_no_stamp_means_no_apply(self):
        self.post()
        rc, out, err = self.tick(E0 + DAYS)
        self.assertEqual(self.first_word(out), "waiting-read", out + err)
        self.assertEqual(rd(self.F), self.orig)
        rc, out, err = self.tick(E0 + DAYS + 7200)
        self.assertEqual(self.first_word(out), "waiting-read", out + err)
        self.assertEqual(rd(self.F), self.orig)
        self.assertEqual(self.calls(self.sync_log), [])

    def test_SET_T33_stamp_older_than_apply_at_means_no_apply(self):
        self.post()
        self.tick(E0 + DAYS)
        self.assertEqual(self.stamp("no", E0 + 3600)[0], 0)  # read before apply_at
        rc, out, err = self.tick(E0 + DAYS + 500)
        self.assertEqual(self.first_word(out), "waiting-read", out + err)
        self.assertEqual(rd(self.F), self.orig)
        self.assertFalse(os.path.exists(self.F + ".pre-diet-" + DAY))
        self.assertEqual(self.calls(self.sync_log), [])

    def test_SET_T45_relay_once_per_session_and_not_again_inside_the_hour(self):
        blockers = os.path.join(self.w, "blockers.md")
        wr(blockers, "open blockers\n")
        self.post()
        before = sorted(os.listdir(self.w))
        rc, out, err = self.tick(E0 + DAYS)
        self.assertEqual(self.first_word(out), "waiting-read", out + err)
        calls = self.calls(self.relay_log)
        self.assertEqual(len(calls), 2, calls)
        self.assertTrue(calls[0].startswith("sessA ") and "DIET-READ" in calls[0], calls)
        self.assertTrue(calls[1].startswith("sessB ") and "DIET-READ" in calls[1], calls)
        self.tick(E0 + DAYS + 1800)
        self.assertEqual(len(self.calls(self.relay_log)), 2, "no second relay inside the hour")
        self.assertEqual(rd(blockers), "open blockers\n")
        after = sorted(os.listdir(self.w))
        new_names = [n for n in after if n not in before]
        allowed = {"row.json", "relay.calls"}
        self.assertTrue(set(new_names) <= allowed, "unexpected new files: %s" % new_names)
        self.assertEqual(rj(self.ROW)["state"], "waiting-read")
        self.assertEqual(rd(self.F), self.orig)


class TestStaleAndUndo(Base):
    def test_SET_T32_edited_line_is_skipped_and_a_new_line_is_kept(self):
        self.post()
        edited = self.lines[4] + " EDITED"
        new_lines = list(self.lines)
        new_lines[4] = edited
        wr(self.F, "\n".join(new_lines) + "\n- Added after posting.\n")
        rc, out, err = self.run_tool("check", "--ops", self.O, "--file", self.F, "--anchors", self.A)
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(out, r"(?i)matched\D*3")
        self.assertRegex(out, r"(?i)skipped\D*1")
        jp = os.path.join(self.w, "d.json")
        self.assertEqual(self.run_tool("diff", "--ops", self.O, "--file", self.F, "--json", jp)[0], 0)
        self.assertIn('"skipped"', rd(jp))
        rc, out, err = self.apply_cmd()
        self.assertEqual(rc, 0, out + err)
        self.assertIn("R-002", out + err, "the skipped op is listed")
        self.assertRegex((out + err).lower(), "skipped")
        new = rd(self.F).split("\n")
        self.assertIn(edited, new)
        self.assertIn("- Added after posting.", new)
        self.assertNotIn(self.lines[12], new)
        self.assertNotIn("## R-002", rd(self.LOG))

    def test_SET_T38_undo_after_a_later_line_keeps_that_line(self):
        rc, out, err = self.apply_cmd()
        self.assertEqual(rc, 0, out + err)
        later = "- Owner line added after the diet."
        wr(self.F, rd(self.F) + later + "\n")
        rc, out, err = self.run_tool("undo", "--ops", self.O, "--file", self.F, "--log", self.LOG, "--state-dir", self.S)
        self.assertEqual(rc, 0, out + err)
        new = rd(self.F).split("\n")
        self.assertIn(later, new, "the later line must stay")
        for old in (self.lines[4], self.lines[22], self.lines[12]):
            self.assertIn(old, new)
        self.assertNotIn("- Echo2: always show the red test first.", new)
        self.assertNotIn("- Charlie: one old incident; no action today (log R-002).", new)
        self.assertNotIn("- Lima: the table format is in the kit template (log R-003).", new)
        last_golf = max(i for i, l in enumerate(new) if l.startswith("- Golf"))
        self.assertEqual(new.index(self.lines[12]), last_golf + 1, "dropped line returns after its neighbour")
        self.assertEqual([l for l in new if l in self.lines and l.strip()].count(self.lines[0]), 1)

    def test_SET_T38_undo_with_same_bytes_is_byte_exact(self):
        self.apply_cmd()
        rc, out, err = self.run_tool("undo", "--ops", self.O, "--file", self.F, "--log", self.LOG, "--state-dir", self.S)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(rd(self.F), self.orig)


class TestCheckRefusals(Base):
    def check(self, ops):
        self.set_ops(ops)
        return self.run_tool("check", "--ops", self.O, "--file", self.F, "--anchors", self.A)

    def test_SET_T44_valid_ops_pass_with_counts(self):
        rc, out, err = self.run_tool("check", "--ops", self.O, "--file", self.F, "--anchors", self.A)
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(out, r"(?i)matched\D*4")
        self.assertRegex(out, r"(?i)skipped\D*0")

    def test_SET_T44_two_ops_on_one_sha_refused(self):
        rc, out, err = self.check([self.op(1, "drop", 13), self.op(2, "shorten", 13, new="- Hotel: short.")])
        self.assertEqual(rc, 1, out + err)
        self.assertEqual(rd(self.F), self.orig)

    def test_SET_T44_sha_on_two_lines_refused(self):
        rc, out, err = self.check([self.op(1, "drop", 11)])
        self.assertEqual(rc, 1, out + err)

    def test_SET_T44_op_on_a_blank_line_refused(self):
        rc, out, err = self.check([self.op(1, "drop", 2)])
        self.assertEqual(rc, 1, out + err)
        rc, out, err = self.check([dict(self.op(1, "drop"), sha=sha(""))])
        self.assertEqual(rc, 1, out + err)

    def test_SET_T44_multi_line_new_refused(self):
        rc, out, err = self.check([self.op(1, "shorten", 13, new="- Hotel: short.\n- Second line.")])
        self.assertEqual(rc, 1, out + err)

    def test_SET_T44_pointer_needs_an_existing_target(self):
        rc, out, err = self.check([self.op(1, "pointer", 13, new="- Hotel: see the doc (log R-001).",
                                           target=os.path.join(self.w, "no-such-file.md"))])
        self.assertEqual(rc, 1, out + err)
        target = os.path.join(self.w, "doc.md")
        wr(target, "x\n")
        rc, out, err = self.check([self.op(1, "pointer", 13, new="- Hotel: see the doc (log R-001).", target=target)])
        self.assertEqual(rc, 0, out + err)

    def test_SET_T44_same_line_twice_in_ops_not_a_stale_skip(self):
        # an op whose sha is on no line is skipped, not refused
        rc, out, err = self.check([dict(self.op(1, "drop"), sha=sha("- A line that is not in the file."))])
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(out, r"(?i)skipped\D*1")


class TestObjectHold(Base):
    """SET-T49: an object yes after apply_at holds; DIET-READ names meta/object."""

    def test_SET_T49_a_object_yes_after_apply_at_holds_and_applies_nothing(self):
        self.assertEqual(self.post()[0], 0)
        self.tick(E0 + DAYS)  # waiting-read, apply_at passed
        self.assertEqual(self.stamp("yes", E0 + DAYS + 100)[0], 0)  # read_at >= apply_at
        rc, out, err = self.tick(E0 + DAYS + 200)
        self.assertEqual(rc, 0, out + err)
        self.assertEqual(self.first_word(out), "held", out + err)
        self.assertEqual(rd(self.F), self.orig, "F must stay byte-same")
        self.assertFalse(os.path.exists(os.path.join(self.S, "applied.json")), "no applied.json")
        self.assertFalse(any("DIET-APPLIED" in l for l in self.calls(self.relay_log)), self.calls(self.relay_log))
        self.assertEqual(self.calls(self.sync_log), [])

    def test_SET_T49_b_diet_read_relay_names_meta_object(self):
        self.assertEqual(self.post()[0], 0)
        rc, out, err = self.tick(E0 + DAYS)
        self.assertEqual(self.first_word(out), "waiting-read", out + err)
        reads = [l for l in self.calls(self.relay_log) if "DIET-READ" in l]
        self.assertTrue(reads, "no DIET-READ relay")
        for l in reads:
            self.assertIn("meta/object", l)


if __name__ == "__main__":
    unittest.main(verbosity=2)
