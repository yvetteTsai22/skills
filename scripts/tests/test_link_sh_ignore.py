"""Fake-HOME tests for skills-ignore.json handling in scripts/link.sh.

Covers tool_managed (never touched), rejected (moved to .link-backup/ on every
run) and the 未收錄 list of untracked skill dirs. Never touches the real HOME.

Run: python3 -m unittest discover -s scripts/tests -v
"""

import json
import os
import time
import unittest

from test_link_sh import LinkShTest, snapshot

UNTRACKED = "未收錄"

IGNORE = {
    "tool_managed": [
        {"pattern": "gitnexus-*", "tool": "GitNexus"},
        {"pattern": "find-docs", "tool": "Context7"},
    ],
    "rejected": [
        {"pattern": "cli-anything-notebooklm", "reason": "test"},
        {"pattern": "source-command-*", "reason": "test"},
        {"pattern": "synced", "reason": "test"},
    ],
}


class SkillsIgnoreTest(LinkShTest):
    def setUp(self):
        super().setUp()
        (self.repo / "skills-ignore.json").write_text(json.dumps(IGNORE))

    def skill(self, rel, text="x\n"):
        self._write(self.home / rel / "SKILL.md", text)
        return self.home / rel

    def untracked_tail(self, stdout):
        self.assertIn(UNTRACKED, stdout)
        tail = stdout.split(UNTRACKED, 1)[1]
        return tail.split("\n\n", 1)[0]

    def test_tool_managed_names_and_globs_are_untouched_and_not_listed(self):
        a = self.skill(".claude/skills/gitnexus-cli")
        b = self.skill(".agents/skills/find-docs")
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        for d in (a, b):
            self.assertFalse(d.is_symlink())
            self.assertTrue((d / "SKILL.md").exists())
        self.assertNotIn(UNTRACKED, res.stdout)
        self.assertEqual(self.backup_dirs(), [])
        self.assert_linked()

    def test_rejected_names_globs_and_symlinks_move_to_backup(self):
        self.skill(".agents/skills/cli-anything-notebooklm")
        self.skill(".agents/skills/source-command-foo")
        link = self.home / ".claude/skills/source-command-foo"
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to("../../.agents/skills/source-command-foo")
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse(os.path.lexists(link))
        self.assertFalse((self.home / ".agents/skills/source-command-foo").exists())
        self.assertFalse((self.home / ".agents/skills/cli-anything-notebooklm").exists())
        [stamp] = self.backup_dirs()
        self.assertTrue((stamp / ".agents/skills/cli-anything-notebooklm/SKILL.md").exists())
        self.assertTrue((stamp / ".agents/skills/source-command-foo/SKILL.md").exists())
        self.assertEqual(os.readlink(stamp / ".claude/skills/source-command-foo"),
                         "../../.agents/skills/source-command-foo")
        self.assertNotIn(UNTRACKED, res.stdout)
        self.assert_linked()

    def test_rejected_container_without_top_level_skill_md_is_moved(self):
        self._write(self.home / ".claude/skills/synced/abc-123/SKILL.md")
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((self.home / ".claude/skills/synced").exists())
        [stamp] = self.backup_dirs()
        self.assertTrue((stamp / ".claude/skills/synced/abc-123/SKILL.md").exists())

    def test_dirs_without_skill_md_and_dot_dirs_are_ignored(self):
        self._write(self.home / ".claude/skills/learned/note.md")
        self.skill(".claude/skills/.trash")
        before = snapshot(self.home / ".claude/skills")
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        after = snapshot(self.home / ".claude/skills")
        for k, v in before.items():
            self.assertEqual(after[k], v)
        self.assertNotIn(UNTRACKED, res.stdout)
        self.assertNotIn("learned", res.stdout)
        self.assertNotIn(".trash", res.stdout)

    def test_untracked_lists_real_dirs_and_foreign_symlinks(self):
        real = self.skill(".agents/skills/nano-banana")
        link = self.home / ".claude/skills/nano-banana"
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to("../../.agents/skills/nano-banana")
        mine = self.skill(".claude/skills/meeseeks-ops")
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        tail = self.untracked_tail(res.stdout)
        for p in (real, link, mine):
            self.assertIn(str(p), tail)
            self.assertTrue(os.path.lexists(p))
        self.assertTrue(link.is_symlink())
        # whitelist skills (now symlinks into the repo) are not listed
        self.assertNotIn("/alpha", tail)
        self.assertEqual(self.backup_dirs(), [])

    def test_rejected_item_is_moved_again_on_second_run(self):
        self.skill(".agents/skills/source-command-a")
        self.run_link()
        time.sleep(1.1)  # new timestamp dir
        self.skill(".agents/skills/source-command-a")
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((self.home / ".agents/skills/source-command-a").exists())
        stamps = self.backup_dirs()
        self.assertEqual(len(stamps), 2)
        for s in stamps:
            self.assertTrue((s / ".agents/skills/source-command-a/SKILL.md").exists())

    def test_dry_run_writes_nothing_but_reports(self):
        self.skill(".agents/skills/source-command-a")
        self.skill(".agents/skills/nano-banana")
        before = snapshot(self.home)
        res = self.run_link("--dry-run")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(snapshot(self.home), before)
        self.assertIn("source-command-a", res.stdout)
        self.assertIn(str(self.home / ".agents/skills/nano-banana"),
                      self.untracked_tail(res.stdout))

    def test_missing_ignore_file_means_empty_lists(self):
        (self.repo / "skills-ignore.json").unlink()
        d = self.skill(".agents/skills/source-command-a")
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertTrue(d.exists())
        self.assertIn(str(d), self.untracked_tail(res.stdout))

    def test_broken_ignore_file_still_exits_zero(self):
        (self.repo / "skills-ignore.json").write_text("{not json")
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assert_linked()


if __name__ == "__main__":
    unittest.main()
