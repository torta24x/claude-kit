# MUT-T1..T2 - mutant-check.sh: a Stop hook that warns, never blocks (written after the hook; pins today's behaviour).
# MUT-T1 a modified tracked file that carries a mutation marker -> a systemMessage naming it; exit 0.
# MUT-T2 outside a git tree, or with no marker -> no output; exit 0.
import json, os, shutil, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitenv  # noqa: E402

HOOK = kitenv.hook("mutant-check.sh")
MARK = "// " + "MUTANT"  # split so this file never carries a live marker


def sh(cwd, *cmd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                          env={"PATH": os.environ.get("PATH", ""), "HOME": cwd, "GIT_CONFIG_NOSYSTEM": "1"})


class Mutant(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)

    def repo(self, extra):
        sh(self.d, "git", "init", "-q")
        with open(os.path.join(self.d, "a.ts"), "w") as f:
            f.write("let x = 1\n")
        sh(self.d, "git", "add", "a.ts")
        sh(self.d, "git", "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "x")
        with open(os.path.join(self.d, "a.ts"), "a") as f:
            f.write(extra)

    def test_t1_marker_warns(self):
        self.repo(MARK + " flip\n")
        r = sh(self.d, "bash", HOOK)
        self.assertEqual(r.returncode, 0)
        self.assertIn("Leftover", json.loads(r.stdout)["systemMessage"])
        self.assertIn("a.ts", json.loads(r.stdout)["systemMessage"])

    def test_t2_quiet_cases(self):
        r = sh(self.d, "bash", HOOK)  # not a git tree
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        self.repo("let y = 2\n")
        r = sh(self.d, "bash", HOOK)
        self.assertEqual((r.returncode, r.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
