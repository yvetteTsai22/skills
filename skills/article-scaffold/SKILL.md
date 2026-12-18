---
name: article-scaffold
description: Builds an article skeleton (opening, structure, ending) from an angle and material already in hand, then runs a peak-end check. Use when outlining a blog post or article before drafting, choosing how to open or end a piece, or 搭骨架、選開頭結尾、峰終檢查.
---

# Article Scaffold

Input: an angle (one sentence) and the material: stories, numbers, quotes, opinions. No angle yet? Find one first (`angle-finder`); this skill arranges material and fills evidence gaps with sourced research; it never invents facts.

## 1. Pick the language file

Detect the language the piece will be written in (the user's draft or request; else the material). Read exactly one file beside this one:

- Chinese: [`zh.md`](zh.md)
- English, or any other language: [`en.md`](en.md)

The file holds the template menus and the selection rules. Everything below applies to both.

## 2. Inventory the material

List every usable item, one line each, tagged: `story`, `number`, `quote` (the author's own words, verbatim), `opinion`, `counterpoint`, `doubt`. Mark the single **peak**: the item a reader is most likely to retell. It is usually a concrete moment with a number or a spoken line, rarely an opinion.

Done when every item is tagged and exactly one is marked peak.

## 2b. Back the big claims with evidence

List the **big claims**: the angle, plus each claim a section will argue. Each needs at least one `evidence` item: an outside source that says the same thing. For every claim without one, research before choosing a structure (dispatch a research subagent when the harness has one, else search yourself). Accept a source only at one of two tiers:

- **Tier 1:** official engineering blogs or docs of established companies, papers, well-known authors.
- **Tier 2:** the same point in at least 2 independent sources.

Marketing pages and single uncorroborated posts do not count. Record each source as an inventory line: `evidence` + claim + URL + one quoted sentence from the page. The draft links these URLs.

When research comes back:

- **Nothing found:** tag the claim `opinion` and show the author two fixes: say it in the first person ("what I saw was..."), or narrow the claim to what the author's own material proves.
- **Counter-evidence found:** add it as a `counterpoint` with its URL, show it to the author, and give that section a beat that concedes it, then answers it.

Done when every big claim has an `evidence` item or an author-approved fix.

## 3. Choose opening, structure, ending

Use the selection rules in the language file. Choose from the material's shape, not from taste: each choice must name the inventory items that make it fit. A template whose condition the material does not meet is out, however good it sounds.

## 4. Write the skeleton

```
ANGLE: <one sentence>

OPENING — <template>
  Why: <which inventory items make it fit>
  Beats: <1–3 lines, using real items>

SECTION n — <role in the structure template>
  Why: ...
  Supports: <how this section moves the angle forward, one line>
  Beats: <items placed here>
  Visual: <only where a new concept first appears: diagram type + one line on what it shows>
  Hand-off: <the question or open point the next section answers>
  ... (one block per section)

ENDING — <template>
  Why: ...
  Callback: <the line or image it returns to, and the section where it was planted; "none" if no callback>
  Beats: ...

PEAK-END CHECK
  Peak: section <n> — <item>
  End: <the last thing the reader sees>
  Verdict: pass | fix
  Fix: <only if fix: which item moves where, or which ending replaces which>
```

Every inventory item lands in one section or is listed under `UNUSED` with a reason. Facts not in the inventory stay out. A section whose `Supports` line you cannot write is off the angle: cut it or rebuild it around the angle. A `Callback` must name a section that already carries the line.

## 5. Peak-end check

Readers remember a piece by its most intense moment and its last moment, and barely by its length (Kahneman's peak-end rule). Check:

1. **Peak placed:** the peak item sits in the opening or the final third, never buried mid-piece behind setup.
2. **End lands:** the last line is something concrete the reader can carry away (a callback to the opening, a scene, a question, the author's doubt), not a summary of what was just said.
3. **Peak and end connect:** the ending reuses an image, number or line from the peak or the opening.

Verdict `pass` only when all three hold. On `fix`, name the concrete move (for example "move Ada's Monday-morning line from section 3 to the opening; end on the lunch that came back") and rewrite the skeleton once with the move applied.

## Hand-off

Return the final skeleton. When drafting follows in the same session, the draft keeps the skeleton's order and quotes the author's `quote` items verbatim.
