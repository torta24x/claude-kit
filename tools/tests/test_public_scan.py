#!/usr/bin/env python3
"""Tests for tools/public-scan and tools/render-placeholders (KIT-T3 .. KIT-T42).

Planted values are built at run time with string joins, so this file scans clean.
Run: python3 tools/tests/test_public_scan.py -v
"""
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
SCAN = os.path.join(TOOLS, "public-scan")
RENDER = os.path.join(TOOLS, "render-placeholders")

NOREPLY = "40603131+torta24x@" + "users.noreply.github.com"
WORD = "zorb" + "glatt"
EMAIL = "some" + "one@" + "comp" + "any.com"


def at(local, domain):
    return local + "@" + domain


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="kit-scan-")
        self.words = os.path.join(self.tmp, "words.txt")
        with open(self.words, "w") as f:
            f.write("# fixture\n\\b" + WORD + "\\b\n")
        self.tree = os.path.join(self.tmp, "tree")
        os.makedirs(os.path.join(self.tree, "skills", "x"))
        self.put("skills/x/SKILL.md", "# Skill\nPlain text, nothing private.\n")
        self.put("README.md", "Hello kit.\nSee hem-fable-chain and torta24x.\n")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, rel, text, root=None, mode="w"):
        p = os.path.join(root or self.tree, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, mode) as f:
            f.write(text)
        return p

    def env(self, **extra):
        e = dict(os.environ)
        e["OSS_PRIVATE_WORDS"] = self.words
        e.update(extra)
        return e

    def scan(self, *args, **kw):
        env = kw.pop("env", None) or self.env()
        cwd = kw.pop("cwd", None)
        return subprocess.run([SCAN] + list(args), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, universal_newlines=True,
                              env=env, cwd=cwd)

    def out(self, r):
        return r.stdout + r.stderr

    def git(self, repo, *args, **kw):
        env = dict(os.environ)
        env.update({
            "GIT_AUTHOR_NAME": "torta24x", "GIT_AUTHOR_EMAIL": NOREPLY,
            "GIT_COMMITTER_NAME": "torta24x", "GIT_COMMITTER_EMAIL": NOREPLY,
        })
        env.update(kw.pop("env", {}))
        r = subprocess.run(["git", "-c", "commit.gpgsign=false", "-C", repo] + list(args),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, env=env)
        return r

    def repo(self, name="repo"):
        d = os.path.join(self.tmp, name)
        os.makedirs(d)
        subprocess.check_call(["git", "init", "-q", d])
        self.git(d, "symbolic-ref", "HEAD", "refs/heads/main")
        return d

    def commit(self, d, msg="change", env=None):
        self.git(d, "add", "-A")
        r = self.git(d, "commit", "-q", "-m", msg, env=env or {})
        self.assertEqual(r.returncode, 0, r.stderr)
        return self.git(d, "rev-parse", "HEAD").stdout.strip()


class TestTree(Base):
    def test_KIT_T3_email_in_skill_file_is_a_hit_and_not_printed(self):
        self.put("skills/x/SKILL.md", "line one\nmail " + EMAIL + " here\n")
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT e-mail skills/x/SKILL.md:2", r.stdout)
        self.assertNotIn(EMAIL, self.out(r))
        self.assertNotIn("comp" + "any", self.out(r))

    def test_KIT_T3a_clean_tree_is_exit_0(self):
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 0, self.out(r))
        self.assertIn("SCAN hits=0", r.stdout)

    def test_KIT_T4_private_network_addresses(self):
        for ip in ("192.168." + "1.20", "10." + "1.2.3"):
            self.put("a.txt", "host " + ip + " up\n")
            r = self.scan(self.tree)
            self.assertEqual(r.returncode, 1, ip)
            self.assertIn("HIT private-address a.txt:1", r.stdout)
            self.assertNotIn(ip, self.out(r))
        self.put("a.txt", "doc range 192.0." + "2.5 only\n")
        self.assertEqual(self.scan(self.tree).returncode, 0)

    def test_KIT_T5_paths_real_vs_made_up(self):
        self.put("a.txt", "/home/" + "jsmith" + "/code\n")
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 1)
        self.assertIn("HIT home-path a.txt:1", r.stdout)
        self.put("a.txt", "/Users/" + "Jsmith" + "/code\n")
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 1)
        self.assertIn("HIT users-path a.txt:1", r.stdout)
        self.put("a.txt", "/home/user/code and /Users/you/x\n")
        self.assertEqual(self.scan(self.tree).returncode, 0)

    def test_KIT_T6_private_word_from_fixture_file(self):
        self.put("a.txt", "x\nthe " + WORD + " here\n")
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 1)
        self.assertIn("HIT word:2 a.txt:2", r.stdout)
        self.assertNotIn(WORD, self.out(r))

    def test_KIT_T7_words_file_missing_is_exit_2(self):
        r = self.scan(self.tree, env=self.env(OSS_PRIVATE_WORDS=os.path.join(self.tmp, "none")))
        self.assertEqual(r.returncode, 2, self.out(r))

    def test_KIT_T8_image_needs_allow_list_line_with_right_hash(self):
        png = b"\x89PNG\r\n\x1a\n" + b"\x00\x01data"
        self.put("docs/a.png", png, mode="wb")
        self.assertEqual(self.scan(self.tree).returncode, 1)
        sha = hashlib.sha256(png).hexdigest()
        self.put("tools/public-scan.images", sha + "  docs/a.png  made-up picture\n")
        self.assertEqual(self.scan(self.tree).returncode, 0)
        self.put("tools/public-scan.images", ("0" * 64) + "  docs/a.png  made-up picture\n")
        self.assertEqual(self.scan(self.tree).returncode, 1)

    def test_KIT_T9_gitleaks_finding_not_printed(self):
        tok = "gh" + "p_" + "aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bD1fH3jK5"
        self.put("conf.txt", "token=" + tok + "\n")
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT gitleaks:", r.stdout)
        self.assertIn("conf.txt:1", r.stdout)
        self.assertNotIn(tok, self.out(r))
        self.assertNotIn(tok[4:20], self.out(r))

    def test_KIT_T12_tunnel_public_ip_artifact_link(self):
        cases = [("tunnel", "x-" + "y.trycloud" + "flare.com"),
                 ("public-ip", "8.8." + "4.4"),
                 ("link", "https://claude.ai/" + "artifact/abc")]
        for kind, val in cases:
            self.put("a.txt", "see " + val + " ok\n")
            r = self.scan(self.tree)
            self.assertEqual(r.returncode, 1, kind)
            self.assertIn("HIT " + kind + " a.txt:1", r.stdout)
            self.assertNotIn(val, self.out(r))

    def test_KIT_T13_soft_allow_only_for_ticket_id(self):
        self.put("b.txt", "see T-" + "1234 here\n")
        self.assertEqual(self.scan(self.tree).returncode, 1)
        self.put("tools/public-scan.allow", "ticket-id\tb.txt\t^see T-" + "1234 here$\tbyte copy of upstream\n")
        self.assertEqual(self.scan(self.tree).returncode, 0)
        self.put("c.txt", "mail " + EMAIL + "\n")
        self.put("tools/public-scan.allow",
                 "ticket-id\tb.txt\t^see T-" + "1234 here$\tbyte copy of upstream\ne-mail\tc.txt\t^mail\ttrying\n")
        self.assertEqual(self.scan(self.tree).returncode, 1)
        self.put("tools/public-scan.allow", "ticket-id\tb.txt\t^see T-" + "1234 here$\t\n")
        self.assertEqual(self.scan(self.tree).returncode, 1)

    def test_KIT_T14_owner_quote_and_noreply_pass(self):
        self.put("a.txt", "note (owner " + "12-31 said) x\n")
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 1)
        self.assertIn("HIT owner-quote a.txt:1", r.stdout)
        self.put("a.txt", at("noreply", "anthropic.com") + " " + at("you", "example.com")
                 + " " + at("git", "github.com") + " " + NOREPLY + "\n")
        self.assertEqual(self.scan(self.tree).returncode, 0)

    def test_KIT_T16_empty_words_nul_file_and_zip(self):
        open(self.words, "w").close()
        self.assertEqual(self.scan(self.tree).returncode, 2)
        with open(self.words, "w") as f:
            f.write("\\b" + WORD + "\\b\n")
        self.put("n.dat", b"ab\x00cd", mode="wb")
        self.assertEqual(self.scan(self.tree).returncode, 1)
        os.remove(os.path.join(self.tree, "n.dat"))
        self.put("z.zip", b"PK-not-binary-looking", mode="wb")
        self.assertEqual(self.scan(self.tree).returncode, 1)

    def test_KIT_T17_gitleaks_fails_open_is_exit_2(self):
        bad = os.path.join(self.tmp, "fakegl")
        self.put("fakegl", "#!/bin/sh\nexit 5\n", root=self.tmp)
        os.chmod(bad, 0o755)
        r = self.scan(self.tree, env=self.env(GITLEAKS=bad))
        self.assertEqual(r.returncode, 2, self.out(r))
        ok_no_report = os.path.join(self.tmp, "fakegl2")
        self.put("fakegl2", "#!/bin/sh\nexit 0\n", root=self.tmp)
        os.chmod(ok_no_report, 0o755)
        r = self.scan(self.tree, env=self.env(GITLEAKS=ok_no_report))
        self.assertEqual(r.returncode, 2, self.out(r))
        junk = os.path.join(self.tmp, "fakegl3")
        self.put("fakegl3", "#!/bin/sh\nfor a; do last=$a; done\n"
                 "while [ $# -gt 0 ]; do [ \"$1\" = \"-r\" ] && R=$2; [ \"$1\" = \"--report-path\" ] && R=$2; shift; done\n"
                 "echo 'not json' > \"$R\"\nexit 0\n", root=self.tmp)
        os.chmod(junk, 0o755)
        r = self.scan(self.tree, env=self.env(GITLEAKS=junk))
        self.assertEqual(r.returncode, 2, self.out(r))

    def test_KIT_T20_home_path_name_must_end_there(self):
        self.put("a.txt", "/home/" + "user-jdoe" + "/x\n")
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 1)
        self.assertIn("HIT home-path a.txt:1", r.stdout)
        self.put("a.txt", "/home/user/x and /home/me\n")
        self.assertEqual(self.scan(self.tree).returncode, 0)

    def test_KIT_T24_whole_path_segment_is_checked_dots_included(self):
        for pre, kind in (("/Users/", "users-path"), ("/home/", "home-path")):
            self.put("a.txt", pre + "you." + "jdoe" + "/x\n")
            r = self.scan(self.tree)
            self.assertEqual(r.returncode, 1, pre)
            self.assertIn("HIT " + kind + " a.txt:1", r.stdout)
            self.put("a.txt", pre + "you" + "/x and (" + pre + "user). and " + pre + "me, ok " + pre + "dev.\n")
            self.assertEqual(self.scan(self.tree).returncode, 0, pre)

    def test_KIT_T21_non_ascii_name_in_git_tree_is_scanned(self):
        d = self.repo("nonascii")
        self.put("caf\u00e9.md", "mail " + EMAIL + "\n", root=d)
        self.commit(d)
        r = self.scan(d)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT e-mail", r.stdout)
        # untracked, not ignored file counts too; ignored does not
        self.put(".gitignore", "skip.txt\n", root=d)
        self.commit(d)
        self.put("skip.txt", "mail " + EMAIL + "\n", root=d)
        os.remove(os.path.join(d, "caf\u00e9.md"))
        self.commit(d)
        self.assertEqual(self.scan(d).returncode, 0)
        self.put("new.txt", "mail " + EMAIL + "\n", root=d)
        self.assertEqual(self.scan(d).returncode, 1)

    def test_KIT_T22_separator_variants_of_word_and_safe_names(self):
        for form in (WORD[:4] + "-" + WORD[4:], WORD[:4] + " " + WORD[4:],
                     WORD[:4] + "_" + WORD[4:], WORD[:4] + "." + WORD[4:]):
            self.put("a.txt", "x " + form + " y\n")
            r = self.scan(self.tree)
            self.assertEqual(r.returncode, 1, form)
            self.assertNotIn(form, self.out(r))
        self.put("a.txt", "hem-fable-chain hem-github-ci torta24x\n")
        self.assertEqual(self.scan(self.tree).returncode, 0)

    def test_KIT_T22b_published_skill_names_pass_other_prefix_words_hit(self):
        with open(self.words, "w") as f:
            f.write("\\bhem-[a-z]\n")
        self.put("a.txt", "hem-fable-chain hem-github-ci hem-account-switch hem-portfolio\n")
        self.assertEqual(self.scan(self.tree).returncode, 0)
        self.put("a.txt", "hem-" + "mystery here\n")
        self.assertEqual(self.scan(self.tree).returncode, 1)

    def test_gitleaks_config_files_are_a_hit(self):
        self.put(".gitleaksignore", "x\n")
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 1)
        self.assertIn("HIT gitleaks-config", r.stdout)


class TestHistory(Base):
    def test_KIT_T10_value_added_then_removed_is_found_in_history(self):
        d = self.repo()
        self.put("a.txt", "mail " + EMAIL + "\n", root=d)
        self.commit(d, "one")
        self.put("a.txt", "clean now\n", root=d)
        sha = self.commit(d, "two")
        self.assertEqual(self.scan(d).returncode, 0)  # tree is clean
        r = self.scan("--rev", sha, cwd=d)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT e-mail", r.stdout)
        self.assertNotIn(EMAIL, self.out(r))

    def test_KIT_T11_session_link_in_message_and_author_mail(self):
        d = self.repo()
        self.put("a.txt", "clean\n", root=d)
        sha = self.commit(d, "subject\n\nhttps://claude.ai/" + "code/session_01abc")
        r = self.scan("--rev", sha, cwd=d)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn(":message", r.stdout)
        d2 = self.repo("r2")
        self.put("a.txt", "clean\n", root=d2)
        sha2 = self.commit(d2, "subject", env={"GIT_AUTHOR_EMAIL": at("dev", "comp" + "any.com")})
        r = self.scan("--rev", sha2, cwd=d2)
        self.assertEqual(r.returncode, 1, self.out(r))

    def test_KIT_T14b_noreply_trailer_and_author_pass_then_real_address_fails(self):
        d = self.repo()
        self.put("a.txt", "clean\n", root=d)
        sha = self.commit(d, "subject\n\nCo-Authored-By: Claude Opus 5.5 <"
                          + at("noreply", "anthropic.com") + ">")
        r = self.scan("--rev", sha, cwd=d)
        self.assertEqual(r.returncode, 0, self.out(r))
        self.put("a.txt", "clean2\n", root=d)
        sha = self.commit(d, "subject\n\nwritten by " + EMAIL)
        r = self.scan("--rev", sha, cwd=d)
        self.assertEqual(r.returncode, 1, self.out(r))

    def test_KIT_T18_session_link_in_tree_file_and_history_line(self):
        self.put("a.txt", "see https://claude.ai/" + "code/session_01x\n")
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 1)
        self.assertIn("HIT link a.txt:1", r.stdout)
        d = self.repo()
        self.put("a.txt", "see https://claude.ai/" + "code/session_01x\n", root=d)
        self.commit(d, "one")
        self.put("a.txt", "gone\n", root=d)
        sha = self.commit(d, "two")
        r = self.scan("--rev", sha, cwd=d)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT link", r.stdout)

    def test_KIT_T19_author_and_committer_mail_checked(self):
        for which, env in (("author-email", {"GIT_AUTHOR_EMAIL": at("dev", "comp" + "any.com")}),
                           ("committer-email", {"GIT_COMMITTER_EMAIL": at("dev", "comp" + "any.com")})):
            d = self.repo(which)
            self.put("a.txt", "clean\n", root=d)
            self.commit(d, "subject", env=env)
            r = self.scan("--all-refs", cwd=d)
            self.assertEqual(r.returncode, 1, self.out(r))
            self.assertIn("HIT " + which, r.stdout)
            self.assertNotIn("comp" + "any", self.out(r))
        d = self.repo("good")
        self.put("a.txt", "clean\n", root=d)
        self.commit(d, "subject")
        r = self.scan("--all-refs", cwd=d)
        self.assertEqual(r.returncode, 0, self.out(r))

    def test_KIT_T25_all_refs_reads_allow_and_image_lists_from_head(self):
        d = self.repo()
        png = b"\x89PNG\r\n\x1a\n" + b"\x00\x01data"
        self.put("docs/a.png", png, root=d, mode="wb")
        self.put("a.txt", "see T-" + "1234\n", root=d)
        self.put("tools/public-scan.images",
                 hashlib.sha256(png).hexdigest() + "  docs/a.png  made-up picture\n", root=d)
        self.put("tools/public-scan.allow", "ticket-id\ta.txt\t^see T-" + "1234$\tmade-up reason\n", root=d)
        self.commit(d, "one")
        r = self.scan("--all-refs", cwd=d)
        self.assertEqual(r.returncode, 0, self.out(r))
        r = self.scan("--rev", "HEAD", cwd=d)
        self.assertEqual(r.returncode, 0, self.out(r))

    def test_KIT_T23_annotated_tag_message_scanned(self):
        d = self.repo()
        self.put("a.txt", "clean\n", root=d)
        self.commit(d, "subject")
        r = self.git(d, "tag", "-a", "v1", "-m", "release by " + EMAIL)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self.scan("--all-refs", cwd=d)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT e-mail tag:v1", r.stdout)
        self.assertNotIn(EMAIL, self.out(r))

    def test_KIT_T3b_pre_push_hook_refuses_planted_value(self):
        d = self.repo()
        shutil.copytree(TOOLS, os.path.join(d, "tools"),
                        ignore=shutil.ignore_patterns("__pycache__", "tests"))
        bare = os.path.join(self.tmp, "remote.git")
        subprocess.check_call(["git", "init", "-q", "--bare", bare])
        self.git(d, "remote", "add", "origin", bare)
        self.git(d, "config", "core.hooksPath", "tools/hooks")
        self.put("a.txt", "clean\n", root=d)
        self.commit(d, "one")
        env = dict(self.env())
        r = subprocess.run(["git", "-C", d, "push", "-q", "origin", "main"], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        good = self.git(bare, "rev-parse", "main").stdout.strip()
        self.put("a.txt", "mail " + EMAIL + "\n", root=d)
        self.commit(d, "two")
        r = subprocess.run(["git", "-C", d, "push", "-q", "origin", "main"], env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("push refused by public-scan", r.stdout + r.stderr)
        self.assertEqual(self.git(bare, "rev-parse", "main").stdout.strip(), good)


class TestRework(Base):
    """KIT-T26 .. KIT-T35: pushed range, diff parsing, names, binaries, rule widths, allow rows."""

    def hook_repo(self):
        d = self.repo()
        shutil.copytree(TOOLS, os.path.join(d, "tools"),
                        ignore=shutil.ignore_patterns("__pycache__", "tests"))
        bare = os.path.join(self.tmp, "remote.git")
        subprocess.check_call(["git", "init", "-q", "--bare", bare])
        self.git(d, "remote", "add", "origin", bare)
        self.git(d, "config", "core.hooksPath", "tools/hooks")
        return d, bare

    def push(self, d, *args):
        return subprocess.run(["git", "-C", d, "push", "-q", "origin"] + list(args), env=self.env(),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)

    def test_KIT_T26_rev_range_scans_only_the_range(self):
        d = self.repo()
        self.put("a.txt", "mail " + EMAIL + "\n", root=d)
        c1 = self.commit(d, "one")
        self.put("a.txt", "clean\n", root=d)
        c2 = self.commit(d, "two")
        self.assertEqual(self.scan("--rev", c2, cwd=d).returncode, 1)
        r = self.scan("--rev", c1 + ".." + c2, cwd=d)
        self.assertEqual(r.returncode, 0, self.out(r))
        self.put("b.txt", "mail " + EMAIL + "\n", root=d)
        c3 = self.commit(d, "three")
        r = self.scan("--rev", c2 + ".." + c3, cwd=d)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT e-mail", r.stdout)

    def test_KIT_T26b_gitleaks_honours_the_range(self):
        d = self.repo()
        tok = "gh" + "p_" + "aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bD1fH3jK5"
        self.put("conf.txt", "token=" + tok + "\n", root=d)
        c1 = self.commit(d, "one")
        self.put("conf.txt", "clean\n", root=d)
        c2 = self.commit(d, "two")
        r = self.scan("--rev", c1 + ".." + c2, cwd=d)
        self.assertEqual(r.returncode, 0, self.out(r))
        self.assertIn("gitleaks=0", r.stdout)

    def test_KIT_T26c_pre_push_scans_only_pushed_commits(self):
        d, bare = self.hook_repo()
        self.put("a.txt", "mail " + EMAIL + "\n", root=d)
        self.commit(d, "old")
        r = self.push(d, "--no-verify", "main")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.put("a.txt", "clean\n", root=d)
        self.commit(d, "fix")
        r = self.push(d, "main")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # new branch: only commits that no remote ref has
        self.git(d, "checkout", "-q", "-b", "feat")
        self.put("b.txt", "fine\n", root=d)
        self.commit(d, "feat ok")
        r = self.push(d, "feat")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.git(d, "checkout", "-q", "-b", "feat2")
        self.put("c.txt", "mail " + EMAIL + "\n", root=d)
        self.commit(d, "feat bad")
        r = self.push(d, "feat2")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("push refused by public-scan", r.stdout + r.stderr)

    def range_scan(self, d, files, binary=False):
        base = self.commit(d, "base")
        for rel, data in files:
            self.put(rel, data, root=d, mode="wb" if binary else "w")
        return base, self.commit(d, "add")

    def test_KIT_T27_added_line_starting_with_plus_plus_space(self):
        d = self.repo()
        self.put("z.txt", "z\n", root=d)
        base, tip = self.range_scan(d, [("b.txt", "++ x\nmail " + EMAIL + "\n")])
        r = self.scan("--rev", base + ".." + tip, cwd=d)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT e-mail", r.stdout)
        self.assertIn("b.txt:2", r.stdout)

    def test_KIT_T28_quoted_non_ascii_path_is_scanned(self):
        d = self.repo()
        self.put("z.txt", "z\n", root=d)
        base, tip = self.range_scan(d, [("\u00e9t\u00e9.txt", "mail " + EMAIL + "\n"),
                                        ('q"t.txt', "mail " + EMAIL + "\n")])
        r = self.scan("--rev", base + ".." + tip, cwd=d)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertEqual(r.stdout.count("HIT e-mail"), 2, r.stdout)

    def test_KIT_T29_file_names_checked_in_history(self):
        d = self.repo()
        self.put("z.txt", "z\n", root=d)
        base, tip = self.range_scan(d, [("notes-" + "T-" + "4321.txt", "clean\n")])
        r = self.scan("--rev", base + ".." + tip, cwd=d)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT ticket-id", r.stdout)
        d2 = self.repo("r2")
        self.put("z.txt", "z\n", root=d2)
        base, tip = self.range_scan(d2, [(at("jo", "gm" + "ail.com") + ".txt", "clean\n")])
        r = self.scan("--rev", base + ".." + tip, cwd=d2)
        self.assertEqual(r.returncode, 1, self.out(r))

    def test_KIT_T30_binary_added_then_deleted_in_range(self):
        d = self.repo()
        self.put("z.txt", "z\n", root=d)
        base = self.commit(d, "base")
        self.put("p.dat", b"ab\x00secret", root=d, mode="wb")
        self.commit(d, "add bin")
        os.remove(os.path.join(d, "p.dat"))
        tip = self.commit(d, "drop bin")
        r = self.scan("--rev", base + ".." + tip, cwd=d)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT binary", r.stdout)

    def test_KIT_T31_ticket_id_lowercase_and_prefixed(self):
        for form in ("t-" + "0409", "feature/t-" + "0241-docs", "ship-t" + "0038", "T" + "0106"):
            self.put("a.txt", "see " + form + " here\n")
            r = self.scan(self.tree)
            self.assertEqual(r.returncode, 1, form)
            self.assertIn("HIT ticket-id a.txt:1", r.stdout)
        self.put("a.txt", "KIT-T26 CIT-T42 abc123 test1234 sha t0x fit-t1\n")
        self.assertEqual(self.scan(self.tree).returncode, 0)

    def test_KIT_T32_owner_quote_variants(self):
        for form in ("owner " + "12-16 said", "(owner " + "2026-12-16 said)", "Owner " + "1-5 note"):
            self.put("a.txt", "note " + form + "\n")
            r = self.scan(self.tree)
            self.assertEqual(r.returncode, 1, form)
            self.assertIn("HIT owner-quote a.txt:1", r.stdout)
        self.put("a.txt", "the owner picks a slot; owner word\n")
        self.assertEqual(self.scan(self.tree).returncode, 0)

    def test_KIT_T33_noreply_only_known_hosts(self):
        for addr in (at("noreply", "comp" + "any.com"), at("x", "noreply.comp" + "any.com"),
                     at("noreply-bot", "gm" + "ail.com")):
            self.put("a.txt", "mail " + addr + "\n")
            r = self.scan(self.tree)
            self.assertEqual(r.returncode, 1, addr)
            self.assertIn("HIT e-mail a.txt:1", r.stdout)
        self.put("a.txt", at("noreply", "anthropic.com") + " " + NOREPLY + " "
                 + at("noreply", "github.com") + "\n")
        self.assertEqual(self.scan(self.tree).returncode, 0)

    def test_KIT_T34_url_encoded_email(self):
        self.put("a.txt", "link ?to=jo%40" + "gm" + "ail.com&x=1\n")
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT e-mail a.txt:1", r.stdout)

    def test_KIT_T42_git_ignored_files_are_not_read(self):
        tok = "gh" + "p_" + "aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bD1fH3jK5"
        d = self.repo("ign")
        self.put(".gitignore", "__pycache__/\n", root=d)
        self.put("a.txt", "clean\n", root=d)
        self.commit(d)
        self.put("__pycache__/x.pyc", "token=" + tok + "\nmail " + EMAIL + "\n", root=d)
        r = self.scan(d)
        self.assertEqual(r.returncode, 0, self.out(r))
        self.assertIn("SCAN hits=0 gitleaks=0", r.stdout)
        self.put("new.txt", "token=" + tok + "\n", root=d)
        r = self.scan(d)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT gitleaks:", r.stdout)
        self.assertIn("new.txt:1", r.stdout)
        self.assertNotIn(self.tmp, r.stdout)

    def test_KIT_T35_allow_row_is_per_line(self):
        self.put("b.txt", "keep T-" + "1234 here\nnew T-" + "5678 there\n")
        self.put("tools/public-scan.allow", "ticket-id\tb.txt\tbyte copy of upstream\n")
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 1, self.out(r))  # old whole-file row is no allow
        self.put("tools/public-scan.allow",
                 "ticket-id\tb.txt\t^keep T-" + "1234 here$\tcron tag kept for migration\n")
        r = self.scan(self.tree)
        self.assertEqual(r.returncode, 1, self.out(r))
        self.assertIn("HIT ticket-id b.txt:2", r.stdout)
        self.assertNotIn("b.txt:1", r.stdout)
        self.put("b.txt", "keep T-" + "1234 here\n")
        self.assertEqual(self.scan(self.tree).returncode, 0)
        for bad in ("ticket-id\tb.txt\t.*\twide\n", "ticket-id\tb.txt\t^keep\t\n",
                    "e-mail\tb.txt\t^keep\twide\n", "ticket-id\tb.txt\t([\tbad regex\n"):
            self.put("tools/public-scan.allow", bad)
            self.assertEqual(self.scan(self.tree).returncode, 1, bad)


class TestRender(Base):
    def test_KIT_T15_render_known_replaced_unknown_kept_source_untouched(self):
        src = os.path.join(self.tmp, "src")
        dst = os.path.join(self.tmp, "dst")
        self.put("a/b.txt", "host __BUILD_HOST__ ip __BUILD_HOST_IP__ other __UNKNOWN_X__\n"
                 "dunder __init__ and __PROJECT__\n", root=src)
        self.put("bin.dat", b"\x00\x01__BUILD_HOST__\xff", root=src, mode="wb")
        os.chmod(os.path.join(src, "a", "b.txt"), 0o755)
        env = os.path.join(self.tmp, "overlay.env")
        with open(env, "w") as f:
            f.write("# c\nBUILD_HOST=box1\nBUILD_HOST_IP=\"192.0.2.9\"\n")
        before = open(os.path.join(src, "a", "b.txt")).read()
        r = subprocess.run([RENDER, env, src, dst], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = open(os.path.join(dst, "a", "b.txt")).read()
        self.assertIn("host box1 ip 192.0.2.9 other __UNKNOWN_X__", got)
        self.assertIn("__init__ and __PROJECT__", got)
        self.assertEqual(open(os.path.join(src, "a", "b.txt")).read(), before)
        self.assertEqual(open(os.path.join(dst, "bin.dat"), "rb").read(),
                         b"\x00\x01__BUILD_HOST__\xff")
        self.assertTrue(os.stat(os.path.join(dst, "a", "b.txt")).st_mode & stat.S_IXUSR)

    def test_KIT_T15b_home_defaults_to_environment(self):
        src = os.path.join(self.tmp, "src")
        dst = os.path.join(self.tmp, "dst")
        self.put("a.txt", "home __HOME__\n", root=src)
        env = os.path.join(self.tmp, "overlay.env")
        open(env, "w").write("X=1\n")
        e = dict(os.environ)
        e["HOME"] = "/tmp/fakehome"
        subprocess.check_call([RENDER, env, src, dst], env=e)
        self.assertEqual(open(os.path.join(dst, "a.txt")).read(), "home /tmp/fakehome\n")


if __name__ == "__main__":
    unittest.main()
