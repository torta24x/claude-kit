# SWP-T1..T10 - careful-scratch: ship worktree merge picks.
# A git checkout <ref|--theirs|--ours> -- <paths> or git restore <paths>, run inside a ship-* worktree
# (<ops>/worktrees/ship-<name>), passes; the same pick anywhere else, a branch switch, a pick whose
# folder cannot be known, or any other destructive call in the command still reaches the guard.
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitenv  # noqa: E402

HOME = os.path.expanduser("~")
OPS = kitenv.OPS
WT = OPS + "/worktrees"
MAIN = HOME + "/code/mainrepo"


def decide(cmd, cwd=MAIN):
    return kitenv.careful_decide(cmd, cwd)


class ShipPicks(unittest.TestCase):
    def test_swp_t1_theirs_pick_after_cd_passes(self):
        cmd = ("cd " + WT + "/ship-demo && git checkout --theirs -- apps/web/src/site/building-model/ "
               "e2e/cad/x.spec.ts && git status --short | grep -v '^M ' | head -20")
        self.assertEqual(decide(cmd), "pass")

    def test_swp_t2_ref_pick_with_substitution_before_passes(self):
        cmd = ("cd " + WT + "/ship-cmp-ui-badges-icons && files=$(git diff --name-only "
               "gh/dev...fix/ci-ui-badges-icons -- docs/01-built); echo $files; git checkout gh/dev -- $files "
               "&& git diff --name-only --diff-filter=U")
        self.assertEqual(decide(cmd), "pass")

    def test_swp_t3_restore_from_session_cwd_passes(self):
        cmd = "cd docs && git restore --staged --worktree 01-built/UI.md && git status --short"
        self.assertEqual(decide(cmd, cwd=WT + "/ship-all"), "pass")

    def test_swp_t4_loop_of_picks_passes(self):
        cmd = ("cd " + WT + "/ship-cmp-ui-nav-tabs && for f in docs/01-built/Engine.md "
               "docs/01-built/UI.md; do git checkout --theirs -- $f; done; git diff --name-only --diff-filter=U")
        self.assertEqual(decide(cmd), "pass")

    def test_swp_t5_pick_outside_ship_worktree_asks(self):
        self.assertEqual(decide("cd " + WT + "/trial && git checkout 09841c602 -- .env.example"), "ask")
        self.assertEqual(decide("cd " + MAIN + " && git checkout gh/dev -- apps/server/src/platform/env.ts"), "ask")
        self.assertEqual(decide("cd docs && git restore --staged --worktree UI.md", cwd=WT + "/trial"), "ask")
        self.assertEqual(decide("cd " + WT + "/shipping && git checkout -- a.ts"), "ask")

    def test_swp_t6_branch_switch_asks(self):
        self.assertEqual(decide("cd " + WT + "/ship-demo && git checkout -f gh/dev"), "ask")

    def test_swp_t7_other_destructive_still_asks(self):
        cmd = "cd " + WT + "/ship-demo && git checkout --theirs -- a.ts && git reset --hard gh/dev"
        self.assertEqual(decide(cmd), "ask")
        cmd = "cd " + WT + "/ship-demo && git checkout --theirs -- a.ts; rm -rf " + MAIN + "/apps"
        self.assertEqual(decide(cmd), "ask")

    def test_swp_t8_other_repo_flags_ask(self):
        S = "cd " + WT + "/ship-all && "
        self.assertEqual(decide(S + "git --git-dir=" + MAIN + "/.git checkout gh/dev -- a.ts"), "ask")
        self.assertEqual(decide(S + "GIT_WORK_TREE=" + MAIN + " git checkout gh/dev -- a.ts"), "ask")
        self.assertEqual(decide(S + "git -C " + MAIN + " checkout gh/dev -- a.ts"), "ask")
        self.assertEqual(decide(S + "git checkout --work-tree=" + MAIN + " gh/dev -- a.ts"), "ask")

    def test_swp_t9_unknown_folder_asks(self):
        self.assertEqual(decide("cd $W && git checkout --theirs -- a.ts"), "ask")
        self.assertEqual(decide("(cd " + WT + "/ship-all); git checkout -- a.ts"), "ask")
        self.assertEqual(decide("x=$(cd " + WT + "/ship-all; pwd); git checkout -- a.ts"), "ask")
        self.assertEqual(decide("cd " + WT + "/ship-all || true; git checkout -- a.ts"), "ask")

    def test_swp_t10_cd_out_of_ship_asks(self):
        cmd = "cd " + WT + "/ship-all && cd ../trial && git checkout -- a.ts"
        self.assertEqual(decide(cmd), "ask")
        self.assertEqual(decide("cd " + WT + "/ship-all && cd " + MAIN + " && git checkout -- a.ts"), "ask")


if __name__ == "__main__":
    unittest.main()
