# T-6005: which lane do framework-performed steps belong in?

**Status:** exploring. Operator asked (2026-12-27) for examples and an outside opinion before choosing.

## The question

832 measured our stored workflow maps with `validate-workflow --coverage` (msg 3e0a42b9). The maps carry rich v1.1 io (165 io, 700 fields, 88 expects), but two measures only look at steps in a lane marked `authority="authority"`:

- the agreed **io coverage** figure (T-5914), and
- the **W-XML-IO-MISSING** warning (a step in an authority lane with no io).

Most of our maps have no such lane, so io coverage reads "not measurable" and the warning never applies to them.

## The authority model the maps are meant to show

| Actor | Role | Lane mark |
|---|---|---|
| Human | Sovereignty: can override anything, accountable | `sovereignty` |
| Framework | Authority: enforces rules, checks gates, logs everything | `authority` |
| Agent | Initiative: proposes, requests, does the work; never decides | `initiative` |

## What our maps draw today (latest version of each)

| Map | Lanes (authority mark, steps) |
|---|---|
| aef-audit-cron v2 | agent (initiative, 16), human (sovereignty, 4) |
| aef-dispatch-loop v6 | agent (initiative, 18), human (sovereignty, 2) |
| aef-existing-project-onboarding v2 | agent (initiative, 18), human (sovereignty, 2) |
| aef-github-pr-intake v3 | contributor (initiative, 10), **ci (authority, 4)**, agent (initiative, 20), **panel (authority, 4)**, operator (sovereignty, 18) |
| aef-greenfield-onboarding v3 | agent (initiative, 12), human (sovereignty, 2) |
| aef-inception-flow v4 | agent (initiative, 18), human (sovereignty, 2) |
| aef-inception-lifecycle v4 | agent (initiative, 16), peer (initiative, 2), human (sovereignty, 6) |
| aef-session-lifecycle v4 | human (sovereignty, 4), agent (initiative, 20) |
| aef-task-lifecycle v7 | agent (initiative, 28), human (sovereignty, 2) |
| aef-tier0-escalation v4 | **framework (authority, 22)**, agent (initiative, 4), human (sovereignty, 8) |

(Step counts include gateways and events in the lane.) Two maps already draw an authority lane: tier0-escalation (the framework as its own lane) and github-pr-intake (CI and the review panel). The other eight draw only the agent and the human.

## Example: aef-task-lifecycle v7

All work steps sit in "Agent · Initiative", including steps the framework performs or enforces, not the agent:

- `agt_1_create` "create the task" (task-create agent writes the file; the agent asks)
- `agt_6_completion` "completion checks: criteria met and checks pass" (the P-010/P-011 gates, run by the framework at `--status work-completed`; the agent cannot pass them by itself)
- `agt_7_archive` "archive the task and record what was learned" (the framework moves the file and writes the episodic record)

The human lane holds one step: `hum_1_partial` "operator reviews the remaining checks and completes the task".

## The options

**(a) Draw a Framework · Authority lane** in the eight maps that lack one, and move the framework-performed steps into it (as tier0-escalation already does). Designer and validator unchanged.
- For: the maps then show the constitution's three actors; io coverage and W-XML-IO-MISSING start working on our maps; it matches the two maps that already do this.
- Against: eight new map versions; a judgement per step about who performs it (many steps are "the agent invokes, the framework executes"); maps get one lane taller; any coverage figure then measures only the framework lane, not the agent's steps.

**(b) Keep the lanes, adopt 832's additive figure "io (all activities)"** (performer steps carrying io / all performer steps). The agreed T-5914 figure is unchanged.
- For: no map edits; our io becomes visible at once; measures the agent's steps too.
- Against: W-XML-IO-MISSING still never fires on our maps (no authority lane), so a step that loses its io goes unnoticed; the maps keep drawing two actors where the model has three.

**(c) Both.**

## External consultation

Two independent seats (codex, claude-code), isolated, given only this report's facts and options. Results in the Dialogue Log below.

### Results (2026-12-27; both seats independent, isolated, given only this report)

Both recommend **(c), staged**: adopt 832's "io (all activities)" figure now; add a Framework · Authority lane map by map, starting with aef-task-lifecycle, justified by accuracy, not by the metric; no empty lanes.

**The rule (both, nearly the same words):** a step goes in the lane of the actor that *determines its outcome*, not the one that triggers it. Framework lane when framework code produces the result after invocation and the agent cannot legitimately change it by judgement. Invoking a command or using a tool does not move an agent step. Split a step at the handover when two actors each produce part of it.

| Step | codex | claude-code |
|---|---|---|
| create the task | Agent, unless evidence shows the writer is framework-controlled; any validation/registration is framework | Split: agent "propose task", framework "validate and register task" |
| completion checks | Framework (the gates produce the result) | Framework |
| archive and record learning | Framework for the move and record; agent if it authors the lessons | Framework; split out "propose learnings" if the agent writes them |

**Risks and additions they raised:**
- Do not move steps to improve a metric; record a reason for each move (both).
- Re-test the existing authority lanes (github-pr-intake's ci and panel) against the same rule; an advisory panel may not merit `authority` (both).
- Report io coverage per lane, not only overall, so a well-documented agent lane cannot hide a weak framework lane (both).
- A step-level missing-io check beyond authority lanes: an opt-in check for all performer lanes, or a regression check flagging a step that had io in the previous version and has none now (claude-code: the best addition).
- Gateways that branch on a gate result belong in the framework lane (claude-code).
- Keep step ids stable even if their `agt_` prefix becomes misleading, unless every reference is checked (claude-code).
- Have a second reviewer classify the pilot map's steps independently; tighten the rule if they disagree often (claude-code).

## Recommendation (agent)

**GO, option (c), staged.** (1) Ask 832 to add the additive "io (all activities)" figure, reported per lane. (2) Adopt the outcome rule above. (3) Pilot it on aef-task-lifecycle: new version with a Framework · Authority lane, a reason recorded for each moved step, classified independently by a second reviewer. (4) Only then the other seven maps, and a re-check of github-pr-intake's ci and panel lanes. (5) Propose to 832 the regression check (a step that loses its io between versions) as the step-level warning. Rationale: both independent seats agree; the maps currently say the agent passes its own gates, which contradicts the constitution; two of our maps already draw the framework as a lane.

## Dialogue Log

- 2026-12-27, operator, on question 1 of 832's message: "please elaborate, give me examples and get external consultation".
