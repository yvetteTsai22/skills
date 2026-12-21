"""Fake-HOME tests for scripts/link.sh.

Each test builds a temp HOME and a fixture repo, runs the whole script with
HOME and LINK_SH_REPO pointed at them, and checks symlinks, .link-backup/,
stdout and the exit code. Never touches the real HOME.

Run: python3 -m unittest discover -s scripts/tests -v
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

LINK_SH = Path(__file__).resolve().parents[1] / "link.sh"
DIFFERENT = "內容不同，未取代"
FAILED = "失敗"


def snapshot(root):
    """Every path under root, with its symlink target or file content."""
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        for name in dirnames + filenames:
            p = Path(dirpath) / name
            rel = str(p.relative_to(root))
            if p.is_symlink():
                out[rel] = ("link", os.readlink(p))
            elif p.is_dir():
                out[rel] = ("dir", None)
            else:
                out[rel] = ("file", p.read_text())
    return out


class LinkShTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name).resolve()
        self.home = base / "home"
        self.repo = base / "repo"
        self.home.mkdir()
        self._make_repo()

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, path, text="x\n"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def _make_repo(self):
        r = self.repo
        self._write(r / "skills/alpha/SKILL.md", "alpha\n")
        self._write(r / "skills/beta/SKILL.md", "beta\n")
        self._write(r / "skills/notaskill/README.md")  # no SKILL.md: skipped
        self._write(r / "commands/cmd.md")
        self._write(r / "agents/agent.md")
        self._write(r / "bin/tool")
        self._write(r / "hooks/hook.py")
        self._write(r / "rules/rule.md")
        self._write(r / "rules/notes.txt")  # not .md: skipped
        self._write(r / "global/CLAUDE.md")

    def run_link(self, *args, path_prefix=None):
        env = dict(os.environ, HOME=str(self.home), LINK_SH_REPO=str(self.repo))
        if path_prefix:
            env["PATH"] = path_prefix + os.pathsep + env["PATH"]
        return subprocess.run(
            ["bash", str(LINK_SH), *args],
            env=env, capture_output=True, text=True, timeout=60,
        )

    def expected_links(self):
        r, h = self.repo, self.home
        return {
            h / ".claude/skills/alpha": r / "skills/alpha",
            h / ".claude/skills/beta": r / "skills/beta",
            h / ".agents/skills/alpha": r / "skills/alpha",
            h / ".agents/skills/beta": r / "skills/beta",
            h / ".claude/commands/cmd.md": r / "commands/cmd.md",
            h / ".claude/agents/agent.md": r / "agents/agent.md",
            h / ".claude/bin/tool": r / "bin/tool",
            h / ".claude/hooks/hook.py": r / "hooks/hook.py",
            h / ".claude/rules/rule.md": r / "rules/rule.md",
            h / ".claude/CLAUDE.md": r / "global/CLAUDE.md",
        }

    def assert_linked(self):
        for dest, src in self.expected_links().items():
            self.assertTrue(dest.is_symlink(), f"{dest} is not a symlink")
            self.assertEqual(os.readlink(dest), str(src))

    def backup_dirs(self):
        root = self.home / ".claude/.link-backup"
        return sorted(root.iterdir()) if root.exists() else []

    # --- locked-in behaviour -------------------------------------------------

    def test_links_every_kind_into_fake_home(self):
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assert_linked()
        self.assertFalse((self.home / ".claude/skills/notaskill").exists())
        self.assertFalse((self.home / ".claude/rules/notes.txt").exists())
        self.assertIn(f"link    {self.home}/.claude/CLAUDE.md -> ", res.stdout)

    def test_second_run_is_a_no_op(self):
        self.run_link()
        res = self.run_link()
        self.assertEqual(res.returncode, 0)
        self.assertEqual(res.stdout, "")
        self.assertEqual(self.backup_dirs(), [])

    def test_real_targets_move_to_backup_keeping_parent_path(self):
        self._write(self.home / ".claude/skills/alpha/SKILL.md", "alpha\n")
        self._write(self.home / ".agents/skills/alpha/SKILL.md", "alpha\n")
        self._write(self.home / ".claude/CLAUDE.md", "old global\n")
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assert_linked()
        [stamp] = self.backup_dirs()
        self.assertEqual(
            (stamp / ".claude/skills/alpha/SKILL.md").read_text(), "alpha\n")
        self.assertEqual(
            (stamp / ".agents/skills/alpha/SKILL.md").read_text(), "alpha\n")
        self.assertEqual((stamp / ".claude/CLAUDE.md").read_text(), "old global\n")
        self.assertIn(f"backup  {self.home}/.claude/skills/alpha", res.stdout)

    def test_foreign_symlink_is_backed_up_and_replaced(self):
        dest = self.home / ".claude/skills/beta"
        dest.parent.mkdir(parents=True)
        dest.symlink_to("../../.agents/skills/beta")
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assert_linked()
        [stamp] = self.backup_dirs()
        self.assertEqual(
            os.readlink(stamp / ".claude/skills/beta"), "../../.agents/skills/beta")

    # --- --dry-run -----------------------------------------------------------

    def test_dry_run_writes_nothing_on_empty_home(self):
        before = snapshot(self.home)
        res = self.run_link("--dry-run")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(snapshot(self.home), before)
        self.assertIn("(dry run, nothing changed)", res.stdout)
        self.assertIn("link    ", res.stdout)

    def test_dry_run_writes_nothing_with_existing_targets(self):
        self._write(self.home / ".claude/skills/alpha/SKILL.md", "alpha\n")
        before = snapshot(self.home)
        res = self.run_link("--dry-run")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(snapshot(self.home), before)
        self.assertIn(f"backup  {self.home}/.claude/skills/alpha", res.stdout)

    def test_dry_run_output_matches_real_run(self):
        dry = self.run_link("--dry-run").stdout
        real = self.run_link().stdout
        self.assertEqual(dry, real + "(dry run, nothing changed)\n")

    # --- argument parsing ----------------------------------------------------

    def test_dry_run_works_in_any_position(self):
        before = snapshot(self.home)
        res = self.run_link("--force", "alpha", "--dry-run")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(snapshot(self.home), before)
        self.assertIn("(dry run, nothing changed)", res.stdout)

    def test_force_is_accepted_and_repeatable(self):
        res = self.run_link("--force", "alpha", "--force", "beta")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertNotIn("Usage", res.stdout + res.stderr)
        self.assert_linked()

    def test_unknown_arg_prints_usage_exits_zero_and_writes_nothing(self):
        before = snapshot(self.home)
        res = self.run_link("--bogus")
        self.assertEqual(res.returncode, 0)
        self.assertIn("Usage", res.stdout + res.stderr)
        self.assertEqual(snapshot(self.home), before)

    def test_force_without_name_prints_usage(self):
        before = snapshot(self.home)
        res = self.run_link("--force")
        self.assertEqual(res.returncode, 0)
        self.assertIn("Usage", res.stdout + res.stderr)
        self.assertEqual(snapshot(self.home), before)

    # --- diff before replace -------------------------------------------------

    def test_identical_real_dir_with_noise_is_backed_up_and_linked(self):
        d = self.home / ".claude/skills/alpha"
        self._write(d / "SKILL.md", "alpha\n")
        self._write(d / ".DS_Store", "junk\n")
        self._write(d / ".git/HEAD", "ref\n")
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assert_linked()
        [stamp] = self.backup_dirs()
        self.assertEqual((stamp / ".claude/skills/alpha/SKILL.md").read_text(), "alpha\n")
        self.assertNotIn(DIFFERENT, res.stdout)

    def test_different_real_dir_is_skipped_and_listed_with_diff_command(self):
        d = self.home / ".claude/skills/alpha"
        self._write(d / "SKILL.md", "local edit\n")
        res = self.run_link()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse(d.is_symlink())
        self.assertEqual((d / "SKILL.md").read_text(), "local edit\n")
        self.assertEqual(self.backup_dirs(), [])
        self.assertIn(DIFFERENT, res.stdout)
        tail = res.stdout.split(DIFFERENT, 1)[1]
        self.assertIn(f"diff -r {self.repo}/skills/alpha {d}", tail)
        # other skills, and the same skill in ~/.agents, still link
        h, r = self.home, self.repo
        for dest, src in [(h / ".claude/skills/beta", r / "skills/beta"),
                          (h / ".agents/skills/alpha", r / "skills/alpha"),
                          (h / ".claude/CLAUDE.md", r / "global/CLAUDE.md")]:
            self.assertEqual(os.readlink(dest), str(src))

    def test_force_replaces_only_the_named_different_dir(self):
        for name in ("alpha", "beta"):
            self._write(self.home / f".claude/skills/{name}/SKILL.md", "local\n")
        res = self.run_link("--force", "alpha")
        self.assertEqual(res.returncode, 0, res.stderr)
        alpha = self.home / ".claude/skills/alpha"
        beta = self.home / ".claude/skills/beta"
        self.assertEqual(os.readlink(alpha), str(self.repo / "skills/alpha"))
        self.assertFalse(beta.is_symlink())
        [stamp] = self.backup_dirs()
        self.assertEqual((stamp / ".claude/skills/alpha/SKILL.md").read_text(), "local\n")
        tail = res.stdout.split(DIFFERENT, 1)[1]
        self.assertIn(str(beta), tail)
        self.assertNotIn(str(alpha), tail)

    def test_symlink_failure_is_listed_backup_kept_exit_zero(self):
        self._write(self.home / ".claude/skills/alpha/SKILL.md", "alpha\n")
        fakebin = Path(self._tmp.name) / "fakebin"
        fakebin.mkdir()
        ln = fakebin / "ln"
        ln.write_text("#!/bin/sh\necho 'ln: simulated failure' >&2\nexit 1\n")
        ln.chmod(0o755)
        res = self.run_link(path_prefix=str(fakebin))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn(FAILED, res.stdout)
        tail = res.stdout.split(FAILED, 1)[1]
        self.assertIn(f"{self.home}/.claude/skills/alpha", tail)
        self.assertIn(f"{self.home}/.agents/skills/beta", tail)  # kept going
        [stamp] = self.backup_dirs()
        self.assertEqual((stamp / ".claude/skills/alpha/SKILL.md").read_text(), "alpha\n")

    def test_dry_run_prints_same_lists_and_writes_nothing(self):
        self._write(self.home / ".claude/skills/alpha/SKILL.md", "local\n")
        before = snapshot(self.home)
        res = self.run_link("--dry-run")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(snapshot(self.home), before)
        self.assertIn(DIFFERENT, res.stdout)
        self.assertIn(f"diff -r {self.repo}/skills/alpha", res.stdout)


if __name__ == "__main__":
    unittest.main()
