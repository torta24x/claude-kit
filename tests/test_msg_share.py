"""Tests for bin/msg-share.py (BUS-T1, BUS-T2, BUS-T3). Fixtures in fixtures/msg-share/.
MSG_SHARE_BIN replaces the tool path. Time is fixed with --now; fixture files get a fresh mtime."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get("MSG_SHARE_BIN") or os.path.join(HERE, "..", "bin", "msg-share.py")
FIX = os.path.join(HERE, "fixtures", "msg-share")
NOW = 1800000000


class Base(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp(prefix="ms-test-")

    def tearDown(self):
        shutil.rmtree(self.w, ignore_errors=True)

    def case(self, name):
        dst = os.path.join(self.w, name)
        shutil.copytree(os.path.join(FIX, name), dst)
        for d, _, files in os.walk(dst):
            for f in files:
                os.utime(os.path.join(d, f), (NOW - 60, NOW - 60))
        return dst

    def run_tool(self, root, *args):
        p = subprocess.run([sys.executable, BIN, "--root", root, "--now", str(NOW)] + list(args),
                           capture_output=True, text=True, timeout=30, env=dict(os.environ, HOME=self.w))
        return p.returncode, p.stdout.strip(), p.stderr

    def js(self, root, *args):
        rc, out, err = self.run_tool(root, "--json", *args)
        self.assertEqual(rc, 0, err)
        return json.loads(out)


class Count(Base):
    def test_BUS_T1_basic_counts_native_typed_share(self):
        d = self.js(self.case("basic"))
        self.assertEqual(d["native"], 2)
        self.assertEqual(d["typed"], 3)
        self.assertEqual(d["share"], 40.0)
        self.assertEqual(d["typed_by"], {"relay_sh": 1, "send_sh": 1, "relay_wrapper": 0, "send_keys": 1})
        self.assertEqual(d["hours"], 24)

    def test_BUS_T1_text_line_agrees_with_json(self):
        root = self.case("basic")
        rc, out, err = self.run_tool(root)
        self.assertEqual(rc, 0, err)
        self.assertEqual(len(out.splitlines()), 1, out)
        self.assertIn("msg-share 24h: native 2, typed 3, share 40.0%", out)
        self.assertIn("own-agent 1 left out", out)
        self.assertIn("log appends 0, reads 0", out)
        self.assertIn("files 1, bad lines 0", out)

    def test_BUS_T1_json_has_all_keys(self):
        d = self.js(self.case("basic"))
        for k in ("hours", "native", "typed", "share", "typed_by", "own_agent", "log_appends",
                  "log_reads", "files", "bad_lines"):
            self.assertIn(k, d)
        self.assertEqual(d["files"], 1)

    def test_BUS_T1_senders_lists_typed_by_project(self):
        d = self.js(self.case("basic"), "--senders")
        self.assertEqual(d["senders"], {"proj-a": 3})


class Classify(Base):
    def setUp(self):
        super().setUp()
        self.d = self.js(self.case("classify"))

    def test_BUS_T2_agent_kind_and_hex_address_are_left_out(self):
        self.assertEqual(self.d["own_agent"], 2)

    def test_BUS_T2_subagent_file_is_counted(self):
        self.assertEqual(self.d["native"], 2)
        self.assertEqual(self.d["files"], 2)

    def test_BUS_T2_names_only_in_grep_cat_echo_count_zero(self):
        self.assertEqual(self.d["typed_by"]["send_sh"], 0)
        self.assertEqual(self.d["typed_by"]["send_keys"], 0)
        self.assertEqual(self.d["typed"], 2)

    def test_BUS_T2_relay_sh_after_timeout_bash_counts_once(self):
        self.assertEqual(self.d["typed_by"]["relay_sh"], 1)

    def test_BUS_T2_relay_wrapper_counts_one(self):
        self.assertEqual(self.d["typed_by"]["relay_wrapper"], 1)

    def test_BUS_T2_log_appends_and_reads_are_apart_from_share(self):
        d = self.js(self.case("logs"), "--log-name", "ship-1222.md")
        self.assertEqual((d["log_appends"], d["log_reads"]), (1, 2))
        self.assertEqual((d["native"], d["typed"], d["share"]), (1, 0, 100.0))


class Heredoc(Base):
    """A heredoc body is data, not a command: cat > f <<'EOF', python - <<'E', <<-EOF, <<"END", bare <<EOF.
    One project folder per case; --senders gives the typed count per case."""

    def setUp(self):
        super().setUp()
        self.d = self.js(self.case("heredoc"), "--senders")

    def test_BUS_T2_heredoc_bodies_count_zero(self):
        for proj in ("h1-cat-quoted", "h2-python", "h3-dash-bare", "h4-dquoted"):
            self.assertNotIn(proj, self.d["senders"], proj)

    def test_BUS_T2_heredoc_call_after_body_still_counts(self):
        self.assertEqual(self.d["senders"], {"h5-real-after": 1})
        self.assertEqual(self.d["typed"], 1)
        self.assertEqual(self.d["typed_by"]["relay_sh"], 1)


class ShellWords(Base):
    """Shell words before the call (do then else elif { ! env X=1) do not hide it: each call is typed 1."""

    CASES = ("s1-for-do", "s2-if-then-else", "s3-elif", "s4-brace", "s5-bang", "s6-env", "s7-env-two")

    def setUp(self):
        super().setUp()
        self.d = self.js(self.case("shellwords"), "--senders")

    def test_BUS_T2_shellwords_each_case_typed_one(self):
        for proj in self.CASES:
            self.assertEqual(self.d["senders"].get(proj), 1, proj)

    def test_BUS_T2_shellwords_totals(self):
        self.assertEqual(self.d["typed"], len(self.CASES))
        self.assertEqual(self.d["typed_by"]["relay_sh"], len(self.CASES))


class Window(Base):
    def test_BUS_T3_call_25h_old_in_fresh_file_is_left_out(self):
        d = self.js(self.case("window"))
        self.assertEqual(d["native"], 1)
        self.assertEqual(d["typed"], 1)

    def test_BUS_T3_hours_flag_widens_window(self):
        d = self.js(self.case("window"), "--hours", "30")
        self.assertEqual(d["native"], 2)

    def test_BUS_T3_broken_line_counts_and_run_goes_on(self):
        d = self.js(self.case("window"))
        self.assertEqual(d["bad_lines"], 1)
        self.assertEqual(d["share"], 50.0)

    def test_BUS_T3_empty_root_share_is_na_exit_0(self):
        root = self.case("empty")
        d = self.js(root)
        self.assertIsNone(d["share"])
        rc, out, err = self.run_tool(root)
        self.assertEqual(rc, 0, err)
        self.assertIn("share n/a", out)

    def test_BUS_T3_absent_root_exit_2(self):
        rc, out, err = self.run_tool(os.path.join(self.w, "nope"))
        self.assertEqual(rc, 2)

    def test_BUS_T3_tool_writes_no_file(self):
        root = self.case("basic")
        before = sorted(os.listdir(root)), sorted(os.listdir(self.w))
        self.run_tool(root)
        self.assertEqual((sorted(os.listdir(root)), sorted(os.listdir(self.w))), before)


if __name__ == "__main__":
    unittest.main()
