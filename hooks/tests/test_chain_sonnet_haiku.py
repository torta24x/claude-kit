# FAB-T13 FAB-T14 FAB-T15 FAB-T16 FAB-T17 FAB-T18 FAB-T19 [sev:high] - at Advanced L1 and L2 Sonnet writes the
# tests and Haiku runs them (agent-chain-guard.py, the hem-fable-chain skill, the smoke check of the swap).
# Sonnet = writer, Haiku = runner; L1 and L2 only; the models of before (Opus test, Sonnet run) still pass there.
# FAB-T13 L1, L2 and a leftover, expired fable word: test on Sonnet and run on Haiku pass and are written down.
# FAB-T14 there: the models of before pass; every other model, or none, is refused and told the new one.
# FAB-T15 no leak: the opus-max ticket under a company root, medium, advanced3 and a fable word with time left stay as they were.
# FAB-T16 the "Fable off" flag: L1 and L2 as T13 and T14; L3 test and run need Opus at effort high.
# FAB-T17 the reminder: L1 and L2 name the new models; L3 and medium word for word as before.
# FAB-T18 the skill says what the hook does (each cell of the table), and holds the names and the test loop.
# FAB-T19 chain_guard_smoke.py says OK for the new hook, FAIL for an empty, broken, missing, old or other file.
# The hook runs as a subprocess in a made-up HOME; no test starts an agent.
# Env: GUARD = hook under test, SKILL = skill file, SMOKE = smoke script (default: the one beside this file).
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_chain_flow_levels import FULL, GUARD, WORDS, Base as LevelsBase
from test_chain_no_fable import NoFable

import kitenv  # noqa: E402

SKILL = kitenv.skill_path()
OT = kitenv.OPUS_T
SMOKE = os.environ.get("SMOKE") or os.path.join(HERE, "chain_guard_smoke.py")
READY = ["check", "plan", "rewrite"]
CNN = "/tmp" + kitenv.ROOT
CNN_LED = {f"{kitenv.NS}:{OT}": READY}


class Base(LevelsBase):
    """Each call has a made-up HOME. The live flow word is never read, not even to compare: the owner may switch it mid-run."""
    def setUp(self):
        pass

    def tearDown(self):
        pass


def levels():
    """(word, until) of each state that is L1 or L2: the two words, and a fable word whose time is over."""
    return (("advanced", None), ("advanced2", None), ("fable", int(time.time()) - 60), ("fable", None))


class New(Base):
    def new_models_pass(self):
        for word, until in levels():
            for desc, role, model in (("test T-9: x", "test", "sonnet"), ("run T-9 r1: x", "run", "haiku")):
                with self.subTest(word=word, until=until, role=role):
                    self.passes(word, desc, model, ledger={"9": READY}, until=until)
                    self.assertEqual(json.loads(self.get("chain-ledger.json")), {"9": sorted(READY + [role])})
                    if word == "fable":
                        self.assertEqual(self.get("chain-flow"), "advanced\n")

    def models_of_before_pass(self):
        for word, until in levels():
            for desc, model in (("test T-9: x", "opus"), ("run T-9 r1: x", "sonnet")):
                with self.subTest(word=word, until=until, desc=desc):
                    self.passes(word, desc, model, ledger={"9": READY}, until=until)

    def others_refused(self):
        for word, until in levels():
            for desc, want, bad in (("test T-9: x", "sonnet", ("fable", "haiku", None)),
                                    ("run T-9 r1: x", "haiku", ("fable", "opus", None))):
                for model in bad:
                    with self.subTest(word=word, until=until, desc=desc, model=model):
                        why = self.denied(f"must run on model '{want}'", word, desc, model, ledger={"9": READY}, until=until)
                        self.assertIn(f'Set model: "{want}"', why)
                        self.assertEqual(json.loads(self.get("chain-ledger.json")), {"9": READY}, "a refusal wrote the ledger")


class TestFABT13NewModels(New):
    def test_sonnet_writes_and_haiku_runs(self):
        self.new_models_pass()


class TestFABT14ModelsOfBefore(New):
    def test_the_models_of_before_still_pass(self):
        self.models_of_before_pass()

    def test_every_other_model_is_told_the_new_one(self):
        self.others_refused()


class TestFABT15NoLeak(Base):
    def test_opus_max_ticket_run_is_haiku_only_at_each_word(self):
        for word in WORDS:
            with self.subTest(word=word):
                self.passes(word, f"run T-{OT} r1: x", "haiku", ledger=CNN_LED, cwd=CNN)
                for bad in ("sonnet", "opus", "fable", None):
                    self.denied("must run on model 'haiku'", word, f"run T-{OT} r1: x", bad, ledger=CNN_LED, cwd=CNN)

    def test_opus_max_ticket_test_is_opus_at_effort_max_only_at_each_word(self):
        for word in WORDS:
            with self.subTest(word=word):
                self.passes(word, f"test T-{OT}: x", "opus", "max", ledger=CNN_LED, cwd=CNN)
                self.denied("effort 'max'", word, f"test T-{OT}: x", "opus", None, ledger=CNN_LED, cwd=CNN)
                for bad in ("sonnet", "haiku", "fable", None):
                    self.denied("must run on model 'opus'", word, f"test T-{OT}: x", bad, "max", ledger=CNN_LED, cwd=CNN)

    def test_the_same_number_in_another_repo_is_a_common_ticket(self):
        self.passes("advanced", f"run T-{OT} r1: x", "sonnet", ledger={str(OT): READY})

    def test_medium_takes_no_model_of_before(self):
        self.passes("medium", "test T-9: x", "sonnet", ledger={"9": FULL})
        self.passes("medium", "run T-9: x", "haiku", ledger={"9": FULL})
        for bad in ("opus", "fable", "haiku", None):
            self.denied("must run on model 'sonnet'", "medium", "test T-9: x", bad, ledger={"9": FULL})
        for bad in ("sonnet", "opus", "fable", None):
            self.denied("must run on model 'haiku'", "medium", "run T-9: x", bad, ledger={"9": FULL})

    def test_level_3_and_a_fable_word_with_time_left_take_only_fable(self):
        for word, until in (("advanced3", None), ("fable", int(time.time()) + 3600)):
            for desc in ("test T-9: x", "run T-9 r1: x"):
                with self.subTest(word=word, desc=desc):
                    self.passes(word, desc, "fable", ledger={"9": FULL}, until=until)
                    for bad in ("opus", "sonnet", "haiku", None):
                        self.denied("must run on model 'fable'", word, desc, bad, ledger={"9": FULL}, until=until)

    def test_only_test_and_run_got_a_second_model(self):
        for word in ("advanced", "advanced2"):
            for desc in ("build T-9: x", "rework T-9 r1: x"):
                with self.subTest(word=word, desc=desc):
                    self.denied("must run on model 'opus'", word, desc, "sonnet", ledger={"9": FULL})
            for desc in ("review T-9: x", "final T-9 r1: x", "context T-9 r1: x"):
                with self.subTest(word=word, desc=desc):
                    self.denied("must run on model", word, desc, "sonnet", ledger={"9": FULL})


class TestFABT16FableOff(NoFable, New):  # each call has the flag file chain-no-fable
    def test_level_1_and_2_do_not_feel_the_flag(self):
        self.new_models_pass()
        self.models_of_before_pass()
        self.others_refused()

    def test_level_3_needs_opus_at_effort_high(self):
        for desc in ("test T-9: x", "run T-9 r1: x"):
            with self.subTest(desc=desc):
                self.passes("advanced3", desc, "opus", "high", ledger={"9": FULL})
                self.denied("effort 'high'", "advanced3", desc, "opus", None, ledger={"9": FULL})
                for bad in ("sonnet", "haiku", "fable", None):
                    self.denied("must run on model 'opus'", "advanced3", desc, bad, "high", ledger={"9": FULL})


class TestFABT17Reminder(Base):
    HEAD = "hem-fable-chain reminder ({} flow): owner tasks go through the hem-fable-chain skill. "
    TAIL = " Descriptions like 'plan T-12 r1: ...'. Ad hoc helpers use 'ops:' or 'explore:'."

    def says(self, word, middle):
        res = self.call(word, "do a thing")
        self.assertNotIn("permissionDecision", res)
        self.assertEqual(res["additionalContext"], self.HEAD.format(word) + middle + self.TAIL)

    def test_level_1_and_2_name_the_new_models(self):
        line = "rewrite on Opus effort medium, then plan/check on Fable, build on Opus, test on Sonnet, run on Haiku"
        self.says("advanced", line + ".")
        self.says("advanced2", f"level 2: {line}; review, final and context on Fable.")

    def test_level_3_and_medium_as_before(self):
        self.says("advanced3", "level 3: every role on Fable (rewrite first).")
        self.says("medium", "rewrite on Opus effort medium, then plan r1 on Fable; later plan rounds, check, review, final on Opus; "
                            "build/rework on Sonnet effort medium; test on Sonnet; run on Haiku.")


# the desk's own rule for a cell it can read (src/docs-flows.mjs): any other text is "unread" on the Docs levels page
CELL = re.compile(r"^([a-z][a-z0-9.-]{1,20})(?:, (?:effort ([a-z]+)|no effort))?$")
IN_FORCE = re.compile(r"\b(medium|advanced(?:\s+l(?:evel\s*)?[123]|[23])?|fable)\b[^.\n]{0,40}\bin force\b", re.I)


class TestFABT18Skill(Base):
    @classmethod
    def setUpClass(cls):
        with open(SKILL) as f:
            cls.t = f.read()
        cls.lines = cls.t.splitlines()

    def part(self, start, end):
        a = next((i for i, l in enumerate(self.lines) if l.startswith(start)), None)
        self.assertIsNotNone(a, f"no line starts {start}")
        b = next(i for i, l in enumerate(self.lines) if i > a and l.startswith(end))
        return "\n".join(self.lines[a:b])

    def test_each_cell_of_the_table_passes_the_hook(self):
        at = next(i for i, l in enumerate(self.lines) if l.startswith("| Role (prefix) | MEDIUM |"))
        seen = []
        for line in self.lines[at + 2:]:
            if not line.startswith("|"):
                break
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            self.assertEqual(len(cells), 5, line)
            for part in re.sub(r"\s*\([^)]*\)\s*$", "", cells[0]).split(" / "):
                m = re.match(r"^([a-z]+) T-n(?: (r1|r2\+|rk))?$", part)
                self.assertTrue(m, part)
                role, rnd = m.group(1), 2 if m.group(2) == "r2+" else 1
                seen.append((role, rnd))
                for word, cell in zip(WORDS, cells[1:]):
                    with self.subTest(role=role, rnd=rnd, word=word, cell=cell):
                        got = CELL.match(cell)
                        self.assertTrue(got, "the desk cannot read this cell")
                        self.passes(word, f"{role} T-9 r{rnd}: x", got.group(1), got.group(2), ledger={"9": FULL})
        self.assertEqual(sorted(seen), sorted([("rewrite", 1), ("plan", 1), ("plan", 2), ("check", 1), ("context", 1), ("build", 1),
                                               ("rework", 1), ("test", 1), ("run", 1), ("review", 1), ("final", 1)]))

    def test_the_table_and_the_calls_name_sonnet_and_haiku(self):
        rows = {l.split("|")[1].split(" T-n")[0].strip(): [c.strip() for c in l.split("|")[2:6]] for l in self.lines
                if re.match(r"^\| (test|run) T-n", l)}
        self.assertEqual(rows, {"test": ["sonnet", "sonnet", "sonnet", "fable"], "run": ["haiku", "haiku", "haiku", "fable"]})
        s3 = self.part("## 3. Build and test", "## 4. Review")
        self.assertIn('Agent(model: "opus", description: "build T-<n>', s3)
        self.assertIn('Agent(model: "sonnet", description: "test T-<n>', s3)
        self.assertIn('Agent(model: "haiku", description: "run T-<n>', s3)
        for old in ('Agent(model: "opus", description: "test T-<n>', 'Agent(model: "sonnet", description: "run T-<n>'):
            self.assertNotIn(old, self.t)
        models = [l for l in self.lines if l.startswith("Models (")]
        self.assertEqual(len(models), 4, models)
        l1 = next(l for l in models if l.startswith("Models (ADVANCED L1"))
        self.assertIn("test = sonnet", l1)
        self.assertIn("run = haiku", l1)

    def test_the_models_of_before_are_named_with_their_limits(self):
        block = self.part("- Rule note: at L1 and L2", "- Switch only on")
        for needle in ("still pass", "L1 and L2", "not owner words"):
            self.assertIn(needle, " ".join(block.split()))

    def test_no_line_says_a_level_is_in_force(self):  # the word file says it; the desk reports each such line
        self.assertEqual([l for l in self.lines if IN_FORCE.search(l)], [])

    def test_the_names_of_the_agents(self):
        names = [l for l in self.lines if l.startswith("Names: the desk makes each name")]
        self.assertEqual(len(names), 1)
        for needle in ("W Rewrite agent", "P Plan agent", "C Check agent", "X Context agent", "D Dev agent", "T Test agent, writer / runner",
                       "R Review agent", "part W2"):
            self.assertIn(needle, names[0])
        self.assertNotIn("module W2", names[0])  # the desk prints "part W2" (ruling R11)

    def test_the_test_loop(self):
        s3 = " ".join(self.part("### Test loop", "## 4. Review").split())
        for needle in ("expectedSheet", '"sheetBase":0', "addRuns", '"sheetRev"', '"match"', "--workers", "BASE_URL", "HEAD_URL",
                       "__OPS_DIR__/scratch/testloop/T-<n>/", "r<k>.json", "`Look:`", "never judges a picture", "round 10",
                       "Testing successful", "SendMessage, same agent", "an older desk: stop and tell the lead", "needs the owner"):
            self.assertIn(needle, s3)
        self.assertNotIn("scratch/shots", self.t)  # one picture folder, the one the desk reads (ruling R6)


    def test_each_desk_command_says_who_calls(self):  # with no DESK_USER the desk answers unknown_user and writes nothing
        calls = list(re.finditer(r"""(\S+ )?\bdesk (?:set|show|move|new|similar|claim|autofill) (?:T-|'|")""", self.t))
        self.assertGreaterEqual(len([c for c in calls if c.group(0).endswith("T-") and self.t[c.end():].startswith("<n>")]), 4, "the test loop")
        for c in calls:
            line = self.t[:c.start()].count("\n") + 1
            with self.subTest(line=line):
                self.assertRegex(c.group(1) or "", r"DESK_USER=\S+ $", c.group(0))


class TestFABT19Smoke(Base):
    def setUp(self):
        super().setUp()
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        with open(GUARD) as f:
            self.new = f.read()

    def file(self, name, text):
        p = os.path.join(self.dir, name)
        with open(p, "w") as f:
            f.write(text)
        return p

    def old_text(self):
        """The hook of before, made from the one under test: its table, its reminder, no second model."""
        t = self.new
        for new, old in (('"test": "sonnet", "review": "opus", "run": "haiku", "final": "opus", "rework": "opus"',
                          '"test": "opus", "review": "opus", "run": "sonnet", "final": "opus", "rework": "opus"'),
                         ("build on Opus, test on Sonnet, run on Haiku", "build/test on Opus, run on Sonnet"),
                         ('{"test": "opus", "run": "sonnet"}.get(role)', "None")):
            self.assertIn(new, t)
            t = t.replace(new, old)
        return t

    def smoke(self, path, *more, sha=None, word="advanced2"):
        self.assertTrue(os.path.exists(SMOKE), f"no smoke script: {SMOKE}")
        home = os.path.join(self.dir, "home")
        hooks = os.path.join(home, ".claude", "hooks")
        os.makedirs(hooks, exist_ok=True)
        state = {"chain-flow": word + "\n", "chain-ledger.json": '{"9": ["plan"]}'}
        for name, text in state.items():
            with open(os.path.join(hooks, name), "w") as f:
                f.write(text)
        if sha is None:
            sha = "0" * 64
            if os.path.exists(path):
                with open(path, "rb") as f:
                    sha = hashlib.sha256(f.read()).hexdigest()
        p = subprocess.run([sys.executable, SMOKE, "--guard", path, "--sha", sha, "--opus-ticket", str(OT), "--root", kitenv.ROOT, *more], capture_output=True, text=True, cwd=self.dir,
                           env={"HOME": home, "PATH": os.environ.get("PATH", "")})
        self.assertNotIn("Traceback", p.stderr)
        for name, text in state.items():
            with open(os.path.join(hooks, name)) as f:
                self.assertEqual(f.read(), text, f"the smoke check moved {name}")
        return p

    def fails(self, path, *more, **k):
        p = self.smoke(path, *more, **k)
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("FAIL", p.stdout)
        return p.stdout

    def test_the_new_hook_is_ok(self):
        p = self.smoke(self.file("guard.py", self.new))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertNotIn("FAIL", p.stdout)
        self.assertGreaterEqual(p.stdout.count("OK"), 6, p.stdout)

    def test_an_empty_file_fails(self):  # it lets every call pass in silence: only the ledger tells
        self.fails(self.file("guard.py", ""))

    def test_an_empty_file_fails_on_the_passes_too(self):
        out = self.fails(self.file("guard.py", ""))
        for want in ("test on sonnet passes", "run on haiku passes"):  # no output is no proof of a pass
            self.assertRegex(out, rf"(?m)^FAIL .*{want}")

    def test_a_broken_file_fails(self):
        self.fails(self.file("guard.py", self.new + "\ndef broken(:\n"))

    def test_a_missing_file_fails(self):
        self.fails(os.path.join(self.dir, "none.py"))

    def test_the_old_hook_fails(self):
        old = self.file("guard.py", self.old_text())
        self.fails(old)
        p = self.smoke(old, "--expect", "old")  # the way back: the old file is what is wanted
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_the_new_hook_fails_where_the_old_one_is_wanted(self):
        self.fails(self.file("guard.py", self.new), "--expect", "old")

    def test_a_wrong_sha_fails(self):
        self.fails(self.file("guard.py", self.new), sha="0" * 64)

    def test_the_real_home_is_proved_at_medium_too(self):  # "real" is the made-up HOME here; its word is medium
        for word in ("medium", "advanced", "advanced2"):
            with self.subTest(word=word):
                p = self.smoke(self.file("guard.py", self.new), "--real", word=word)
                self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
                self.assertRegex(p.stdout, r"(?m)^OK +7 ")
                self.assertNotIn("NOTE", p.stdout)

    def test_the_real_home_line_fails_when_only_medium_is_wrong(self):
        row = '"test": "sonnet", "review": "opus", "run": "haiku", "final": "opus", "rework": "sonnet"'
        self.assertEqual(self.new.count(row), 1)
        out = self.fails(self.file("guard.py", self.new.replace(row, row.replace("sonnet", "opus", 1))), "--real", word="medium")
        self.assertEqual(len(re.findall(r"(?m)^FAIL +\d", out)), 1, out)
        self.assertRegex(out, r"(?m)^FAIL +7 ")

    def test_a_leak_into_opus_max_ticket_fails(self):
        self.assertIn("not opus_max_ticket and FLOW", self.new)
        self.fails(self.file("guard.py", self.new.replace("not opus_max_ticket and FLOW", "FLOW")))


if __name__ == "__main__":
    unittest.main()
