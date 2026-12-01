#!/usr/bin/env python3
"""Stop hook: nudge the agent to propose saving a lesson as an evolver Gene.

Wired from a project's `.claude/settings.local.json` (local scope only). It never writes a Gene:
when the turn just finished holds a signal worth a lesson (a commit, tests that passed), it hands
the agent a reminder to *offer* one, and the user decides. The judgement of what is worth keeping
stays with the agent, guided by the project's CLAUDE.local.md rule.

Quiet by design: at most MAX_NUDGES per session, only on signals newer than the last check, and
never after the agent already distilled. Any error lets Claude stop as usual (exit 0).
"""

from __future__ import annotations

import json
import os
import re
import sys

STATE_DIR = os.path.expanduser("~/.claude/state/evolver-gene-nudge")
MAX_NUDGES = 2

COMMIT = re.compile(r"\bgit\s+commit\b")
TESTS = re.compile(r"\b(pytest|make\s+test|npm\s+(run\s+)?test|pnpm\s+test|go\s+test|cargo\s+test)\b")
DISTILLED = re.compile(r"\bevolver\s+(distill|solidify|--review)\b")
DISTILL_TOOL = "mcp__evolver__evolver_distill_conversation"

NUDGE = (
    "Gene check (evolver): this turn {what}. If it holds a lesson worth keeping (a verified fix, "
    "a review round handled, a problem that took several tries, or a correction from the user), "
    "offer it in one sentence: what was learned and why it is worth keeping, then ask whether to "
    "save it as a Gene. Do not save without a yes. If nothing here is worth keeping, or the user "
    "already declined this lesson, say nothing about it."
)


def load_state(session_id: str) -> dict:
    try:
        with open(os.path.join(STATE_DIR, f"{session_id}.json")) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"offset": 0, "nudges": 0}


def save_state(session_id: str, state: dict) -> None:
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(os.path.join(STATE_DIR, f"{session_id}.json"), "w") as f:
        json.dump(state, f)


def read_new_entries(path: str, offset: int) -> tuple[list[dict], int]:
    """Transcript entries after line `offset`, and the new line count."""
    entries = []
    count = 0
    with open(path) as f:
        for count, line in enumerate(f, start=1):
            if count <= offset:
                continue
            try:
                entries.append(json.loads(line))
            except ValueError:
                continue
    return entries, max(count, offset)


def blocks(entries: list[dict], kind: str):
    for entry in entries:
        content = (entry.get("message") or {}).get("content")
        if isinstance(content, list):
            yield from (b for b in content if isinstance(b, dict) and b.get("type") == kind)


def find_signals(entries: list[dict]) -> tuple[set[str], bool]:
    """Signals in successful Bash calls, and whether the agent already distilled."""
    failed = {b.get("tool_use_id") for b in blocks(entries, "tool_result") if b.get("is_error")}
    signals: set[str] = set()
    distilled = False
    for use in blocks(entries, "tool_use"):
        if use.get("name") == DISTILL_TOOL:
            distilled = True
        if use.get("name") != "Bash" or use.get("id") in failed:
            continue
        command = (use.get("input") or {}).get("command", "")
        if DISTILLED.search(command):
            distilled = True
        if COMMIT.search(command):
            signals.add("made a commit")
        if TESTS.search(command):
            signals.add("ran tests that passed")
    return signals, distilled


def main() -> int:
    event = json.load(sys.stdin)
    if event.get("stop_hook_active"):
        return 0
    session_id = event.get("session_id") or ""
    transcript = event.get("transcript_path") or ""
    if not session_id or not os.path.isfile(transcript):
        return 0
    state = load_state(session_id)
    entries, offset = read_new_entries(transcript, state.get("offset", 0))
    signals, distilled = find_signals(entries)
    nudge = bool(signals) and not distilled and state.get("nudges", 0) < MAX_NUDGES
    state = {"offset": offset, "nudges": state.get("nudges", 0) + (1 if nudge else 0)}
    save_state(session_id, state)
    if nudge:
        what = " and ".join(sorted(signals))
        output = {"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": NUDGE.format(what=what)}}
        print(json.dumps(output))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # never stop Claude from finishing its turn
        sys.exit(0)
