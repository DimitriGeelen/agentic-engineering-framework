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

### 2026-12-05 — operator: "go"

After the agent laid out the plan (measure, pilot, count arcs, then bring a go/no-go), the operator
answered "go". The agent took that as: proceed with the plan. It ran the two cheap measurements the
same hour (below), wrote the recommendation, and handed the recorded decision to the operator on the
inception page, since an agent cannot record an inception decision.

## Measurement (2026-12-05, 950 active tasks, read with grep over frontmatter)

| Question | Result |
|---|---|
| Tasks with a heuristic estimate | 949 |
| Tasks with a confirmed score (`bvp_scores:`) | **1** |
| Estimates with no signal on any of 9 drivers | 14% |
| ... one signal | 6% |
| ... two signals | 6% |
| ... three or more | 74% |
| Tasks with an arc (arc_id or arc: tag) | 263 (28%) |
| Tasks with no arc | 687 (72%) |

What it says:

1. **There is no ground truth.** The ranking rests on estimates nobody has checked. "How wrong is the
   estimator" cannot be answered from existing data, and telemetry alone would stay almost empty,
   because confirmations do not happen. The first build slice must create ground truth.
2. **The "everything scores the same" shape is real for about a fifth of tasks**, not for all. For the
   other three quarters the heuristic does spread tasks out; whether that spread means value is
   unverified.
3. **Arcs cannot be the scoring context for most work.** 72% of tasks have none. Every task is judged
   against the global drivers; a task with an arc is additionally judged against its arc's drivers.

Method note: a script reading the task folder was refused by the Human-AC write guard (a script handed
`.tasks/` is not inspected), so the counts come from `grep` and the framework's own read paths. The
rank-correlation figures first planned (score vs text length) were not computed for that reason; the
pilot's comparison with the operator's ordering answers the same question better.

## Recommendation (summary; the task file holds the full text)

GO, in three slices with a stop point after the first: (1) pilot: rubric bundle, judged estimator
writing proposals only, about 30 tasks with three estimates each, operator ground truth on about 10;
stop if it does not beat the heuristic. (2) roll out with telemetry and arc-scoped drivers where an
arc exists. (3) MCP tools `bvp_estimate`, `bvp_explain`, `bvp_telemetry`, and the skill as a loader.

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
