# FAB-T1..T5 - the retired word "fable" in chain-flow: every role on Fable, only until the epoch in chain-flow-until.
import json, os, shutil, subprocess, sys, tempfile, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitenv  # noqa: E402

G = kitenv.hook("agent-chain-guard.py")
fut, past = int(time.time()) + 3600, int(time.time()) - 60


def run(home, desc, model, effort=None):
    ti = {"description": desc, "model": model, "prompt": "x"}
    if effort:
        ti["effort"] = effort
    p = subprocess.run([sys.executable, G], input=json.dumps({"tool_name": "Agent", "tool_input": ti}),
                       capture_output=True, text=True, env={**os.environ, "HOME": home})
    return p.stdout


class FableWord(unittest.TestCase):
    def home(self, word, until=None):
        h = tempfile.mkdtemp(dir=os.environ.get("TMPDIR", "/tmp"))
        self.addCleanup(shutil.rmtree, h, True)
        os.makedirs(h + "/.claude/hooks")
        with open(h + "/.claude/hooks/chain-flow", "w") as f:
            f.write(word + "\n")
        if until is not None:
            with open(h + "/.claude/hooks/chain-flow-until", "w") as f:
                f.write(str(until))
        return h

    def word(self, h):
        with open(h + "/.claude/hooks/chain-flow") as f:
            return f.read().strip()

    def prep(self, h, t, adv=False):
        self.assertNotIn("deny", run(h, f"rewrite T-{t}: x", "opus" if adv else "fable", "medium" if adv else None))
        for r in ("plan", "check"):
            self.assertNotIn("deny", run(h, f"{r} T-{t}: x", "fable"), r)

    def test_t1_fable_flow_build_on_fable_passes_opus_denied(self):
        h = self.home("fable", fut); self.prep(h, 90)
        self.assertNotIn("deny", run(h, "build T-90: x", "fable"))
        h = self.home("fable", fut); self.prep(h, 91)
        self.assertIn("deny", run(h, "build T-91: x", "opus"))

    def test_t2_every_role_on_fable_no_effort_demand(self):
        h = self.home("fable", fut); self.prep(h, 92)
        for r in ("context", "build", "test", "run", "review"):
            out = run(h, f"{r} T-92: x", "fable")
            self.assertNotIn("deny", out, (r, out))

    def test_t3_expired_goes_back_to_advanced(self):
        h = self.home("fable", past); self.prep(h, 93, adv=True)
        self.assertEqual(self.word(h), "advanced")
        self.assertIn("deny", run(h, "build T-93: x", "fable"))
        self.assertNotIn("deny", run(h, "build T-93: x", "opus"))

    def test_t4_no_until_file_is_expired(self):
        h = self.home("fable"); self.prep(h, 94, adv=True)
        self.assertEqual(self.word(h), "advanced")

    def test_t5_advanced_unchanged(self):
        h = self.home("advanced"); self.prep(h, 95, adv=True)
        self.assertIn("deny", run(h, "build T-95: x", "fable"))


if __name__ == "__main__":
    unittest.main()
