---
name: cold-reader
description: Reviews a finished draft as a cold reader, someone who never saw the interview, notes, tickets or client, and lists where that reader gets lost, bored or unconvinced. Use after a draft is written and before the author reads it, or when asked for a 冷讀, fresh-eyes or outsider review of a post.
---

# cold-reader

A **cold reader** has only the page. The writing agent knows the interview, the tickets and the client, so it cannot see the gaps it leaves; that is why this review runs in a separate context.

## 1. Dispatch

Start a subagent and give it only:

- the draft, and
- the language file matching the draft's body text: Chinese [`zh.md`](zh.md), English or any other language [`en.md`](en.md).

Nothing else: no notes, no conversation, no source material. A reviewer that has seen the material is no longer cold.

Done when the subagent is running with exactly those two inputs.

## 2. Review (the subagent's task)

Apply every rule in the language file to every section of the draft. For each problem, one line:

```
<section heading or first words of the paragraph>: <rule name> — <the smallest fix>
```

Quote the draft's words to locate the problem. A fix changes or adds words; it never adds a fact the draft does not hold. Where a fix needs a fact only the author has, write `ASK: <the question>` instead.

Done when every rule has been applied to every section, and the list ends with one line per rule that found nothing: `<rule name>: clean`.

## 3. Apply

Back in the writing context, apply each fix, and put every `ASK` line to the author before changing that passage. Report what changed in one line per finding.

Done when every finding is applied, asked, or marked as declined with a reason.
