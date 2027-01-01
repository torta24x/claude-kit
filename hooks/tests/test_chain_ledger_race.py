# LRC-T1 LRC-T2 LRC-T3 [sev:high] - ledger race in agent-chain-guard.py.
# The order gate loads chain-ledger.json, adds the role and writes it; parallel Agent calls must not read a
# truncated file (false deny "before plan, check") and must not lose entries.
# LRC-T1 N=16 parallel hook calls on tickets that hold plan+check: zero false denies.
# LRC-T2 the same run loses no key: every ticket ends with its new role, every filler entry stays.
# LRC-T3 the ledger file is valid JSON after the run (atomic write, no torn file).
# LRC-T4 a reader that takes no lock (Desk graph, migrate script) never sees a torn ledger while hooks write.
import json, os, shutil, subprocess, sys, tempfile, threading, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kitenv  # noqa: E402

GUARD = os.environ.get("LRC_GUARD") or kitenv.hook("agent-chain-guard.py")
CWD = "/home/x/code/mainrepo"
N = 16
ROUNDS = 6
FILLER = 3000  # big ledger = wide truncate-then-write window, so the race shows up reliably


class LedgerRace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.mkdtemp()
        hooks = os.path.join(cls.home, ".claude", "hooks")
        os.makedirs(hooks)
        with open(os.path.join(hooks, "chain-flow"), "w") as f:
            f.write("medium")
        cls.led_p = os.path.join(hooks, "chain-ledger.json")
        cls.denies, cls.bad_json = [], []
        led = {str(100000 + i): ["check", "plan", "rewrite"] for i in range(FILLER)}
        cls.tickets = [str(90000 + r * N + i) for r in range(ROUNDS) for i in range(N)]
        for t in cls.tickets:
            led[t] = ["check", "plan"]
        cls.seeded = led
        with open(cls.led_p, "w") as f:
            f.write(json.dumps(led))
        env = {"HOME": cls.home, "PATH": os.environ.get("PATH", "")}
        cls.torn_reads, cls.reads, stop = 0, 0, threading.Event()

        def reader():
            while not stop.is_set():
                try:
                    with open(cls.led_p) as f:
                        text = f.read()
                except FileNotFoundError:
                    continue
                cls.reads += 1
                try:
                    json.loads(text)
                except ValueError:
                    cls.torn_reads += 1

        th = threading.Thread(target=reader, daemon=True)
        th.start()
        for r in range(ROUNDS):
            procs = []
            for i in range(N):
                t = cls.tickets[r * N + i]
                payload = json.dumps({"tool_name": "Agent", "cwd": CWD,
                                      "tool_input": {"description": f"test T-{t}: race", "model": "sonnet"}})
                p = subprocess.Popen([sys.executable, GUARD], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, env=env)
                procs.append((t, p, payload))
            for t, p, payload in procs:
                p.stdin.write(payload)
                p.stdin.close()
            for t, p, _ in procs:
                o = p.stdout.read()
                p.stdout.close()
                p.stderr.close()
                p.wait()
                if "deny" in o:
                    cls.denies.append((t, o.strip()[:160]))
        stop.set()
        th.join()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.home, True)

    def final(self):
        with open(self.led_p) as f:
            text = f.read()
        try:
            return json.loads(text)
        except ValueError:
            self.fail(f"torn ledger: {len(text)} chars, not valid JSON")

    def test_lrc_t1_no_false_deny(self):
        self.assertEqual(len(self.denies), 0, f"{len(self.denies)} false denies of {N * ROUNDS}: {self.denies[:1]}")

    def test_lrc_t2_no_lost_keys(self):
        led = self.final()
        lost = [k for k in self.seeded if k not in led]
        no_role = [t for t in self.tickets if "test" not in led.get(t, [])]
        self.assertEqual((len(lost), len(no_role)), (0, 0), f"lost keys {lost[:5]}, tickets without 'test' {no_role[:5]}")

    def test_lrc_t3_valid_json(self):
        self.assertIsInstance(self.final(), dict)

    def test_lrc_t4_lockfree_reader_never_torn(self):
        self.assertGreater(self.reads, 0)
        self.assertEqual(self.torn_reads, 0, f"{self.torn_reads} torn reads of {self.reads}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
