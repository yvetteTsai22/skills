# Agent skills and workflow tools

A collection of reusable instructions and tools for AI coding assistants. It includes writing and planning skills, pull request review workflows, helper scripts, and a few Linear-oriented workflows.

The skills use the Agent Skills format and can be used with Claude Code, Codex, and other compatible tools. The slash commands, subagents, hooks, and installer in this repository are currently set up for Claude Code.

This is a personal, evolving collection. You’re welcome to browse it, adapt the pieces that are useful to you, and suggest improvements.

## What’s here

| Directory | Contents |
|---|---|
| [`skills/`](skills/) | Standalone skills, each documented in its own `SKILL.md`. Topics include writing, note-taking, planning, and review workflows. |
| [`commands/`](commands/) | Claude Code slash commands for pull request review and follow-up. |
| [`agents/`](agents/) | Subagent instructions used by the pull request review commands. |
| [`bin/`](bin/) | Helper scripts used by review workflows. |
| [`hooks/`](hooks/) | A Bash guard used to keep review-agent shell access read-only. |
| [`rules/`](rules/) | Global rules for Claude Code, loaded in every session: library docs lookup, Mermaid labels, research source criteria, GitNexus usage. |
| [`global/CLAUDE.md`](global/CLAUDE.md) | The global Claude Code instructions file: language, git and Python conventions. |
| [`crew/`](crew/) | Example configuration for workflows that use Linear. |
| [`scripts/link.sh`](scripts/link.sh) | Optional installer that symlinks repository files into Claude Code and Agent Skills directories. |

Some workflows depend on external tools or account setup. Check the relevant `SKILL.md` or command before using one; the Linear profile file in `crew/` is an example, and should be copied and configured for your own workspace.

## Browse and use a skill

Open any skill’s `SKILL.md` and follow its instructions in a compatible assistant. You can also copy a skill into your assistant’s configured skills directory. Skills are independent, so you can use only the ones that fit your workflow.

## Install the Claude Code workflows

The installer links skills into `~/.claude/skills/` and `~/.agents/skills/`, and links commands, agents, helper scripts, hooks, rules, and the global `CLAUDE.md` into their corresponding `~/.claude/` locations.

```bash
git clone https://github.com/yvetteTsai22/skills.git
cd skills
./scripts/link.sh --dry-run  # preview the planned changes
./scripts/link.sh           # create or refresh the links
```

Skill targets are handled carefully. A symlink at the target is replaced. A real directory whose content matches the repo copy (ignoring `.git` and `.DS_Store`) is moved to `~/.claude/.link-backup/<timestamp>/` and replaced with a link. A real directory whose content differs is skipped and listed under 「內容不同，未取代」 with a `diff -r` command; pass `--force <name>` (repeatable) to replace it anyway. Other targets (commands, agents, rules and so on) that are not already links into the checkout are moved to `.link-backup/` before linking. The script always exits 0 and prints what it skipped or failed at the end. Review the dry-run output first. The links point to your checkout, so changes pulled into that checkout are reflected immediately.

### What the repo tracks

| Path | Purpose |
|---|---|
| `skills/` | Skills written here, tracked in git. |
| `vendor.json` | Third-party skills: upstream `owner/repo`, a pinned 40-character commit `sha`, and each skill's `name` and `path` inside that repo. `link.sh` never pulls; it checks out the pinned sha. |
| `vendor/` | Gitignored clones of the `vendor.json` repos at `vendor/<owner>/<repo>`. No third-party code is committed. |
| `skills-ignore.json` | `tool_managed`: names or shell globs that another tool owns (for example `gitnexus-*`); `link.sh` never touches or lists them. `rejected`: skills not kept, each with a `reason`; `link.sh` moves matches to `.link-backup/` on every run. |

`skills/content-from-zero/` is gitignored and exists only in a local checkout. In each new checkout, import it again with `scripts/import-skill content-from-zero --mine`.

## 裝了新 skill 之後

After you install a skill with another tool, bring it into the repo:

1. Run `scripts/link.sh --dry-run` and read the 「未收錄」 list: skill directories in `~/.claude/skills` or `~/.agents/skills` that the repo does not track.
2. For each skill you keep, run `scripts/import-skill <name>`. It picks the source in this order:
   - `~/.agents/.skill-lock.json` (written by the `skills` CLI) has the skill: its repo is cloned to `vendor/` and added to `vendor.json` at upstream HEAD. The lock file wins over any flag.
   - `--from <owner/repo>`: for a skill not in the lock file. The repo must contain `<name>/SKILL.md`.
   - `--mine`: a skill you wrote. It is copied to `skills/<name>/`; the original stays until the next `link.sh` swaps it for a link.

   For each skill you do not keep, add `{"pattern": "<name>", "reason": "<why>"}` to `rejected` in `skills-ignore.json`.
3. Run `scripts/link.sh` to link the new skills and move the rejected ones to `.link-backup/`.

Commit `vendor.json`, `skills-ignore.json` and any new `skills/<name>/`.

When you install with the Vercel `skills` CLI, select both agents, Claude Code and Codex, so both tools see the skill.

### Update a third-party skill

`link.sh` stays on the pinned sha, so updates are manual:

```bash
cd vendor/<owner>/<repo>
git fetch
git diff <old-sha>..<new-sha> -- <path>   # read what changed
```

Then set the new `sha` in `vendor.json`, commit, and run `scripts/link.sh`.

### Modify a third-party skill

Copy it to `skills/<name>/` so it becomes a skill of this repo, remove it from `vendor.json`, and keep the upstream LICENSE file and a note of where it came from.

### Hide a skill from one tool

Use that tool's own settings; `vendor.json` has no per-tool switch. In Claude Code, use `skillOverrides` in settings. In Codex, add a `[[skills.config]]` entry with `enabled = false` to its config.

## Contribute

Issues and pull requests are welcome. For a focused change, update the relevant skill or workflow and check that its referenced files and setup instructions still match the repository. There is no build step. If you change installation behavior, run the fake-HOME tests with `python3 -m unittest discover -s scripts/tests` and review `./scripts/link.sh --dry-run`.

Please don’t include credentials, private workspace identifiers, or local configuration in contributions. Use `crew/LINEAR-PROFILES.example.md` as the safe template for Linear workspace setup.

## License

No license is currently specified. Please open an issue if you’d like to reuse or redistribute this collection and need licensing terms clarified.
