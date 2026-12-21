"""Fake-HOME tests for scripts/import-skill.

Upstreams are local bare git repos (LINK_SH_VENDOR_URL), the lock file is a
fake ~/.agents/.skill-lock.json under a temp HOME, and the repo is a fixture
(LINK_SH_REPO). No network, never touches the real HOME.

Run: python3 -m unittest discover -s scripts/tests -v
"""

import json
import os
import subprocess
from pathlib import Path

from test_link_sh_vendor import VendorTest, git

IMPORT = Path(__file__).resolve().parents[1] / "import-skill"


class ImportSkillTest(VendorTest):
    def run_import(self, *args):
        env = dict(os.environ, HOME=str(self.home), LINK_SH_REPO=str(self.repo),
                   LINK_SH_VENDOR_URL=str(self.upstreams))
        return subprocess.run(["python3", str(IMPORT), *args], env=env,
                              capture_output=True, text=True, timeout=60)

    def write_lock(self, skills):
        self._write(self.home / ".agents/.skill-lock.json",
                    json.dumps({"version": 3, "skills": skills}))

    def lock_entry(self, repo="acme/tools", path="skills/gamma/SKILL.md", folder_hash=None):
        e = {"source": repo, "sourceType": "github", "skillPath": path}
        if folder_hash:
            e["skillFolderHash"] = folder_hash
        return e

    def vendor(self):
        return json.loads((self.repo / "vendor.json").read_text())

    def tree_hash(self, rev, path, repo="acme/tools"):
        return git("rev-parse", f"{rev}:{path}", cwd=self.work / repo)

    def test_lock_skill_is_written_to_vendor_json_and_cloned(self):
        h = self.tree_hash("HEAD", "skills/gamma")
        self.write_lock({"gamma": self.lock_entry(folder_hash=h)})
        res = self.run_import("gamma")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.vendor(), [self.entry(self.sha1)])
        self.assertEqual(self.clone_head(), self.sha1)
        self.assertNotIn("warning", res.stderr)
        # link.sh then links it.
        self.assertEqual(self.run_link().returncode, 0)
        self.assert_vendor_linked()

    def test_lock_root_skill_path_uses_dot(self):
        sha = self.make_upstream("acme/solo", {"SKILL.md": "solo\n"})
        self.write_lock({"solo": self.lock_entry(repo="acme/solo", path="SKILL.md")})
        res = self.run_import("solo")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.vendor(), [self.entry(sha, repo="acme/solo", name="solo", path=".")])

    def test_folder_hash_mismatch_warns_but_writes_head(self):
        self.write_lock({"gamma": self.lock_entry(folder_hash="0" * 40)})
        res = self.run_import("gamma")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("warning", res.stderr)
        self.assertIn("skillFolderHash", res.stderr)
        self.assertEqual(self.vendor(), [self.entry(self.sha1)])

    def test_from_finds_skill_in_upstream(self):
        sha = self.make_upstream("acme/more", {"plugins/x/skills/delta/SKILL.md": "d\n",
                                               "README.md": "r\n"})
        res = self.run_import("delta", "--from", "acme/more")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.vendor(), [self.entry(sha, repo="acme/more", name="delta",
                                                    path="plugins/x/skills/delta")])

    def test_from_without_the_skill_fails_and_leaves_vendor_json(self):
        self.write_vendor([])
        before = (self.repo / "vendor.json").read_text()
        res = self.run_import("nope", "--from", "acme/tools")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("nope", res.stderr)
        self.assertEqual((self.repo / "vendor.json").read_text(), before)

    def test_from_with_two_matches_fails(self):
        self.make_upstream("acme/dup", {"a/delta/SKILL.md": "1\n", "b/delta/SKILL.md": "2\n"})
        res = self.run_import("delta", "--from", "acme/dup")
        self.assertNotEqual(res.returncode, 0)
        self.assertFalse((self.repo / "vendor.json").exists())

    def test_from_with_two_matches_prefers_top_level_skills_dir(self):
        # ECC keeps mirrors under .agents/, docs/<lang>/, plugins/; skills/<name> is the real one.
        sha = self.make_upstream("acme/ecc", {"skills/delta/SKILL.md": "1\n",
                                              "docs/ja/skills/delta/SKILL.md": "2\n"})
        res = self.run_import("delta", "--from", "acme/ecc")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.vendor(), [self.entry(sha, repo="acme/ecc", name="delta",
                                                    path="skills/delta")])

    def test_from_root_skill_with_matching_name_uses_dot(self):
        sha = self.make_upstream("acme/solo", {"SKILL.md": "---\nname: solo\n---\n"})
        res = self.run_import("solo", "--from", "acme/solo")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.vendor(), [self.entry(sha, repo="acme/solo", name="solo", path=".")])

    def test_from_root_skill_with_other_name_fails(self):
        self.make_upstream("acme/solo", {"SKILL.md": "---\nname: other\n---\n"})
        res = self.run_import("solo", "--from", "acme/solo")
        self.assertNotEqual(res.returncode, 0)
        self.assertFalse((self.repo / "vendor.json").exists())

    def test_stale_lock_path_falls_back_to_search_with_warning(self):
        self.write_lock({"gamma": self.lock_entry(path="old/gamma/SKILL.md")})
        res = self.run_import("gamma")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("old/gamma", res.stderr)
        self.assertEqual(self.vendor(), [self.entry(self.sha1)])

    def test_from_unreachable_repo_fails(self):
        res = self.run_import("delta", "--from", "acme/missing")
        self.assertNotEqual(res.returncode, 0)
        self.assertFalse((self.repo / "vendor.json").exists())

    def test_second_skill_from_same_repo_joins_entry_keeping_sha(self):
        self.write_lock({"gamma": self.lock_entry(),
                         "eps": self.lock_entry(path="skills/eps/SKILL.md")})
        self.commit("acme/tools", {"skills/eps/SKILL.md": "e\n"})
        sha_eps = git("rev-parse", "HEAD", cwd=self.work / "acme/tools")
        self.write_vendor([self.entry(sha_eps)])
        sha3 = self.commit("acme/tools", {"skills/gamma/SKILL.md": "g3\n"})
        res = self.run_import("eps")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("warning", res.stderr)  # HEAD moved past the pin
        self.assertNotEqual(sha3, sha_eps)
        entry = self.entry(sha_eps)
        entry["skills"].append({"name": "eps", "path": "skills/eps"})
        self.assertEqual(self.vendor(), [entry])

    def test_skill_missing_at_pinned_sha_fails(self):
        self.write_vendor([self.entry(self.sha1)])
        self.commit("acme/tools", {"skills/eps/SKILL.md": "e\n"})
        self.write_lock({"eps": self.lock_entry(path="skills/eps/SKILL.md")})
        before = (self.repo / "vendor.json").read_text()
        res = self.run_import("eps")
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual((self.repo / "vendor.json").read_text(), before)

    def test_mine_copies_into_skills_and_link_sh_replaces_original(self):
        orig = self.home / ".claude/skills/mine1"
        self._write(orig / "SKILL.md", "m\n")
        self._write(orig / "ref/notes.md", "n\n")
        res = self.run_import("mine1", "--mine")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual((self.repo / "skills/mine1/ref/notes.md").read_text(), "n\n")
        self.assertTrue(orig.is_dir() and not orig.is_symlink())
        self.assertFalse((self.repo / "vendor.json").exists())
        self.assertEqual(self.run_link().returncode, 0)
        self.assertEqual(os.readlink(orig), str(self.repo / "skills/mine1"))

    def test_mine_follows_symlink_in_agents_dir(self):
        real = self.home / ".agents/skills/mine2"
        self._write(real / "SKILL.md", "m\n")
        (self.home / ".claude/skills").mkdir(parents=True)
        (self.home / ".claude/skills/mine2").symlink_to("../../.agents/skills/mine2")
        res = self.run_import("mine2", "--mine")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue((self.repo / "skills/mine2/SKILL.md").is_file())
        self.assertTrue(real.is_dir())

    def test_mine_without_skill_md_fails(self):
        self._write(self.home / ".claude/skills/bare/README.md")
        res = self.run_import("bare", "--mine")
        self.assertNotEqual(res.returncode, 0)
        self.assertFalse((self.repo / "skills/bare").exists())

    def test_no_source_fails(self):
        res = self.run_import("ghost")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("ghost", res.stderr)
        self.assertFalse((self.repo / "vendor.json").exists())

    def test_already_imported_fails(self):
        self.write_vendor([self.entry(self.sha1)])
        res = self.run_import("gamma", "--from", "acme/tools")
        self.assertNotEqual(res.returncode, 0)
        res = self.run_import("alpha", "--mine")
        self.assertNotEqual(res.returncode, 0)

    def test_bad_args_fail(self):
        for args in ([], ["a", "b"], ["a", "--from"], ["a", "--from", "x/y", "--mine"],
                     ["../x", "--mine"]):
            self.assertNotEqual(self.run_import(*args).returncode, 0, args)
