"""Tests for the rule text of native messages (BUS-T4).
BUS_T4_FILES = paths joined by ":" (live role files). Each path is a file or a folder;
a folder adds its *.md files (backups such as *.md.bak-* are left out).
A role file is a file whose name ends in ROLE.md (ROLE.md, atlas-ROLE.md).
Not set = the kit files; then the kit checks run too."""
import glob
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.abspath(os.path.join(HERE, ".."))
ENV = os.environ.get("BUS_T4_FILES")
KIT_MODE = not ENV
if ENV:
    FILES = []
    for p in ENV.split(":"):
        if os.path.isdir(p):
            FILES += sorted(glob.glob(os.path.join(p, "*.md")))
        elif p:
            FILES.append(p)
else:
    FILES = sorted(glob.glob(os.path.join(KIT, "skills", "*", "SKILL.md"))) + \
        [os.path.join(KIT, "global", "CLAUDE.template.md")]


def rd(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


class Roles(unittest.TestCase):
    def test_BUS_T4_files_exist(self):
        self.assertTrue(FILES)
        for p in FILES:
            self.assertTrue(os.path.isfile(p), p)

    def test_BUS_T4_no_file_names_send_sh(self):
        """No file names send.sh, with no exception for "no send.sh" wording.
        Files named CLAUDE.md are left out of this one check: the global CLAUDE.md is Atlas's
        rule text; it names send.sh only to forbid it, and FORMAT LOCK keeps its owner lines
        word for word, so a test may not force an edit there. Every other check still runs on it."""
        for p in FILES:
            if os.path.basename(p) == "CLAUDE.md":
                continue
            for n, line in enumerate(rd(p).split("\n"), 1):
                if "send.sh" in line:
                    self.fail("%s:%d names send.sh" % (p, n))

    def test_BUS_T4_relay_sh_line_says_fallback_or_wake(self):
        for p in FILES:
            for n, line in enumerate(rd(p).split("\n"), 1):
                if "relay.sh" in line:
                    self.assertRegex(line.lower(), r"fallback|wake", "%s:%d" % (p, n))

    def test_BUS_T4_each_role_file_holds_sendmessage_and_listagents(self):
        roles = [p for p in FILES if os.path.basename(p).endswith("ROLE.md")]
        if not roles:
            self.skipTest("no ROLE.md in the list")
        for p in roles:
            t = rd(p)
            self.assertIn("SendMessage", t, p)
            self.assertIn("ListAgents", t, p)

    @unittest.skipUnless(KIT_MODE, "kit checks run on the kit files only")
    def test_BUS_T4_kit_template_has_no_pane_read_relay_line(self):
        t = rd(os.path.join(KIT, "global", "CLAUDE.template.md"))
        self.assertNotIn("in tmux and reads the pane to confirm", t)
        self.assertIn("SendMessage", t)

    @unittest.skipUnless(KIT_MODE, "kit checks run on the kit files only")
    def test_BUS_T4_kit_skill_has_messages_between_sessions(self):
        t = rd(os.path.join(KIT, "skills", "hem-fable-chain", "SKILL.md"))
        self.assertEqual(len(re.findall(r"^## Messages between sessions$", t, re.M)), 1)
        self.assertLess(t.index("## Messages between sessions"), t.index("## Naming contract"))


if __name__ == "__main__":
    unittest.main()
