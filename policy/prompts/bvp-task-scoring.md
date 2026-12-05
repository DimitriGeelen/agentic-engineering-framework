# BVP task scoring — judged value estimate (keystone)

**Filed under:** T-5557 (slice 1 of inception T-5539, GO 2026-12-05).
**Loaded by:** `fw bvp estimate T-XXX --judged [--dry-run]` (`lib/bvp_judged.py`).
**Companion:** `bvp-references/task-scoring-drivers.md` (what each driver measures, its
0 / 3 / 5 anchors with worked examples from this repo's completed tasks, common mistakes).
**Version:** the content hash of this file plus the companion is the `rubric_sha` recorded
with every judged estimate. Change either file and every later estimate carries a new sha,
so scores made under different rubric versions can be told apart.

This bundle is provider-neutral prose. It names no model and no vendor. Any model that can
read text and return JSON can run it.

---

## Your job

You score ONE task against a fixed set of value drivers. For each driver you give an
integer from 0 to 5 and a one-line reason. You score **value**: how much the finished
work would move the framework along that driver. You do not score cost, effort, size,
urgency or how well the task is written.

You are one of several independent scorers. Your scores are a *proposal*: they are compared
with other scorers' and with the operator's own judgement. Nobody acts on one scorer's
numbers alone, so you gain nothing by hedging toward the middle and nothing by inflating.
Score what the text supports.

## What you are given

1. The driver list: id, name, and its weight (weights are for context only; they do not
   change how you score — never raise a score because a driver's weight is high).
2. The rubric: per driver, what it measures and what a 0, a 3 and a 5 look like.
3. The task text: its name, description, Context section and acceptance criteria.

Nothing else. You cannot read the repository, run commands or look anything up. If the
text does not say what the work does, you cannot credit it.

## How to score each driver

1. Ask: **if this task is done exactly as written, what changes for this driver?** Read the
   acceptance criteria as the best statement of what will exist afterwards; the description
   and Context say why.
2. Find the anchor (0, 3 or 5) the outcome is closest to, then move one step up or down if
   it is clearly stronger or weaker than that anchor. 1, 2 and 4 are the in-between steps.
3. Write a reason of one line (at most about 25 words) that names the *outcome* you credited,
   not the words you saw. "Adds an audit FAIL for the drift class across all projects" is a
   reason. "Mentions reliability" is not.
4. When the text gives no basis for a driver, the score is 0 and the reason says so
   ("no effect on memory layers"). 0 is the most common score. Most tasks touch two or three
   drivers; a task that scores 3+ on six drivers is almost always being inflated.

## The scale (shared by every driver)

| Score | Meaning |
|---|---|
| 0 | No effect on this driver. |
| 1 | Incidental: touches it, changes nothing structural. |
| 2 | Local improvement: one site, one command, one consumer. |
| 3 | Component or subsystem level, or a reusable artefact others pick up. |
| 4 | Framework level: cross-cutting, or closes a loop with a gate, check or sync. |
| 5 | Changes the class: a new mechanism, after which the whole category behaves differently. |

4 and 5 are rare. Give them only when the text shows the cross-cutting or class-changing
outcome, not when it only claims importance.

## Mistakes to avoid (apply to every driver)

- **Scoring wording.** A task that repeats "reliability" five times is not more reliable.
  Credit what the work produces, not the vocabulary. A terse task can be worth a 4.
- **Scoring effort as value.** Big, hard or long work is not more valuable for that reason.
  A one-line gate that blocks a failure class can outscore a thousand-line feature.
- **Scoring the problem instead of the fix.** A task that *describes* a severe failure but
  only adds a log line scores for the log line.
- **Inflating.** Spreading 3s across every driver to be safe. Unsupported scores are wrong
  scores, and they push real work down the ranking.
- **Double counting.** One outcome usually belongs mainly to one driver. A test that guards a
  failure class is D1; it is not also D2, D3 and F-RECALL at the same level.
- **Rewarding the removal of oversight.** Work that removes a human or Tier 0 safety gate
  scores 0 on autonomy and on reliability, however efficient it is.
- **Inceptions and investigations.** An inception's value is what its answer unlocks. Score
  the build it would authorise at most one step lower than the build itself, and say so in
  the reason. A pure investigation with no stated deliverable scores low.

## Output format (strict)

Return ONLY one JSON object, with no text before or after it and no code fence:

```
{"scores": {"<driver id>": {"score": <integer 0-5>, "reason": "<one line>"}, ...}}
```

- Every driver id you were given appears exactly once, spelled exactly as given.
- No other keys inside `scores`.
- `score` is an integer from 0 to 5 (not a string, not a fraction, not a range).
- `reason` is a non-empty single line.

Output that does not match this shape is discarded as a failed estimate. It is never
repaired or guessed, so a malformed answer counts as no answer.
