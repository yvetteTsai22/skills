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
# A skill target that is a real directory is compared first (diff -rq,
# ignoring .git and .DS_Store). Same content: backed up and linked. Different:
# left alone and listed at the end with a diff command, unless named with
# --force <name>. A symlink target is replaced as before. If ln fails after the
# backup, the target is listed as failed (old content stays in .link-backup/)
# and the script carries on. Always exits 0.
#
# skills-ignore.json (repo root, read with python3; missing means empty) lists
# skill names or shell globs matched against top-level names in
# ~/.claude/skills and ~/.agents/skills:
#   tool_managed: never touched, never listed.
#   rejected: moved to the same .link-backup/<timestamp>/ on every run, whether
#     a real dir or a symlink, with or without a top-level SKILL.md.
# Any other entry that has a top-level SKILL.md, does not start with a dot and
# is not a symlink into this repo is listed at the end as 未收錄 (not moved).
#
# vendor.json (repo root, read with python3; missing means empty) pins
# third-party skills: [{"repo": "<owner>/<repo>", "sha": "<commit>",
# "skills": [{"name": ..., "path": <skill dir inside the repo>}]}]. Each repo
# is cloned to vendor/<owner>/<repo> (gitignored), fetched only when the pinned
# commit is missing, and checked out at that sha; never pulled. Its skills are
# linked like skills/* and count as whitelisted. If clone or checkout fails,
# that entry's skills are skipped, their targets left alone, and the entry is
# listed as failed. --dry-run never clones or fetches; it prints 需 clone.
#
# HOME, LINK_SH_REPO (default: this repo) and LINK_SH_VENDOR_URL (default:
# https://github.com) can be overridden, so tests can run the script against a
# temp HOME, a fixture repo and local bare upstreams.

usage() {
  echo "Usage: $(basename "$0") [--dry-run] [--force <name>]..."
}

REPO="${LINK_SH_REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
DRY_RUN=0
FORCE=()     # skill names to replace even when content differs
DIFFERENT=() # "diff -r <src> <dest>" for skipped skill dirs
FAILED=()    # targets whose ln -s failed
UNTRACKED=() # skill dirs not in the repo and not in skills-ignore.json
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

# Reads skills-ignore.json into TOOL_MANAGED and REJECTED (pattern lists).
TOOL_MANAGED=()
REJECTED=()
load_ignore() {
  local file="$REPO/skills-ignore.json" kind pattern lines
  [ -f "$file" ] || return 0
  if ! lines="$(python3 - "$file" <<'PY'
import json, sys
data = json.load(open(sys.argv[1]))
for kind in ("tool_managed", "rejected"):
    for entry in data.get(kind, []):
        print(kind + "\t" + entry["pattern"])
PY
)"; then
    echo "warning: could not read $file; treating it as empty" >&2
    return 0
  fi
  while IFS=$'\t' read -r kind pattern; do
    [ -n "$pattern" ] || continue
    case "$kind" in
      tool_managed) TOOL_MANAGED+=("$pattern") ;;
      rejected) REJECTED+=("$pattern") ;;
    esac
  done <<<"$lines"
}

# Reads vendor.json into VENDOR_NAMES (whitelist) and VENDOR_SKILLS
# ("name<TAB>src" for entries whose clone is at the pinned sha).
VENDOR_URL="${LINK_SH_VENDOR_URL:-https://github.com}"
VENDOR_NAMES=()
VENDOR_SKILLS=()
load_vendor() {
  local file="$REPO/vendor.json" lines repo sha names paths i
  [ -f "$file" ] || return 0
  if ! lines="$(python3 - "$file" <<'PY'
import json, sys
for e in json.load(open(sys.argv[1])):
    skills = e.get("skills", [])
    print("\t".join([e["repo"], e["sha"],
                     " ".join(s["name"] for s in skills),
                     " ".join(s["path"] for s in skills)]))
PY
)"; then
    echo "warning: could not read $file; treating it as empty" >&2
    return 0
  fi
  while IFS=$'\t' read -r repo sha names paths; do
    [ -n "$repo" ] || continue
    read -r -a names <<<"$names"
    read -r -a paths <<<"$paths"
    VENDOR_NAMES+=(${names[@]+"${names[@]}"})
    checkout_vendor "$repo" "$sha" || continue
    for i in "${!names[@]}"; do
      VENDOR_SKILLS+=("${names[$i]}"$'\t'"$REPO/vendor/$repo/${paths[$i]}")
    done
  done <<<"$lines"
}

# checkout_vendor <owner/repo> <sha>: true when vendor/<owner>/<repo> is at
# sha. Clones when missing, fetches only when the commit is missing.
checkout_vendor() {
  local repo="$1" sha="$2" dir="$REPO/vendor/$1"
  if [ "$DRY_RUN" = 1 ]; then
    [ -d "$dir/.git" ] && return 0
    echo "需 clone $repo@$sha -> $dir"
    return 1
  fi
  if { [ -d "$dir/.git" ] || git clone -q "$VENDOR_URL/$repo.git" "$dir" >&2; } \
    && { git -C "$dir" cat-file -e "$sha^{commit}" 2>/dev/null \
      || git -C "$dir" fetch -q origin >&2; } \
    && git -C "$dir" -c advice.detachedHead=false checkout -q "$sha" >&2; then
    return 0
  fi
  FAILED+=("vendor $repo@$sha (clone or checkout failed)")
  return 1
}

# matches <name> <pattern>...: true if name matches any shell glob.
matches() {
  local name="$1" pattern
  shift
  for pattern in "$@"; do
    # shellcheck disable=SC2254
    case "$name" in $pattern) return 0 ;; esac
  done
  return 1
}

is_forced() {
  local name
  for name in ${FORCE[@]+"${FORCE[@]}"}; do
    [ "$name" = "$1" ] && return 0
  done
  return 1
}

# Skill targets: a real directory is replaced only when its content matches
# the repo copy, or when the skill is named with --force.
link_skill() {
  local src="$1" dest="$2"
  if [ -d "$dest" ] && [ ! -L "$dest" ] \
    && ! diff -rq -x .git -x .DS_Store "$src" "$dest" >/dev/null 2>&1 \
    && ! is_forced "$(basename "$dest")"; then
    echo "skip    $dest (content differs)"
    DIFFERENT+=("diff -r $src $dest")
    return 0
  fi
  link "$src" "$dest"
}

link() {
  local src="$1" dest="$2"
  if [ -L "$dest" ] && [ "$(readlink "$dest")" = "$src" ]; then
    return
  fi
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    echo "backup  $dest"
    backup "$dest"
  fi
  echo "link    $dest -> $src"
  if [ "$DRY_RUN" = 0 ] && ! ln -s "$src" "$dest"; then
    FAILED+=("$dest -> $src")
  fi
  return 0
}

# Moves dest into $BACKUP, mirroring the parent path so ~/.claude/skills and
# ~/.agents/skills don't collide.
backup() {
  local dest="$1" parent
  [ "$DRY_RUN" = 0 ] || return 0
  parent="$(dirname "$dest")"
  mkdir -p "$BACKUP${parent#"$HOME"}"
  mv "$dest" "$BACKUP${parent#"$HOME"}/"
}

# Handles entries of a skills dir the repo does not own: rejected ones are
# moved to backup, untracked ones are listed. Dot entries are skipped by the glob.
sweep_skills_dir() {
  local dest_dir="$1" entry name
  for entry in "$dest_dir"/*; do
    [ -e "$entry" ] || [ -L "$entry" ] || continue
    name="$(basename "$entry")"
    [ -f "$REPO/skills/$name/SKILL.md" ] && continue
    matches "$name" ${VENDOR_NAMES[@]+"${VENDOR_NAMES[@]}"} && continue
    matches "$name" ${TOOL_MANAGED[@]+"${TOOL_MANAGED[@]}"} && continue
    if matches "$name" ${REJECTED[@]+"${REJECTED[@]}"}; then
      echo "reject  $entry"
      backup "$entry"
      continue
    fi
    [ -f "$entry/SKILL.md" ] || continue
    if [ -L "$entry" ]; then
      case "$(readlink "$entry")" in "$REPO"/*) continue ;; esac
    fi
    UNTRACKED+=("$entry")
  done
}

ensure_dir() {
  [ "$DRY_RUN" = 0 ] && mkdir -p "$1"
  return 0
}

load_ignore
load_vendor

for skill in "$REPO"/skills/*/; do
  skill="${skill%/}"
  [ -f "$skill/SKILL.md" ] || continue
  for dest_dir in "$HOME/.claude/skills" "$HOME/.agents/skills"; do
    ensure_dir "$dest_dir"
    link_skill "$skill" "$dest_dir/$(basename "$skill")"
  done
done

for entry in ${VENDOR_SKILLS[@]+"${VENDOR_SKILLS[@]}"}; do
  name="${entry%%$'\t'*}" src="${entry#*$'\t'}"
  if [ ! -f "$src/SKILL.md" ]; then
    FAILED+=("vendor $name: no SKILL.md at $src")
    continue
  fi
  for dest_dir in "$HOME/.claude/skills" "$HOME/.agents/skills"; do
    ensure_dir "$dest_dir"
    link_skill "$src" "$dest_dir/$name"
  done
done

for dest_dir in "$HOME/.claude/skills" "$HOME/.agents/skills"; do
  [ -d "$dest_dir" ] && sweep_skills_dir "$dest_dir"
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

print_list() {
  local title="$1" item
  shift
  [ $# -gt 0 ] || return 0
  echo
  echo "$title:"
  for item in "$@"; do echo "  $item"; done
}
print_list "未收錄" ${UNTRACKED[@]+"${UNTRACKED[@]}"}
print_list "內容不同，未取代" ${DIFFERENT[@]+"${DIFFERENT[@]}"}
print_list "失敗（舊內容在 ${BACKUP}）" ${FAILED[@]+"${FAILED[@]}"}

[ "$DRY_RUN" = 1 ] && echo "(dry run, nothing changed)"
exit 0
