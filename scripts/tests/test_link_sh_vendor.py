"""Fake-HOME tests for vendor.json handling in scripts/link.sh.

Upstream repos are local bare git repos; LINK_SH_VENDOR_URL points link.sh at
them instead of GitHub, so no test touches the network. Never touches the
real HOME.

Run: python3 -m unittest discover -s scripts/tests -v
"""

import json
import os
import subprocess
import unittest

from test_link_sh import FAILED, LinkShTest, snapshot

UNTRACKED = "未收錄"


def git(*args, cwd=None):
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
        env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                 GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t"),
    ).stdout.strip()


class VendorTest(LinkShTest):
    def setUp(self):
        super().setUp()
        self.upstreams = self.home.parent / "upstreams"
        self.work = self.home.parent / "work"
        self.sha1 = self.make_upstream("acme/tools", {"skills/gamma/SKILL.md": "g1\n"})

    def make_upstream(self, repo, files):
        bare = self.upstreams / f"{repo}.git"
        bare.parent.mkdir(parents=True, exist_ok=True)
        git("init", "-q", "--bare", str(bare))
        work = self.work / repo
        git("clone", "-q", str(bare), str(work))
        return self.commit(repo, files)

    def commit(self, repo, files):
        work = self.work / repo
        for rel, text in files.items():
            self._write(work / rel, text)
        git("add", "-A", cwd=work)
        git("commit", "-q", "-m", "c", cwd=work)
        git("push", "-q", "origin", "HEAD", cwd=work)
        return git("rev-parse", "HEAD", cwd=work)

    def write_vendor(self, entries):
        (self.repo / "vendor.json").write_text(json.dumps(entries))

    def entry(self, sha, repo="acme/tools", name="gamma", path="skills/gamma"):
        return {"repo": repo, "sha": sha, "skills": [{"name": name, "path": path}]}

    def run_link(self, *args, path_prefix=None):
        os.environ["LINK_SH_VENDOR_URL"] = str(self.upstreams)
        try:
            return super().run_link(*args, path_prefix=path_prefix)
        finally:
            del os.environ["LINK_SH_VENDOR_URL"]

    def clone_head(self, repo="acme/tools"):
        return git("rev-parse", "HEAD", cwd=self.repo / "vendor" / repo)

    def assert_vendor_linked(self, repo="acme/tools", name="gamma", path="skills/gamma"):
        src = self.repo / "vendor" / repo / path
        for d in (".claude/skills", ".agents/skills"):
            dest = self.home / d / name
            self.assertTrue(dest.is_symlink(), f"{dest} is not a symlink")
            self.assertEqual(os.readlink(dest), str(src))

    def test_vendor_skill_links_into_both_dirs_at_pinned_sha(self):
        self.write_vendor([self.entry(self.sha1)])
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assert_vendor_linked()
        self.assertEqual(self.clone_head(), self.sha1)
        self.assert_linked()
        self.assertNotIn(UNTRACKED, res.stdout)
        self.assertNotIn(FAILED, res.stdout)

    def test_new_upstream_commit_is_not_followed(self):
        self.write_vendor([self.entry(self.sha1)])
        self.run_link()
        self.commit("acme/tools", {"skills/gamma/SKILL.md": "g2\n"})
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.clone_head(), self.sha1)
        self.assertEqual((self.home / ".claude/skills/gamma/SKILL.md").read_text(), "g1\n")

    def test_changing_sha_moves_clone(self):
        self.write_vendor([self.entry(self.sha1)])
        self.run_link()
        sha2 = self.commit("acme/tools", {"skills/gamma/SKILL.md": "g2\n"})
        self.write_vendor([self.entry(sha2)])
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.clone_head(), sha2)
        self.assertEqual((self.home / ".agents/skills/gamma/SKILL.md").read_text(), "g2\n")

    def test_failed_entry_is_listed_and_others_still_link(self):
        self._write(self.home / ".claude/skills/broken/SKILL.md", "mine\n")
        self.write_vendor([
            self.entry("0" * 40, repo="acme/missing", name="broken", path="x"),
            self.entry(self.sha1),
        ])
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assert_vendor_linked()
        self.assert_linked()
        self.assertIn(FAILED, res.stdout)
        self.assertIn("acme/missing", res.stdout.split(FAILED, 1)[1])
        # Target left alone, and vendor skills are whitelisted: no 未收錄 entry.
        self.assertEqual((self.home / ".claude/skills/broken/SKILL.md").read_text(), "mine\n")
        self.assertNotIn(UNTRACKED, res.stdout)

    def test_bad_sha_in_existing_clone_is_listed_and_skipped(self):
        self.write_vendor([self.entry(self.sha1)])
        self.run_link()
        self.write_vendor([self.entry("f" * 40)])
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("acme/tools", res.stdout.split(FAILED, 1)[1])
        self.assertEqual(self.clone_head(), self.sha1)

    def test_dry_run_does_not_clone_or_write(self):
        self.write_vendor([self.entry(self.sha1)])
        before = (snapshot(self.home), snapshot(self.repo))
        res = self.run_link("--dry-run")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((self.repo / "vendor").exists())
        self.assertEqual((snapshot(self.home), snapshot(self.repo)), before)
        self.assertIn("需 clone", res.stdout)

    def test_second_run_is_a_no_op(self):
        self.write_vendor([self.entry(self.sha1)])
        self.run_link()
        res = self.run_link()
        self.assertEqual(res.stdout, "")

    def test_force_matches_root_path_skill_by_name(self):
        sha = self.make_upstream("acme/solo", {"SKILL.md": "s1\n"})
        self.write_vendor([self.entry(sha, repo="acme/solo", name="solo", path=".")])
        self._write(self.home / ".agents/skills/solo/SKILL.md", "old\n")
        res = self.run_link("--force", "solo")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertNotIn("content differs", res.stdout)
        self.assertEqual((self.home / ".agents/skills/solo/SKILL.md").read_text(), "s1\n")

    def test_missing_vendor_json_is_empty(self):
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((self.repo / "vendor").exists())
        self.assert_linked()


class GitignoreTest(unittest.TestCase):
    def test_vendor_dir_is_gitignored(self):
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        res = subprocess.run(["git", "check-ignore", "-q", "vendor/acme/x"], cwd=root)
        self.assertEqual(res.returncode, 0)


if __name__ == "__main__":
    unittest.main()
