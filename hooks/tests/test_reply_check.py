"""Tests for hooks/reply-check.py (SET-T1..T5, T30, T41, T42, T43, T47).
The hook is found at ../reply-check.py. Each run uses a temp log and a temp HOME."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.environ.get("REPLY_CHECK_BIN") or os.path.join(HERE, "..", "reply-check.py")
FIX = os.path.join(HERE, "fixtures", "reply-check")

GOOD_TABLE = (
    "| # | Item | Branch | Who | State | Note |\n"
    "|---|------|--------|-----|-------|------|\n"
    "| 1 | Sample | - | 🤖 | ⏳ | Doing it |\n"
)


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return f.read()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="rc-test-")
        self.log = os.path.join(self.tmp, "logs", "reply-check.log")

    def run_hook(self, text=None, extra=None, env_extra=None, raw=None):
        payload = {"hook_event_name": "Stop", "session_id": "abcdef1234567890",
                   "stop_hook_active": False}
        if text is not None:
            payload["last_assistant_message"] = text
        if extra:
            payload.update(extra)
        env = {k: v for k, v in os.environ.items()
               if k not in ("REPLY_CHECK", "CLAUDE_CODE_ENTRYPOINT")}
        env["HOME"] = self.tmp
        env["REPLY_CHECK_LOG"] = self.log
        if env_extra:
            env.update(env_extra)
        data = raw if raw is not None else json.dumps(payload)
        t0 = time.time()
        p = subprocess.run([sys.executable, HOOK], input=data, capture_output=True,
                           text=True, env=env, timeout=30)
        ms = (time.time() - t0) * 1000
        return p.returncode, p.stdout, p.stderr, ms

    def log_lines(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, encoding="utf-8") as f:
            return [l for l in f.read().splitlines() if l.strip()]

    def assertPass(self, text, **kw):
        rc, out, err, ms = self.run_hook(text, **kw)
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip(), "", "expected no block, got: " + out)
        return ms

    def assertBlock(self, text, *needles, **kw):
        rc, out, err, ms = self.run_hook(text, **kw)
        self.assertEqual(rc, 0, err)
        self.assertTrue(out.strip(), "expected a block line, got nothing (hook missing or too lax)")
        j = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(j.get("decision"), "block")
        reason = j.get("reason", "")
        self.assertTrue(reason.startswith("reply-check: "), reason)
        for n in needles:
            self.assertIn(n, reason)
        return reason


class TestPointerWords(Base):
    def test_SET_T1_pointer_phrase_blocks_and_names_phrase(self):
        reason = self.assertBlock("Done. See the last reply for the list.", "last reply", "R1")
        self.assertIn("Write the corrected reply now, in full.", reason)
        lines = self.log_lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertRegex(lines[0], r"^\S+ block rules=R1 source=field ms=\d+ sid=abcdef12$")

    def test_SET_T1_each_phrase_blocks(self):
        for phrase in ("see above", "as above", "earlier reply", "previous reply", "LAST REPLY"):
            with self.subTest(phrase=phrase):
                self.assertBlock("Status follows: %s applies." % phrase, "R1")

    def test_SET_T1_phrase_inside_a_table_cell_blocks(self):
        t = GOOD_TABLE + "| 2 | Other | - | 🤖 | ⏳ | as above |\n"
        self.assertBlock(t, "R1", "row 2")

    def test_SET_T1_plain_text_passes(self):
        self.assertPass("Two tests pass and one fails. Details follow in this reply.\n" + GOOD_TABLE)


class TestBlockerRows(Base):
    def test_SET_T2_blocker_for_owner_without_steps_blocks(self):
        self.assertBlock(fixture("blocker-no-steps.md"), "R2b", "row 1")

    def test_SET_T2_same_reply_with_steps_passes(self):
        self.assertPass(fixture("blocker-with-steps.md"))


class TestTableMarkup(Base):
    def test_SET_T3_br_tag_in_cell_blocks(self):
        t = GOOD_TABLE + "| 2 | Two<br>lines | - | 🤖 | ⏳ | x |\n"
        self.assertBlock(t, "R3", "row 2")

    def test_SET_T3_backtick_in_cell_blocks(self):
        t = GOOD_TABLE + "| 2 | Run `ls` | - | 🤖 | ⏳ | x |\n"
        self.assertBlock(t, "R3")

    def test_SET_T3_nbsp_entity_and_other_tags_block(self):
        for cell in ("a&nbsp;b", "<b>bold</b>", "<span class=\"x\">y</span>", "line<br/>two"):
            with self.subTest(cell=cell):
                self.assertBlock(GOOD_TABLE + "| 2 | %s | - | 🤖 | ⏳ | x |\n" % cell, "R3")

    def test_SET_T3_placeholders_are_not_tags(self):
        self.assertPass(GOOD_TABLE + "| 2 | Use <n> rows and say <word to say> | - | 👷 | 🔲 | go |\n")

    def test_SET_T3_fence_outside_tables_passes(self):
        t = "Run this:\n\n```bash\necho `date` <br> &nbsp;\n```\n\n" + GOOD_TABLE
        self.assertPass(t)

    def test_SET_T3_table_lines_inside_a_fence_are_ignored(self):
        t = "```\n| 1 | a<br>b | x |\n```\n" + GOOD_TABLE
        self.assertPass(t)


class TestStopHookActive(Base):
    def test_SET_T4_stop_hook_active_never_blocks_but_logs(self):
        rc, out, err, ms = self.run_hook("See the last reply.", extra={"stop_hook_active": True})
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip(), "")
        lines = self.log_lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertRegex(lines[0], r"^\S+ retry-pass rules=R1 ")


class TestRealShape(Base):
    def test_SET_T5_four_section_reply_passes_fast(self):
        text = fixture("four-section.md")
        ms = self.assertPass(text)
        self.assertLess(ms, 300, "hook took %d ms" % ms)
        lines = self.log_lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertRegex(lines[0], r"^\S+ pass rules=- source=field ms=\d+ sid=abcdef12$")

    def test_SET_T5_big_reply_under_300_ms(self):
        text = fixture("four-section.md") * 12
        self.assertLess(len(text.encode("utf-8")), 60000)
        ms = self.assertPass(text)
        self.assertLess(ms, 300, "hook took %d ms" % ms)


class TestQuotedPhrases(Base):
    def test_SET_T30_phrase_in_fence_code_span_or_quotes_passes(self):
        cases = [
            "```\nsee above\n```\n",
            "The phrase `see above` is banned.\n",
            'The phrase "as above" is banned.\n',
            "The phrase “earlier reply” is banned.\n",
            "Rule: no `previous reply` wording.\n",
        ]
        for c in cases:
            with self.subTest(case=c):
                self.assertPass(c)

    def test_SET_T30_phrase_outside_quotes_still_blocks(self):
        self.assertBlock('He said "fine" and then: see above.\n', "R1")


class TestBlockerRowRules(Base):
    def test_SET_T41_page_link_without_steps_passes(self):
        self.assertPass(fixture("blocker-page-link.md"))

    def test_SET_T41_robot_blocker_with_fix_passes(self):
        t = GOOD_TABLE.replace("| 1 | Sample | - | 🤖 | ⏳ | Doing it |",
                               "| 1 | Shard | - | 🤖 | 🚫 | Fix: rerun the shard |")
        self.assertPass(t)

    def test_SET_T42_blocker_note_waiting_blocks_r2a(self):
        self.assertBlock(fixture("blocker-waiting.md"), "R2a", "row 1")

    def test_SET_T42_option_line_in_note_passes(self):
        t = GOOD_TABLE.replace("| 1 | Sample | - | 🤖 | ⏳ | Doing it |",
                               "| 1 | Shard | - | 🤖 | 🚫 | Option B: skip the shard |")
        self.assertPass(t)

    def test_SET_T42_continuation_row_note_counts(self):
        t = (GOOD_TABLE.replace("| 1 | Sample | - | 🤖 | ⏳ | Doing it |",
                                "| 1 | Shard | - | 🤖 | 🚫 | waiting |")
             + "|  |  |  |  |  | Fix: rerun the shard |\n")
        self.assertPass(t)

    def test_SET_T42_steps_for_row_number_must_match(self):
        t = fixture("blocker-no-steps.md") + "\nSteps for row 2\n"
        self.assertBlock(t, "R2b")


class TestSkipsAndFailOpen(Base):
    BAD = "See the last reply."

    def test_SET_T43_sdk_entrypoint_passes_and_logs_skip(self):
        for ep in ("sdk-cli", "sdk-ts", "sdk-py", "mcp", "claude-code-github-action", "bench"):
            with self.subTest(ep=ep):
                if os.path.exists(self.log):
                    os.remove(self.log)
                self.assertPass(self.BAD, env_extra={"CLAUDE_CODE_ENTRYPOINT": ep})
                lines = self.log_lines()
                self.assertEqual(len(lines), 1, lines)
                self.assertIn(" skip-entrypoint ", lines[0])

    def test_SET_T43_interactive_entrypoint_still_checked(self):
        self.assertBlock(self.BAD, "R1", env_extra={"CLAUDE_CODE_ENTRYPOINT": "cli"})

    def test_SET_T43_reply_check_off_env_skips(self):
        self.assertPass(self.BAD, env_extra={"REPLY_CHECK": "off"})
        lines = self.log_lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertIn(" skip-off ", lines[0])

    def test_SET_T43_off_file_beside_hook_skips(self):
        import shutil
        d = os.path.join(self.tmp, "hookdir")
        os.makedirs(d)
        hook_copy = os.path.join(d, "reply-check.py")
        shutil.copy(HOOK, hook_copy)
        open(os.path.join(d, "reply-check.off"), "w").close()
        env = {k: v for k, v in os.environ.items()
               if k not in ("REPLY_CHECK", "CLAUDE_CODE_ENTRYPOINT")}
        env.update({"HOME": self.tmp, "REPLY_CHECK_LOG": self.log})
        p = subprocess.run([sys.executable, hook_copy], text=True, capture_output=True, env=env,
                           input=json.dumps({"hook_event_name": "Stop", "last_assistant_message": self.BAD}))
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout.strip(), "")
        self.assertIn(" skip-off ", "\n".join(self.log_lines()))

    def test_SET_T43_other_event_passes(self):
        self.assertPass(self.BAD, extra={"hook_event_name": "SubagentStop"})
        self.assertIn(" skip-event ", "\n".join(self.log_lines()))

    def test_SET_T43_bad_json_exits_zero_no_stdout(self):
        for raw in ("{not json", "", "[1,2", "null"):
            with self.subTest(raw=raw):
                rc, out, err, ms = self.run_hook(raw=raw)
                self.assertEqual(rc, 0, err)
                self.assertEqual(out.strip(), "")

    def test_SET_T43_no_text_passes(self):
        rc, out, err, ms = self.run_hook(None)
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip(), "")

    def test_SET_T43_several_faults_join_in_one_line(self):
        t = "See the last reply.\n" + GOOD_TABLE + "| 2 | a<br>b | - | 🤖 | ⏳ | x |\n"
        rc, out, err, ms = self.run_hook(t)
        self.assertEqual(rc, 0, err)
        lines = [l for l in out.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1, out)
        reason = json.loads(lines[0])["reason"]
        self.assertIn("R1", reason)
        self.assertIn("R3", reason)
        self.assertIn("; ", reason)


class TestTranscriptTurn(Base):
    """SET-T47: the transcript fallback reads only the newest turn."""

    def test_SET_T47_a_old_turn_text_is_not_read(self):
        path = os.path.join(FIX, "transcript-old-turn.jsonl")
        rc, out, err, ms = self.run_hook(None, extra={"transcript_path": path})
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.strip(), "", "old-turn reply was checked: " + out)
        self.assertIn(" source=none ", "\n".join(self.log_lines()))

    def test_SET_T47_b_tool_result_does_not_reset_the_turn(self):
        path = os.path.join(FIX, "transcript-tool-result.jsonl")
        rc, out, err, ms = self.run_hook(None, extra={"transcript_path": path})
        self.assertEqual(rc, 0, err)
        self.assertTrue(out.strip(), "same-turn reply was not checked")
        j = json.loads(out.strip().splitlines()[-1])
        self.assertEqual(j.get("decision"), "block")
        self.assertIn("R1", j.get("reason", ""))


if __name__ == "__main__":
    unittest.main(verbosity=2)
