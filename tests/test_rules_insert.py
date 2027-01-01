"""Tests for bin/rules-insert.py (SET-T40). Fixtures in fixtures/rules-diet/."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.environ.get("RULES_INSERT_BIN") or os.path.join(HERE, "..", "bin", "rules-insert.py")
FIX = os.path.join(HERE, "fixtures", "rules-diet")
KEY = "# Ask first: what auto mode blocks"


def rd(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


class Insert(unittest.TestCase):
    def setUp(self):
        self.w = tempfile.mkdtemp(prefix="ri-test-")
        self.rules = os.path.join(self.w, "rules.md")
        self.v1 = os.path.join(self.w, "section-v1.md")
        self.v2 = os.path.join(self.w, "section-v2.md")
        shutil.copy(os.path.join(FIX, "section-v1.md"), self.v1)
        shutil.copy(os.path.join(FIX, "section-v2.md"), self.v2)

    def use(self, name):
        shutil.copy(os.path.join(FIX, name), self.rules)
        return rd(self.rules)

    def run_tool(self, *args):
        p = subprocess.run([sys.executable, BIN] + list(args), capture_output=True, text=True, timeout=30,
                           env=dict(os.environ, HOME=self.w))
        return p.returncode, p.stdout.strip(), p.stderr

    def count_key(self):
        return sum(1 for l in rd(self.rules).split("\n") if l.startswith(KEY))

    def test_SET_T40_absent_section_is_added_at_the_end(self):
        base = self.use("insert-base.md")
        rc, out, err = self.run_tool(self.rules, self.v1)
        self.assertEqual(rc, 0, err)
        self.assertEqual(out, "inserted")
        new = rd(self.rules)
        self.assertTrue(new.startswith(base), "existing text must stay first, unchanged")
        tail = new[len(base):]
        self.assertTrue(tail.endswith(rd(self.v1)), tail)
        self.assertEqual(self.count_key(), 1)
        self.assertEqual([l for l in new.split("\n") if l.startswith("@~/")],
                         ["@~/rules-a.md", "@~/rules-b.md", "@~/rules-c.md"])

    def test_SET_T40_second_run_changes_nothing(self):
        self.use("insert-base.md")
        self.run_tool(self.rules, self.v1)
        once = rd(self.rules)
        rc, out, err = self.run_tool(self.rules, self.v1)
        self.assertEqual(rc, 0, err)
        self.assertEqual(out, "same")
        self.assertEqual(rd(self.rules), once)
        self.assertEqual(self.count_key(), 1)

    def test_SET_T40_stale_section_is_replaced_not_doubled(self):
        self.use("insert-stale.md")
        self.assertEqual(self.count_key(), 1)
        rc, out, err = self.run_tool(self.rules, self.v2)
        self.assertEqual(rc, 0, err)
        self.assertEqual(out, "replaced")
        new = rd(self.rules)
        self.assertEqual(self.count_key(), 1)
        self.assertIn("(tag two)", new)
        self.assertNotIn("(old tag)", new)
        self.assertNotIn("An old action.", new)
        self.assertIn(rd(self.v2), new)
        self.assertIn("# Other section (sample)\n- Bravo: keep changes small.", new, "next section must stay")
        self.assertIn("- Alpha: run the checks.", new)

    def test_SET_T40_replace_then_same(self):
        self.use("insert-stale.md")
        self.run_tool(self.rules, self.v2)
        rc, out, err = self.run_tool(self.rules, self.v2)
        self.assertEqual(out, "same")

    def test_SET_T40_replace_with_other_tag_then_back(self):
        self.use("insert-base.md")
        self.run_tool(self.rules, self.v1)
        rc, out, err = self.run_tool(self.rules, self.v2)
        self.assertEqual(out, "replaced")
        self.assertEqual(self.count_key(), 1)

    def test_SET_T40_remove_takes_out_the_section_only(self):
        base = self.use("insert-base.md")
        self.run_tool(self.rules, self.v1)
        rc, out, err = self.run_tool(self.rules, self.v1, "--remove")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out, "removed")
        new = rd(self.rules)
        self.assertEqual(self.count_key(), 0)
        self.assertIn("- Bravo: keep changes small.", new)
        self.assertEqual(len([l for l in new.split("\n") if l.startswith("@~/")]), 3)
        self.assertEqual(new.rstrip("\n"), base.rstrip("\n"))

    def test_SET_T40_missing_import_lines_refuse_and_write_nothing(self):
        base = self.use("insert-no-imports.md")
        rc, out, err = self.run_tool(self.rules, self.v1)
        self.assertEqual(rc, 3, out + err)
        self.assertEqual(rd(self.rules), base)

    def test_SET_T40_no_temp_files_are_left(self):
        self.use("insert-base.md")
        rc, out, err = self.run_tool(self.rules, self.v1)
        self.assertEqual((rc, out), (0, "inserted"), err)
        self.assertEqual(sorted(os.listdir(self.w)), ["rules.md", "section-v1.md", "section-v2.md"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
