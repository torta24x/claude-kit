# FAB-T6 FAB-T7 FAB-T8 FAB-T9 FAB-T10 FAB-T11 FAB-T12 - the three Advanced levels in agent-chain-guard.py.
# advanced = L1, advanced2 = L2 (Fable required on review, final, context), advanced3 = L3 (every role on Fable,
# no effort rule, no timer).
# FAB-T6 model per word and role. FAB-T7 sonnet-build tickets. FAB-T8 opus-max ticket under a company root.
# FAB-T9 rewrite effort. FAB-T10 order gate. FAB-T11 odd words, leftover fable, until file, reminder.
# FAB-T12 parity with the desk (DESK_REPO).
# The hook runs as a subprocess in its own temp HOME; each test ends with a proof that the real flow files did not move.
# Env: GUARD = guard under test (default: the rendered kit hook), DESK_REPO = desk checkout for FAB-T12.
import json, os, pwd, shutil, subprocess, sys, tempfile, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kitenv  # noqa: E402

GUARD = os.environ.get("GUARD") or kitenv.hook("agent-chain-guard.py")
OT = kitenv.OPUS_T
ST = kitenv.SONNET_T[-1]
OTHER = 59  # a ticket in no exception list
REAL_HOOKS = os.path.join(pwd.getpwuid(os.getuid()).pw_dir, ".claude", "hooks")  # not $HOME: a caller may have moved it
WORDS = ("medium", "advanced", "advanced2", "advanced3")
MODELS = ("fable", "opus", "sonnet", "haiku")
FULL = ["rewrite", "plan", "check", "build", "run", "final"]
# Typed from the plan table 2.2: (role, round) -> model per word, in the order of WORDS.
TABLE = {
    ("rewrite", 1): ("opus", "opus", "opus", "fable"),
    ("plan", 1): ("fable", "fable", "fable", "fable"),
    ("plan", 2): ("opus", "fable", "fable", "fable"),
    ("check", 1): ("opus", "fable", "fable", "fable"),
    ("context", 1): ("sonnet", "opus", "fable", "fable"),
    ("build", 1): ("sonnet", "opus", "opus", "fable"),
    ("rework", 1): ("sonnet", "opus", "opus", "fable"),
    ("test", 1): ("sonnet", "sonnet", "sonnet", "fable"),
    ("run", 1): ("haiku", "haiku", "haiku", "fable"),
    ("review", 1): ("opus", "opus", "fable", "fable"),
    ("final", 1): ("opus", "opus", "fable", "fable"),
}
# the models of before still pass at L1 and L2, beside the model of the table.
ACCEPTED = {("advanced", "test"): "opus", ("advanced2", "test"): "opus",
            ("advanced", "run"): "sonnet", ("advanced2", "run"): "sonnet"}
EFFORT = {("medium", "rewrite"): "medium", ("advanced", "rewrite"): "medium", ("advanced2", "rewrite"): "medium",
          ("medium", "build"): "medium", ("medium", "rework"): "medium"}


def real_state():
    """Bytes and mtime of the real word file and until file; None = the file is not there."""
    out = {}
    for name in ("chain-flow", "chain-flow-until"):
        p = os.path.join(REAL_HOOKS, name)
        try:
            with open(p, "rb") as f:
                out[name] = (f.read(), os.stat(p).st_mtime_ns)
        except FileNotFoundError:
            out[name] = None
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self._real = real_state()

    def tearDown(self):
        self.assertEqual(real_state(), self._real, "the real ~/.claude/hooks flow files moved")

    def call(self, word, desc, model=None, effort=None, ledger=None, cwd="/tmp/x", until=None):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        self.hooks = os.path.join(home, ".claude", "hooks")
        os.makedirs(self.hooks)
        self.put("chain-flow", word + "\n")
        if until is not None:
            self.put("chain-flow-until", str(until))
        if ledger is not None:
            self.put("chain-ledger.json", json.dumps(ledger))
        ti = {"description": desc, "prompt": "x"}
        if model:
            ti["model"] = model
        if effort:
            ti["effort"] = effort
        p = subprocess.run([sys.executable, GUARD], capture_output=True, text=True,
                           input=json.dumps({"tool_name": "Agent", "cwd": cwd, "tool_input": ti}),
                           env={"HOME": home, "PATH": os.environ.get("PATH", ""), "CHAIN_BOOST_UNTIL": "0"})
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)["hookSpecificOutput"] if p.stdout.strip() else None

    def put(self, name, text):
        with open(os.path.join(self.hooks, name), "w") as f:
            f.write(text)

    def get(self, name):
        p = os.path.join(self.hooks, name)
        if not os.path.exists(p):
            return None
        with open(p) as f:
            return f.read()

    def passes(self, *a, **k):
        res = self.call(*a, **k)
        self.assertIsNone(res, (a, k, res))

    def denied(self, needle, *a, **k):
        res = self.call(*a, **k)
        self.assertEqual((res or {}).get("permissionDecision"), "deny", (a, k, res))
        self.assertIn(needle, res["permissionDecisionReason"], (a, k))
        return res["permissionDecisionReason"]


def desc_of(role, rnd, ticket="T-9"):
    return f"{role} {ticket} r{rnd}: x"


class TestFABT6Models(Base):
    def test_each_word_and_role(self):
        for i, word in enumerate(WORDS):
            for (role, rnd), row in TABLE.items():
                with self.subTest(word=word, role=role, rnd=rnd):
                    d, eff = desc_of(role, rnd), EFFORT.get((word, role))
                    self.passes(word, d, row[i], eff, ledger={"9": FULL})
                    for bad in [m for m in MODELS if m not in (row[i], ACCEPTED.get((word, role)))] + [None]:
                        self.denied(f"must run on model '{row[i]}'", word, d, bad, eff, ledger={"9": FULL})

    def test_l2_requires_fable_not_only_allows_it(self):
        for role in ("review", "final", "context"):
            with self.subTest(role=role):
                why = self.denied("must run on model 'fable' (got 'opus')", "advanced2", f"{role} T-9: x", "opus",
                                  ledger={"9": FULL})
                self.assertIn("advanced2 flow", why)

    def test_medium_build_effort_and_no_effort_rule_above(self):
        for role in ("build", "rework"):
            self.denied("effort 'medium'", "medium", f"{role} T-9: x", "sonnet", ledger={"9": FULL})
            for word, model in (("advanced", "opus"), ("advanced2", "opus"), ("advanced3", "fable")):
                for eff in (None, "high"):
                    self.passes(word, f"{role} T-9: x", model, eff, ledger={"9": FULL})


class TestFABT7SonnetBuild(Base):
    def test_exception_per_level(self):
        for t in (str(n) for n in kitenv.SONNET_T):
            for desc in (f"build T-0{t}: x", f"build T-{t}: x"):
                led = {t: ["plan", "check"]}
                with self.subTest(desc=desc):
                    self.passes("advanced", desc, "sonnet", ledger=led)
                    self.passes("advanced2", desc, "sonnet", ledger=led)
                    self.denied("must run on model 'fable'", "advanced3", desc, "sonnet", ledger=led)

    def test_only_those_tickets_and_only_build(self):
        for word in ("advanced", "advanced2"):
            with self.subTest(word=word):
                self.denied("must run on model 'opus'", word, f"build T-{OTHER}: x", "sonnet", ledger={str(OTHER): FULL})
                            # a Sonnet test passes on every ticket now, so "only build" (the sonnet-build exception) is shown by rework
                self.denied("must run on model 'opus'", word, f"rework T-{ST}: x", "sonnet", ledger={str(ST): FULL})
                self.passes(word, f"test T-{ST}: x", "sonnet", ledger={str(ST): FULL})


class TestFABT8OpusMax(Base):
    CNN = "/tmp" + kitenv.ROOT
    LED = {f"{kitenv.NS}:{OT}": ["rewrite", "plan", "check"]}

    def test_same_at_each_word(self):
        for word in WORDS:
            with self.subTest(word=word):
                k = {"ledger": self.LED, "cwd": self.CNN}
                for role in ("build", "test"):
                    self.passes(word, f"{role} T-{OT}: x", "opus", "max", **k)
                    self.denied("effort 'max'", word, f"{role} T-{OT}: x", "opus", "high", **k)
                    self.denied("must run on model 'opus'", word, f"{role} T-{OT}: x", "fable", "max", **k)
                self.passes(word, f"run T-{OT}: x", "haiku", **k)
                self.denied("must run on model 'haiku'", word, f"run T-{OT}: x", "fable", **k)
                self.passes(word, f"context T-{OT}: x", "sonnet", **k)
                self.passes(word, f"review T-{OT}: x", "opus", **k)
                self.passes(word, f"rewrite T-{OT}: x", "opus", "medium", **k)

    def test_rewrite_still_needs_effort_medium_at_each_word(self):
        for word in WORDS:
            for eff in (None, "high"):
                with self.subTest(word=word, eff=eff):
                    self.denied("effort 'medium'", word, f"rewrite T-{OT}: x", "opus", eff, ledger={}, cwd=self.CNN)

    def test_opus_max_order_text_names_the_opus_rewrite(self):  # its rewrite runs on Opus at every word
        for word in WORDS:
            with self.subTest(word=word):
                self.denied("Run the Opus rewrite (effort medium) first", word, f"plan T-{OT} r1: x", "opus", ledger={}, cwd=self.CNN)

    def test_other_cwd_has_no_exception(self):
        self.denied("must run on model 'fable'", "advanced3", f"build T-{OT}: x", "opus", "max", ledger={str(OT): FULL})


class TestFABT9RewriteEffort(Base):
    def test_l1_l2_need_effort_medium(self):
        for word in ("medium", "advanced", "advanced2"):
            for eff in (None, "high", "max"):
                with self.subTest(word=word, eff=eff):
                    self.denied("effort 'medium'", word, "rewrite T-9: x", "opus", eff)

    def test_l3_opus_is_told_the_model_never_the_effort(self):
        for eff in (None, "medium", "high"):
            with self.subTest(eff=eff):
                why = self.denied("model 'fable'", "advanced3", "rewrite T-9: x", "opus", eff)
                self.assertNotIn("Set effort", why)

    def test_l3_fable_needs_no_effort(self):
        self.passes("advanced3", "rewrite T-9: x", "fable")
        self.assertEqual(json.loads(self.get("chain-ledger.json")), {"9": ["rewrite"]})


class TestFABT10Order(Base):
    def model(self, word, role):
        return TABLE[(role, 1)][WORDS.index(word)]

    def blocked(self, needle, word, role, have):
        led = {"9": have}
        why = self.denied(needle, word, f"{role} T-9 r1: x", self.model(word, role), EFFORT.get((word, role)), ledger=led)
        self.assertEqual(self.get("chain-ledger.json"), json.dumps(led), "a denial wrote the ledger")
        return why

    def test_no_stage_is_skipped(self):
        for word in WORDS:
            with self.subTest(word=word):
                self.blocked("before rewrite T-9", word, "plan", [])
                self.blocked("before plan T-9", word, "check", ["rewrite"])
                for role in ("build", "test", "run", "review"):
                    self.blocked("before check T-9", word, role, ["rewrite", "plan"])
                self.blocked("before build, run T-9", word, "final", ["rewrite", "plan", "check"])
                self.blocked("before run T-9", word, "final", ["rewrite", "plan", "check", "build"])
                self.blocked("before final T-9", word, "rework", ["rewrite", "plan", "check", "build", "run"])

    def test_rewrite_text_names_the_model_of_the_word(self):
        for word in WORDS:
            with self.subTest(word=word):
                why = self.blocked("before rewrite T-9", word, "plan", [])
                if word == "advanced3":
                    self.assertIn("Run the Fable rewrite first", why)
                    self.assertNotIn("Opus", why)
                else:
                    self.assertEqual(why, "hem-fable-chain: 'plan T-9 r1' before rewrite T-9. Run the Opus rewrite "
                                          "(effort medium) first; no stage is skipped.")

    def test_a_pass_writes_the_ledger(self):
        for word in WORDS:
            with self.subTest(word=word):
                self.passes(word, "check T-9: x", self.model(word, "check"), ledger={"9": ["plan"]})
                self.assertEqual(json.loads(self.get("chain-ledger.json")), {"9": ["check", "plan"]})


class TestFABT11Words(Base):
    def test_unknown_word_is_medium(self):
        for word in ("advanced4", "advanced1", "level3", ""):
            with self.subTest(word=word):
                self.passes(word, "run T-9: x", "haiku", ledger={"9": FULL})
                self.denied("must run on model 'sonnet'", word, "test T-9: x", "fable", ledger={"9": FULL})

    def test_leftover_fable_with_time_left(self):
        end = str(int(time.time()) + 3600)
        self.passes("fable", "build T-9: x", "fable", ledger={"9": FULL}, until=end)
        self.assertEqual((self.get("chain-flow"), self.get("chain-flow-until")), ("fable\n", end))

    def test_leftover_fable_with_time_left_is_the_l3_map(self):
        end = str(int(time.time()) + 3600)
        for role, rnd in TABLE:
            with self.subTest(role=role, rnd=rnd):
                self.passes("fable", desc_of(role, rnd), "fable", ledger={"9": FULL}, until=end)
                self.denied("must run on model 'fable'", "fable", desc_of(role, rnd), "opus", ledger={"9": FULL}, until=end)
        self.denied("Run the Fable rewrite first", "fable", "plan T-9 r1: x", "fable", ledger={}, until=end)

    def test_leftover_fable_over_or_without_until_is_l1(self):
        for until in (int(time.time()) - 60, "garbage", None):
            with self.subTest(until=until):
                self.passes("fable", "build T-9: x", "opus", ledger={"9": FULL}, until=until)
                self.assertEqual(self.get("chain-flow"), "advanced\n")
                self.denied("must run on model 'opus'", "fable", "build T-9: x", "fable", ledger={"9": FULL}, until=until)

    def test_until_beside_a_level_word_changes_nothing(self):
        for word in ("advanced", "advanced2", "advanced3"):
            for until in (str(int(time.time()) - 60), str(int(time.time()) + 3600)):
                with self.subTest(word=word, until=until):
                    model = TABLE[("review", 1)][WORDS.index(word)]
                    self.passes(word, "review T-9: x", model, ledger={"9": FULL}, until=until)
                    self.assertEqual((self.get("chain-flow"), self.get("chain-flow-until")), (word + "\n", until))
                    self.denied(f"'{model}'", word, "review T-9: x", "sonnet", ledger={"9": FULL}, until=until)

    def reminder(self, word):
        res = self.call(word, "do a thing")
        self.assertNotIn("permissionDecision", res)
        return res["additionalContext"]

    def test_reminder_per_level(self):
        l2, l3 = self.reminder("advanced2"), self.reminder("advanced3")
        self.assertIn("level 2", l2)
        self.assertRegex(l2, r"(?i)review, final(,| and) context[^.;]* fable|fable[^.;]*review, final(,| and) context")
        self.assertIn("level 3", l3)
        self.assertRegex(l3, r"(?i)every role[^.;]* fable")
        for t in (l2, l3):
            self.assertNotIn("timer", t)
        self.assertEqual(self.reminder("advanced"),
                         "hem-fable-chain reminder (advanced flow): owner tasks go through the hem-fable-chain skill. "
                                              "rewrite on Opus effort medium, then plan/check on Fable, build on Opus, test on Sonnet, run on Haiku. "
                         "Descriptions like 'plan T-12 r1: ...'. Ad hoc helpers use 'ops:' or 'explore:'.")


class TestFABT12DeskParity(Base):
    def test_guard_and_desk_agree(self):
        repo = os.environ.get("DESK_REPO")
        if not repo:
            self.skipTest("DESK_REPO not set")
        js = ("const m=await import(process.argv[1]);const [w,k]=JSON.parse(process.argv[2]);console.log(JSON.stringify("
              "w.flatMap(f=>k.map(([r,n])=>[f,r,n,m.expectedModel(f,r,n),m.expectedEffort(f,r)]))))")
        p = subprocess.run(["node", "--input-type=module", "-e", js, os.path.join(os.path.abspath(repo), "src", "chain-flow.mjs"),
                            json.dumps([WORDS, list(TABLE)])], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        rows = json.loads(p.stdout)
        self.assertEqual(len(rows), len(WORDS) * len(TABLE))
        for word, role, rnd, model, eff in rows:
            with self.subTest(word=word, role=role, rnd=rnd, desk=(model, eff)):
                self.assertIn(model, MODELS)
                k = {"ledger": {"9": FULL}}
                self.passes(word, desc_of(role, rnd), model, eff, **k)
                self.denied("must run on model", word, desc_of(role, rnd), "haiku" if model != "haiku" else "opus", eff, **k)
                if eff:
                    self.denied(f"effort '{eff}'", word, desc_of(role, rnd), model, None, **k)


if __name__ == "__main__":
    unittest.main()
