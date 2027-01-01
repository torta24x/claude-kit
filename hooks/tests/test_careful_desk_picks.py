# DWP-T1..T6 - careful-scratch: desk worktree merge picks.
# The ship-* file-pick rule (SWP) also covers desk<n>-* worktrees (<ops>/worktrees/desk12-wt72).
# A branch switch, another folder, or any other destructive call in the command still reaches the guard.
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitenv  # noqa: E402

HOME = os.path.expanduser("~")
OPS = kitenv.OPS
WT = OPS + "/worktrees"
MAIN = HOME + "/code/mainrepo"


def decide(cmd, cwd=MAIN):
    return kitenv.careful_decide(cmd, cwd)


class DeskPicks(unittest.TestCase):
    def test_dwp_t1_real_prompt_passes(self):
        cmd = ("cd " + WT + "/desk12-wt72 && git checkout --theirs -- public/theme.css 2>/dev/null "
               "|| git show 9183367:public/theme.css > public/theme.css; git diff --stat HEAD -- public/theme.css")
        self.assertEqual(decide(cmd), "pass")

    def test_dwp_t2_restore_from_session_cwd_passes(self):
        self.assertEqual(decide("cd public && git checkout HEAD -- app.js", cwd=WT + "/desk12-wt14"), "pass")

    def test_dwp_t3_branch_switch_asks(self):
        self.assertEqual(decide("cd " + WT + "/desk12-wt72 && git checkout -f main"), "ask")

    def test_dwp_t4_other_destructive_asks(self):
        cmd = "cd " + WT + "/desk12-wt72 && git checkout --theirs -- a.css && git reset --hard main"
        self.assertEqual(decide(cmd), "ask")

    def test_dwp_t5_lookalike_folders_ask(self):
        self.assertEqual(decide("cd " + WT + "/desktop-x && git checkout -- a.ts"), "ask")
        self.assertEqual(decide("cd " + WT + "/desk12 && git checkout -- a.ts"), "ask")
        self.assertEqual(decide("cd " + OPS + "/repo && git checkout -- a.ts"), "ask")

    def test_dwp_t6_cd_out_of_desk_asks(self):
        cmd = "cd " + WT + "/desk12-wt72 && cd " + MAIN + " && git checkout -- a.ts"
        self.assertEqual(decide(cmd), "ask")


if __name__ == "__main__":
    unittest.main()
