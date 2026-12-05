# BVP task scoring — per-driver rubric

Companion to `../bvp-task-scoring.md` (T-5557). One section per active driver in
`policy/value-drivers.yaml`. Each section says what the driver measures, what a 0, a 3 and
a 5 look like with a worked example from this repo's completed tasks, and the mistakes
specific to that driver. The worked examples are judgements of the finished work; they are
anchors, not a lookup table — a new task is scored by comparing its outcome to them.

The section heading carries the driver id in the form `## <id> — <name>`; the loader checks
that every active driver has one.

---

## D1 — Antifragility

**Measures:** whether the work turns a failure into standing protection, so the same class
of failure is caught or prevented next time. Fixing one instance is little; making the class
detectable or impossible is the point.

- **0 — no failure context.** A new feature or a cosmetic change with no failure behind it.
  Example: T-1487 (Watchtower nav: add a Reviewer Audit link, rename a menu entry).
- **3 — the class is caught within one component.** A regression test, lint or audit check
  that catches the same failure class in that component from now on. Example: T-1890
  (the focus-drift bypass flag was rejected by downstream parsers; fixed in each consumer and
  pinned by an end-to-end test per mechanism).
- **5 — a new mechanism that converts incidents into standing protection framework-wide.**
  Example: T-1550 (`## RCA` template plus a completion gate: bug-class tasks can no longer
  close without a root cause; 99% had shipped without one). Also T-1671 (closure of an arc
  refused from agent sessions after four premature-closure incidents).

**Driver-specific mistakes:** a unit test for the one bug fixed is D2-ish, not D1 3, unless
it targets the class. Defensive code without a test or gate is at most 1.

## D2 — Reliability

**Measures:** predictable, observable, auditable execution — removing silent failures, making
a path visible, making behaviour deterministic.

- **0 — nothing observable changes.** Example: T-1487 (navigation link and label).
- **3 — a silent-failure mode removed in one component.** Example: T-2290 (doctor's MCP
  manifest stale check compared mtimes and fired on identical content; it now compares
  content, so the warning means drift).
- **5 — a silent-failure class removed, so regressing needs a structural change.**
  Example: T-1771 (cron registry, generated file and deployed crontab drifted silently for
  days; doctor and audit now fail on the drift and cron-touching tasks must verify it).

**Driver-specific mistakes:** a try/except that swallows errors is negative reliability (0).
A new log line nobody reads is 1, not 3.

## D3 — Usability

**Measures:** how clear, fast and unsurprising the framework is for the people and agents
using it — defaults, error messages, discoverability, fewer repeated steps.

- **0 — no human- or agent-facing surface.** Example: T-1081 (internal rename left over in
  `fw gaps`, gaps.yaml to concerns.yaml).
- **3 — friction removed at component level.** Example: T-1144 (session-end protocol and the
  handover agent push automatically, so the operator no longer pushes by hand).
- **5 — a new way of working.** Example: T-4907 (every task carries a plain-language context —
  background, problem, goal, expected outcome — enforced before work starts, so a reader no
  longer needs the chat that produced the task).

**Driver-specific mistakes:** renaming internal identifiers is not usability. A long help text
is not better than a short one.

## D4 — Portability

**Measures:** freedom from lock-in to one machine, path, provider, language or environment.

- **0 — no environment assumption changes.** Example: T-1487.
- **3 — a component works across a class of environments, or a new abstraction over a
  locked-in concept.** Example: T-1257 (the instructions told consumer projects to run
  `bin/fw`, which only exists in the framework repo; the path rule became context-aware).
- **5 — a framework layer becomes environment-neutral.** Example: T-1633 (`fw upgrade` no
  longer depends on the developer's filesystem layout; a fresh-machine simulation guards the
  whole consumer-facing class).

**Driver-specific mistakes:** removing one hard-coded value is 1 unless the value becomes
resolved per project or per provider.

## F-RECALL — Recall Leverage

**Measures:** durable, retrievable knowledge — work after which future sessions stop
rediscovering what is already known. Rewards better retrieval and synthesis, not more capture.

- **0 — knowledge dies with the session.** Example: T-1487.
- **3 — a reusable artefact future sessions can find.** Example: T-074 (decisions and
  learnings promoted from episodic summaries into project memory, where `fw recall` and the
  handover read them).
- **5 — the retrieval or synthesis layer itself improves, so every later task benefits.**
  Example: T-005 (the Context Fabric: working, project and episodic memory as files that every
  later session reads).

**Driver-specific mistakes:** writing more logs or longer handovers is not recall leverage;
volume competes for the context budget.

## F-AUTONOMY — Autonomy / Unattended Operation

**Measures:** fewer human checkpoints on low-risk work, earned by replacing a human gate with
an at-least-as-safe mechanical one. Never by removing oversight on consequential actions.

- **0 — no effect, or removes a safety-critical gate** (that is a sovereignty violation and
  scores 0, never high). Example: T-1081.
- **3 — a feedback loop closes, so a signal reaches action without a human relay.** Example:
  T-179 (budget-critical sessions hand over and restart automatically instead of waiting for
  the operator).
- **5 — a redundant human gate replaced by a mechanical one that is at least as safe.**
  Example: T-1324 (recording an inception decision ticks the review criterion that merely
  restated it, so the operator no longer ticks a box for a decision already recorded).

**Driver-specific mistakes:** bypass flags, `--force` paths and auto-approvals of Tier 0 or
sovereignty decisions score 0. "Runs in the background" alone is not autonomy.

## F3 — V_PROMPT_QUALITY

**Measures:** the quality of the prompts, preambles, rubrics and agent instructions that steer
model behaviour — structural and reusable over one-off rewording.

- **0 — no prompt or instruction text touched.** Example: T-1081.
- **3 — a reusable prompt template or rubric agents pick up across tasks.** Example: T-099
  (reusable sub-agent dispatch prompt templates for four patterns: investigate, enrich, audit,
  develop).
- **5 — the prompt substrate itself: prompts as versioned data, meta-prompts, structural
  evolution.** Example: T-1293 (prompt file schema plus `fw prompt create/list/show/copy`, so
  prompts become managed artefacts rather than inline strings).

**Driver-specific mistakes:** editing one message's wording is 1. A long prompt is not a
better prompt.

## F1 — V_CONTEXT_FABRIC

**Measures:** the memory layers (working, project, episodic memory and semantic search) and
their retrieval contract.

- **0 — no memory layer touched.** Example: T-1487.
- **3 — writes to a layer with a retrieval contract.** Example: T-019 (the handover checks
  that completed tasks have enriched episodic summaries before it is written, so the episodic
  layer the next session reads is complete).
- **5 — the retrieval or synthesis substrate improves.** Example: T-005 (the three memory
  types created as the framework's memory substrate).

**Driver-specific mistakes:** raw log volume is not memory structure. Overlap with F-RECALL
is real; F1 asks about the layer's structure, F-RECALL about whether future work reuses it.

## F2 — V_COMPONENT_FABRIC

**Measures:** the topology layer — component cards, dependency edges, blast radius, drift
detection — and its use in audits and cost estimates.

- **0 — no fabric or topology touched.** Example: T-1487.
- **3 — drift detection or enrichment for a subsystem.** Example: T-1436 (fourteen edgeless
  component cards given their dependency edges, so blast radius for that area is computable).
  Contrast T-1044 (cards registered for new test files, no edges): 1.
- **5 — the fabric substrate itself: a new edge type, drift class or fabric-fed audit
  dimension.** Example: T-1754 (`fw fabric enrich` learns a new source of edges, a `.bats`
  parser, so a whole file class gains dependency edges automatically from then on) is a 4;
  a task that adds a new drift class to `fw fabric drift` or feeds the fabric into an audit
  dimension is the clean 5.

**Driver-specific mistakes:** "touched a file that has a card" is 0. A card without edges is 1.
