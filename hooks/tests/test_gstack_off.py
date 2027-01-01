# GOF-T1..T3 - gstack-off.py in a made-up HOME (written after the hook; pins today's behaviour).
# GOF-T1 off moves gstack hook entries to settings.gstack-off.json and gstack's skills to skills-off-gstack.
# GOF-T2 --on puts both back.
# GOF-T3 no settings.json = non-zero exit and nothing moved.
import json, os, shutil, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitenv  # noqa: E402

HOOK = kitenv.hook("gstack-off.py")
GS_CMD = "bash ~/.claude/skills/gstack/hosts/claude/hooks/destructive-guard-hook"


class GstackOff(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        self.cl = os.path.join(self.home, ".claude")
        os.makedirs(os.path.join(self.cl, "skills", "gstack", "ship"))
        for d in ("skills/gstack/ship/SKILL.md", "skills/gstack/ship2/SKILL.md.tmpl"):
            os.makedirs(os.path.dirname(os.path.join(self.cl, d)), exist_ok=True)
            open(os.path.join(self.cl, d), "w").close()
        os.makedirs(os.path.join(self.cl, "skills", "ship"))   # gstack's skill, linked at the top
        os.makedirs(os.path.join(self.cl, "skills", "ship2"))
        os.makedirs(os.path.join(self.cl, "skills", "keep"))   # not a gstack skill
        self.settings = {"hooks": {"PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command", "command": GS_CMD},
                                          {"type": "command", "command": "python3 ~/.claude/hooks/git-guard.py"}]},
            {"matcher": "Edit", "hooks": [{"type": "command", "command": GS_CMD}]}]}}
        with open(os.path.join(self.cl, "settings.json"), "w") as f:
            json.dump(self.settings, f)

    def run_hook(self, *args):
        return subprocess.run([sys.executable, HOOK] + list(args), capture_output=True, text=True,
                              env={"HOME": self.home, "PATH": os.environ.get("PATH", "")})

    def cmds(self):
        with open(os.path.join(self.cl, "settings.json")) as f:
            s = json.load(f)
        return [h["command"] for g in s["hooks"]["PreToolUse"] for h in g["hooks"]]

    def test_t1_off(self):
        r = self.run_hook()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.cmds(), ["python3 ~/.claude/hooks/git-guard.py"])
        self.assertTrue(os.path.exists(os.path.join(self.cl, "settings.gstack-off.json")))
        off = os.path.join(self.cl, "skills-off-gstack")
        self.assertEqual(sorted(os.listdir(off)), ["gstack", "ship", "ship2"])
        self.assertEqual(sorted(os.listdir(os.path.join(self.cl, "skills"))), ["keep"])

    def test_t2_on_restores(self):
        self.assertEqual(self.run_hook().returncode, 0)
        r = self.run_hook("--on")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(os.listdir(os.path.join(self.cl, "skills"))), ["gstack", "keep", "ship", "ship2"])
        self.assertEqual(sorted(self.cmds()), sorted([GS_CMD, GS_CMD, "python3 ~/.claude/hooks/git-guard.py"]))

    def test_t3_no_settings(self):
        os.remove(os.path.join(self.cl, "settings.json"))
        r = self.run_hook()
        self.assertNotEqual(r.returncode, 0)
        self.assertTrue(os.path.isdir(os.path.join(self.cl, "skills", "ship")))


if __name__ == "__main__":
    unittest.main()
