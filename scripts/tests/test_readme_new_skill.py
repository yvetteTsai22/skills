"""Checks README's 「裝了新 skill 之後」 section against the real scripts.

Runs the section's three steps in a fake HOME (untracked skill listed, imported,
linked), checks every command and flag it names exists in the scripts, and
checks the CLAUDE.md Layout rows and pointer. Never touches the real HOME.

Run: python3 -m unittest discover -s scripts/tests -v
"""

import json
import os
import re
import unittest
from pathlib import Path

from test_import_skill import ImportSkillTest

ROOT = Path(__file__).resolve().parents[2]
SECTION = "裝了新 skill 之後"


def readme_section():
    text = (ROOT / "README.md").read_text()
    m = re.search(rf"^## {SECTION}\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        raise AssertionError(f"README has no '## {SECTION}' section")
    return m.group(1)


class ReadmeDocsTest(unittest.TestCase):
    def test_section_names_the_three_steps_in_order(self):
        s = readme_section()
        steps = [s.find("scripts/link.sh --dry-run"), s.find("scripts/import-skill"),
                 s.find("skills-ignore.json"), s.find("3. Run `scripts/link.sh`")]
        self.assertNotIn(-1, steps, steps)
        self.assertEqual(steps, sorted(steps))
        for word in ("--from", "--mine", ".skill-lock.json", "rejected", "reason",
                     "Claude Code", "Codex"):
            self.assertIn(word, s)

    def test_flags_in_readme_exist_in_scripts(self):
        text = (ROOT / "README.md").read_text()
        link = (ROOT / "scripts/link.sh").read_text()
        imp = (ROOT / "scripts/import-skill").read_text()
        for cmd, src in (("link.sh", link), ("import-skill", imp)):
            for flag in set(re.findall(rf"{cmd}[^\n`]*?(--[a-z-]+)", text)):
                self.assertIn(f'"{flag}"' if cmd == "import-skill" else f"{flag})", src,
                              f"README names {cmd} {flag}, script has no such flag")

    def test_readme_covers_vendor_update_modify_hide_and_install(self):
        text = (ROOT / "README.md").read_text()
        for word in ("vendor.json", "skills-ignore.json", "vendor/", "content-from-zero",
                     "git fetch", "git diff", "LICENSE", "skillOverrides",
                     "[[skills.config]]", "enabled = false", "--force"):
            self.assertIn(word, text)

    def test_readme_has_no_private_paths(self):
        text = (ROOT / "README.md").read_text()
        for bad in ("/Users/", "@elsewhen", "linear.app/", "~/projects/skills"):
            self.assertNotIn(bad, text)

    def test_claude_md_layout_rows_and_pointer(self):
        text = (ROOT / "CLAUDE.md").read_text()
        for row in ("| `vendor.json` |", "| `skills-ignore.json` |", "| `vendor/` |"):
            self.assertIn(row, text)
        self.assertRegex(text, rf"README.*{SECTION}")


class ReadmeStepsTest(ImportSkillTest):
    """The three README steps, run against a fake HOME."""

    def test_three_steps_take_a_new_skill_into_the_repo(self):
        orig = self.home / ".agents/skills/fresh"
        self._write(orig / "SKILL.md", "fresh\n")
        self._write(self.home / ".agents/skills/junk/SKILL.md", "junk\n")
        # 1. dry run lists both as 未收錄
        res = self.run_link("--dry-run")
        self.assertIn(str(orig), res.stdout.split("未收錄:")[1])
        # 2. import one, reject the other
        self.assertEqual(self.run_import("fresh", "--mine").returncode, 0)
        self._write(self.repo / "skills-ignore.json", json.dumps(
            {"rejected": [{"pattern": "junk", "reason": "not used"}]}))
        # 3. link
        res = self.run_link()
        self.assertEqual(res.returncode, 0)
        self.assertNotIn("未收錄", res.stdout)
        for d in (".claude/skills", ".agents/skills"):
            self.assertEqual(os.readlink(self.home / d / "fresh"), str(self.repo / "skills/fresh"))
        self.assertFalse((self.home / ".agents/skills/junk").exists())


if __name__ == "__main__":
    unittest.main()
