# Skill discovery and context cost (TSA-284)

Checked 2026-12-17 against the official docs below.

## 1. Claude Code (https://code.claude.com/docs/en/skills)
- Loads from: enterprise (managed settings dir `.claude/skills/`), personal `~/.claude/skills/`, project `.claude/skills/`, nested `<subdir>/.claude/skills/` (loaded on demand), `--add-dir` dirs, plugins (`<plugin>/skills/`, namespaced `plugin:skill`), and claude.ai-synced skills (`~/.claude/skills/synced/`).
- `~/.agents/skills` is not mentioned. Claude Code does not read it.
- Symlinks: skill folders may be symlinks in enterprise/personal/project locations. SKILL.md is read from the target and loaded once even if several locations point to it.

## 2. Codex CLI (https://learn.chatgpt.com/docs/build-skills, redirect from https://developers.openai.com/codex/skills)
- Scans: repo `.agents/skills` (cwd, parents, repo root), user `$HOME/.agents/skills`, admin `/etc/codex/skills`, bundled system skills.
- `~/.codex/skills` is not listed in the current docs.
- "Codex supports symlinked skill folders and follows the symlink target."

## 3. Context cost and controls
Claude Code:
- Per skill, `description` + `when_to_use` is truncated at 1,536 chars in the listing. The page documents no total cap on the listing.
- `disable-model-invocation: true`: description is not loaded into context; the user can still run `/name`.
- `skillOverrides` setting: `on` / `name-only` / `user-invocable-only` / `off` per skill. `disableBundledSkills: true` for bundled ones.
- Permission deny rules: `Skill(name)`, `Skill(name *)`.
- Plugin skills load only where the plugin is enabled.
- An invoked SKILL.md stays in context. After compaction, the first 5,000 tokens per skill are re-attached, 25,000 tokens total.

Codex:
- Listing budget: up to 2% of the model context window for all skill names and locations. Configurable via `skills.max_context_tokens` (max 10,000).
- Disable: `[[skills.config]] path=... enabled=false` in `~/.codex/config.toml`. `[skills.bundled] enabled=false` per project.
- `agents/openai.yaml` with `policy.allow_implicit_invocation: false` keeps explicit `$skill` only.

## 4. Local measurement
Method: per `*/SKILL.md`, dir name length + frontmatter `description` length (capped at 1,536).

| Set | Skills | Chars | Tokens (chars/4) |
|---|---|---|---|
| `~/.claude/skills` (today) | 85 | 24,803 | ~6.2k |
| `~/.agents/skills` | 226 | 50,173 | ~12.5k |
| Union | 226 | ~50k | ~12.5k |

All 85 Claude skills are also in `~/.agents/skills`. Linking all 226 into `~/.claude/skills` roughly doubles listing cost (about +6k tokens per session) unless trimmed with `skillOverrides` (`name-only` / `off`) or `disable-model-invocation`. In Codex the 2% budget caps the listing, so not every description fits.
