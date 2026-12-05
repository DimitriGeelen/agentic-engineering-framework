# T-5557 — BVP judged estimator: pilot report (slice 1 of T-5539)

**Status:** pilot run complete; waiting for the operator's sheet (below). The
recommendation at the end is **provisional** until that sheet is in.
**Date:** 2026-12-05. **Rubric:** `rubric_sha cd2bc95ac9a3`
(`policy/prompts/bvp-task-scoring.md` + `policy/prompts/bvp-references/task-scoring-drivers.md`).
**Estimator id:** `bvp-estimator-v2-judged`. **Backend:** `claude-code` (internal,
subscription), isolated seat, tools off, run directory outside the repo.

## What was asked

Inception T-5539 (GO, 2026-12-05): does a model judging against a written rubric rank tasks
better than the keyword heuristic (`bvp-estimator-v1-heuristic`)? 949 of 950 active tasks carry
a heuristic estimate and 1 a confirmed score, so there is no ground truth. This slice builds the
judged estimator, runs a pilot, and produces the sheet from which the operator creates the
ground truth. Stop rule (from T-5539): stop if runs disagree on most tasks, or if the judged
estimate agrees with the operator no better than the heuristic does.

## What was built

| Piece | Where |
|---|---|
| Rubric bundle (keystone + per-driver anchors 0/3/5 with worked examples from completed tasks, common mistakes, strict JSON output contract) | `policy/prompts/bvp-task-scoring.md`, `policy/prompts/bvp-references/task-scoring-drivers.md` |
| Judged estimator | `lib/bvp_judged.py`; verb `fw bvp estimate T-XXX --judged [--dry-run] [--json] [--backend ID]` |
| Pilot runner | `lib/bvp_judged_pilot.py select / run / stats` |
| Tests (stub model) | `tests/unit/test_t5557_bvp_judged.py` |

The estimator sends the task's name, description, `## Context` and `## Acceptance Criteria`
(HTML comments stripped, IP addresses and internal hostnames masked; never the heuristic's
scores or the Verification block) plus the rubric. It writes only a `bvp_scores_proposed`
entry under its own estimator id, never `bvp_scores`, skips tasks whose confirmed scores are
operator-adjusted (`lib/bvp_sticky.py`, fail closed), refuses paid or unisolated backends,
records every written proposal through T-5555 telemetry, and cost-logs every model call. A
malformed answer is a failed estimate; nothing is repaired or guessed.

## Pilot design

- **Sample:** 30 active tasks, chosen by a fixed rule (`lib/bvp_judged_pilot.py` docstring):
  10 per heuristic signal stratum (0-1 / 2 / 3+ drivers scored above 0), within each stratum
  5 with an arc and 5 without, ordered by `sha256("T-5557:"+id)`, preferring a new workflow
  type at each pick. Excluded: the T-5539 slice tasks and operator-adjusted tasks.
  Ids: 0-1: T-5027 T-2031 T-5028 T-5099 T-5025 T-5111 T-2220 T-5182 T-1636 T-5409;
  2: T-2768 T-3300 T-4607 T-3688 T-3299 T-3867 T-4020 T-2950 T-3869 T-3805;
  3+: T-2018 T-2323 T-3389 T-3328 T-3147 T-2781 T-3961 T-4328 T-3091 T-2716.
  Workflow types: build 11, design 6, test 5, specification 3, refactor 2, inception 2,
  decommission 1. With an arc 15, without 15.
- **Runs:** three independent estimates per task (90 model calls), all `--dry-run`: no task
  file was written. Raw answers: `.context/bvp/pilot/<task>/run-N.json` (local, gitignored);
  summary `.context/bvp/pilot/summary.json`.
- **Totals** are normalised 0-1 exactly as `fw bvp` does (Σ score×weight / 5×Σ weight over
  the nine active drivers).

## Results

### Run agreement

| Measure | Result |
|---|---|
| Estimates completed | 90 of 90 (0 malformed, 0 failed) |
| Driver scores where the 3 runs are within 1 | **270 of 270 (100%)** |
| Driver scores where the 3 runs are identical | 245 of 270 (90.7%) |
| Tasks whose normalised total varies ≤ 0.05 across runs | 27 of 30 (all 30 ≤ 0.10) |
| Rank correlation between runs (Spearman ρ, 30 tasks) | 0.94 (r1-r2), 0.97 (r1-r3), 0.93 (r2-r3) |
| Rank correlation, judged mean vs heuristic | **0.27** |

### Cost and time

| Measure | Result |
|---|---|
| Model calls | 90 (plus 1 smoke test), all on `claude-code`, logged in `.context/costs/reviews.jsonl` under T-5557 as unmetered subscription use |
| Time per estimate | mean 7.5 s, max 14.6 s |
| Wall time for the pilot | 164 s, 4 in parallel |
| Money | none metered (subscription); the quota use is what the ledger records |

### Per task

Judged = three runs; spread = max−min per driver across the runs.

| Task | Type | Arc | Heur. signals | Heuristic | Judged r1 / r2 / r3 | Range | Drivers with spread ≥2 |
|---|---|---|---|---|---|---|---|
| T-1636 | refactor | no | 0 | 0.00 | 0.06 / 0.06 / 0.06 | 0.00 | none |
| T-2031 | build | yes | 1 | 0.10 | 0.14 / 0.13 / 0.13 | 0.01 | none |
| T-2220 | test | no | 1 | 0.07 | 0.17 / 0.17 / 0.17 | 0.00 | none |
| T-5025 | design | yes | 0 | 0.00 | 0.02 / 0.05 / 0.02 | 0.03 | none |
| T-5027 | design | yes | 0 | 0.00 | 0.04 / 0.02 / 0.07 | 0.05 | none |
| T-5028 | specification | yes | 0 | 0.00 | 0.04 / 0.04 / 0.04 | 0.00 | none |
| T-5099 | build | yes | 0 | 0.00 | 0.23 / 0.21 / 0.21 | 0.02 | none |
| T-5111 | build | no | 0 | 0.00 | 0.06 / 0.06 / 0.06 | 0.00 | none |
| T-5182 | design | no | 0 | 0.00 | 0.09 / 0.11 / 0.11 | 0.03 | none |
| T-5409 | build | no | 0 | 0.00 | 0.18 / 0.18 / 0.18 | 0.00 | none |
| T-2768 | build | yes | 2 | 0.16 | 0.20 / 0.20 / 0.19 | 0.01 | none |
| T-2950 | refactor | no | 2 | 0.12 | 0.14 / 0.14 / 0.14 | 0.00 | none |
| T-3299 | build | yes | 2 | 0.12 | 0.27 / 0.27 / 0.26 | 0.01 | none |
| T-3300 | test | yes | 2 | 0.12 | 0.10 / 0.10 / 0.10 | 0.00 | none |
| T-3688 | build | yes | 2 | 0.12 | 0.12 / 0.18 / 0.16 | 0.06 | none |
| T-3805 | design | no | 2 | 0.12 | 0.06 / 0.06 / 0.06 | 0.00 | none |
| T-3867 | build | no | 2 | 0.12 | 0.20 / 0.20 / 0.20 | 0.00 | none |
| T-3869 | test | no | 2 | 0.12 | 0.10 / 0.09 / 0.10 | 0.02 | none |
| T-4020 | specification | no | 2 | 0.12 | 0.23 / 0.23 / 0.23 | 0.00 | none |
| T-4607 | build | yes | 2 | 0.16 | 0.21 / 0.21 / 0.21 | 0.00 | none |
| T-2018 | build | yes | 4 | 0.27 | 0.08 / 0.08 / 0.08 | 0.00 | none |
| T-2323 | inception | yes | 9 | 0.40 | 0.06 / 0.06 / 0.06 | 0.00 | none |
| T-2716 | design | no | 5 | 0.26 | 0.16 / 0.17 / 0.14 | 0.03 | none |
| T-2781 | build | no | 3 | 0.21 | 0.19 / 0.19 / 0.16 | 0.03 | none |
| T-3091 | decommission | no | 5 | 0.28 | 0.14 / 0.17 / 0.17 | 0.03 | none |
| T-3147 | design | yes | 4 | 0.23 | 0.13 / 0.13 / 0.13 | 0.00 | none |
| T-3328 | test | yes | 3 | 0.29 | 0.21 / 0.21 / 0.21 | 0.00 | none |
| T-3389 | specification | yes | 5 | 0.36 | 0.16 / 0.24 / 0.16 | 0.08 | none |
| T-3961 | inception | no | 9 | 0.40 | 0.14 / 0.14 / 0.10 | 0.04 | none |
| T-4328 | test | no | 3 | 0.17 | 0.17 / 0.14 / 0.17 | 0.03 | none |

### Per driver: how often the three runs agree

| Driver | Identical | Within 1 |
|---|---|---|
| D1 | 26/30 | 30/30 |
| D2 | 25/30 | 30/30 |
| D3 | 26/30 | 30/30 |
| D4 | 27/30 | 30/30 |
| F-RECALL | 28/30 | 30/30 |
| F-AUTONOMY | 27/30 | 30/30 |
| F3 | 28/30 | 30/30 |
| F1 | 29/30 | 30/30 |
| F2 | 29/30 | 30/30 |

### Observations

1. **The heuristic collapses tasks onto a few vectors.** The 30 tasks carry 14 distinct
   heuristic totals; the judged means take 27. Eight tasks share the all-zero heuristic
   vector, and eight others share exactly `D1=2, D3=3, rest 0` (total 0.12) although they
   range from a cron-seeding bug (T-3867) to an operator release ruling (T-4020) to a
   consult answer (T-3805).
2. **Inceptions are where the two disagree most.** The heuristic gives both inceptions 0.40
   (VoI `→2` on every driver, the grandfathered default) — the top of this sample. The judged
   estimator, told by the rubric to score an inception at most one step below the build it
   would authorise, puts them at 0.06 and 0.13. That is a policy difference (the heuristic's
   inception exception vs the rubric's rule), not only a scoring difference; the operator's
   ordering will say which is closer.
3. **Judged totals are compressed** (0.03–0.27): the rubric's "0 is the most common score,
   4–5 are rare" holds. Ranking only needs order, but a later roll-out should not compare
   judged totals with heuristic totals on one scale.
4. **No driver ever spread by 2 or more** across runs.

## What the pilot does and does not show

**Shows:** the estimator is stable. Re-running it gives the same ranking (ρ 0.93–0.97) and the
same per-driver scores within one point on every cell. Every answer met the output contract.
It is cheap enough to run on every task (7.5 s per estimate on a subscription seat). It ranks
the sample very differently from the heuristic (ρ 0.27), and gives reasons a reader can check.

**Does not show:**
- **That the judged ranking is better.** Agreement between runs is self-consistency, not
  validity: the three runs are the same model, same prompt, same rubric. A model can be
  consistently wrong. Only the operator's sheet below can show which ranking is closer to
  value.
- **Independence across vendors.** All 90 runs used one backend. The T-5539 design calls for
  independent seats; running a second internal backend (codex, opencode) is a slice-2 question.
- **Anything about the 920 tasks outside the sample**, or about arc-scoped drivers (not scored
  here; slice 2).

## Operator sheet

The ten sampled tasks where the judged and heuristic rankings disagree most. **Question: order
these ten by value (most valuable first), or correct the scores.** A simple ordered list of
ids is enough. Each link opens the task.

| Task | What it is | Heuristic | Judged (mean of 3) |
|---|---|---|---|
| [T-5099](http://192.168.10.107:3000/tasks/T-5099) | Operator runmes for the isolated test-VM pool: pool-limited API token, token-scope check, test template | 0.00 | 0.22 |
| [T-2323](http://192.168.10.107:3000/tasks/T-2323) | Inception: where in the agent's tool loop the harness checks for yield points (substrate ADR §6.1) | 0.40 | 0.06 |
| [T-3961](http://192.168.10.107:3000/tasks/T-3961) | Inception: Tier 0 keeps one pending-action slot that every block overwrites — keyed pending entries | 0.40 | 0.13 |
| [T-5409](http://192.168.10.107:3000/tasks/T-5409) | Pick up ring20's orchestration module: pin it, connect it through the shared worker contract | 0.00 | 0.18 |
| [T-2018](http://192.168.10.107:3000/tasks/T-2018) | Tasks board: bulk multi-select and a floating action bar | 0.27 | 0.08 |
| [T-3299](http://192.168.10.107:3000/tasks/T-3299) | The G-020 scope gate blocks both escape routes its own block message prescribes | 0.12 | 0.27 |
| [T-4020](http://192.168.10.107:3000/tasks/T-4020) | Record the ruling: master receives only verified-working releases; bleeding-edge is the test state | 0.12 | 0.23 |
| [T-2220](http://192.168.10.107:3000/tasks/T-2220) | Playwright contract test for the inception-decide side-effect warning | 0.07 | 0.17 |
| [T-3867](http://192.168.10.107:3000/tasks/T-3867) | Cron seeding appends a job at column 0 into an indented registry (consumer bug) | 0.12 | 0.20 |
| [T-3805](http://192.168.10.107:3000/tasks/T-3805) | Answer TermLink's hub-routing consult rounds 1-3 | 0.12 | 0.06 |

Order by the heuristic: T-2323 = T-3961 > T-2018 > T-3299 = T-4020 = T-3867 = T-3805 > T-2220 >
T-5099 = T-5409. Order by the judged estimate: T-3299 > T-4020 > T-5099 > T-3867 > T-5409 >
T-2220 > T-3961 > T-2018 > T-2323 = T-3805. Once the operator's order is in, the comparison is
the rank correlation of each against it (and per-driver deltas where scores were corrected).

## Recommendation (provisional)

**Continue to the operator sheet; do not stop.** On run agreement alone the stop rule's first
leg is not met: the runs agree on every task (100% within one point, ρ ≥ 0.93), far from
"disagree on most tasks". The second leg — agreement with the operator better than the
heuristic's — is untested until the sheet is in. If the operator's order correlates with the
judged order clearly better than with the heuristic's, proceed to slice 2 (T-5558); if not,
stop, as T-5539 decided.

## Reproduce

```
cd /opt/999-Agentic-Engineering-Framework && python3 lib/bvp_judged_pilot.py select && python3 lib/bvp_judged_pilot.py run --runs 3 --workers 4 && python3 lib/bvp_judged_pilot.py stats
```
