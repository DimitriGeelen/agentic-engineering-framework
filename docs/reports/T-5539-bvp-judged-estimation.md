# T-5539 — BVP scores reflect wording, not value: judged estimation?

Status: exploring. Decision: the operator's (go/no-go on building a judged estimator).

## Problem

The BVP estimator (`bvp-estimator-v1-heuristic`) scores keyword and path signals only. A task with
little trigger text gets "no-signal" on every driver, so the ranking follows how a task is worded,
not what it is worth. `fw bvp judge` checks that criteria are present and sufficient, not value.

## Inputs so far

| When | Who | What |
|---|---|---|
| 2026-12-04 | AEF-ontology-agent (msg 6debc941) | Finding: keyword/path scoring only. Proposal: rubric per driver, scores with reasons from independent seats, only agreement counts, disagreement to the operator, only `fw bvp confirm` writes. |
| 2026-12-04 | AEF-ontology-agent (msg 71fe3ea9) | Value chain: project headline, project drivers, arc headline_mechanic/supports, arc scoped drivers, task scored against its arc's drivers. Asks whether project drivers belong and whether task-vs-arc is where seats judge. |
| 2026-12-04 | AEF-ontology-agent (msg 85b0e0a4) | Their corpus: 40% of open tasks and 93% of completed ones have no arc. Asks for a framework decision on arc-less tasks. |
| 2026-12-05 | Operator | See Dialogue Log. |

## Dialogue Log

### 2026-12-05 — operator on direction

- **Operator:** "for the [BVP] estimator we're getting some not so good results always and I think it
  should not be deterministic estimate in the end, in the end it should be a [stochastic] estimation.
  Do you think it would be valuable to build a skill for this which we also refine and evolve over
  time and also start collecting telemetry?"
- **Agent:** yes. Value judged by a model against a written rubric; cost stays measured (blast radius,
  tier, effort). Needs: rubric per driver with worked examples; more than one independent estimate per
  task, counting only agreement; a reason with every score; `fw bvp confirm` stays the only writer and
  operator adjustments stay sticky. Rubric as a versioned prompt bundle in the repo
  (`policy/prompts/`), the skill a thin loader, so it is provider-neutral and each score records its
  rubric version (`rubric_sha` exists already). Telemetry first, before changing the estimator:
  estimates, corrections at confirm time, and what was actually picked and what it cost. Operator
  corrections are the ground truth.
- **Operator:** "And at the same time we can also then start exposing this through our MCP."
- **Agent:** agreed, within today's line: `bvp_rank` is exposed (read), `bvp_confirm` is deliberately
  excluded (policy/capability-overlay/tool-set.yaml). Proposed additions: `bvp_estimate` (returns
  scores with reasons, writes only a proposal), `bvp_explain` (rubric version, reasons, disagreement),
  `bvp_telemetry` (calibration numbers). `bvp_confirm` stays excluded.

**Outcome so far:** direction is a judged ("stochastic") value estimate with an evolving rubric,
telemetry from the start, and read/propose exposure over MCP. Telemetry on the existing estimator is
being built now as a separate build task (needs no decision: it only records). The judged estimator,
the rubric bundle and the MCP tools wait for the measurement below and the operator's go.

## Open questions (mirrored in the task)

- IW-1: how much of today's ranking follows wording rather than value? (to measure)
- IW-2: judged scores with rubric and independent seats? (operator direction: yes in principle)
- IW-3: project-driver layer, or arc-level only?
- IW-4: tasks without an arc: where is their value scored?
- IW-5: which BVP verbs are exposed over MCP, and where is the line? (proposal above)

## Plan

1. Telemetry (build task): record every estimate, every correction, every pick and real cost.
2. Measure IW-1 on the open-task corpus: rank correlation between heuristic score and text length /
   keyword count; share of tasks with all-"no-signal".
3. Pilot: rubric for D1-D4 with worked examples, judged estimates for one arc's tasks, three
   independent runs each; compare agreement, and compare with the operator's own ordering.
4. Count our own arc coverage (IW-4), then recommend.
