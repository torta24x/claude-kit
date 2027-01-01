# KIT-T36 KIT-T37 KIT-T38 - public text clean-up of grid/, hooks/, skills/ and bin/kit-sync.sh.
# KIT-T36: no dated owner quote and no IST time line.
# KIT-T37: no internal session, branch, worktree, review id or dated rule tag.
# KIT-T38: the kit-sync cron tag carries no ticket id.
import os, re, unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
DIRS = ("grid", "hooks", "skills")
SKIP_DIRS = {"__pycache__", "node_modules", "fixtures"}
SELF = os.path.abspath(__file__)


def files():
    for d in DIRS:
        for base, dirs, names in os.walk(os.path.join(ROOT, d)):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            for n in names:
                p = os.path.join(base, n)
                if os.path.abspath(p) == SELF or n == "pre-push":
                    continue
                yield p
    yield os.path.join(ROOT, "bin", "kit-sync.sh")


def hits(pattern):
    rx = re.compile(pattern)
    out = []
    for p in files():
        try:
            with open(p, encoding="utf-8") as fh:
                text = fh.read()
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if rx.search(line):
                out.append("%s:%d: %s" % (os.path.relpath(p, ROOT), i, line.strip()[:100]))
    return out


class KitTextClean(unittest.TestCase):
    def test_kit_t36_no_dated_owner_quote_or_ist(self):
        h = hits(r"[Oo]wner( words)?:? \(?20\d\d-\d\d-\d\d|\bIST\b")
        self.assertEqual(h, [], "\n".join(h))

    def test_kit_t37_no_internal_ids(self):
        # Banned forms are built from parts, so this file holds none of them.
        ids = ["desk" + "122[45]", "t-" + "024[12]-", "ship-t" + "0038", "ship-t" + "0106", "CIT-" + "T42",
               "rule 12" + "-19", "retro 12" + "-23", "on hold 12" + "-02", r"\b1[0-2]-[0-3]\d Q\d+"]
        h = hits("|".join(ids))
        self.assertEqual(h, [], "\n".join(h))

    def test_kit_t38_cron_tag_has_no_ticket(self):
        src = open(os.path.join(ROOT, "bin", "kit-sync.sh"), encoding="utf-8").read()
        self.assertIn('KS_TAG="# kit-sync"', src)
        self.assertNotIn("T-" + "0411", src)


if __name__ == "__main__":
    unittest.main()
