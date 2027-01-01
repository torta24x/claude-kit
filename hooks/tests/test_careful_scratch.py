# CSW-T1..T6 - careful-scratch: scratch worktree removal.
# A forced `git worktree remove` passes only when every target is a literal path inside a scratch root;
# everything else still reaches the guard unchanged (a fake guard here). stdlib unittest, hook run as a subprocess.
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitenv  # noqa: E402

HOME = os.path.expanduser("~")
OPS = kitenv.OPS


def decide(cmd, cwd=None):
    return kitenv.careful_decide(cmd, cwd)


class ScratchWorktrees(unittest.TestCase):
    def test_csw_t1_tmp_worktree_passes(self):
        self.assertEqual(decide("git worktree remove --force /tmp/claude-1000/x/scratchpad/cols-red-wt"), "pass")

    def test_csw_t2_var_named_scratch_path_passes(self):
        cmd = "S=/tmp/claude-1000/x/scratchpad\ngit worktree remove --force $S/cols-red-wt; git worktree list"
        self.assertEqual(decide(cmd), "pass")

    def test_csw_t3_ops_scratch_passes(self):
        self.assertEqual(decide(f"git -C {OPS}/repo worktree remove --force {OPS}/scratch/legend-ci/wt99"), "pass")

    def test_csw_t4_real_worktree_still_asks(self):
        self.assertEqual(decide(f"git worktree remove --force {OPS}/worktrees/land-fix"), "ask")

    def test_csw_t5_unresolved_or_glob_still_asks(self):
        self.assertEqual(decide("git worktree remove --force $UNSET/wt"), "ask")
        self.assertEqual(decide("git worktree remove --force /tmp/*"), "ask")
        self.assertEqual(decide("git worktree remove --force /tmp/../" + HOME.lstrip("/") + "/code/x"), "ask")

    def test_csw_t6_other_destructive_still_asks(self):
        self.assertEqual(decide("git worktree remove --force /tmp/a/wt && git reset --hard"), "ask")
        self.assertEqual(decide("git worktree remove --force /tmp/a/wt; rm -rf " + HOME + "/code/x"), "ask")


if __name__ == "__main__":
    unittest.main()
