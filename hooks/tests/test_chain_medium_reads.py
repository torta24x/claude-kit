# FAB-T20 FAB-T21 [sev:high] - the swap check and the skill also hold at the word medium.
# FAB-T20 chain_guard_smoke.py --real proves the HOME it is given at every word in use, and moves neither word file nor ledger.
# FAB-T21 the skill, read at medium: where a failing test goes, which model a call takes, DESK_USER in each desk command.
# Env: GUARD, SKILL, SMOKE as in test_chain_sonnet_haiku.py. No agent is started; every HOME is made up.
import os, re, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kitenv  # noqa: E402

GUARD = os.path.abspath(os.environ.get("GUARD") or kitenv.hook("agent-chain-guard.py"))
SKILL = kitenv.skill_path()
SMOKE = os.environ.get("SMOKE") or os.path.join(HERE, "chain_guard_smoke.py")


class TestFABT20Real(unittest.TestCase):
    def real(self, word, flag=False, guard=GUARD):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        hooks = os.path.join(home, ".claude", "hooks")
        os.makedirs(hooks)
        state = {"chain-ledger.json": '{"9": ["check", "plan", "rewrite"]}'}
        if word is not None:
            state["chain-flow"] = word + "\n"
        if flag:
            state["chain-no-fable"] = "x"
        for n, t in state.items():
            with open(os.path.join(hooks, n), "w") as f:
                f.write(t)
        p = subprocess.run([sys.executable, SMOKE, "--guard", guard, "--real", "--opus-ticket", str(kitenv.OPUS_T), "--root", kitenv.ROOT], capture_output=True, text=True,
                           env={"HOME": home, "PATH": os.environ.get("PATH", "")})
        for n, t in state.items():
            with open(os.path.join(hooks, n)) as f:
                self.assertEqual(f.read(), t, n)
        return p.returncode, next((l for l in p.stdout.splitlines() if " 7 " in l), ""), p.stdout

    def test_each_word_is_proved(self):
        for word, flag in (("medium", False), ("medium", True), ("advanced", False), ("advanced2", False), ("advanced2", True),
                           ("advanced3", False), ("advanced3", True), (None, False)):
            with self.subTest(word=word, flag=flag):
                code, line, out = self.real(word, flag)
                self.assertTrue(line.startswith("OK"), out)
                self.assertIn(word or "medium", line)
                self.assertEqual(code, 0, out)

    def test_a_hook_that_reads_another_word_fails(self):
        with open(GUARD) as f:
            t = f.read()
        old = 'FLOW = open(_os.path.expanduser("~/.claude/hooks/chain-flow")).read().strip().lower() or "medium"'
        self.assertIn(old, t)
        bad = os.path.join(tempfile.mkdtemp(), "guard.py")
        self.addCleanup(shutil.rmtree, os.path.dirname(bad), True)
        with open(bad, "w") as f:
            f.write(t.replace(old, 'FLOW = "advanced2"'))
        code, line, out = self.real("medium", guard=bad)
        self.assertTrue(line.startswith("FAIL"), out)
        self.assertEqual(code, 1)


class TestFABT21SkillAtMedium(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(SKILL) as f:
            cls.t = f.read()
        cls.one = " ".join(cls.t.split())
        cls.medium = " ".join(cls.t.split("- In MEDIUM, ")[1].split("\n- ")[0].split())

    def test_a_failing_test_goes_to_the_dev_agent_in_every_flow(self):
        for gone in ("re-prompt after revise or red", "a red goes back to the planner", "A red run hop names"):
            self.assertNotIn(gone, self.one)
        self.assertIn("In every flow", self.one)
        self.assertIn("only when the expected line or the scope is wrong", self.one)
        self.assertRegex(self.one, r'"from":"run","to":"build","verdict":"mismatch"')

    def test_medium_says_which_model_a_call_takes(self):
        for needle in ('model: "sonnet", effort: "medium"', "context is Sonnet", "final are Opus", "plan T-<n> r2"):
            self.assertIn(needle, self.medium)
        self.assertIn("In every flow each `model:`", self.one)
        self.assertNotIn("(Sonnet, same agent", self.one)
        self.assertNotIn("A build prompt written by the lead or by Opus;", self.one)
        self.assertIn("The former models do not pass at MEDIUM or L3", self.one)

    def test_each_desk_command_says_who(self):
        bare = [self.t[m.start() - 25:m.end() + 25] for m in re.finditer(r"\bdesk (?:new|set|show|similar|move)\b(?= [\"'T{])", self.t)
                if not self.t[:m.start()].endswith("DESK_USER=manager ")]
        self.assertEqual(bare, [])
        self.assertGreaterEqual(self.t.count("DESK_USER=manager desk set"), 5)
        self.assertIn("`unknown_user`", self.t)


if __name__ == "__main__":
    unittest.main()
