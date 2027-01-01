# GGD-T1..: git-guard.py decisions, from the rules in its docstring. Coverage tests written after the hook
# (they pin today's decisions); run against the live hook and the rendered export: same result for each case.
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kitenv  # noqa: E402

GUARD = kitenv.hook("git-guard.py")


def decide(cmd, owner=None):
    """(exit code, stderr). owner = the owner's latest message text, or None for no transcript row."""
    with tempfile.TemporaryDirectory() as d:
        tr = os.path.join(d, "t.jsonl")
        rows = []
        if owner is not None:
            rows.append(json.dumps({"type": "user", "message": {"role": "user", "content": owner}}))
        with open(tr, "w") as fh:
            fh.write("\n".join(rows) + "\n")
        ev = {"tool_input": {"command": cmd}, "transcript_path": tr, "cwd": d}
        r = subprocess.run([sys.executable, GUARD], input=json.dumps(ev), capture_output=True, text=True)
        return r.returncode, r.stderr


class GitGuard(unittest.TestCase):
    def ok(self, cmd, owner=None):
        self.assertEqual(decide(cmd, owner)[0], 0, cmd)

    def no(self, cmd, owner=None, word=None):
        code, err = decide(cmd, owner)
        self.assertEqual(code, 2, cmd)
        if word:
            self.assertIn(word, err)

    # GGD-T1 rule 0: no watch word, allowed
    def test_t01_no_watch_word_allowed(self):
        self.ok("ls -la")
        self.ok("echo hello | wc -l")

    # GGD-T2 safe verbs
    def test_t02_safe_verbs(self):
        for c in ("git status", "git log --oneline -5", "git diff HEAD", "git commit -m x", "git add a.txt b.txt",
                  "git worktree add ../x"):
            self.ok(c)

    # GGD-T3 sweep adds refused
    def test_t03_sweep_add_refused(self):
        for c in ("git add -A", "git add .", "git add --all", "git add -u"):
            self.no(c, word="Stage explicit paths")

    # GGD-T4 stash refused
    def test_t04_stash_refused(self):
        self.no("git stash", word="stash")
        self.no("git stash pop")

    # GGD-T5 destructive resets and cleans refused
    def test_t05_destructive_refused(self):
        self.no("git reset --hard")
        self.no("git clean -fd")
        self.no("git checkout -- .")

    # GGD-T6 push without consent refused (no transcript row)
    def test_t06_push_needs_consent(self):
        self.no("git push origin main", owner=None, word="push")
        self.no("git push origin main", owner="please look at the branch")

    # GGD-T7 push with an imperative consent allowed
    def test_t07_push_with_consent(self):
        self.ok("git push origin main", owner="push it")
        self.ok("git push origin main", owner="ok, go ahead and push now")

    # GGD-T8 negation, question, deferral void the consent
    def test_t08_consent_voided(self):
        for said in ("do not push yet", "should I push?", "push tomorrow", "push. then wait", "push but wait"):
            self.no("git push origin main", owner=said)

    # GGD-T9 force, delete, no-verify pushes refused even with consent
    def test_t09_force_and_noverify(self):
        self.no("git push --force", owner="push it", word="denied")
        self.no("git push -d origin x", owner="push it", word="denied")
        self.no("git push --no-verify", owner="push it", word="--no-verify")

    # GGD-T10 remote add only to github
    def test_t10_remote_rules(self):
        self.no("git remote add o https://example.org/x", word="https://github.com")
        self.ok("git remote add o https://github.com/acme/x")

    # GGD-T11 unresolved command refused: function body
    def test_t11_function_body_refused(self):
        self.no("f() { git push; }; f", owner="push it", word="cannot resolve")

    # GGD-T12 alias expansion: an unknown verb is an alias the guard cannot read
    def test_t12_unknown_verb_refused(self):
        self.no("git ll", word="cannot resolve")
        self.no("git config alias.p push", word="cannot resolve")

    # GGD-T13 heredoc fed to a shell refused
    def test_t13_heredoc_to_shell_refused(self):
        self.no("cat <<EOF | sh\ngit status\nEOF", word="cannot resolve")
        self.no("sh < script.sh", word="cannot resolve")

    # GGD-T14 unsafe -c key refused
    def test_t14_unsafe_config_key(self):
        self.no("git -c core.pager=x status", word="cannot resolve")

    # GGD-T15 a variable set in the command resolves
    def test_t15_variable_set_in_command(self):
        self.ok("g=git; $g status")
        self.no("$UNSET_PROGRAM status extra git", word="cannot resolve")

    # GGD-T16 nested: shell -c string with a sweep add is judged
    def test_t16_shell_c_string_judged(self):
        self.ok("bash -c 'git status'")
        self.no("bash -c 'git add -A'", word="Stage explicit paths")

    # GGD-T17 command substitution is read
    def test_t17_substitution_read(self):
        self.ok("echo $(git log -1)")
        self.no("echo $(git add -A)", word="Stage explicit paths")

    # GGD-T18 push inside a list needs consent too
    def test_t18_push_in_list(self):
        self.no("git commit -m x && git push origin main", owner="commit it")
        self.ok("git commit -m x && git push origin main", owner="commit and push")

    # GGD-T19 a tool_result row is not the owner's word
    def test_t19_tool_result_not_owner(self):
        with tempfile.TemporaryDirectory() as d:
            tr = os.path.join(d, "t.jsonl")
            rows = [json.dumps({"type": "user", "message": {"role": "user", "content": "push it"}}),
                    json.dumps({"type": "user", "message": {"role": "user", "content": [
                        {"type": "tool_result", "content": "ok"}]}}),
                    json.dumps({"type": "user", "message": {"role": "user", "content": "just look at it"}})]
            with open(tr, "w") as fh:
                fh.write("\n".join(rows) + "\n")
            ev = {"tool_input": {"command": "git push origin main"}, "transcript_path": tr, "cwd": d}
            r = subprocess.run([sys.executable, GUARD], input=json.dumps(ev), capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)

    # GGD-T20 missing transcript fails closed for a push, not for a plain command
    def test_t20_missing_transcript(self):
        ev = {"tool_input": {"command": "git push origin main"}, "transcript_path": "/nonexistent/x", "cwd": "/"}
        r = subprocess.run([sys.executable, GUARD], input=json.dumps(ev), capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("cannot read", r.stderr)
        ev["tool_input"]["command"] = "ls"
        r = subprocess.run([sys.executable, GUARD], input=json.dumps(ev), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)

    # GGD-T21 bad input never blocks
    def test_t21_bad_input_passes(self):
        for raw in ("not json", "{}", json.dumps({"tool_input": {"command": 5}})):
            r = subprocess.run([sys.executable, GUARD], input=raw, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, raw)

    # GGD-T22 quotes do not hide the watch word
    def test_t22_quoted_watch_word(self):
        self.no("'g'it add -A", word="Stage explicit paths")
        self.no("git 'add' -A", word="Stage explicit paths")


if __name__ == "__main__":
    unittest.main()
