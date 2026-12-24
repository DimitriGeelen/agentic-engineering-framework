# Inceptions — Agentic Engineering Framework

## Overview

An **inception** is the framework's discipline for *exploring a problem before
building*. The output of an inception is **decisional knowledge** — a GO,
NO-GO, or DEFER answer to a single question — not source code, not a feature,
not a deliverable. The artefact you ship is a recommendation backed by
evidence; the build that may follow is a separate task with its own scope.

**Core principle: An inception is one question, answered with evidence, by a
trace another agent can replay.** (See CLAUDE.md §"Task Sizing Rules" — "one
inception = one question".)

This doc owns inception **lifecycle**, the **disposition gate** that prevents
exploration theatre, the **scoring exception** that lets inceptions rank
against build work without mis-mapping, the **three-tier adjudication** that
routes decisions to the right authority, and the **park state** that DEFER
collapses into. The complementary documents are
[010-TaskSystem.md](010-TaskSystem.md) (the underlying task substrate) and
[040-ValueDrivers.md](040-ValueDrivers.md) (the scoring system inceptions
extend).

---

## Lifecycle

An inception is a `workflow_type: inception` task with the same lifecycle
shape as any other task — `captured → started-work → work-completed` — plus
two structural rails specific to exploration:

| State | Meaning | Transition rule |
|-------|---------|-----------------|
| `captured` | Inception filed, question scoped, no exploration yet | Promote via `fw work-on T-XXX` (status → `started-work`, horizon → `now`) |
| `started-work` | Exploration in progress — research artifact open, dialogue happening | Two-commit exploration budget (see "Commit budget" below); ends with a decision |
| `work-completed` | Decision recorded (GO / NO-GO / DEFER), constituent build tasks filed if GO | Set via `fw inception decide T-XXX go|no-go|defer --rationale "..."` then `fw task update --status work-completed` |

### Recommendation: EXPLORING until the questions are disposed (T-5226)

The `## Recommendation` block has four values. Three are verdicts; one is not:

| Value | Meaning | Who writes it, when |
|-------|---------|---------------------|
| `EXPLORING` | Not ready for decision | The default when an agent files an inception. It stays until every IW question is disposed. |
| `GO` / `NO-GO` / `DEFER` | The agent's advice to the operator | The agent, once every IW question is disposed. The operator may also file with a verdict (`--i-am-human`). |

An agent files with a rationale (why this is worth exploring) and no verdict:

```
fw inception start "<question>" --rationale "<why, with evidence>"
```

The recommendation reads `EXPLORING`. While it does:

- `fw task review`, `fw task review-batch` and `fw inception decide` refuse
  the inception and emit no decide link. The message names how many
  questions are still open.
- The Watchtower page `/inception/<id>` shows `EXPLORING — not ready for
  decision` and offers no decision buttons.

When every IW question is disposed and the recommendation still reads
`EXPLORING`, `fw audit` (C-006b) and the handover report the inception as
**ready for a recommendation**. The agent then replaces `EXPLORING` with GO,
NO-GO or DEFER plus a rationale, and hands it off with `fw task review`. The
operator only ever sees a verdict the agent wrote after the questions were
answered.

Why: a verdict forced at filing time made a fresh inception read "GO" before
anything was explored. It looked finished, to the agent too, and T-5211 and
T-5212 reached the operator too early that way (T-5215, G-133).

### The inception lifecycle map: every inception an instance (T-5227)

The lifecycle above is drawn as a designer map, `aef-inception-lifecycle`
(Watchtower `/designer`). The map is the class; each inception is an
instance sitting on one step. The steps:

| Step (map node) | An inception is here when | Next step owned by |
|---|---|---|
| exploring, waiting on the agent (`il_wait_agent`) | EXPLORING, `waiting_on: agent` (or no `waiting_on`) | agent |
| exploring, waiting on a peer (`il_wait_peer`) | EXPLORING, `waiting_on: peer` | peer (the agent reminds them) |
| exploring, waiting on the operator (`il_wait_operator`) | EXPLORING, `waiting_on: operator` | operator |
| ready for a recommendation (`il_ready`) | EXPLORING and every IW question disposed | agent |
| awaiting the operator's decision (`il_awaiting_decision`) | GO / NO-GO / DEFER written, no decision yet | operator (decide link) |
| decided GO, build tasks open (`il_go_building`) | Decision GO, and still in `active/` or an open task names it (`unlocks_inception_decision`, `related_tasks` or its name) | — |
| decided NO-GO or DEFER (`il_decided`) | Decision NO-GO or DEFER, still in `active/` | — |
| closed (`il_closed`) | In `completed/` with no open build task | — |

An inception whose status is not a lifecycle status, or whose `waiting_on`
is not one of the three values, has no step: it shows as NO-POSITION, as a
task does on the task map. The placement rules live in one table,
`lib/inception_lifecycle.py` `NODES`; every reader below uses it.

**Two fields, inceptions only.** In the frontmatter:

- `waiting_on: agent|peer|operator` — who holds the next step. Default `agent`.
- `revisit_at: YYYY-MM-DD` — when the inception comes back to its owner.
  Default: filing date + 7 days.

`fw inception start` and `fw task create --type inception` write both
(`--waiting-on`, `--revisit-at` to choose). Change them with
`fw inception wait T-XXX agent|peer|operator [--revisit YYYY-MM-DD]`, which
also records when the step was entered (`step_entered_at`) and an Updates
line. Invalid values, and either field on a non-inception, are refused by
the filing commands and by the Write/Edit gate (`check-inception-schema`).
The time a step was entered is `step_entered_at` when recorded, else the
newest dated status change or decision in `## Updates`, else `created`.

**Daily routing.** Once a day `fw audit` (C-006c) lists every inception
whose revisit date has passed on a step someone owns, under that owner:

- **agent** — in the handover, "Overdue Inceptions — Next Actions for the Agent".
- **peer** — in the handover, "Remind the Peer": the agent sends the
  reminder (`fw sidecar send --to <peer>`); no cron sends it.
- **operator** — in `fw operator pending` and on the Watchtower approvals
  page under "Questions waiting for you". These are questions, not decisions:
  they link the task and never a decide button.

**Measurement.** `fw inception lifecycle [--json]` prints, per step, how
many inceptions are on it, the median days they have been there and how
many are overdue. `fw inception lifecycle --overdue [--owner X]` lists the
overdue ones by owner. The designer shows the same counts as badges on the
map (`GET /api/overlay?id=aef-inception-lifecycle`); a step holding an
overdue inception is marked alert. `GET /api/instances?template=aef-inception-lifecycle`
returns each open inception on its step, in the runtime-projection v2 shape
shared with the task map (no new fields; dates come from the CLI).

Origin: operator rulings 2026-11-18 on question 2 (the follow-up, option 1:
an inception lifecycle map with instances, the dates as triggers and
measurements).

### Linking a build to its inception (T-1984, T-5886)

A build task says which inception decision it builds in its frontmatter:

```yaml
unlocks_inception_decision: [T-XXX:decision-id]   # the inception lists inception_decisions:
unlocks_inception_decision: [T-XXX]               # bare: the inception lists none
```

or with `fw task update T-YYY --unlocks T-XXX:decision-id` (or `--unlocks T-XXX`).

- **`T-XXX:decision-id`** is the normal form. The id must exist under that
  inception's `inception_decisions:`.
- **Bare `T-XXX`** is for inceptions that have no `inception_decisions:`,
  mostly those decided before the field existed. It is accepted only when
  `T-XXX` exists, is an inception and has a recorded GO. It covers the whole
  inception. Against an inception that does list decisions it is refused, and
  the message names the ids to choose from.

The write-time hook (`check-inception-decisions`), `--unlocks` and the
`fw audit` GO-scope check share one rule, `lib/inception_decisions.py`. The
audit counts either form as a declared build link; a mention in a task's text
is not one. Declare a bare link only for a build you know was built from that
inception: it removes the inception from the audit's "NO declared build link"
list.

### Research artifact (C-001)

The first commit in an inception **must** create the research artifact:

```
docs/reports/T-XXX-<slug>.md
```

The thinking trail IS the artifact — conversations are ephemeral, files
permanent. Update the file incrementally as dialogue produces findings; do
**not** wait until the end. Commit after each meaningful segment (Step 0
discovery, candidate matrix, dialogue round, decision). The framework's
inception-decide preflight grep's this file for evidence sections; an empty
or skeletal artifact will not pass the disposition gate (see below).

The artifact has a required **`## Dialogue Log`** section for human-dialogue
phases. Findings capture *what* was decided; the dialogue log captures *why*
and *how* the reasoning evolved. Reviewer-agent's `defer-as-hedge` detector
(T-2145) reads both.

### Commit budget

The default exploration budget is **two commits** (configurable via
`FW_INCEPTION_COMMIT_LIMIT`, default `2`). After two T-XXX commits, the
commit-msg hook blocks further commits until `fw inception decide T-XXX go|no-go|defer`
is recorded. This bounds the "still thinking, just one more spike" failure
mode.

**Storage exemption (T-2195).** Only **exploration commits** count toward
the budget. A commit is exploration if it touches anything outside the
inception's own task file (`.tasks/active/T-XXX-*.md`):

- **Storage** (exempt): filing-only, demote, status-flip, frontmatter edit, AC
  text revision — bookkeeping with zero research content
- **Exploration** (counts): research-artifact edit
  (`docs/reports/T-XXX-*.md`), prototype spike, implementation source edit

The classifier lives at `agents/git/lib/hooks.sh::_count_inception_exploration_commits`;
the contract is pinned by `tests/unit/inception_commit_counter.bats` (7
cases). Override remains available for unusual cases:

```
FW_INCEPTION_COMMIT_LIMIT=6 fw inception decide T-XXX go --rationale "..."
```

The override is logged Tier-2. Origin: T-2186 itself hit the old counter
at commit 3 because filing + demote (both storage commits) consumed 2/2 with zero
exploration — the same scoring-shaped rigidity the inception was recalibrating.

### Producer ≠ judge

Under `$CLAUDECODE=1` (an agent session), `fw inception decide` is **refused**.
The agent produces the recommendation; the human decides. Override flags
exist for script/test contexts (`--i-am-human`) and the Watchtower backend
(`--from-watchtower`). The structural lockout is at `lib/inception.sh`.

See CLAUDE.md §"Presenting Work for Human Review" for the recommendation
shape. The agent's job ends at:

```
fw task review T-XXX     # emit class-correct Watchtower URL
```

---

## Disposition Gate

An inception body has an **`## Open Questions`** section listing each
exploration question (typically `IW-1 … IW-N`). The disposition gate is
**shipped** at `agents/task-create/update-task.sh::check_disposition_gate`
(T-2190): it fires on `--status work-completed` when `workflow_type: inception`
and the `## Open Questions` section exists, refusing if any IW-N question
lacks both a `disposition:` line and a `rationale:` line. Bypass family:

- `--skip-disposition-gate "rationale"` — direct CLI invocation, logged Tier-2
- `FW_SKIP_DISPOSITION_GATE=1 <command>` — env-var (T-1890 producer/consumer
  parity for git commit and any external caller that rejects unknown flags),
  logged Tier-2

Backward compatibility: inceptions filed before T-2190 don't carry the
section and are grandfathered (gate no-ops). New inceptions get the section
from the template (T-2188).

Per-question shape:

```
- **IW-1: <question text>**
  confidence: 0-3      (0=guess, 3=verified)
  disposition: answered | deferred | dissolved
  rationale: <evidence: file:line, decision id, dialogue ref>
```

Each question must end with a **disposition** of one of three forms:

| Disposition | Meaning | What evidence looks like |
|-------------|---------|--------------------------|
| **answered** | Question resolved with verifiable rationale | File / code path / decision cited inline; reviewer can replay the check |
| **dissolved** | Question turned out to be ill-formed (premise false, conflation, etc.) | Step-0 discovery that refuted the question's framing |
| **deferred** | Genuinely needs more information; cannot be answered now | Specific evidence needed + revisit trigger filed (see Park State below) |

**Never binary.** An IW question must not collapse to a yes/no — that's the
shape that hides confidence gaps. Either explain what was found ("answered"),
explain why the question is malformed ("dissolved"), or explain what
information would make it answerable ("deferred"). The gate refuses bare
checkboxes.

### Evidence-or-justified-absence discipline (§ACD)

A disposition without evidence is theatre. The reviewer-agent's `defer-as-hedge`
detector (T-2145, extended in T-2191) catches the failure mode where a
disposition reads as "answered" but the artifact has no Step-0 / candidate
matrix / dialogue trace to back it up. The signal vocabulary it flags:
*"seems to be"*, *"likely"*, *"probably"*, *"appears that"* without an
accompanying cited evidence line.

Cross-ref CLAUDE.md §"DEFER is for evidence gaps, NOT confidence gaps"
(T-2144 origin) — the same discipline applies to dispositions, not just to
final Recommendation.

---

## Scoring Exception

Inceptions break the BVP cost model in a specific way: the F8 composite cost
formula in [040-ValueDrivers.md](040-ValueDrivers.md) is:

```
cost = 0.6 × blast_radius + 0.3 × tier + 0.1 × effort
```

An inception's `components:` is empty by definition (the build doesn't exist
yet), so `blast_radius` evaluates to `0`. This drags inception cost low and
makes inceptions *look* cheaper than the build slices they unblock — even
when the inception will authorise a 5-component refactor. The 040 formula was
designed for build-shaped work; inceptions need a proxy.

### `target_blast_radius` (T-2188 — shipped)

Inceptions carry a frontmatter field declaring the **anticipated** blast
radius of the build work the inception would authorise on GO:

```yaml
workflow_type: inception
target_blast_radius: 5    # int 0..9 — expected component count if GO
voi_score: 0.7            # float 0..1 — value-of-information (see below)
```

The estimator (T-2189) detects `workflow_type: inception` and substitutes
`target_blast_radius` into the F8 cost formula, recovering rank parity with
build tasks.

**Validation gate.** The PreToolUse hook `check-inception-schema`
(`agents/context/check-inception-schema.py`) blocks Write/Edit on
`.tasks/{active,completed}/T-*.md` files when `workflow_type: inception`
and either field is missing or out of range. Range guide for
`target_blast_radius`:

- `0` — docs only
- `1` — single file
- `3` — small subsystem (S)
- `5` — cross-subsystem (M)
- `7` — multi-arc (L)
- `9` — framework-wide (XL)

**Bypass.** `FW_ALLOW_INCEPTION_SCHEMA_DRIFT=1 <command>` skips the check
and logs Tier-2 to `.context/working/.gate-bypass-log.yaml`. Per T-1890
producer/consumer parity, the env-var works through git commit and any
external caller that rejects unknown flags.

**Legacy.** Inceptions filed before T-2188 don't carry these fields and are
grandfathered (the hook only matches `workflow_type: inception` files that
exist; absent frontmatter on a write would pass through). T-2193 backfills
historic inceptions so the estimator can rank them too.

### Value of Information (VoI)

`voi_score` is the **expected value of resolving the question** independent
of the build cost. An inception that resolves a question affecting 5
constituent tasks has higher VoI than one resolving a single-task question.
VoI feeds into BVP scoring as a free driver on inception tasks only;
build-task BVP is unchanged.

The two fields together let `fw bvp rank` surface inceptions against builds
on the same axis: *"this question is worth resolving because answering it
unblocks N tasks of expected blast-radius B"*.

---

## Three-Tier Adjudication

Not every inception decision needs the same level of authority. The framework
routes by stakes:

| Tier | Stakes | Decider | Mechanism |
|------|--------|---------|-----------|
| **Low** | Reversible, local, single-task scope | Reviewer-agent self-eval | `bin/fw reviewer T-XXX` PASS verdict is sufficient; agent records decision |
| **Medium** | Cross-task, touches policy doc, or affects scoring rubric | Reviewer + human nod | Reviewer-agent verdict + `fw task review T-XXX` → human acknowledges via Watchtower |
| **High** | Strategic, irreversible, cross-arc, or sovereignty-adjacent | Human only | `fw task review T-XXX` → human GOes/NO-GOes via Watchtower `/inception/<id>` |

**Stake markers (write these in the inception body):**

- **Low:** "Reversible by single commit revert", "scoped to one component",
  "no downstream readers"
- **Medium:** "Affects N tasks", "edits .context/<policy>.yaml", "shipped
  weights change"
- **High:** "Affects framework directive", "renames frontmatter field",
  "edits enforcement hook", "irreversible external publish"

The reviewer-agent's static scan (T-2191) classifies stake from the inception
body's scope-fence + components touched and refuses agent self-eval when
markers indicate medium/high.

### Producer ≠ judge, again

Three-tier doesn't bypass producer ≠ judge. The agent never decides its own
inception — even low-stake. The reviewer-agent is independent of the
producer (separate static scan, different evidence inputs); the human is
independent of both. The triad is *who can sign*, not *who can self-grade*.

---

## Park State

An inception that cannot be answered now is **deferred** — not abandoned, not
silently dropped. DEFER decomposes into three frontmatter fields:

```yaml
status: work-completed     # the decision IS the closure
horizon: later             # excludes from priority scheduling
revisit_at: 2026-09-01     # daily revisit-scan trigger (G-053)
revisit_evidence_needed: > # what would make this answerable
  Once T-2191 ships and the reviewer-agent emits disposition findings,
  re-evaluate whether IW-3 can be answered from production data.
```

**`revisit_at` + `revisit_evidence_needed`** (T-1451) together park an
inception with a specific resurfacing trigger. The G-053 daily scan
surfaces `revisit_at` dates that have arrived without `--horizon now`
re-promotion; the human reads `revisit_evidence_needed` and decides whether
the trigger condition has been met.

### DEFER is for evidence gaps, NOT confidence gaps

This is worth stating explicitly because the failure mode is reliable:
agents reach for DEFER when they don't *want* to commit to a recommendation,
not when they *can't*. If the artifact contains a complete Step-0, candidate
matrix, and dialogue log, you have the evidence to recommend GO or NO-GO —
DEFER is wrong.

DEFER is also not "still exploring". While questions are open the
recommendation reads `EXPLORING`; DEFER is a verdict written after they are
disposed.

Use DEFER **only** when:

- A spike is needed that the inception couldn't run (env access, external
  dep, sovereignty-blocked tool)
- A dependency is unresolved (another task / external party must move first)
- An external party must respond (vendor, regulator, upstream maintainer)

If a peer reviewer walked your artifact and asked *"is the evidence
incomplete?"* and you'd answer *"no, just the implications are
uncomfortable"* — that's a confidence gap. Recommend GO or NO-GO with the
rationale you have.

Cross-ref CLAUDE.md §"DEFER is for evidence gaps, NOT confidence gaps"
(T-2144 origin, T-2145 reviewer detector).

---

## Worked example

A canonical end-to-end inception, with the same shape every inception
should follow:

1. **File.** `fw inception start "Recalibrate inception workflow" --rationale
   "<why>"` — creates `T-XXX` in `captured` with the recommendation
   `EXPLORING`. Body has Problem Statement, Open Questions (`IW-1..IW-7`),
   Scope Fence, Assumptions.
2. **Promote.** `fw work-on T-XXX` — status → `started-work`, focus set.
3. **Step 0.** Discovery against actual framework code. Refute or confirm
   the inception's working conclusions before treating them as fact. Commit
   findings.
4. **Dispositions.** Walk each Open Question. Each gets answered / dissolved
   / deferred with cited evidence. Commit.
5. **Recommendation.** Once every question is disposed, replace `EXPLORING`
   in `## Recommendation` with GO, NO-GO, or DEFER, with rationale and
   concrete evidence list. Commit.
6. **Hand off.** `fw task review T-XXX` — emits the class-correct Watchtower
   URL (`/inception/<id>`). Stop. Do **not** run `fw inception decide`.
7. **Human decides** via Watchtower. The `/inception/<id>` POST is
   filesystem-equivalent to a direct CLI invocation with `--from-watchtower`.
8. **File constituent slices** (if GO). Each is a separate build task with
   `related_tasks: [T-XXX]` and its own ACs. The inception itself doesn't
   "do the work"; it authorises it.
9. **Close.** `fw task update T-XXX --status work-completed`. Episodic
   auto-generated. Inception moves to `completed/`.

T-2186 itself was filed under this exact lifecycle and ships as the worked
example anchored at `docs/reports/T-2186-recalibrate-inception-workflow-seed.md`.

---

## Anti-patterns

- **Treating a pickup message's detailed spec as authorisation to skip
  inception.** A pickup message is a *proposal*. The more detailed it is,
  the more likely it needs inception, not less. CLAUDE.md §"Pickup Message
  Handling" (G-020 origin).
- **Building under the inception task ID after GO.** The build is a separate
  task. The inception authorises; it doesn't execute. After GO, file the
  constituent build slices and close the inception.
- **DEFER as a hedge.** Covered above.
- **Skipping the research artifact ("I'll write it after").** Conversations
  are ephemeral. Without the on-disk trail you have a folklore decision the
  next agent can't audit. C-001 requires the artifact *first*, updated
  incrementally.
- **Umbrella inceptions ("explore A, B, and C together").** One inception =
  one question. Compound inceptions produce all-or-nothing decisions and
  coarse traceability. Split.

---

## Cross-references

- [010-TaskSystem.md](010-TaskSystem.md) — task lifecycle, frontmatter,
  workflow types, AC discipline
- [040-ValueDrivers.md](040-ValueDrivers.md) — BVP scoring, drivers,
  estimator semantics, F8 cost composite
- [012-ArcSystem.md](012-ArcSystem.md) — arcs as collections of related
  tasks (inceptions can authorise arc-spanning work)
- `docs/reports/T-2186-recalibrate-inception-workflow-seed.md` — the
  inception that produced this doc; canonical worked example
- CLAUDE.md §"Inception Discipline" — the agent-facing behavioural rules
  (operational complement to this doc)
- CLAUDE.md §"Presenting Work for Human Review" — recommendation shape and
  handoff command
- CLAUDE.md §"DEFER is for evidence gaps, NOT confidence gaps" — T-2144
  origin
- T-2186 (`docs/reports/T-2186-recalibrate-inception-workflow-seed.md`) —
  the recalibration inception that produced this doc

---

## Implementation status (2026-06-03)

This doc is the keystone of T-2186 Slice 1 (T-2187). The constituent slices
that wire the discipline into structural enforcement:

| Slice | Task | What it ships |
|-------|------|---------------|
| 2 | T-2188 | Frontmatter schema: `target_blast_radius` + `voi_score` + PreToolUse validation |
| 3 | T-2189 | Estimator `workflow_type=inception` branch — substitute `target_blast_radius` into F8 |
| 4 | T-2190 | `## Open Questions` body section + disposition gate in `update-task.sh` |
| 5 | T-2191 | Reviewer-agent disposition completeness + extend `defer-as-hedge` |
| 6 | T-2192 | Watchtower `/bvp` scatter inception axis (rank inceptions vs builds) |
| 7 | T-2193 | Migration: backfill `target_blast_radius` on existing inceptions |
| 8 | T-2194 | Filing-time placeholder check (Open Questions non-empty) |
| 9 | T-2195 | Commit-counting semantics — exempt storage from exploration budget |

Until those slices ship, the discipline is documented but not yet
structurally enforced beyond the existing $CLAUDECODE=1 lockout and 2-commit
budget. The doc IS the spec the slices implement against.
