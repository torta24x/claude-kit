# CLG-T1 CLG-T2 CLG-T3 CLG-T4 CLG-T5 CLG-T6 [sev:high] - hook ledger keyed by board namespace + ticket.
# Two boards must not share one ledger entry (one could skip the rewrite gate of the other). Key by repo + ticket.
# CLG-T1 own-board key: company-root cwd -> "<ns>:<n>"; map file rules (override, {}, bad file, longest path).
# CLG-T2 a bare entry never feeds an own-board ticket of the same number.
# CLG-T3 an own-board entry never feeds a main-board ticket of the same number.
# CLG-T4 main-board tickets keep one bare key from any cwd.
# CLG-T5 zero padding makes one key (T-07 == T-7) in both boards.
# CLG-T6 migrate-chain-ledger.py moves the bare entry of the opus-max ticket to "<ns>:<n>" safely (backup, idempotent, dry-run).
# CLG-T7 the map path matches whole path pieces only, not a substring of a folder name.
# CLG-T8 migration keeps the ledger file mode (0664 stays 0664).
# CLG-T9 a failed ledger write leaves no backup, so the next run still migrates.
import json, os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kitenv  # noqa: E402

GUARD = kitenv.hook("agent-chain-guard.py")
MIGRATE = kitenv.hook("migrate-chain-ledger.py")
FIXTURE = os.path.join(HERE, "fixtures", "chain-ledger.sample.json")
OT, NS, ROOT = kitenv.OPUS_T, kitenv.NS, kitenv.ROOT

LLM = "/home/x/code/personal" + ROOT + "/ops/manager"   # a cwd under the company root
MAINREPO = "/home/x/code/mainrepo"
MGR = "/home/x/code/ops/desk/manager"
STAGE = "/home/x/code/ops/desk-work/stage"
ALL = ["build", "check", "plan", "test"]


class Base(unittest.TestCase):
    def setUp(self):
        self.new_home()

    def new_home(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        self.hooks = os.path.join(self.home, ".claude", "hooks")
        os.makedirs(self.hooks)
        open(os.path.join(self.hooks, "chain-flow"), "w").write("medium")
        self.led_p = os.path.join(self.hooks, "chain-ledger.json")

    def seed(self, d):
        open(self.led_p, "w").write(json.dumps(d))

    def seed_raw_map(self, text):
        open(os.path.join(self.hooks, "chain-namespaces.json"), "w").write(text)

    def call(self, desc, model, effort=None, cwd=MAINREPO):
        ti = {"description": desc, "model": model}
        if effort is not None:
            ti["effort"] = effort
        p = subprocess.run([sys.executable, GUARD], input=json.dumps({"tool_name": "Agent", "cwd": cwd, "tool_input": ti}),
                           capture_output=True, text=True, env={"HOME": self.home, "PATH": os.environ.get("PATH", "")})
        self.assertEqual(p.returncode, 0, p.stderr)
        out = p.stdout.strip()
        return json.loads(out) if out else None

    def ledger(self):
        return json.load(open(self.led_p)) if os.path.exists(self.led_p) else None

    def ledger_text(self):
        return open(self.led_p).read() if os.path.exists(self.led_p) else None

    def assertPass(self, res):
        self.assertIsNone(res, res)

    def assertDenied(self, res, needle):
        self.assertTrue(bool(res) and res["hookSpecificOutput"].get("permissionDecision") == "deny", res)
        self.assertIn(needle, res["hookSpecificOutput"].get("permissionDecisionReason", ""))

    def rewrite(self, n, cwd):
        return self.call("rewrite T-%s: x" % n, "opus", "medium", cwd)


class TestCLGT1OwnBoardKey(Base):
    def test_a_own_board_key(self):
        self.assertPass(self.rewrite(OT, LLM))
        self.assertPass(self.call(f"plan T-{OT} r1: x", "opus", None, LLM))
        self.assertEqual(self.ledger(), {f"{NS}:{OT}": ["plan", "rewrite"]})

    def test_b_bare_entry_untouched(self):
        self.seed({str(OT): ["build", "check", "plan", "test"]})
        self.assertPass(self.rewrite(OT, LLM))
        led = self.ledger()
        self.assertEqual(led[str(OT)], ["build", "check", "plan", "test"])
        self.assertEqual(led[f"{NS}:{OT}"], ["rewrite"])

    def test_c_map_override(self):
        self.seed_raw_map(json.dumps({"/other_repo": "other"}))
        self.assertPass(self.rewrite(7, "/srv/other_repo/x"))
        self.assertPass(self.rewrite(8, LLM))
        self.assertEqual(self.ledger(), {"other:7": ["rewrite"], "8": ["rewrite"]})

    def test_d_empty_map_no_own_boards(self):
        self.seed_raw_map("{}")
        self.assertPass(self.rewrite(7, LLM))
        self.assertEqual(self.ledger(), {"7": ["rewrite"]})

    def test_e_bad_map_falls_back_to_default(self):
        self.seed_raw_map("not json")
        self.assertPass(self.rewrite(7, LLM))
        self.assertEqual(self.ledger(), {f"{NS}:7": ["rewrite"]})
        self.new_home()
        self.seed_raw_map("[]")
        self.assertPass(self.rewrite(7, LLM))
        self.assertEqual(self.ledger(), {f"{NS}:7": ["rewrite"]})

    def test_f_longest_path_wins(self):
        self.seed_raw_map(json.dumps({ROOT: NS, ROOT + "/ops": "ops"}))
        self.assertPass(self.rewrite(7, LLM))
        self.assertEqual(self.ledger(), {"ops:7": ["rewrite"]})
        self.new_home()
        self.seed_raw_map(json.dumps({ROOT + "/ops": "ops", ROOT: NS}))
        self.assertPass(self.rewrite(7, LLM))
        self.assertEqual(self.ledger(), {"ops:7": ["rewrite"]})


class TestCLGT2DeskDoesNotFeedOwnBoard(Base):
    def test_desk_entry_does_not_feed_own_board(self):
        self.seed({str(OT): ALL})
        before = self.ledger_text()
        self.assertDenied(self.call(f"plan T-{OT} r1: x", "opus", None, LLM), f"before rewrite T-{OT}")
        self.assertDenied(self.call(f"build T-{OT}: x", "opus", "max", LLM), f"before plan, check T-{OT}")
        self.assertEqual(self.ledger_text(), before)


class TestCLGT3OwnBoardDoesNotFeedDesk(Base):
    def test_own_board_entry_does_not_feed_desk(self):
        self.seed({f"{NS}:{OT}": ALL})
        before = self.ledger_text()
        self.assertDenied(self.call(f"build T-{OT}: x", "sonnet", "medium", MAINREPO), f"before plan, check T-{OT}")
        self.assertDenied(self.call(f"plan T-{OT} r1: x", "fable", None, MAINREPO), f"before rewrite T-{OT}")
        self.assertEqual(self.ledger_text(), before)


class TestCLGT4DeskAnyCwd(Base):
    def test_desk_one_key_from_any_cwd(self):
        self.assertPass(self.rewrite("0025", MAINREPO))
        self.assertPass(self.call("plan T-25 r1: x", "fable", None, MGR))
        self.assertPass(self.call("plan T-25 r1: x", "fable", None, STAGE))
        self.assertEqual(self.ledger(), {"25": ["plan", "rewrite"]})


class TestCLGT5PaddingOneKey(Base):
    def test_desk_half(self):
        self.assertPass(self.rewrite("0093", MAINREPO))
        self.assertPass(self.call("plan T-93 r1: x", "fable", None, MAINREPO))
        self.assertEqual(list(self.ledger().keys()), ["93"])

    def test_own_board_half(self):
        self.assertPass(self.rewrite("0093", LLM))
        self.assertPass(self.call("plan T-93 r1: x", "fable", None, LLM))
        self.assertEqual(list(self.ledger().keys()), [f"{NS}:93"])


class MigrateBase(Base):
    def setUp(self):
        super().setUp()
        self.assertTrue(os.path.exists(MIGRATE), MIGRATE)
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.p = os.path.join(self.tmp, "ledger.json")
        self.bak = self.p + ".bak-ns-migrate"

    def fixture_copy(self):
        with open(FIXTURE) as f:
            text = f.read()
        assert '"150": ' in text
        with open(self.p, "w") as f:  # the sample's bare "150" stands for the opus-max ticket of this run
            f.write(text.replace('"150": ', '"%d": ' % OT, 1))

    def run_m(self, *args, ledger=True):
        cmd = [sys.executable, MIGRATE] + (["--ledger", self.p] if ledger else []) + list(args)
        return subprocess.run(cmd, capture_output=True, text=True)

    def rb(self, p):
        return open(p, "rb").read()


class TestCLGT6Migrate(MigrateBase):
    def test_a_key_renamed_in_place(self):
        self.fixture_copy()
        before = open(self.p).read()
        r = self.run_m()
        self.assertEqual(r.returncode, 0, r.stderr)
        after = open(self.p).read()
        self.assertEqual(after, before.replace('"%d": ' % OT, '"%s:%d": ' % (NS, OT), 1))
        self.assertEqual(len(json.loads(after)), len(json.loads(before)))

    def test_b_backup_bytes(self):
        self.fixture_copy()
        orig = self.rb(self.p)
        self.assertEqual(self.run_m().returncode, 0)
        self.assertTrue(os.path.exists(self.bak))
        self.assertEqual(self.rb(self.bak), orig)

    def test_c_second_run_already_migrated(self):
        self.fixture_copy()
        self.run_m()
        l1, b1 = self.rb(self.p), self.rb(self.bak)
        r = self.run_m()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("already migrated", r.stdout)
        self.assertEqual((self.rb(self.p), self.rb(self.bak)), (l1, b1))

    def test_d_new_bare_entry_untouched_after_migration(self):
        self.fixture_copy()
        self.run_m()
        d = json.load(open(self.p))
        d[str(OT)] = ["rewrite"]
        open(self.p, "w").write(json.dumps(d))
        self.run_m()
        self.assertEqual(json.load(open(self.p))[str(OT)], ["rewrite"])

    def test_e_merge_into_existing_target(self):
        open(self.p, "w").write(json.dumps({str(OT): ["a", "b"], f"{NS}:{OT}": ["c"]}))
        r = self.run_m()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.load(open(self.p)), {f"{NS}:{OT}": ["a", "b", "c"]})

    def test_f_dry_run_writes_nothing(self):
        self.fixture_copy()
        orig = self.rb(self.p)
        r = self.run_m("--dry-run")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.rb(self.p), orig)
        self.assertFalse(os.path.exists(self.bak))

    def test_g_bad_inputs(self):
        r = self.run_m(ledger=False)
        self.assertNotEqual(r.returncode, 0)
        r = self.run_m()  # missing file
        self.assertEqual(r.returncode, 2)
        self.assertFalse(os.path.exists(self.p))
        self.assertFalse(os.path.exists(self.bak))
        open(self.p, "w").write("not json")
        r = self.run_m()
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.rb(self.p), b"not json")
        self.assertFalse(os.path.exists(self.bak))


class TestCLGT7PathPieceMatch(Base):
    def test_a_folder_name_containing_the_root_name_stays_desk(self):
        self.assertPass(self.rewrite("0051", "/home/x/code/ops/desk-work/t51/acmeapp-notes"))
        self.assertPass(self.rewrite("0052", "/home/x/acmeapp_old/y"))
        self.assertEqual(self.ledger(), {"51": ["rewrite"], "52": ["rewrite"]})

    def test_b_repo_root_and_worktree_still_match(self):
        self.assertPass(self.rewrite(7, "/home/x/code/personal" + ROOT))
        self.assertPass(self.rewrite(8, "/home/x/code/personal" + ROOT + "/.worktrees/t70"))
        self.assertEqual(self.ledger(), {f"{NS}:7": ["rewrite"], f"{NS}:8": ["rewrite"]})


class TestCLGT8MigrateKeepsMode(MigrateBase):
    def test_mode_kept(self):
        self.fixture_copy()
        os.chmod(self.p, 0o664)
        self.assertEqual(self.run_m().returncode, 0)
        self.assertEqual(os.stat(self.p).st_mode & 0o777, 0o664)


class TestCLGT9FailedWriteNoBackup(MigrateBase):
    def run_broken(self):
        code = ("import os, runpy, sys\n"
                "def boom(*a, **k):\n    raise OSError('disk full')\n"
                "os.replace = boom\n"
                "sys.argv = [%r, '--ledger', %r]\n"
                "runpy.run_path(%r, run_name='__main__')\n") % (MIGRATE, self.p, MIGRATE)
        return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)

    def test_failed_write_then_rerun(self):
        self.fixture_copy()
        orig = self.rb(self.p)
        self.assertNotEqual(self.run_broken().returncode, 0)
        self.assertEqual(self.rb(self.p), orig)
        self.assertFalse(os.path.exists(self.bak))
        self.assertEqual(sorted(os.listdir(self.tmp)), ["ledger.json"])
        r = self.run_m()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"{NS}:{OT}", json.load(open(self.p)))


if __name__ == "__main__":
    unittest.main()
