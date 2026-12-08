---
name: verify-pr-fixes
description: Use when checking whether a PR author addressed review comments you left, after they pushed fixes or replied — one PR or a whole stack.
---

# Verify PR fixes

Every comment you left on a PR gets a **verdict** backed by evidence from the PR as it stands now. Read-only throughout: the output is a report to the user; GitHub, the code and git stay untouched.

## Steps

1. **Find your threads.** Your login is `gh api user --jq .login`. Inline comments and their replies come from `gh api --paginate repos/O/R/pulls/N/comments`: a reply carries `in_reply_to_id` pointing at the thread's first comment, and `original_commit_id` is the commit you commented on. Keep every thread whose first comment is yours. Also read your top-level review bodies (`gh api repos/O/R/pulls/N/reviews`) and your PR conversation comments (`gh api --paginate repos/O/R/issues/N/comments`): `/pr-review` posts its `### Code review` findings there, and each numbered finding gets its own row; the author's answer is usually a later conversation comment. Done when every comment of yours in all three sources has a row.

2. **Read the author's answer.** Every reply after yours in the thread: a "fixed in <sha>", a pushback, a question. A reply is evidence, never the verdict: check the claimed sha, and open any ticket the reply says it edited or filed.

3. **Find the fix.** Compare the comment's `originalCommit` with the current head. When the branch was rebased (`gh api repos/O/R/compare/OLD...HEAD` shows `diverged`), lower stack rungs get mixed into the compare: list commits that touch the commented file (`gh api 'repos/O/R/commits?sha=HEAD&path=FILE'`) and read the current file around the moved line instead. Read files at a commit with `git show <sha>:<path>`; HEAD stays where it is.

4. **Judge each comment** against what it asked for, part by part, when it suggested a multi-part fix:
   - **resolved**: the code now does what the comment asked, or an equivalent.
   - **partial**: some parts done; name the missing part.
   - **open**: no change, no reply.
   - **pushed back**: the author argues it should stay; summarise the argument and say whether it holds against the code.
   - **moved**: the author agreed but the work went to a follow-up (ticket, other repo); name it.

5. **Hunt regressions in the fix lines only.** The fix is new code, written fast. For each hunk of the fix, answer two questions in writing:
   - **Every new condition:** which inputs slip past it? `NULL`/`None` from rows written before a new column, an empty list, a value the old code never produced.
   - **Every new call or side effect:** in which states does it now fire that nobody tested? A re-run, notification or write reached on a path where it fails again or fires twice.

   Also flag a docstring the fix made false and a new test that locks in a questionable behaviour. Each answer with a concrete input is a note with severity; "no regressions" is a claim you back with the hunks you checked.

6. **Check CI** on the head (`gh pr checks N`). A fix on red CI is unproven.

## Report

Write the report in the language the user writes in; code, paths, shas and the quoted replies stay verbatim. One table per PR, then the notes:

| Comment (file:line) | Verdict | Evidence |
|---|---|---|
| short gist | resolved | sha, file:line; reply: "<author's words, verbatim>" or reply: none |

End with what is still on the author: open and partial items, follow-ups promised but not yet filed. The last line is a recommendation to the user, in the report only: **Approve** (every comment resolved, moved, or pushed back with an argument that holds; CI green) or **Not yet**, with the item that blocks it. The user decides and acts on GitHub. For a stack, run the steps per PR in one subagent each, then merge the tables. Step 5 is judgement: run it on the session's own model, never a small one. A subagent should be lean (Bash plus file reads, no MCP tools; a general-purpose agent loads every MCP schema) and on the main model. On Claude Code, `pr-review-scout` with its model overridden to the session's (it defaults to Haiku).
