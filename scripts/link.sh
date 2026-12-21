#!/usr/bin/env bash
set -euo pipefail

# Links everything in this repo into the directories each agent harness reads:
#   skills/*   -> ~/.claude/skills/ and ~/.agents/skills/
#   commands/* -> ~/.claude/commands/
#   agents/*   -> ~/.claude/agents/
#   bin/*      -> ~/.claude/bin/
#   hooks/*    -> ~/.claude/hooks/
#   rules/*.md -> ~/.claude/rules/
#   global/CLAUDE.md -> ~/.claude/CLAUDE.md
# Each entry is a symlink into this repo, so edits here take effect at once.
#
# An existing real file or directory at a target path is moved to
# ~/.claude/.link-backup/<timestamp>/ before it is replaced, never deleted.
# Run with --dry-run to see what would change.
#
# HOME and LINK_SH_REPO (default: this repo) can be overridden, so tests can
# run the script against a temp HOME and a fixture repo.

usage() {
  echo "Usage: $(basename "$0") [--dry-run] [--force <name>]..."
}

REPO="${LINK_SH_REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
DRY_RUN=0
FORCE=()  # skill names; consumed by a later change
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --force)
      if [ $# -lt 2 ]; then usage; exit 0; fi
      FORCE+=("$2"); shift ;;
    *) usage; exit 0 ;;
  esac
  shift
done
BACKUP="$HOME/.claude/.link-backup/$(date +%Y%m%d-%H%M%S)"

link() {
  local src="$1" dest="$2"
  if [ -L "$dest" ] && [ "$(readlink "$dest")" = "$src" ]; then
    return
  fi
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    echo "backup  $dest"
    if [ "$DRY_RUN" = 0 ]; then
      # Mirror the parent path so ~/.claude/skills and ~/.agents/skills don't collide.
      local parent
      parent="$(dirname "$dest")"
      mkdir -p "$BACKUP${parent#"$HOME"}"
      mv "$dest" "$BACKUP${parent#"$HOME"}/"
    fi
  fi
  echo "link    $dest -> $src"
  [ "$DRY_RUN" = 0 ] && ln -s "$src" "$dest"
  return 0
}

ensure_dir() {
  [ "$DRY_RUN" = 0 ] && mkdir -p "$1"
  return 0
}

for skill in "$REPO"/skills/*/; do
  skill="${skill%/}"
  [ -f "$skill/SKILL.md" ] || continue
  for dest_dir in "$HOME/.claude/skills" "$HOME/.agents/skills"; do
    ensure_dir "$dest_dir"
    link "$skill" "$dest_dir/$(basename "$skill")"
  done
done

for kind in commands agents bin hooks; do
  ensure_dir "$HOME/.claude/$kind"
  for file in "$REPO/$kind"/*; do
    [ -f "$file" ] || continue
    link "$file" "$HOME/.claude/$kind/$(basename "$file")"
  done
done

ensure_dir "$HOME/.claude/rules"
for file in "$REPO"/rules/*.md; do
  [ -f "$file" ] || continue
  link "$file" "$HOME/.claude/rules/$(basename "$file")"
done

link "$REPO/global/CLAUDE.md" "$HOME/.claude/CLAUDE.md"

[ "$DRY_RUN" = 1 ] && echo "(dry run, nothing changed)"
exit 0
