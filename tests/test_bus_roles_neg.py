"""Negative cases for the BUS-T4 rule text checks (BUS-T4-sendsh-strict, BUS-T4-role-neg).
Each case writes temp files, runs test_bus_roles.py on them by BUS_T4_FILES and reads the verdict.
BUS_T4_TEST replaces the path of the checked test file."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
T4 = os.environ.get("BUS_T4_TEST") or os.path.join(HERE, "test_bus_roles.py")
GOOD = ("Send by SendMessage; find the session with ListAgents.\n"
        "relay.sh is the fallback to wake a session.\n")


class Neg(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp(prefix="bus-t4-neg-")

    def tearDown(self):
        shutil.rmtree(self.w, ignore_errors=True)

    def put(self, name, text):
        p = os.path.join(self.w, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def t4(self, paths, test):
        env = dict(os.environ, BUS_T4_FILES=":".join(paths))
        p = subprocess.run([sys.executable, T4, "-v", "Roles." + test],
                           capture_output=True, text=True, timeout=60, env=env)
        return p.returncode, p.stdout + p.stderr

    def assertRed(self, paths, test, what):
        rc, out = self.t4(paths, test)
        self.assertNotEqual(rc, 0, "%s: %s passed\n%s" % (what, test, out))
        self.assertIn("FAIL", out, out)
        self.assertNotIn("skipped", out, out)

    def assertGreen(self, paths, test, what):
        rc, out = self.t4(paths, test)
        self.assertEqual(rc, 0, "%s: %s failed\n%s" % (what, test, out))
        self.assertNotIn("skipped", out, out)

    # BUS-T4-sendsh-strict
    def test_BUS_T4_sendsh_strict_no_send_sh_wording_fails(self):
        p = self.put("ROLE.md", GOOD + "Relay with send.sh; no send.sh retry.\n")
        self.assertRed([p], "test_BUS_T4_no_file_names_send_sh", "ROLE.md with send.sh")

    def test_BUS_T4_sendsh_strict_bare_no_send_sh_line_fails(self):
        p = self.put("SKILL.md", "Use relay.sh as the wake fallback; no send.sh.\n")
        self.assertRed([p], "test_BUS_T4_no_file_names_send_sh", "SKILL.md with no send.sh")

    def test_BUS_T4_sendsh_strict_claude_md_left_out_of_send_sh_only(self):
        p = self.put("CLAUDE.md", "Relay by SendMessage; no send.sh.\n")
        self.assertGreen([p], "test_BUS_T4_no_file_names_send_sh", "CLAUDE.md send.sh check")
        q = self.put("CLAUDE.md", "Relay with relay.sh always.\n")
        self.assertRed([q], "test_BUS_T4_relay_sh_line_says_fallback_or_wake", "CLAUDE.md relay.sh rule")

    # BUS-T4-role-neg
    def test_BUS_T4_role_neg_atlas_role_without_sendmessage_fails(self):
        p = self.put("atlas-ROLE.md", "Find the session with ListAgents.\n")
        self.assertRed([p], "test_BUS_T4_each_role_file_holds_sendmessage_and_listagents",
                       "atlas-ROLE.md without SendMessage")

    def test_BUS_T4_role_neg_com_role_without_listagents_fails(self):
        p = self.put("com-ROLE.md", "Send by SendMessage.\n")
        self.assertRed([p], "test_BUS_T4_each_role_file_holds_sendmessage_and_listagents",
                       "com-ROLE.md without ListAgents")

    def test_BUS_T4_role_neg_both_present_passes(self):
        a = self.put("atlas-ROLE.md", GOOD)
        c = self.put("com-ROLE.md", GOOD)
        self.assertGreen([a, c], "test_BUS_T4_each_role_file_holds_sendmessage_and_listagents",
                         "role files with both words")


if __name__ == "__main__":
    unittest.main()
