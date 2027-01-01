# HKP-T1..T6 - a hook whose placeholders are NOT rendered (a value still starting "__") must treat them as empty:
# the site feature is off, nothing crashes, nothing is allowed that was refused. The raw hooks/ source is run.
# HKP-T1 agent-chain-guard: no exception tickets, no namespaces, and no chain-flow file (default flow medium).
# HKP-T2 careful-scratch: only the /tmp roots pass; no ops-folder scratch, no worktree picks.
# HKP-T3 git-guard: no placeholder in it; decisions are unchanged.
# HKP-T4 gstack-off: no placeholder in it; runs in a made-up HOME.
# HKP-T5 migrate-chain-ledger: no default move, so no --move = exit 2 and nothing written.
# HKP-T6 mutant-check: no placeholder in it; quiet outside a git tree.
import json, os, re, shutil, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitenv  # noqa: E402

SRC = kitenv.SRC
RAW = lambda n: os.path.join(SRC, n)  # noqa: E731
TOKEN = re.compile(r"__[A-Z][A-Z0-9_]*__")


class Raw(unittest.TestCase):
    def home(self):
        h = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, h, True)
        os.makedirs(h + "/.claude/hooks")
        return h

    def test_t1_agent_chain_guard(self):
        self.assertTrue(TOKEN.search(open(RAW("agent-chain-guard.py")).read()), "hook should hold placeholders")
        h = self.home()   # no chain-flow file at all
        def call(desc, model, effort=None, cwd="/tmp/acmeapp"):
            ti = {"description": desc, "model": model}
            if effort:
                ti["effort"] = effort
            p = subprocess.run([sys.executable, RAW("agent-chain-guard.py")], capture_output=True, text=True,
                               input=json.dumps({"tool_name": "Agent", "cwd": cwd, "tool_input": ti}),
                               env={"HOME": h, "PATH": os.environ.get("PATH", ""), "CHAIN_BOOST_UNTIL": "0"})
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout)["hookSpecificOutput"] if p.stdout.strip() else None
        self.assertIsNone(call("rewrite T-61: x", "opus", "medium"))
        self.assertIsNone(call("plan T-61 r1: x", "fable"))         # medium default: plan r1 on fable
        self.assertIsNone(call("check T-61: x", "opus"))
        self.assertEqual(call("build T-61: x", "opus", "medium")["permissionDecision"], "deny")  # medium: sonnet
        # no exception: an opus-max style ticket gets no Opus build, and no namespace key
        self.assertEqual(call("build T-61: x", "opus", "max")["permissionDecision"], "deny")
        # a cwd that spells the raw token must not become a namespace (the raw value counts as empty)
        self.assertIsNone(call("rewrite T-62: x", "opus", "medium", cwd="/tmp/__COMPANY_ROOTS__/x"))
        with open(h + "/.claude/hooks/chain-ledger.json") as f:
            self.assertEqual(sorted(json.load(f)), ["61", "62"])

    def test_t2_careful_scratch(self):
        self.assertTrue(TOKEN.search(open(RAW("careful-scratch.py")).read()))
        def decide(cmd, cwd="/home/x/proj", proc=None):
            env = dict(os.environ, CAREFUL_GUARD=kitenv.fake_guard())
            p = subprocess.run([sys.executable, RAW("careful-scratch.py")], capture_output=True, text=True, env=env,
                               input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": cwd}), cwd=proc)
            return "ask" if '"ask"' in p.stdout else "pass"
        self.assertEqual(decide("rm -rf /tmp/claude-1000/x/a"), "pass")
        self.assertEqual(decide("rm -rf /scratch/a"), "ask")             # "<empty>/scratch" is not a root
        self.assertEqual(decide("cd /worktrees/ship-a && git checkout -- a.ts"), "ask")
        self.assertEqual(decide("git checkout -- a.ts", cwd="/worktrees/ship-a"), "ask")
        d = tempfile.mkdtemp()   # the raw token as a folder name is not the ops folder
        self.addCleanup(shutil.rmtree, d, True)
        raw = d + "/__OPS_DIR__"
        self.assertEqual(decide("cd %s/worktrees/ship-a && git checkout -- a.ts" % raw, proc=d), "ask")

    def test_t3_git_guard(self):
        self.assertIsNone(TOKEN.search(open(RAW("git-guard.py")).read()))
        p = subprocess.run([sys.executable, RAW("git-guard.py")], capture_output=True, text=True,
                           input=json.dumps({"tool_input": {"command": "git add -A"}}))
        self.assertEqual(p.returncode, 2)

    def test_t4_gstack_off(self):
        self.assertIsNone(TOKEN.search(open(RAW("gstack-off.py")).read()))
        h = self.home()
        with open(h + "/.claude/settings.json", "w") as f:
            json.dump({"hooks": {}}, f)
        os.makedirs(h + "/.claude/skills")
        p = subprocess.run([sys.executable, RAW("gstack-off.py")], capture_output=True, text=True,
                           env={"HOME": h, "PATH": os.environ.get("PATH", "")})
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_t5_migrate_chain_ledger(self):
        self.assertTrue(TOKEN.search(open(RAW("migrate-chain-ledger.py")).read()))
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        led = os.path.join(d, "l.json")
        with open(led, "w") as f:
            f.write('{"5": ["plan"]}')
        p = subprocess.run([sys.executable, RAW("migrate-chain-ledger.py"), "--ledger", led], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(open(led).read(), '{"5": ["plan"]}')
        self.assertEqual(os.listdir(d), ["l.json"])
        p = subprocess.run([sys.executable, RAW("migrate-chain-ledger.py"), "--ledger", led, "--move", "5=ns"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.load(open(led)), {"ns:5": ["plan"]})

    def test_t6_mutant_check(self):
        self.assertIsNone(TOKEN.search(open(RAW("mutant-check.sh")).read()))
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        p = subprocess.run(["bash", RAW("mutant-check.sh")], cwd=d, capture_output=True, text=True)
        self.assertEqual((p.returncode, p.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
