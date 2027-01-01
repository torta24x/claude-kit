# SMK-T1 chain_guard_smoke.py passes against the hook under test (made-up calls, temp HOME, no agent started).
import os, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kitenv  # noqa: E402


class Smoke(unittest.TestCase):
    def test_smoke_passes(self):
        r = subprocess.run([sys.executable, os.path.join(HERE, "chain_guard_smoke.py"), "--guard",
                            kitenv.hook("agent-chain-guard.py"), "--opus-ticket", str(kitenv.OPUS_T), "--root", kitenv.ROOT], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("SMOKE OK", r.stdout)

    def test_smoke_fails_on_empty_hook(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            g = os.path.join(d, "g.py")
            open(g, "w").close()
            r = subprocess.run([sys.executable, os.path.join(HERE, "chain_guard_smoke.py"), "--guard", g],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)


if __name__ == "__main__":
    unittest.main()
