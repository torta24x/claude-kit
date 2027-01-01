# FLW-T33 FLW-T34 FLW-T35 FLW-T36 FLW-T35b - agent-chain-guard.py (stdlib unittest, hook run as a subprocess).
# FLW-T33 rewrite prefix: opus + effort medium in both flows and the opus-max exception; other models / efforts denied.
# FLW-T34 plan r1 gate: plan r1 needs a rewrite (or an existing plan) in the ledger; r2+ never gated; denial writes nothing.
# FLW-T35 nothing else moved: the nine old roles keep their models, order texts, passes and reminder.
# FLW-T36 skill and maps agree: SKILL.md carries the rewrite step; chain-flow.mjs says opus/medium (needs DESK_REPO).
# FLW-T35b Fable boost end = boost_end(fixed date, CHAIN_BOOST_UNTIL); env only shortens or switches off ("0").
import ast, json, os, shutil, subprocess, sys, tempfile, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitenv  # noqa: E402

GUARD = os.environ.get("GUARD") or kitenv.hook("agent-chain-guard.py")
SKILL = kitenv.skill_path()
OWNER_BOOST_END = 1797888600  # boost window end, epoch seconds
OT = kitenv.OPUS_T            # opus-max exception ticket
ST = kitenv.SONNET_T[0]       # sonnet-build exception ticket
XCWD = "/tmp" + kitenv.ROOT   # a cwd under the company root


class Base(unittest.TestCase):
    def run_hook(self, desc, model=None, effort=None, flow="medium", ledger=None, cwd="/tmp/x", tool="Agent",
                 raw=None, extra=None, boost="0"):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        hooks = os.path.join(home, ".claude", "hooks")
        os.makedirs(hooks)
        open(os.path.join(hooks, "chain-flow"), "w").write(flow)
        led_p = os.path.join(hooks, "chain-ledger.json")
        if ledger is not None:
            open(led_p, "w").write(json.dumps(ledger))
        ti = {"description": desc}
        if model is not None:
            ti["model"] = model
        if effort is not None:
            ti["effort"] = effort
        ti.update(extra or {})
        payload = raw if raw is not None else json.dumps({"tool_name": tool, "cwd": cwd, "tool_input": ti})
        p = subprocess.run([sys.executable, GUARD], input=payload, capture_output=True, text=True,
                           env={"HOME": home, "PATH": os.environ.get("PATH", ""), "CHAIN_BOOST_UNTIL": boost})
        self.last_ledger_path = led_p
        out = p.stdout.strip()
        self.assertEqual(p.returncode, 0, p.stderr)
        res = json.loads(out) if out else None
        return res, led_p

    def deny(self, res):
        return bool(res) and res["hookSpecificOutput"].get("permissionDecision") == "deny"

    def reason(self, res):
        return res["hookSpecificOutput"].get("permissionDecisionReason", "")

    def ledger(self, p):
        return json.load(open(p)) if os.path.exists(p) else None

    def assertPass(self, res):
        self.assertIsNone(res, res)

    def assertDenied(self, res, *needles):
        self.assertTrue(self.deny(res), res)
        for n in needles:
            self.assertIn(n, self.reason(res))


class TestFLWT33RewritePrefix(Base):
    def test_passes_both_flows(self):
        for flow in ("medium", "advanced"):
            for d in ("rewrite T-21: x", "rewrite T-21 r1: x"):
                res, _ = self.run_hook(d, "opus", "medium", flow=flow)
                self.assertPass(res)

    def test_wrong_model_denied(self):
        for flow in ("medium", "advanced"):
            for model in ("fable", "sonnet", None):
                res, _ = self.run_hook("rewrite T-21: x", model, "medium", flow=flow)
                self.assertDenied(res, "must run on model 'opus'")

    def test_effort_must_be_medium(self):
        for flow in ("medium", "advanced"):
            for eff in (None, "high", "low", "max"):
                res, _ = self.run_hook("rewrite T-21: x", "opus", eff, flow=flow)
                self.assertDenied(res, "effort 'medium'")

    def test_ledger_gains_rewrite(self):
        res, p = self.run_hook("rewrite T-21: x", "opus", "medium")
        self.assertPass(res)
        self.assertEqual(self.ledger(p), {"21": ["rewrite"]})

    def test_opus_max_ticket(self):
        res, _ = self.run_hook(f"rewrite T-{OT}: x", "opus", "medium", flow="advanced", cwd=XCWD)
        self.assertPass(res)
        res, _ = self.run_hook(f"rewrite T-{OT}: x", "opus", None, flow="advanced", cwd=XCWD)
        self.assertDenied(res, "effort")


class TestFLWT34PlanGate(Base):
    def test_plan_r1_without_rewrite_denied(self):
        for flow, model in (("medium", "fable"), ("advanced", "fable")):
            res, _ = self.run_hook("plan T-60 r1: x", model, flow=flow)
            self.assertDenied(res, "before rewrite T-60", "Run the Opus rewrite (effort medium) first; no stage is skipped.")

    def test_exact_text(self):
        res, _ = self.run_hook("plan T-60 r1: x", "fable")
        self.assertEqual(self.reason(res),
                         "hem-fable-chain: 'plan T-60 r1' before rewrite T-60. Run the Opus rewrite (effort medium) first; no stage is skipped.")

    def test_plan_r1_after_rewrite_passes(self):
        res, _ = self.run_hook("plan T-60 r1: x", "fable", ledger={"60": ["rewrite"]})
        self.assertPass(res)

    def test_existing_plan_exempt(self):
        res, p = self.run_hook("plan T-60 r1: x", "fable", ledger={"60": ["plan"]})
        self.assertPass(res)

    def test_plan_r2_not_gated(self):
        res, _ = self.run_hook("plan T-60 r2: x", "opus", "medium")
        if res is not None:
            self.assertNotIn("rewrite", json.dumps(res))
        self.assertPass(res)

    def test_same_ticket_key(self):
        res, p = self.run_hook("rewrite T-60: x", "opus", "medium")
        self.assertPass(res)
        led = self.ledger(p)
        self.assertEqual(list(led), ["60"])
        res2 = subprocess.run([sys.executable, GUARD], capture_output=True, text=True,
                              env={"HOME": os.path.dirname(os.path.dirname(os.path.dirname(p))), "PATH": os.environ.get("PATH", "")},
                              input=json.dumps({"tool_name": "Agent", "cwd": "/tmp/x",
                                                "tool_input": {"description": "plan T-60 r1: x", "model": "fable"}}))
        self.assertEqual(res2.stdout.strip(), "")

    def test_denied_call_writes_nothing(self):
        res, p = self.run_hook("plan T-60 r1: x", "fable")
        self.assertDenied(res)
        self.assertFalse(os.path.exists(p))
        seeded = {"7": ["plan", "check"]}
        res, p = self.run_hook("plan T-60 r1: x", "fable", ledger=seeded)
        self.assertDenied(res)
        self.assertEqual(open(p).read(), json.dumps(seeded))

    def test_no_round_is_r1(self):
        res, _ = self.run_hook("plan T-60: x", "fable")
        self.assertDenied(res, "before rewrite T-60")


class TestFLWT35NothingElseMoved(Base):
    FULL = {"9": ["rewrite", "plan", "check", "build", "run", "final"]}
    MED = [("plan T-9 r1: x", "fable"), ("plan T-9 r2: x", "opus"), ("check T-9: x", "opus"), ("context T-9: x", "sonnet"),
           ("build T-9: x", "sonnet"), ("test T-9: x", "sonnet"), ("review T-9: x", "opus"), ("run T-9: x", "haiku"),
           ("final T-9: x", "opus"), ("rework T-9: x", "sonnet")]
    ADV = [("plan T-9 r1: x", "fable"), ("plan T-9 r2: x", "fable"), ("check T-9: x", "fable"), ("context T-9: x", "opus"),
           ("build T-9: x", "opus"), ("test T-9: x", "sonnet"), ("review T-9: x", "opus"), ("run T-9: x", "haiku"),
           ("final T-9: x", "opus"), ("rework T-9: x", "opus")]
    # at advanced test = sonnet and run = haiku; the models of before still pass there (FAB-T14 pins that).
    BEFORE = {("advanced", "test"): "opus", ("advanced", "run"): "sonnet"}

    def test_models(self):
        for flow, table in (("medium", self.MED), ("advanced", self.ADV)):
            for desc, model in table:
                eff = "medium" if flow == "medium" and desc.split()[0] in ("build", "rework") else None
                res, _ = self.run_hook(desc, model, eff, flow=flow, ledger=self.FULL)
                self.assertPass(res)
                for bad in ("fable", "opus", "sonnet", "haiku"):
                    if bad in (model, self.BEFORE.get((flow, desc.split()[0]))):
                        continue
                    res, _ = self.run_hook(desc, bad, eff, flow=flow, ledger=self.FULL)
                    self.assertDenied(res, f"must run on model '{model}'")

    def test_build_rework_effort(self):
        for d in ("build T-9: x", "rework T-9: x"):
            res, _ = self.run_hook(d, "sonnet", None, ledger=self.FULL)
            self.assertDenied(res, "effort 'medium'")

    def test_order_texts(self):
        res, _ = self.run_hook("check T-60: x", "opus")
        self.assertDenied(res, "Run the Fable plan first")
        res, _ = self.run_hook("final T-60: x", "opus", ledger={"60": ["plan", "check"]})
        self.assertDenied(res, "before build, run", "Run the Fable build first")

    def test_free_passes(self):
        res, _ = self.run_hook("anything", None, extra={"subagent_type": "fork"})
        self.assertPass(res)
        for d in ("ops: x", "explore: x"):
            res, _ = self.run_hook(d)
            self.assertPass(res)
        res, _ = self.run_hook("plan T-1 r1: x", tool="Bash")
        self.assertPass(res)

    def test_garbage_stdin(self):
        res, _ = self.run_hook("", raw="not json {")
        self.assertPass(res)

    def test_sonnet_build_ticket_advanced(self):
        res, _ = self.run_hook(f"build T-{ST}: x", "sonnet", flow="advanced", ledger={str(ST): ["plan", "check"]})
        self.assertPass(res)

    def test_reminder_names_rewrite(self):
        for flow in ("medium", "advanced"):
            res, _ = self.run_hook("do a thing", flow=flow)
            self.assertFalse(self.deny(res))
            self.assertIn("rewrite", res["hookSpecificOutput"]["additionalContext"])


class TestFLWT36SkillAgrees(Base):
    def test_skill_text(self):
        self.assertTrue(os.path.exists(SKILL), SKILL)
        t = open(SKILL).read()
        self.assertTrue(any(l.startswith("| rewrite T-n") for l in t.splitlines()), "flows row")
        for needle in ("## 0b. Rewrite", 'description: "rewrite T-<n>:', "rewrite T-n:", "plan r1 needs rewrite",
                       "a plan r1 without its rewrite node"):
            self.assertIn(needle, t)
        self.assertGreaterEqual(t.count("rewrite = opus @medium"), 2)

    def test_hook_says_opus_medium(self):
        res, _ = self.run_hook("rewrite T-21: x", "fable", "medium")
        self.assertDenied(res, "'opus'")
        res, _ = self.run_hook("rewrite T-21: x", "opus", "high")
        self.assertDenied(res, "'medium'")

    def test_chain_flow_maps(self):
        repo = os.environ.get("DESK_REPO")
        if not repo:
            self.skipTest("DESK_REPO not set")
        js = ("const m=await import(process.argv[1]);console.log(JSON.stringify([m.expectedModel('medium','rewrite'),"
              "m.expectedModel('advanced','rewrite'),m.expectedEffort('medium','rewrite'),m.expectedEffort('advanced','rewrite')]))")
        p = subprocess.run(["node", "--input-type=module", "-e", js, os.path.join(repo, "src", "chain-flow.mjs")],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), ["opus", "opus", "medium", "medium"])


def load_boost_end():
    """Exec only the guard's boost_end def (ast), so the test needs no clock and runs no hook code."""
    tree = ast.parse(open(GUARD).read())
    defs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "boost_end"]
    assert defs, "agent-chain-guard.py has no top-level def boost_end"
    ns = {}
    exec(compile(ast.Module(body=defs, type_ignores=[]), GUARD, "exec"), ns)
    return ns["boost_end"]


class TestFLWT35bBoostEnd(Base):
    O = OWNER_BOOST_END

    def test_env_never_extends(self):
        f = load_boost_end()
        self.assertEqual(f(self.O, str(self.O + 10 ** 6)), self.O)
        self.assertEqual(f(self.O, "inf"), self.O)

    def test_env_shortens_or_off(self):
        f = load_boost_end()
        self.assertEqual(f(self.O, "0"), 0)
        self.assertEqual(f(self.O, str(self.O - 10)), self.O - 10)

    def test_garbage_is_owner(self):
        f = load_boost_end()
        for v in (None, "", "abc", "-5", "nan", " "):
            self.assertEqual(f(self.O, v), self.O, v)

    def test_guard_uses_owner_date(self):
        src = open(GUARD).read()
        self.assertIn("boost_end(", src.split("def boost_end", 1)[1])
        self.assertIn("2026, 12, 22, 3, 0", src)
        self.assertIn("CHAIN_BOOST_UNTIL", src)

    def test_hook_env(self):
        led = {"9": ["rewrite", "plan", "check"]}
        res, _ = self.run_hook("review T-9: x", "fable", flow="advanced", ledger=led, boost="0")
        self.assertDenied(res, "must run on model 'opus'")
        res, _ = self.run_hook("review T-9: x", "fable", flow="advanced", ledger=led, boost=str(int(time.time()) - 10))
        self.assertDenied(res, "must run on model 'opus'")
        far, _ = self.run_hook("review T-9: x", "fable", flow="advanced", ledger=led, boost=str(self.O + 10 ** 6))
        if time.time() < self.O:
            self.assertPass(far)
        else:  # past the owner date a far-future env must not keep Fable on review
            self.assertDenied(far, "must run on model 'opus'")

    # the table cells are read and compared with the plan table, not one long line.
    def test_skill_names_fable_flow(self):
        t = open(SKILL).read()
        rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in t.splitlines() if l.startswith("|")]
        at = next(i for i, r in enumerate(rows) if r[0] == "Role (prefix)")
        want = {"rewrite T-n": "opus opus opus fable", "plan T-n r1": "fable fable fable fable",
                "plan T-n r2+": "opus fable fable fable", "check T-n": "opus fable fable fable",
                "context T-n": "sonnet opus fable fable", "build T-n": "sonnet opus opus fable",
                "test T-n": "sonnet sonnet sonnet fable", "run T-n": "haiku haiku haiku fable",
                "review T-n": "opus opus fable fable"}
        for role, models in want.items():
            row = next(r for r in rows[at + 1:] if r[0].startswith(role))
            self.assertEqual([c.split(",")[0].split(" ")[0] for c in row[1:]], models.split(), role)
        self.assertIn("| Role (prefix) | MEDIUM | ADVANCED L1 (advanced) | ADVANCED L2 (advanced2) | ADVANCED L3 (advanced3) |", t)
        self.assertIn("`medium`, `advanced`, `advanced2` or `advanced3`", t)
        for level in ("L1, word advanced", "L2, word advanced2", "L3, word advanced3"):
            self.assertIn(f"Models (ADVANCED {level})", t)
        self.assertIn("chain-flow-until", t)
        lines = [l for l in t.splitlines() if l.startswith("Models (")]
        self.assertEqual(len(lines), 4, lines)
        self.assertNotIn("FABLE (timed)", t)
        self.assertNotIn("FABLE, timed", t)
        self.assertGreaterEqual(t.count("rewrite = opus @medium"), 2)


if __name__ == "__main__":
    unittest.main()
