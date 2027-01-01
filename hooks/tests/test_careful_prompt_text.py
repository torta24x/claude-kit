# CPT-T1..T7 - careful-scratch: prompt text is data.
# Text written to a file is masked before the guard reads it: cat heredocs grouped as `{ cat <<EOF ...; } > file`,
# and string literals inside a python heredoc that runs no shell. Anything that could execute still reaches the guard.
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitenv  # noqa: E402

HOME = os.path.expanduser("~")
OPS = kitenv.OPS


def decide(cmd, cwd=None):
    return kitenv.careful_decide(cmd, cwd)


class PromptText(unittest.TestCase):
    def test_cpt_t1_grouped_cat_to_file_passes(self):
        cmd = ("S=/tmp/claude-1000/x/scratchpad\n{ cat <<'EOF'\n# build brief\n"
               "- cleanup: git worktree remove --force $W; rm -rf " + HOME + "/code/x\nEOF\n"
               "cat <<'EOF'\n- then git reset --hard origin/main\nEOF\n} > $S/cols-prompt-tests.md; wc -l $S/cols-prompt-tests.md")
        self.assertEqual(decide(cmd), "pass")

    def test_cpt_t2_python_string_edit_passes(self):
        cmd = ("cd /tmp/claude-1000/x/scratchpad && python3 - <<'EOF'\np='virt-prompt-C.md'; s=open(p).read()\n"
               "s=s.replace(\"cd $R && git worktree remove --force $W\", \"cd $R && git worktree remove --force $W; git worktree list\")\n"
               "open(p,'w').write(s)\nEOF\ngrep -n rows-drawn virt-prompt-C.md")
        self.assertEqual(decide(cmd), "pass")

    def test_cpt_t3_python_subprocess_still_asks(self):
        cmd = "python3 - <<'EOF'\nimport subprocess\nsubprocess.run('rm -rf " + HOME + "/code/x', shell=True)\nEOF"
        self.assertEqual(decide(cmd), "ask")

    def test_cpt_t4_python_os_system_still_asks(self):
        cmd = "python3 - <<'EOF'\nimport os\nos.system('rm -rf " + HOME + "/code/x')\nEOF"
        self.assertEqual(decide(cmd), "ask")

    def test_cpt_t5_grouped_cat_piped_to_shell_still_asks(self):
        cmd = "{ cat <<'EOF'\ngit reset --hard\nEOF\n} | bash"
        self.assertEqual(decide(cmd), "ask")

    def test_cpt_t6_bash_heredoc_still_asks(self):
        self.assertEqual(decide("bash <<'EOF'\ngit reset --hard\nEOF"), "ask")

    def test_cpt_t7_command_after_heredoc_still_checked(self):
        cmd = "{ cat <<'EOF'\nnotes\nEOF\n} > /tmp/x/p.md; git reset --hard"
        self.assertEqual(decide(cmd), "ask")


if __name__ == "__main__":
    unittest.main()
