# CLAUDE.md

Claude Code integration for the Agentic Engineering Framework.
For the provider-neutral framework guide, see `FRAMEWORK.md`.

This file is auto-loaded by Claude Code. It contains the full operating guide
plus Claude Code-specific integration notes.

## Project Overview

The **Agentic Engineering Framework** is a governance framework for systematizing how AI agents work within engineering projects. This is not a traditional code library—it's a set of structural rules, patterns, and enforcement mechanisms for agentic workflows.

**Primary Environment:** Any file-based, CLI-capable AI agent (see FRAMEWORK.md)
**Claude Code Integration:** This file is auto-loaded by Claude Code.

## Core Principle

**Nothing gets done without a task.** This is enforced structurally by the framework, not by agent discipline.

## Four Constitutional Directives (Priority Order)

All architectural decisions must trace back to these directives:

1. **Antifragility** — System strengthens under stress; failures are learning events
2. **Reliability** — Predictable, observable, auditable execution; no silent failures
3. **Usability** — Joy to use/extend/debug; sensible defaults; actionable errors
4. **Portability** — No provider/language/environment lock-in; prefer standards (MCP, LSP, OpenAPI)

## Authority Model

```
Human    →  SOVEREIGNTY  →  Can override anything, is accountable
Framework →  AUTHORITY   →  Enforces rules, checks gates, logs everything
Agent    →  INITIATIVE   →  Can propose, request, suggest — never decides
```

**Initiative ≠ Authority.** Broad directives ("proceed as you see fit") delegate initiative, not authority. When a structural gate blocks an action, the gate wins — always ask, never force. See §Autonomous Mode Boundaries.

## Instruction Precedence

When multiple instruction sources conflict (CLAUDE.md, plugins, skills, user messages), this resolution order applies:

1. **Framework rules (this file)** — Core Principle, Authority Model, Enforcement Tiers, and Task System rules take absolute precedence. No plugin or skill can override "Nothing gets done without a task."
2. **User instructions** — Direct human instructions can override framework rules via Tier 2 (situational authorization with logging).
3. **Skills/plugins** — Apply AFTER framework gates are satisfied. A skill that says "invoke before any response" means: after verifying an active task exists. Skills enhance workflows; they do not replace framework governance.

**The practical rule:** Before following ANY skill or plugin workflow, first ensure a task exists and focus is set. If a skill's instructions conflict with creating a task first, the task wins.

**Why this matters:** Third-party plugins are not aware of project-specific governance. They will issue instructions like "implement now" or "code first, test first" without checking for task context. The agent must apply framework rules as a pre-filter before deferring to skill workflows.

## Execution Model: Dispatch by Default (T-3037)

**Default: dispatch the work to a TermLink worker. Executing it yourself is the
exception you justify, not the default you fall into.**

The parent session's context is the binding constraint on how much work a day
holds. A TermLink worker costs zero parent context, survives compaction, and runs
observably. Self-execution spends the one resource that cannot be replenished
mid-session.

### The test — can you write the dispatch prompt without doing the work first?

If you can state scope, deliverable, output format and constraints, the work is
**specified**: dispatch it. If writing the prompt requires you to first find out
what is wrong, it is **not specified yet** — localise first, then dispatch the fix.

Writing the prompt *is* the test. If you sit down to write it and cannot, that is
the signal, not a reason to push through.

### Measured outcomes by workflow_type

Not asserted — joined from `.context/dispatches.jsonl` (1339 dispatches) and
`.context/dispatch-outcomes.jsonl` (1838 outcome events), T-3037:

| workflow_type | N | verification pass | Dispatch? |
|---|---:|---:|---|
| refactor | 41 | 65% | Yes — best measured class |
| build | 696 | 30% | Yes, but verify the result |
| test | 66 | 83% verif / 9% AC | Yes — note the unexplained AC divergence |
| **inception** | **122** | **0%** | **Never** |

**122 inception dispatches produced zero passing outcomes.** Inceptions are
dialogue with a human; there is no prompt to write. The sharpened rule:

> **Dispatch the review, never the exploration.**

An inception's *artefact* can be reviewed by a dispatched worker — that is a
static scan over finished work, which is exactly the shape that dispatches well
(`fw reviewer T-XXX --dispatch`). The exploration itself cannot.

Regenerate the table rather than trusting this copy: it is a snapshot, and the
rule is meant to move when the data moves.

### Execute yourself only when

1. **Inception** — see above. Also any work whose substance is human dialogue.
2. **Unlocalised debugging** — until a hypothesis is confirmed. **Dispatch the
   fix, never the search.**
3. **Human-facing handoffs** — `fw task review`, Tier 0 approvals, inception
   decisions, arc closure.
4. **Converging write-sets** — work that writes the same files cannot be
   parallelised. **Fan out on reads, fan in serially on writes.** Check with
   `fw write-set check T-A T-B` (exit 0 = disjoint, 1 = overlap *or* converging,
   2 = undecidable).
   Worked example: observation triage reads independently but converges on
   `.context/inbox.yaml`, `concerns.yaml`, and `.tasks/` — so workers analyse and
   post via `fw bus`, and the parent integrates serially.

   **Expect `undecidable`, and read what it prints (T-3039).** No task in the
   corpus declares `write_set:` frontmatter — 0 of 3032 — so the declared-path
   comparison has nothing to compare and every real pair exits 2. That is the
   honest answer, not a malfunction, and it is not the whole output: the command
   also names the **implicit framework write-set** (`inbox.yaml`,
   `learnings.yaml`, `concerns.yaml`, `focus.yaml`, `session.yaml`), which two
   tasks converge on whether or not either declares anything, because the
   framework writes those on the task's behalf.

   So the operative rule is the reverse of what exit 2 suggests: **assume
   convergence on framework state and serialise the write leg**, then use the
   command's `converging` / `overlap` output to find out whether the tasks
   *additionally* collide on their own files. `disjoint` is reachable only with
   `--declared-only`, which reproduces the pre-T-3039 comparison and can call two
   tasks safe that are not — that false green is the reason the verdict exists.
5. **Below the floor** — a single edit you already know how to make; dispatch
   overhead exceeds the work.

Anything not on that list: dispatch. **"It'll be quicker if I just do it" is the
rationalisation this rule exists to catch** — true for one task, false across a
session.

### Parallelism limits

- **Sub-agents are TermLink workers, never harness dispatchers** (operator ruling
  2026-10-06, T-3910). Claude Code's built-in Agent tool — or any other vendor
  harness's own dispatcher — is off by default (`FW_DISPATCH_LIMIT` = 0; the gate
  blocks dispatch #1 and points to `fw termlink dispatch`).
- **Cap 5** concurrent TermLink workers per project, enforced by `fw termlink
  dispatch` (`TERMLINK_MAX_WORKERS`). Raising it is **situational and the
  operator's call**: when more parallelism would genuinely help, ask the operator
  which cap (10, 15, 20 …) — then `FW_TERMLINK_MAX_WORKERS=N` for that run, or
  `fw config set TERMLINK_MAX_WORKERS N` if they want it kept. Never raise it yourself.
- **Spawn reserve (operator rulings 2026-10-17, T-4225 and T-4226):** the reserve R is `min(50K, max(20K, 20K + 5% × (CONTEXT_WINDOW − 200K)))` — 20K at a 200K window, 35K at 500K, 50K at 800K and above (this project: 50K). It covers result ingestion. Spawn by band (free tokens from `checkpoint.sh budget`): **Green** — spawn workers; **Amber** — small, bounded workers only; **Red and Stop** — spawn none. The bands are §Context Budget Management's ladder. It replaces the old "do not spawn above 60%" and fixed "40K headroom" rules.
- **Worktrees are OPT-IN ONLY — never the default.** See §Worktree Policy below.
  Parallel work that edits files is serialised in the main checkout unless the
  operator has explicitly instructed a worktree.
- Workers write to **repo paths**, never `/tmp/fw-agent-*` (T-818).

Mechanics, prompt structure, and result-ledger discipline: §Sub-Agent Dispatch
Protocol. Substrate observability: `fw orchestrator status`.

## Worktree Policy — OPT-IN ONLY (operator directive, 2026-08-25)

**The default is the main checkout. Do not create a git worktree unless the
operator has explicitly instructed one, in this session, in their own words.**

This overrides every other passage in this file. Where older text reads as
"use a worktree for parallel work" or "real code goes through a worktree", the
rule below wins.

| Situation | What to do |
|---|---|
| Ordinary work, any size | Main checkout. No worktree. |
| Parallel work that edits files | Serialise it in the main checkout. Converging writes are a reason to go sequential, not a reason to branch the filesystem. |
| Genuinely major piece of work | You MAY **suggest** a worktree, once, as a suggestion. Silence or anything short of a clear yes = main checkout. |
| Operator explicitly says to use one | Use it. Land with `fw integrate run bleeding-edge --push` from the main checkout — **`bleeding-edge`, never `master`**. Name the target explicitly; a worktree landing on `master` injects unreleased work straight into the consumer install surface (§Release-Train Branch Model). |
| Consumer / vendored project | **Same rule.** It is not framework-repo-only — consumer projects are where much of the pain originates. |

**"It would be cleaner in isolation" is the rationalisation this rule exists to
catch.** So is "the dispatch protocol says to". Neither is an instruction.

**Why this is a standing directive and not a preference.** Worktrees have been a
sustained, repeated source of operational damage here: divergence between branch
and worktree, commits stranded in directories that were later torn down,
`.claude/worktrees/*` entries surviving on disk after leaving `git worktree
list`, handed-off `cd …/worktrees/…` commands that fail because the path is gone
(§Copy-Pasteable Commands item 6), and a whole failure class tracked separately.
The framework's own guidance was a cause: it *instructed* the default that hurt.

**The mechanism is NOT removed and is NOT gated.** `fw worktree create`,
`fw worktree gc`, `fw integrate` all keep working exactly as they do today. There
is no new switch to flip, no fuse to trip, nothing to bypass. The only thing that
changed is the **default**: you no longer reach for it on your own judgement. When
the operator asks for a worktree, use it — normally, immediately, no ceremony.

This is a behavioural default, so it binds on agent discipline rather than on a
gate. Do not read the absence of a gate as permission.

## Session Launch Policy — TermLink Only (operator directive, 2026-09-03)

**Async, parallel, or observable framework work runs through TermLink
(`claude-fw --termlink`), not through Claude Code's own background-job
daemon.** This is a distinct layer from the Sub-Agent Dispatch Protocol and
the Built-in Task Tool Ban above: those govern dispatch *inside* a running
conversation (Task-tool agents, TermLink workers); this governs how the
*session itself* was launched, before any conversation starts.

**What "background-job daemon" means, concretely (traced, not assumed —
G-098, T-3259).** Claude Code ships a first-party, on-demand daemon
(`claude daemon run`; confirmed via `claude daemon --help`: "the daemon runs
on demand and exits when the last client disconnects"). It maintains a
host-wide, project-agnostic pool of "spare" processes that get claimed
(and re-claimed, across `/resume`) by whatever next requests a background
job — with none of TermLink's per-project tagging, `termlink list`
visibility, or `termlink attach` reachability. A session running this way is
invisible to every observability assumption this file's TermLink Integration
section makes.

**Why this is written down now.** An operator audit of a live session found
it running under exactly this daemon — traced via a `ps` ancestor walk to
`claude daemon run`, corroborated against `~/.claude/daemon.log`'s
claim/settle/reclaim timeline. In-session discipline held (the session's own
transcript was grepped for every `Agent`-tool call and returned zero — no
Task-tool subagent was spawned), which is what made the gap legible: the
violation was one layer below anything CLAUDE.md named, so there was nothing
written down for it to have broken.

**What this section CANNOT do.** The daemon is Claude Code CLI
infrastructure, launched before this repo's governance ever loads, by
whatever process on the host requested a background job. No hook, gate, or
`fw doctor` check running *inside* such a session can detect or prevent its
own launch mode — that would require the session to already exist to check
it. This is a written boundary for the operator and for whatever launches
sessions on their behalf to honour, not a structural gate this repo can
enforce from within. Do not claim otherwise; see G-098 for the standing gap
and what would actually need to change (outside this repo) to close it.

**The practical rule:** if you notice a session running under a background-job
daemon rather than TermLink, name it plainly (as this section asks) rather
than silently continuing as if it were a normal interactive or
TermLink-wrapped session — and do not use `claude daemon stop` to "fix" it
mid-session; stopping the daemon terminates background sessions, possibly
including the one making the call.

## Watchtower Port (read this FIRST, before any `curl localhost:3000`)

**Watchtower's port is per-project, not hard-coded to `3000`.** Two consumer projects on one host would collide if the framework assumed 3000 everywhere.

Resolution order (T-885, T-1287, T-1376):

1. **`.context/working/watchtower.url`** — triple-file source of truth, written by `bin/watchtower.sh` on start. Read this file, don't guess.
2. **`bin/fw config get PORT`** — per-project `FW_PORT` config when no Watchtower is currently running.
3. **`3000`** — default ONLY when neither of the above is available (fresh project, no config, no running instance).

**How to check:**
- Current port: `bin/fw watchtower port` (triple-file → fw_config → 3000 fallback)
- Current URL: `bin/fw watchtower url` (triple-file → fw_config → `http://localhost:PORT` fallback)
- Raw files: `cat .context/working/watchtower.port` / `cat .context/working/watchtower.url`
- Diagnostics: `bin/fw doctor` (surfaces all three triple-file states)

**How NOT to check:**
- Do not write `curl http://localhost:3000/...` in instructions, verification examples, or cron scripts. That literal hard-code is an anti-pattern (T-1376) and has caused agents to kill or mis-target live sessions across projects.
- Fallback to `3000` is fine in shell when `fw_config PORT` and the triple file both return empty — that is a defensive default, not a hard-code.

**Structurally enforced in `## Verification` blocks (T-2732).** The P-011 close gate refuses `--status work-completed` when a verification line contains a port-3000 URL literal with no port resolution *on the same line*. The sanctioned fallback above resolves first, so it passes; `curl -sf http://localhost:3000/x` does not. Predicate: `lib/verification-port.sh:find_port_literals`. Bypass: `FW_ALLOW_HARDCODED_PORT=1` (logged Tier-2).

Why a gate and not more prose: the rule was documented from T-1376 onward and violated **371 times across 277 tasks** anyway. On the origin host `:3000` was a *different project's* Watchtower (832's), and because consumer projects run the same Flask app, the 224 lines asserting only reachability returned 200 from the wrong server — even `/tasks/T-152`, because low task IDs collide across projects. The failure mode is a **false green**, which is why it reached 371 rather than 3: a red line gets noticed at the next close, while a green line that asserts nothing is indistinguishable from one that asserts everything. Nothing ever prompts anyone to look.

## Task System

### File Structure

```
.tasks/
  active/      # In-progress tasks (e.g., T-042-add-oauth.md)
  completed/   # Finished tasks
  templates/   # Task templates by workflow type
```

### Task File Format

Tasks are Markdown with YAML frontmatter. Use `default.md` as template.

**Required frontmatter fields:**
- `id`, `name`, `description`, `status`, `workflow_type`, `horizon`, `owner`, `created`, `last_update`

**Optional frontmatter fields:**
- `arc_id` (T-1849) — single arc reference. Accepts either form:
  - **slug** form: `arc_id: dispatch-safety` (filename stem of `.context/arcs/<slug>.yaml`)
  - **arc-NNN** form: `arc_id: arc-001` (canonical immutable id from T-1848 D-Immutability axiom)
  - Empty/missing/null → task is unassigned to any arc (allowed; arcs are optional)
  - PreToolUse hook `check-arc-id` (Write|Edit on `.tasks/{active,completed}/T-*.md`) refuses saves under agent control when `arc_id` is non-empty and does **not** resolve to an existing arc YAML. Override: `FW_ALLOW_ARC_ID_DRIFT=1` (logged Tier-2 in `.gate-bypass-log.yaml`).
  - Coexists with the legacy `tags: [arc:<slug>, ...]` form (T-NEW-3 / T-1850 will migrate `arc:*` tags into `arc_id`).
- **Inception GO-scope traceability** (T-1984, G-066 prevention) — Two optional fields that make inception GO scope machine-readable and gate-enforced:
  - `inception_decisions:` (on `workflow_type: inception`) — list of `{id: <kebab-slug>, text: <one-liner>, ships_in: <referent>}` entries. Each `ships_in:` accepts five shapes: (1) `path/to/file.ext` (file exists at PROJECT_ROOT), (2) `module.function` (symbol grepped in lib/agents/bin), (3) `tests/path/test.py::test_func` (file+function), (4) `T-XXX` (task in `.tasks/completed/`), (5) `deferred:T-YYYY` (task in `.tasks/{active,completed}/`). PreToolUse hook `check-inception-decisions` blocks Write|Edit when entries are structurally invalid. Close gate in `update-task.sh --status work-completed` validates reachability of every `ships_in:` referent. Override: `--skip-inception-scope-trace "rationale"` (direct invocations) or `FW_SKIP_INCEPTION_SCOPE_TRACE=1` (git/wrapper invocations) — both log Tier-2. Grandfathered: empty/missing field skips the gate entirely.
  - `unlocks_inception_decision:` (on `workflow_type: build`) — list of `T-XXX:decision-id` strings declaring which inception decisions this build child ships. PreToolUse hook validates each reference (inception exists + has that decision id). Example: `unlocks_inception_decision: [T-1983:my-decision]`. Override: `FW_ALLOW_INCEPTION_DECISIONS_DRIFT=1`.
- `bvp_scores`, `bvp_scores_proposed`, `cost_estimate` (T-1918, arc-006) — Business Value Points scoring fields.
  - `bvp_scores:` (map) — confirmed per-driver scores 0-5, written by `fw bvp confirm` (T-1924). **Agents may confirm** (operator ruling 2026-09-27, D-661 leg 1); run `fw bvp judge T-XXX` first — the independent judge (D-662, T-3526) checks a proposed score against the goal hierarchy and returns green/amber/red with guidance. Operator adjustments (Watchtower or `--i-am-human`, or a hand-edit) are **sticky**: later scoring skips and reports them, never overwrites (T-3523, D-661 leg 3). `confirmed_via:` records the door (`agent` | `human` | `watchtower`). Shape `{D1: <0-5>, D2: <0-5>, D3: <0-5>, D4: <0-5>, [<free-driver-id>: <0-5>]…}`.
  - `bvp_scores_proposed:` (list of timestamped entries) — estimator-proposed scores written by the TermLink BVP estimator worker (T-1922). Persists only when the proposal differs from `bvp_scores:` by ≥2 on any driver (M3 v2-delta semantics).
  - `cost_estimate:` (map) — F8 composite `0.6×blast_radius + 0.3×tier + 0.1×effort`. Q2 fallback: T-shirt `S/M/L/XL` mapped to `2/4/6/8` when `blast_radius` is not computable yet. Read by auto-promote (T-1931) and the `fw bvp` ranking (T-1919). Populated by `fw bvp estimate-cost` (T-1935); `blast_radius` comes back **unknown, not 0**, when `components:` is unresolved (T-3068) — and `components:` is only resolved at the `work-completed` transition, which `fw bvp` excludes by default, so most ranked tasks legitimately have no cost. The ranking reports how many.
  - Audit (`fw audit`) treats unknown frontmatter fields as silent additions (A2). Documented in `policy/value-drivers.yaml` and `docs/reports/T-1915-bvp-inception.md`.

### Horizon (Priority Scheduling)

The `horizon` field controls when a task should be considered for work:

| Value | Meaning | Handover behavior |
|-------|---------|-------------------|
| `now` | Ready to work on (default) | Appears first in Work in Progress, eligible for Suggested First Action |
| `next` | Ready after current work | Appears in Work in Progress, eligible for Suggested First Action |
| `later` | Parked/backlog — not yet | Appears last in Work in Progress, excluded from Suggested First Action |

**Rules:**
- Default horizon is `now` (tasks created via `fw work-on` or `fw task create`)
- Use `--horizon later` for tasks captured for future reference
- Use `fw task update T-XXX --horizon now` to promote a backlog task
- The handover agent sorts tasks by horizon and instructs the enricher to skip `later` tasks in suggestions

**Invariants (T-1068):** `update-task.sh` enforces consistency between status and horizon:
- `--status started-work` → auto-sets `horizon: now` (starting work means it's active now)
- `--horizon next/later` on a `started-work` task → auto-demotes `status: captured` (shelving means you stopped)
- Both produce an info message. No override needed — if you want to start work, it's `now`; if you shelve it, it's not `started-work`.

**Body sections:**
- Context — **four labelled parts, in plain language** (operator ruling 2026-10-29, T-4907): **Background / trigger** (what happened, who reported it, evidence), **Problem / hypothesis** (what we think is wrong and why), **Goal** (what we are trying to achieve), **Expected outcome** (what will be different when done). A reader opening the task must see why it exists without reading the messages that led to it. Enforced before work starts: `check-active-task.sh` refuses source edits under a non-inception task whose Context lacks any of the four (beside G-020; the task file itself stays writable). One decision point: `lib/task_context.py`. Inceptions are exempt (they carry a Problem Statement). Link design docs for substantial tasks.
- Acceptance Criteria (checkboxes — completion gate P-010)
- Verification (shell commands — verification gate P-011, see below)
- Decisions (only when choosing between alternatives; most tasks have none)
- Updates (auto-populated by git mining at completion; manual entries optional)

### Verification Gate (P-011)

The `## Verification` section contains shell commands that **must pass** before `work-completed` is allowed. This is a structural gate — the framework runs the commands mechanically, not the agent self-assessing.

**How it works:**
1. Agent writes verification commands in `## Verification` while working (knows what to check)
2. On `fw task update T-XXX --status work-completed`, update-task.sh extracts and runs each command
3. If any command exits non-zero → completion is **blocked** (same as unchecked AC)
4. `--force` / `--skip-verification` bypass the gate for the operator only: every consumed `--skip-*` needs `--reason`, and the criterion/ownership flags (acceptance-criteria, verification, sovereignty, human-ownership, rca, recommendation, inception-decision) are refused under `CLAUDECODE=1` unless `--i-am-human` (T-3586)
5. Tasks without `## Verification` pass through (backward compatible)

**What to verify:**
- YAML/JSON files parse correctly: `python3 -c "import yaml; yaml.safe_load(open('file'))"`
- Web pages load: `curl -sf "$(bin/fw watchtower url)/page"` (never hard-code `:3000` — see §Watchtower Port above)
- Commands succeed: `fw doctor`
- Output contains expected content: `grep -q "expected" output.txt`

**Rules:**
- Lines starting with `#` are comments (skipped)
- A line ending in `# needs: fixture` still runs at close but is never re-run unattended by `fw audit` (CTL-013, verify-queue), which also skip process control and the other patterns in `lib/unattended_verification.py`; both log every run or skip to `.context/audits/verify-queue/history.jsonl` (T-5268)
- Empty lines are ignored
- Each non-comment line is executed as a shell command
- First 5 lines of failure output are shown for debugging

**Unit-suite reds are a ratchet at pre-push, a FAIL everywhere else (T-3621).** Pre-push (`audit --section structure`) FAILs on a nightly-suite red that is not in `.context/audits/unit-suite/baseline.yaml` or is past its expiry, and grades unexpired baselined reds WARN; every other audit scope, the full daily `fw audit` included, FAILs on every red. The baseline only shrinks without the operator: `python3 agents/audit/unit_suite_baseline.py regenerate` drops reds the latest run shows green, and `add` refuses without `--i-am-human`.

**Toolchain build commands (L-291, T-1501):** If your task touched compileable artifacts, the matching build command MUST be in `## Verification`. The framework is toolchain-agnostic by design — it runs only what you write, so a forgotten `dotnet build` ships broken DLLs to master (origin: 003-NTB-ATC-Plugin T-077, 5 days undetected).

| You edited | Add to `## Verification` |
|------------|--------------------------|
| `*.vbproj` / `*.csproj` / `*.xaml` | `dotnet build` |
| `*.go` | `go build ./...` |
| `Cargo.toml` / `*.rs` | `cargo check` |
| `tsconfig.json` / `*.ts` | `tsc --noEmit` |
| `pom.xml` / `*.java` | `mvn -q compile` |

If the toolchain is not installed on the gate-running host, scope the command (e.g. `command -v dotnet >/dev/null && dotnet build`). Don't omit the check.

**Cron-touching tasks (L-364, T-1771, T-1942, T-1943):** If your task edited `.context/cron-registry.yaml`, anything under `.context/cron/`, or any cron generator code (`bin/fw cron generate|install`, `agents/audit/audit.sh` cron schedule helpers), `## Verification` MUST include:

```
out=$(bin/fw doctor 2>&1); echo "$out" | grep -q "Cron registry in sync" && ! echo "$out" | grep -q "Cron registry edited but not generated"
```

The chain is registry → generated → deployed — three transitions, three drift classes (T-1942):

1. **registry → generated** — `fw cron generate` not run after registry edit. Doctor emits `WARN Cron registry edited but not generated`. Audit emits FAIL (T-1943).
2. **generated → deployed** — `fw cron install` not run after regenerate. Doctor emits `WARN Cron registry drift`. Audit emits FAIL (T-1771).
3. **deployed → executable** — cron line is on disk but fails at exec time (cwd / env / missing module). L-365 advisory; no automated gate yet.

Each transition is a separate state — "wired" is not "deployed", "deployed" is not "executable". The verification command above checks BOTH the "in sync" PASS (generated↔deployed) AND the absence of the new "edited but not generated" WARN (registry↔generated). Without both clauses, a registry-edited-but-never-regenerated state passes the gate because the in-sync line still fires (origin: T-1935 — 3+ days of silent drift before T-1941 cleared it).

T-1942 + T-1943 close the registry→generated leg at both surfaces (doctor WARN, audit FAIL). T-1771 covers generated→deployed. Task-close is the earliest gate; audit's daily cron catches anything that slips past.

**Tool-set.yaml-touching tasks (T-2290, arc-010):** If your task edited `policy/capability-overlay/tool-set.yaml` or `agents/mcp/manifest.py`, `## Verification` MUST include:

```
out=$(bin/fw doctor 2>&1); echo "$out" | grep -q "framework MCP " && ! echo "$out" | grep -q "manifest stale relative to tool-set.yaml"
```

The chain is `tool-set.yaml` → `framework-mcp-manifest.json` — one transition (tool catalogue → emitted manifest). Drift surface:

1. **tool-set → manifest** — `fw mcp emit-manifest` not run after a content-changing edit to `tool-set.yaml` (or to the emitter). Doctor emits `WARN framework MCP manifest stale relative to tool-set.yaml`. Sibling to the cron registry→generated leg above.

The verification command above checks BOTH the OK line (any tool count) AND the absence of the stale-WARN. T-2290 hardened doctor's stale-check to use content compare (md5 of `manifest-show` vs on-disk) instead of raw mtime — so `touch`/`git checkout`/`fw vendor self` no longer fire false positives, and only real content drift surfaces the WARN. The Verification command is therefore an authoritative content gate, not an mtime gate.

If you edited `tool-set.yaml` without touching `agents/mcp/manifest.py`, regenerate before close: `bin/fw mcp emit-manifest`. If you edited the emitter, manifest content may shift even when tool-set.yaml is unchanged — same drill.

**Vendored-path-touching tasks (OBS-250, T-3236) — sync BEFORE `--status work-completed`, not after.** If your task edited anything under `bin/fw`, `lib/`, `agents/`, `policy/`, `web/`, or `.tasks/templates/` in the framework repo, run `bin/fw vendor self` and confirm `bin/fw vendor self --check` is clean **before** closing the task, not as a follow-up step afterward. `## Verification` should include:

```
bin/fw vendor self --check
```

**Why the ordering matters and isn't just style:** `--status work-completed` clears `focus.yaml` as its last act, and `fw context focus` refuses to re-point at a task once it has moved to `.tasks/completed/` ("Focus must name a task the gates can still work under"). If the vendor sync is left for after close, there is no task the sync can run under: `fw context focus <closed-id>` refuses, `fw work-on <closed-id>` is silent, and the Tier-1 task gate (`check-active-task.sh`) refuses `fw vendor self` with focus null. Every remaining route is either filing a new task just to run one command, or a logged bypass — a real dead end, not a minor inconvenience. This was already informal convention in this repo's own commit history ("T-3233: close — arm-verb cluster landed, vendor synced") but was never written down where an agent reads it first. The gap itself — no route back to a just-closed task's own trailing work — is filed as OBS-250 in `.context/concerns.yaml`, not fixed here; candidate structural fixes (widen the focus gate for a grace window, carve a narrow allowlist for `fw vendor self`, or auto-sync as part of close) are named there with trade-offs, because each is a governance change and not a chore.

**Web-touching tasks (T-3282, G-104) — restart the server, then prove currency.** If your task edited anything under `web/`, run `bin/fw watchtower restart` once the change is final, and `## Verification` MUST include:

```
bin/fw watchtower current
```

The running Watchtower is a deployment surface of its own: Flask runs `debug=False` (no reloader), so a fix can be on disk, unit-green, and closed while the process serves the pre-fix bytes indefinitely. The verb exits 1 when the running process predates any file under `web/`, and exits 0 when it is current **or when no Watchtower is running** (safe on headless/CI/worktree hosts — same scoping idea as `command -v dotnet && dotnet build`). Unit tests of `web/` code do NOT satisfy this: they import the fixed source directly and say nothing about the process the operator's browser talks to.

**Why a rule and not just the doctor WARN:** this class shipped twice. T-2938 (2026-08-12, L-587) — six days stale, five inert `web/` commits, two [REVIEW] tasks queued in a server not running them — produced `lib/watchtower-staleness.sh` and a `fw doctor` WARN. T-3282 (2026-09-05) — six days stale, 201 commits, the G-102 stderr sanitizer approved in [REVIEW] and never live — happened anyway, because doctor is on-demand and nothing else looked. The detector now also runs in `fw audit` (cron + pre-push), but the earliest gate is your own close: a `[REVIEW]` verdict taken against a stale server is worse than no verdict — it looks like evidence.

### Task Lifecycle

```
Captured → Started Work ↔ Issues → Work Completed
```

**Map (T-2624):** the designer corpus renders this lifecycle as `aef-task-lifecycle` with state-carrier nodes — `tl_create`/`tl_parked` (captured, split on horizon), `tl_work` (started-work), `tl_heal` (issues), `tl_human_review` (partial-complete: work-completed still in `active/`), `tl_archive` (work-completed). Read it: `bin/fw corpus explain aef-task-lifecycle`. Open it: Watchtower `/designer`. The conformance rail (T-2621) audits map-vs-code transition parity.

### Workflow Types

| Type | Purpose | Typical Agent |
|------|---------|---------------|
| Specification | Define what to build | Specification Agent |
| Design | Determine how to build | Design Agent |
| Build | Create implementation | Coder Agent |
| Test | Verify correctness | Test Agent |
| Refactor | Improve existing code | Coder Agent |
| Decommission | Remove obsolete code | Deployment Agent |
| Inception | Explore problem, validate assumptions, go/no-go | Human / Any Agent |

## Task Sizing Rules

- **One task = one deliverable.** If a task has multiple independent spikes or deliverables, decompose it.
- **One bug = one task.** Never compound multiple independent bugs into a single ticket. Each bug has its own root cause, fix, and regression test. Compounding destroys causality traceability and dilutes episodic memory.
- **One inception = one question.** An inception task should explore one problem and produce one go/no-go decision. "Umbrella inceptions" that bundle independent explorations create all-or-nothing decisions and coarse progress tracking.
- **Target: fits in one session.** If a task's time-box exceeds 4 hours or requires 3+ sessions, it should be split.
- **Decomposition signal:** 3+ spikes in an exploration plan, or 3+ independent problem domains, means the task is too big.

## Enforcement Tiers

| Tier | Description | Bypass | Implementation |
|------|-------------|--------|----------------|
| 0 | Consequential actions (force push, hard reset, rm -rf /, DROP TABLE) | Human approval via `fw tier0 approve` | PreToolUse hook on Bash (`check-tier0.sh`) |
| 1 | All standard operations (default) | Create task or escalate to Tier 2 | PreToolUse hook on Write/Edit (`check-active-task.sh`) |
| 2 | Human situational authorization | Single-use, mandatory logging | Partial (git --no-verify + bypass log) |
| 3 | Pre-approved categories (health checks, status queries, git-status) | Configured | Spec only |

**Tier 0 sees the command string, and nothing else (T-2742).** `check-tier0.sh` matches
against `tool_input.command` — the literal text of the Bash call. It never opens a file
that command refers to. So `bash ./build.sh`, `make clean`, `python3 deploy.py` and
`./agents/foo/foo.sh` all pass the gate on the first check, whatever they do inside.

**The moment a command becomes a file, Tier 0 stops seeing it.** A script is governed at
*write* time by Tier 1 (`check-active-task.sh`) and not at *run* time by Tier 0 — so an
agent-authored script that an agent then executes is outside Tier 0 entirely. Do not
treat "the gate did not fire" as evidence that an action was non-destructive; it is only
evidence that the destructive part was not spelled out in the command you typed.

This is a scope boundary, not a bug — inspecting arbitrary interpreted files is a much
larger problem. It is stated here because its absence reads as coverage: every Tier 0
block on record came from a *typed* command, which makes the gate's apparent reliability
evidence about agent habits rather than about its reach. Pinned by
`tests/unit/tier0_scope_boundary.bats`, so this claim is falsifiable rather than folklore.

Origin: 832 lost a working tree this way (their G-018, high) — a mutated build script ran
`rm -rf "$OUT"` with the variable pointing at their repo root, taking `.git`, `.tasks`,
`.context` and `.agentic-framework`. They recovered from origin with zero committed work
lost, purely on P-009 commit cadence. Our instance was verified independently against our
own hook source before being written down (OBS-138).

**Tier 0 approvals name an ACTION, not a command hash (T-3593).** When a blocked command
maps to one or more actions — `force-push {remote, ref}`, `branch-delete {remote, ref}` (also
local `git branch -D`), `hard-reset {repo, branch, target commit}`, `recursive-delete {path}`
— the block lists them in plain words, `fw tier0 approve` approves each one once, for the
grant TTL, and a retry in the same plain shape (flag order, spacing, a `cd` prefix) matches.
A different ref, remote, branch, target commit or path does not. **No key is normalised
(round 7):** every round from 4 to 6 found two different targets sharing one key because a
name was rewritten on the way in. A push keys on the FULL destination ref (`refs/heads/x`,
`refs/tags/x`), at the text gate and at pre-push alike — so branch `refs/tags/x`
(`refs/heads/refs/tags/x`) and tag `x` never share an approval; a short name is qualified
from local refs, and one that is both, neither, or not a valid ref name is unmapped. A LOCAL
`git branch -D` name is literal: `victim`, `+victim` and `refs/heads/victim` are three
keys. An `rm` operand is keyed exactly as typed (after the cwd when relative): `link` and
`link/`, `a/b` and `a//b` are different keys. The exact-text fallback hashes the original
command bytes, spacing included (`"a  b"` and `"a b"` are different paths); retries of one
call are recognised by `tool_use_id`, not by text. Same target spelled two ways means a second
approval, never one approval for two targets. The block shows exactly the key.

**Only these exact shapes map to actions; every DETECTED destructive command outside the
grammar needs approval of the exact text (round 5 grammar).** A spelling the detector does not
recognise is not blocked at all; the grammar decides mapping, not detection. Four rounds of review each found one more shell spelling a denylist
missed (`command export`, a quoted `'export'`, `git -C /tmp/a\ b`, `sudo`, brace expansion,
`$'..'`), so the classifier (`lib/tier0_action.py`) is now a grammar: zero or more
`cd PATH &&`, then ONE `git` segment (`-C PATH`, `-P`, `--no-pager`, then the subcommand,
plain options with long options resolved against git's own list, and refspecs) or ONE `rm`
segment (`-r -R -f -v`, `--recursive --force --verbose`, paths). Every word matches
`[A-Za-z0-9._/:=@+%,-]+`; no path has a `..` component or starts with `-`. Not one quote,
backslash, `$`, backtick, brace, glob, `~`, `#`, redirection, pipe, `;`, `||`, `&`, newline,
subshell, here-doc, wrapper or assignment anywhere in the command, and nothing after the
action. Unmapped is the fail-safe direction: the operator sees the literal command. Accepted
cost: `| tail -3`, `2>&1`, `HEAD~1`, `rm -rf *`, `git status && …` all need exact-text
approval. Inside the grammar the round-4 rules still hold: a push from a repo other than the
project is unmapped; a pattern the action does not cover (`--no-verify` riding on a force
push) is unmapped; a bare relative `cd` (not `./`-anchored) while `CDPATH` is set in the
hook's environment is unmapped. HOOK BYPASS labelling is a separate, best-effort warning —
the grammar never depends on it. The bypass log records which path matched (`match_path:
action|command-hash`) and who approved (`authorized_by`, copied from the approval record).
**Push approvals have two clocks:** the text gate *admits* a push, and an admitted approval
not consumed by pre-push within 60 s (`TIER0_ADMIT_TTL`) expires. **Duplicate hook fires
(T-1508) are bound to the tool call:** the second fire of the same PreToolUse `tool_use_id`
is let through; a second tool call with identical text is not, and a payload with no
`tool_use_id` gets no grace. This trusts the harness to give each call a unique id. **The
exact-text path fails closed:** it consumes an approval only under its lock (flock(2) taken by
python, so no util-linux dependency), and when the lock cannot be taken within
`TIER0_LOCK_TIMEOUT` (10 s) nothing is consumed and the command blocks. The one exception is
the same-call duplicate fire above: a second fire of an already admitted `tool_use_id` is let
through without consuming anything, and is admitted even when the lock could not be taken.

**Who may approve:** any typed command whose text — quotes, backslashes and the `$` of `$'…'`
removed, and ANSI-C quoting (`$'tier\x30'`, `\NNN`, `\uHHHH`, `\cX`, …) decoded the way
bash decodes it, including the cut at a decoded NUL (`$'tier\0junk'0` is `tier0`) — contains the word `tier0` is Tier 0 unless it is a plainly spelled bare
`fw tier0` or `fw tier0 status|list|help|--help|-h` (optionally after one `cd PATH &&`), or a
plainly spelled `fw approvals withdraw <12- or 64-hex id> --reason <one argument>` with nothing
after it, whose reason is data and is not read (withdraw approves nothing, T-5621/T-5636). That covers `sudo`, `su`, `runuser`, `tmux`, `screen`, `setsid`, `nohup`,
`env -i`, `bash -c`, and reassembled verbs (`` `echo approve` ``, `appr{o,}ve`, `tier""0`,
`X=tier0; … $X approve`); executing or importing `tier0_action` is Tier 0 too. The cost: a
read-only command that names the bare word `tier0` (a grep for it, a commit message using it)
is blocked; write "Tier 0" or name the file instead. A plain read-only form followed by
one inert filter (`| grep|head|tail|wc` with plain words, optionally after a literal
`2>&1`) is still refused, but writes no approval card and no pending hash, only a line in
`.context/working/tier0-read-refusals.jsonl` (T-4953, operator option 1): re-run it without
the pipe. A command refused only by this word rule, whose every occurrence of the word is
inside a single-quoted string or a double-quoted string without `$`, backtick or backslash (a
commit message, a grep pattern, `bash -c '…'`), is also refused with no card and no pending
hash, one line in the same log (T-5636): rephrase it. Any other shape, or any second risk,
keeps its card. The module itself refuses
`approve-pending` under `CLAUDECODE=1`; `--i-am-human` overrides it and the record says
`approved_by: agent-override`. **What this does NOT claim:** every agent here runs as the
same user with write access to the repo, so an agent can write an approval record into
`.context/working/tier0-action-approvals.json` directly, from a script or from python, and the
gate cannot distinguish that from a genuine one (the same residual T-3581 names). It does not
see anything inside a script or file, nor a word built at run time from pieces the text does
not contain (`printf`, `eval` of a computed string, a command substitution). The check is fail-closed
against accidents and unsophisticated self-approval, not forgery-resistant. Everything above
about scripts still holds: `rm -rf` inside a script has no equivalent control.

**Force-push and ref deletion are enforced at git pre-push (T-3594).** The pre-push hook
(installed by `fw git install-hooks`, delivered to consumers by `fw upgrade`) reads git's
ref-update lines and refuses a non-fast-forward update or a ref deletion unless a matching
action approval exists (same verb, ref, remote), which it then consumes. A moved tag (any
update under `refs/tags/` whose remote value exists) counts as a forced update. That holds for
any push that runs the hook — typed, `bash push.sh`, make. New refs and fast-forwards (handover
pushes, mirror sync, tag creation) pass untouched. The text gate only *admits* a push
approval; pre-push consumes it, so one approval covers one push. **Limit:** any path that
skips client-side hooks skips this one too — `git push --no-verify`; a `core.hooksPath`
override from `-c`, `--config-env`, an `include.path`/`includeIf` file, or a config file
selected by `HOME`, `XDG_CONFIG_HOME`, `GIT_CONFIG_GLOBAL`, `GIT_CONFIG_SYSTEM` or
`GIT_CONFIG`, or carried by `GIT_CONFIG_PARAMETERS` / `GIT_CONFIG_COUNT`+`KEY_n`/`VALUE_n`;
another repository's own configuration (`-C`, `--git-dir`, `GIT_DIR`); plumbing (`git
send-pack`) or forge-API ref updates. **Typed, the text gate labels HOOK BYPASS:**
`--no-verify` (any abbreviation git accepts, quoted or not) and `git commit -n` (separate or
combined, e.g. `-anm`) on any git command; git's own global `-c`/`--config-env` (in the
global-option position, so `stat -c` or `bash -c` next to a `.git/hooks` path is not) setting
`core.hooksPath` (any case), `include.path` or `includeIf.*`, or with a quoted value
containing whitespace; `git config [--global|--system] core.hooksPath|include.path|includeIf.*
<v>` (an include written persistently); `GIT_CONFIG_PARAMETERS`/`GIT_CONFIG_KEY_n` whose visible value
names `core.hooksPath`; and any assignment of `HOME`, `XDG_CONFIG_HOME` or a `GIT_CONFIG*`
variable listed above anywhere before a hook-running `git push|commit|merge|pull|rebase|am|
cherry-pick|revert`. **Not labelled** (it is still unmapped, so it can only be approved as
exact text): an include already present in a config file, `-C`/`--git-dir`/`GIT_DIR`
pointing at a repository whose own config sets `hooksPath`, `sudo` (root's config), and `git -c alias.x='push -f' x` (pre-push still
refuses the forced update). Inside a script none of these is seen. Server-side branch and tag
protection (OneDev) is the stronger control and is the operator's decision.

## Working with Tasks

When starting work (**BEFORE reading code, editing files, or invoking skills**):
1. Check for existing task or create new one following `default.md` template
2. Set status to `started-work`
3. Set focus: `fw context focus T-XXX`
4. THEN proceed with implementation (skills, code changes, etc.)
5. Record decisions in Decisions section ONLY when choosing between alternatives
6. Updates section is auto-populated at completion — manual entries optional

When encountering errors or unexpected behavior (**NEVER silently work around them**):
1. **STOP and investigate** — do not switch to an alternative path without understanding WHY the error occurred
2. Report the error and your investigation findings to the user
3. If the error is in framework tooling: fix it (this is higher priority than the current task)
4. If the error is environmental: document it and inform the user
5. Only after investigation may you proceed with an alternative approach
6. If the error seems minor but you cannot explain it: that is a signal, not noise — investigate anyway

When discovering structural flaws (bugs in framework tooling, spec-reality gaps):
1. **Register first, fix second.** Add the flaw to `concerns.yaml` BEFORE or alongside the fix
2. Gaps persist in the register (visible in Watchtower, checked by audit); completed tasks archive and become invisible
3. Each independent bug gets its own task (see Task Sizing Rules: "One bug = one task")

When encountering task-level issues:
1. Set status to `issues`
2. Log error reference and healing loop suggestions
3. Record resolution when fixed for pattern learning

When completing:
1. Verify all acceptance criteria met
2. If source files were changed: run `fw fabric blast-radius HEAD` to understand downstream impact
3. Record any design choices in the task's `## Decisions` section (auto-captured to context fabric on completion)
4. Set status to `work-completed`
5. Framework auto-generates episodic summary and captures decisions for future reference

## Context Integration

Tasks feed three memory types:
- **Working Memory** — Active task status and pending actions
- **Project Memory** — Patterns across all tasks (failure modes, effective approaches)
- **Episodic Memory** — Completed task histories for future reference

**Semantic recall health (T-3783):** `lib/vector_index_health.py` is the one check behind `fw doctor`, `fw audit` (corpus-health), the handover and the hourly `fw index reindex`. It FAILs when the index is missing, `web.embeddings` will not import the way the reindex imports it, the manifest is older than `INDEX_MAX_AGE_HOURS` or the index is missing more than `INDEX_MAX_LAG` tasks/learnings, the canary query misses, or `index-reindex-hourly` is not in the cron registry. It pushes the operator once when it turns red, and `fw recall`/`fw ask` print `semantic recall degraded: …` on stderr. Remedy: `fw index reindex`; for a missing job or import, `fw upgrade` then `fw cron install`. An empty recall with that banner showing means recall is broken, not that nothing is known.

## Error Escalation Ladder

Graduated response from tactical to structural:
1. **A** — Don't repeat the same failure
2. **B** — Improve technique
3. **C** — Improve tooling
4. **D** — Change ways of working

### Proactive Level D: Operational Reflection

Not all improvement comes from failures. When you notice a practice repeating ad-hoc across 3+ tasks, consider codifying it:

1. **Mine** episodic memory for evidence of the pattern (how often, what worked, what broke)
2. **Assess** codification value — use inception go/no-go criteria
3. **Codify** if warranted: protocol in CLAUDE.md, templates in agents/, guidelines
4. **Record** as learning + decision + workflow pattern

**Trigger:** An organic question about "how we do X" + 3+ instances in episodic memory.

**Canonical example:** T-097 analyzed sub-agent dispatching across 96 tasks → discovered the real problem (result management, not agent specialization) → produced dispatch protocol (T-098) and prompt templates (T-099). The framework used its own episodic memory as the evidence base for an architectural decision.

### Gap Homing (T-1333)

**A gap belongs in the register where the FIX lives, not where it was HIT.** When a concern's root cause is in another repo or project, file it there — filing it locally creates a zombie entry nobody who could fix it will ever read. If cross-cutting, cross-link, but home the entry where the fix lands. Worked example: G-045 (fleet cert co-rotation) — framework hit the symptom, TermLink owns the fix, so the register entry here points at TermLink's `T-1054` rather than describing the fix ourselves.

## fw CLI (Primary Interface)

`fw` is the single entry point for all framework operations — it resolves paths, sets env vars, and routes to agents. Discover commands via `fw help`, `fw <cmd> --help`, or the Quick Reference section below.

**Path resolution:** `fw` finds the framework via `bin/fw`'s location (inside framework repo) or via `.framework.yaml` in the project root (shared tooling mode).

**`fw upgrade` (canonical onboarding):** Syncs governance to a consumer project — refreshes shims (bin/fw, .claude/settings.json hooks), updates the version pin in `.framework.yaml`, syncs vendored scripts. It does NOT copy framework source into the consumer — agents and libraries stay in the framework repo, accessed via the shim. Run from the framework repo (`fw upgrade /path/to/project`) or from inside the consumer (`fw upgrade`).

## Agents

Agents are mechanical scripts in `agents/<name>/` paired with an `AGENT.md` intelligence file. Invoke via `fw` (see Quick Reference) or directly via `./agents/<name>/<name>.sh`. Most agents have a one-liner already catalogued in Quick Reference — this section only describes behavior and when to invoke.

- **task-create** — Before ANY new work. `fw work-on "name" --type build` is the one-step entry. `fw task update --status issues` auto-triggers healing diagnosis; `--status work-completed` auto-finalizes (date_finished, move to completed/, generate episodic).
- **audit** — Periodic compliance check. Exit codes: 0=pass, 1=warnings, 2=failures. Run after completing work or on suspected drift.
- **session-capture** — MANDATORY before ending any session or switching context. Review `agents/session-capture/AGENT.md`: all work captured as tasks, all decisions recorded, all learnings stored, all open questions tracked.
- **git** — Enforces task traceability (P-002). Every commit must reference `T-XXX`. `fw git install-hooks` installs commit-msg, post-commit, pre-push. Use `--no-verify` only for emergencies and log via Tier 2.
- **handover** — MANDATORY at end of every session. `fw handover --commit` generates, commits, and pushes. Never end a session with unpushed commits.
- **context** — Context Fabric management (working/project/episodic memory). Session init via `fw context init`; focus via `fw context focus T-XXX`; capture via `fw context add-learning|add-pattern|add-decision|generate-episodic`.
- **healing** — Triggered on `status: issues`. Antifragile loop: classify failure → lookup matching patterns → suggest recovery via Error Escalation Ladder → log resolution for future learning.
- **resume** — Post-compaction recovery. `fw resume status` for full synthesis (handover + working memory + git + tasks); `sync` to fix stale working memory; `quick` for one-line summary.

## Component Fabric

The Component Fabric (`.fabric/`) is a structural topology map of every significant file — each component has a YAML card in `.fabric/components/` with id, name, type, subsystem, location, purpose, interfaces, depends_on, depended_by.

**When to use:** before modifying a file → `fw fabric deps <path>`; before committing → `fw fabric blast-radius [ref]`; after creating a new file → `fw fabric register <path>`; periodic health → `fw fabric drift` (detects unregistered/orphaned/stale). Also: `fw fabric overview` for the subsystem summary, `fw fabric impact <path>` for the full downstream chain, `fw fabric search <keyword>` to find by tag/name/purpose.

Watchtower `/fabric` surfaces the subsystem overview, filterable component table, dependency graph, and per-component detail pages.

## Context Budget Management (P-009)

**Context is a finite, non-renewable resource within a session.** Treat it like a battery gauge.

### Commit Cadence Rule
- **Commit after every meaningful unit of work** (not just at session end)
- A "meaningful unit" = completing a subtask, finishing a file, or making a decision
- Each commit is a checkpoint: if context runs out, work up to the last commit is safe
- Target: at least one commit every 15-20 minutes of active work

### Handover Timing Rule
- **Generate handover AFTER work is done, not before**
- Never generate a skeleton handover "to fill in later" — the session may not survive to fill it
- When generating handover: fill in ALL [TODO] sections immediately in the same operation
- For mid-session checkpoints: `fw handover --checkpoint`

### Agent Output Discipline
- When using Task/Agent tools, request concise output (summaries, not raw data)
- See **Sub-Agent Dispatch Protocol** below for detailed rules on managing sub-agent results
- Prefer `fw resume quick` over `fw resume status` for routine checks
- Prefer `git log --oneline -5` over `git log -5`

### Work Proposal Rule
- **Before proposing the next unit of work, check context budget** (`checkpoint.sh budget`: band and free tokens)
- Green: proceed normally; spawn workers
- Amber: propose only small, bounded tasks and small workers; commit first
- Red: propose only wrap-up actions (commit, learnings, handover); spawn none
- Stop: handover immediately, no new work
- **A stop or handover recommendation names the live band and free tokens (T-5347).** In Green and Amber, a long session, many tasks closed, or "the next session starts clean" is not a reason to stop: propose the next valuable work. A recommendation made before a compaction is stale; re-derive it from `checkpoint.sh budget`. An account or subscription usage notice (weekly or 5-hour limit, "94% used") is a different limit: report it to the operator with the figure and reset time, and do not stop or hand over on it yourself (T-5349). Origin: operator, 2026-11-21: agents pushed handovers at 200–500K "absolutely not at the levels that are set".

**The bands are one ladder, computed from the spawn reserve R, not fixed percentages** (operator ruling 2026-10-17, T-4226). `lib/budget_ladder.py` is the single computation; `checkpoint.sh` and `budget-gate.sh` both read it. With W = `CONTEXT_WINDOW`, R = min(50K, max(20K, 20K + 5% × (W − 200K))), f = clamp((W − 200K)/600K, 0, 1) and free = W − used: **Stop** (critical) when free ≤ R; **Red** (urgent) when free ≤ (1.5 + 0.5f)·R; **Amber** (warn) when free ≤ (2 + f)·R; **Green** (ok) otherwise. Worked values in used tokens: 200K → Amber 160K / Red 170K / Stop 180K; 500K → 412.5K / 438.75K / 465K; 800K → 650K / 700K / 750K; 975K → 825K / 875K / 925K. The level names in machine output stay ok / warn / urgent / critical.
**This project is set to 975,000** (operator ruling, 2026-09-30 — `fw config set CONTEXT_WINDOW 975000`, persisted in `.framework.yaml`), so the bands sit at **825K / 875K / 925K** used. The registry default is 800,000 (operator 2026-10-13, T-4147) for projects that do not set it.

Quote the band and its free tokens, not a bare percentage, when reasoning about budget — and read the
live figure from `checkpoint.sh budget` (it prints `band` and `free_tokens`) rather than assuming the default. A session on a
1M-context model was reported as "91.5% full, wrap-up only" at 274K because the 300K
default was being used as the denominator; the same measurement against the real cap was
~30%. **A budget band is a claim about a ratio, and half of that ratio is configuration.**

Quote the *percentage*, not the token figure, when reasoning about budget — and read the
live number from `checkpoint.sh budget` rather than assuming the default. A session on a
1M-context model was reported as "91.5% full, wrap-up only" at 274K because the 300K
default was being used as the denominator; the same measurement against the real cap was
~30%. **A budget band is a claim about a ratio, and half of that ratio is configuration.**
- **This applies especially in autonomous mode** — without a human to catch the mistake, proposing work that can't complete in remaining context risks losing all uncommitted work

### Automated Monitoring and Critical Protocol

- **Primary enforcement:** PreToolUse `budget-gate.sh` reads actual token usage from the session JSONL and blocks Write/Edit/Bash at critical (exit code 2). Fallback: PostToolUse `checkpoint.sh` (warnings + auto-handover, T-136).
- **Escalation ladder:** Amber (warn) → Red (urgent) → Stop (critical, BLOCK) — free-token thresholds from one spawn reserve R (T-4226; §Context Budget Management). **This project is set to 975K**, so the bands sit at 825K / 875K / 925K used. Read the live figure from `checkpoint.sh budget`; do not assume the default.
- **At critical (or if you see a SESSION WRAPPING UP block):** only wrap-up is allowed. Allowed: git commit/add, `fw handover`, `fw task update`, reading files, Write/Edit to `.context/` `.tasks/` `.claude/`. Blocked: Write/Edit to source files, general Bash.
- Status cached in `.context/working/.budget-status` (JSON: level, tokens, timestamp). Check via `./agents/context/checkpoint.sh status`. If no transcript available, fails open (PostToolUse fallback handles it).
- Wrap up calmly — task files already carry all essential state from continuous capture.

## Configuration (T-819, T-891)

4-tier resolution: explicit CLI flag > `FW_*` env var > `.framework.yaml` > hardcoded default. Persistent per-project config: `fw config set KEY VALUE` writes to `.framework.yaml`.

Agent-relevant settings:
- `FW_CONTEXT_WINDOW` (registry default 800000; **this project: 975000**) — budget enforcement ceiling. Every band in §Context Budget Management is a percentage of it.
- `FW_PORT` (3000) — Watchtower listen port (also resolved via triple-file; see Watchtower Port section)
- `FW_SAFE_MODE` (0) — bypass task gate (escape hatch). **Must be set on the Claude
  process itself, not as a command prefix (T-3179).** `check-active-task.sh` reads the
  hook process's environment, never the command string, so `FW_SAFE_MODE=1 <cmd>` inside
  a Bash call is silently inert — the agent reads this line, tries the prefix, and stays
  blocked with no indication why. Set it before launching (`FW_SAFE_MODE=1 claude-fw`),
  or use the gate-specific mechanism the block message names. Contrast `FW_SWITCH_FOCUS=1`,
  which the focus-drift gate *does* parse out of the command string (T-1890) — the two
  look alike and behave oppositely.
- `FW_DISPATCH_LIMIT` (0) — built-in harness sub-agent (Agent tool) dispatches allowed before the TermLink gate blocks; 0 = never through the harness (T-3910)
- `FW_TERMLINK_MAX_WORKERS` (5) — concurrent `fw termlink dispatch` workers per project; raise only on the operator's say-so (T-3910)
- `FW_NTFY_URL` / config `NTFY_URL` (empty) — T-2439: ntfy server base URL for push notifications. Empty = let the skills-manager dispatcher use its own (possibly host-local) default. **Set it per-install (`fw config set NTFY_URL <url>`) so the framework publishes to the chosen ntfy instance and can never silently fall back to a host's local server** — the dispatcher runs locally on whichever host calls `fw_notify`, and inferring the target from another host's config shipped pushes to a decommissioned server (origin). `fw notify status` / `fw notify test` print the resolved server up front. Surfaces in Watchtower `/config`.
- `FW_BRANCH_BEHIND_WARN` (50) — T-100143: branch-hygiene behind-threshold. `fw doctor` WARNs on live branches more than N commits behind origin/master (shared with the T-100144 handover nudge).
- `FW_STALE_ARC_DAYS` (30) — T-1855: stale-arc audit WARN threshold. In-progress arcs whose constituent tasks (matched by `arc_id:`) have no commit in the last N days surface a WARN. Silent on draft/closed/abandoned arcs and on zero-population arcs.
- `FW_ALLOW_ARC_ID_DRIFT` (0) — T-1849: single-use bypass for the `arc_id:` validation hook when the field doesn't resolve to an existing arc YAML. Logged Tier-2 to `.context/working/.gate-bypass-log.yaml`.
- `FW_RETIRE_WHEN_ADVISORY` (1) — T-2169: audit retire_when advisory rail. For each ACTIVE `free_drivers[]` entry in `policy/value-drivers.yaml` with `retire_when:` text, audit runs a per-driver recognition heuristic against the corpus and emits a WARN when the condition appears recognisably met (F-RECALL: 4/4 signals; F-ORCH: T-1643 cleanly in completed/ OR G-064 closed). Drivers with `retire_when:` text but no dedicated heuristic emit an INFO (not WARN). WARN-only, never blocks. Set to `0` to silence the section entirely.

**The list above is a deliberate subset, not an incomplete one (T-2841).** It carries the settings an agent may actually need to reason about mid-session; internal tuning constants are omitted on purpose, because this file is loaded into every agent context on every session and duplicating the registry here is a permanent cost for a lookup that is one command away. The complete, authoritative list is `lib/config.sh` `FW_CONFIG_REGISTRY`, surfaced by `fw config list`, `env | grep FW_`, and Watchtower `/config`; every key carries its own description there. `fw doctor` warns on out-of-range values.

`tests/lint/config-registry-parity.bats` enforces the direction that matters: **this file must not name an `FW_` key the registry does not define.** A documented setting that does not exist reads as authoritative and is worse than an undocumented live one. It deliberately does *not* require every registry key to appear here — that assertion contradicted this paragraph, was red for months unnoticed, and would have been satisfiable only by the bloat described above.

## Sub-Agent Dispatch Protocol

When using Claude Code's Task tool to dispatch sub-agents (Explore, Plan, Code, etc.), follow these rules. Based on evidence from 96 tasks where 8 used sub-agents.

### Result Management Rules

**Content generators** (enrichment, file creation, report writing):
- Sub-agent MUST write output to disk (Write tool), NOT return full content
- Return only: file path + one-line summary (e.g., "Wrote .context/episodic/T-073.yaml — enriched from skeleton")
- This prevents context explosion (T-073: 9 agents returning full YAML spiked context by 30K+ tokens)

**Investigators/researchers** (codebase exploration, root cause analysis):
- Return structured summaries with findings, NOT raw file contents
- Format: numbered findings with file:line references
- Keep return under 2K tokens per agent

**Auditors/reviewers** (compliance checks, code review):
- Write detailed report to file if >1K tokens
- Return summary + file path to orchestrator
- Include pass/warn/fail counts in summary

### Dispatch Guidelines

| Factor | Rule |
|--------|------|
| Max parallel agents | **5** (T-073 used 9 → context explosion; T-061 used 4, T-086 used 5 → fine) |
| Token headroom | Keep the **spawn reserve** free before dispatching: 20K at a 200K window, rising 5% of the window above 200K, capped at 50K (§Parallelism limits, T-4225) |
| When parallel | Tasks are independent, no shared files, no sequential dependency |
| When sequential | Tasks depend on prior results, or editing same files |
| Background agents | Use `run_in_background: true` for agents >2K tokens expected output |

### Task Tool vs TermLink Dispatch

The Task tool and TermLink dispatch are two different mechanisms for parallel work. **Choose based on the work type:**

| Factor | Task tool agent | TermLink dispatch (`fw termlink dispatch`) |
|--------|----------------|---------------------------------------------|
| Edit/Write tools | Yes (sub-agent) | Yes (spawns full `claude -p` worker) |
| Context isolation | No (shares parent context window) | Yes (independent process, zero context cost) |
| Max parallel | 5 (hard limit) | Unlimited (real OS processes) |
| Observable from outside | No | Yes (attach, stream, output) |
| Survives context pressure | No (compressed with parent) | Yes (independent session) |

**Use Task tool agents when:**
- Quick research or codebase exploration (<2K token results)
- Single-file edits within the current session
- Lightweight sub-tasks that benefit from shared context

**Use TermLink dispatch when:**
- Heavy parallel work (>3 agents, or agents doing multi-file edits)
- E2E testing or command execution requiring terminal isolation
- Work that should survive parent context compaction
- Tasks where you want to observe progress remotely

**The rule:** If you're about to dispatch 3+ Task tool agents that will each produce >1K tokens or edit files, use TermLink dispatch instead. The context savings are significant — Task agents share the parent's context budget, TermLink workers do not.

**Evidence:** T-522 session — 3 evaluation agents dispatched via Task tool consumed ~25K parent context tokens. Same work via TermLink dispatch would cost zero parent context.

**TermLink output rule (T-818):** TermLink workers MUST write directly to target files in the repo (e.g., `docs/reports/T-XXX-analysis.md`), NOT to `/tmp/fw-agent-*`. If the parent session hits budget critical before integrating `/tmp/` results, outputs are lost. The `/tmp/` convention is for Task tool agents only (consumed immediately). See `agents/dispatch/preamble.md` for full instructions.

### Prompt Template Structure

When dispatching sub-agents, include in the prompt:

1. **Scope**: Exactly what to investigate/produce (one clear deliverable)
2. **Framework context**: Relevant framework structure (task format, episodic template, etc.)
3. **Output format**: How to return results (write to file vs. return summary)
4. **Constraints**: Don't modify files outside scope, don't return raw data
5. **Token hint**: "Keep your response concise — the orchestrator has limited context budget"

### Result Ledger (`fw bus`)

The result ledger formalizes the "write to disk, return path + summary" convention into a protocol with typed YAML envelopes and automatic size gating. Use it for sub-agent dispatch:

```bash
# Sub-agent posts result (instead of returning full content)
fw bus post --task T-XXX --agent explore --summary "Found 3 issues" --result "inline data"
fw bus post --task T-XXX --agent code --summary "Wrote file" --blob /path/to/output

# Orchestrator reads manifest (5 lines instead of 25KB)
fw bus manifest T-XXX

# Orchestrator reads specific result if needed
fw bus read T-XXX R-001

# Cleanup after task completion
fw bus clear T-XXX
```

**Size gating:** Payloads < 2KB are inline. Payloads >= 2KB are auto-moved to `.context/bus/blobs/` and referenced. This prevents T-073-class context explosions (~97% context savings in simulation).

### Cross-Machine Dispatch (`fw dispatch`)

For cross-machine communication without TermLink, use SSH-based dispatch:

```bash
# Send result to remote machine
fw dispatch send --host dev-server --task T-XXX --agent explore --summary "Found issues"

# Or use --remote flag with bus post
fw bus post --remote dev-server --task T-XXX --agent explore --summary "Found issues"

# List available SSH hosts
fw dispatch hosts
```

**Requirements:**
- SSH access to remote host (configured in `~/.ssh/config`)
- Agentic Framework installed on remote host
- Remote user has write access to `.context/bus/`

**How it works:** The local machine serializes the bus envelope as JSON and pipes it via SSH to `fw bus receive` on the remote machine, which stores it in the remote bus channel.

### Dispatch Patterns

- **Parallel investigation / audit / enrichment:** 3-5 Task agents scan independent aspects; each writes findings to disk, returns path + summary. Cap at 5 parallel. Use `fw bus post` for formal tracking.
- **Sequential TDD:** Fresh agent per implementation task with review between.
- **TermLink parallel workers:** Spawn TermLink sessions for isolated heavy work. `termlink interact --json` for sync commands, `termlink pty inject/output` for interactive control. Cleanup with `termlink signal SIGTERM` + `termlink clean`. Preferred over Task agents when context isolation matters.

## Agent Behavioral Rules

These rules govern agent behavior during work. They are structural expectations, not suggestions.

### Choice Presentation
Always present choices as a **numbered or lettered list** so the user can reply with just the identifier (e.g., "1" or "b"). Never present options as prose paragraphs.

### Autonomous Mode Boundaries
When the human says "proceed as you see fit", "go ahead", "do what you think is best", or similar broad directives, this delegates **initiative** (choosing what to work on), NOT **authority** (approving, completing, or bypassing). Specifically:

**Delegated (agent may do autonomously):**
- Choose which task to work on next
- Choose implementation approach within a task
- Run verification, tests, audits
- Commit completed work and report back

**NOT delegated (requires explicit human approval per action):**
- Completing human-owned tasks (`owner: human`)
- Using `--force` to bypass any gate (sovereignty, AC, verification)
- **Suggesting** `--force` or batch-completion of human-owned tasks without first listing each task's unchecked Human ACs
- Changing task ownership away from human
- Destructive actions (Tier 0)
- Any action the sovereignty gate or structural enforcement blocks

**The rule:** If a structural gate blocks you, that gate exists precisely for moments like this. A broad directive does not override structural enforcement. Stop and ask.

### Pickup Message Handling (G-020, T-469)
Pickup messages from other sessions are **PROPOSALS, not build instructions.** A detailed spec with file lists and implementation steps is a suggestion, not authorization.

Before acting on a pickup message:
1. **Assess scope** — if it describes >3 new files, a new subsystem, a new CLI route, or a new Watchtower page, create an **inception** task (not build)
2. **Write real ACs** before editing any source file — the build readiness gate (G-020) will block tasks with placeholder ACs
3. **Never treat detailed specs as authorization to skip scoping** — the more detailed a pickup message is, the more likely it needs inception, not less

**Why this rule exists:** A pickup message from session 010-termlink caused complete governance bypass. The agent created a build task with placeholder ACs and immediately started editing `bin/fw` and building a Watchtower page. Human intervened 3 times. Root cause: imperative tone ("Create a PR", "Files to Include") caused the agent to internalize the spec as a build instruction rather than a proposal requiring scoping.

### Human Task Completion Rule (T-372, T-373)
Human ACs represent real verification steps. Unvalidated deliverables carry downstream risk. A clean task list is not progress — validated deliverables are progress.

**You MAY suggest closing a human-owned task IF you provide evidence that the Human ACs are already satisfied:**
- Cite specific evidence (file exists, endpoint responds, output matches expected, config is in place)
- Explain why no further human action is needed
- Example: "T-371 hook is registered in settings.json:100-108 and running (tool counter = 3). Evidence suggests the AC is met — want to close it?"

**You MAY suggest the human prioritize verification when there's a reason:**
- "T-289 pipeline setup is blocking deployment. Could you test it? Here are the steps..."
- "T-366 articles are building on each other — quality review now catches tone issues before they compound."

**You MUST NOT suggest closing without evidence:**
- No "batch-close stale tasks" — each task needs individual evidence
- No "just use `--force`" — that skips the verification the AC exists to perform
- No treating Human ACs as administrative overhead — they catch real problems

**Use `fw task verify`** to see what Human ACs are unchecked before suggesting anything.

**The test:** "Can I cite specific evidence that this task's Human ACs are satisfied?" If yes, suggest closing with that evidence. If no, either help the human execute the verification steps, or move on.

**Delegation, when the open criteria are deterministic (D-626, T-3445).** The rule above asks whether you can cite evidence a human AC is *already* satisfied. There is a second question: whether that human AC needed to be a human AC at all. Operator ruling 2026-09-23, verbatim — *"if it is not high risk, agent can use the reviewer agent which is critical for review and with a positive outcome close it."* `fw task delegate T-XXX [--dry-run]` classifies a human-owned task's open Human criteria and reports who closes each one. **Since T-4916 (operator 2026-10-30, "b") it converts nothing:** deterministic criteria used to become `[REVIEWER]` Agent criteria for the T-1985 auto-tick, T-4778 narrowed that tick to named scanner checks, and converted criteria were left with no close path. Deterministic criteria are now reviewer-judged like the rest, and criteria an earlier delegation converted go back under `### Human` with `fw task delegate T-XXX --reroute-converted [--dry-run]` (matched against the task's own `delegations.jsonl` records, text unchanged, owner restored). A criterion whose literal is out of date gets amber with a `PROPOSED RESTATEMENT:` for the operator to accept once, never green on intent (decision "i"). The operator decides with `fw reviewer restatement list | accept <verdict-id> [--text "exact wording"] | reject <verdict-id> --reason "…"` (T-4930, T-4939; agents may only `--dry-run`); accept rewrites the criterion title, then commit and re-run `fw reviewer judge`. **Only three classes stay human (T-3557, GO 2026-09-30): tier-0-or-bypass, act-in-the-world, sovereignty fields.** Since T-5482 (T-5481 GO, operator 2026-12-03: no rubber stamping) act-in-the-world means only acts bound to a secret or an external account (log in, keys and tokens, 2FA, payment, accounts or entities at another service); an act whose outcome a read-only command can observe (install, publish, deploy, push, release, a live system) is `act-outcome-observable` and reviewer-judged: the reviewer never performs it and votes green only on read-only command evidence of the outcome, amber when it is absent. Deterministic, render-surface, taste, unclassified and inception-decision criteria are *reviewer-judged*: an independent agent reviewer evaluates them and may escalate to you. `fw task delegate` and `fw reviewer surface` report them as `REVIEWER-JUDGES` and convert nothing; they are closed by an independent reviewer's **recorded verdict** (T-3579, hardened by T-3581): `fw reviewer verdict record T-XXX --ac N --outcome green|amber|red|escalate --reviewer ID --rung R --dispatch-id ID --digest D` appends to `.context/reviews/verdicts.jsonl`, and `update-task.sh --status work-completed` reads that ledger — a green verdict for the criterion's current text ticks it, satisfies the P-013 render gate (only when EVERY criterion that asks about rendering has its own valid green — an unrelated green, or a green beside a render amber, does not) and hands ownership to the agent when nothing else is open, with no `--skip-*` flag. **A row counts only with verified provenance:** it must name a *review dispatch* (`fw termlink dispatch --task-type review` writes an HMAC-signed record to `.context/reviews/review-dispatches.jsonl`; `record` refuses an unknown, non-review or other-task dispatch), the producer set (from git, commits referencing the task) must be non-empty and free of the reviewer and the dispatch's worker identity, and the commit that introduced the row must exist and not be a producer's — uncommitted rows never count. The ledger is **append-only as verified against git history**: a modified, deleted (withdrawals included), duplicated or replaced row makes the whole ledger refuse, and every row is validated before any is selected, so a malformed row blocks its criterion instead of resurrecting an older green. A committed row that does not verify because of a framework defect a completed task has since fixed can be acknowledged (`fw reviewer verdict acknowledge <row> --fixed-by T-XXXX --reason "…"`, appended to `.context/reviews/acknowledged-refusals.jsonl`, append-only too): audit grades it WARN instead of FAIL, never PASS, and the row still never counts (T-3657). A missing verdict module refuses the close and fails `fw audit`. The digest covers the criterion's title plus Steps/Expected/If-not (`fw reviewer verdict digest T-XXX --ac N`). Every close attempt **revalidates** each reviewer-derived tick and withdraws it (box unticked, ownership back to the operator) if a later red, an edit, a producer collision, missing evidence or a torn ledger line invalidates it; `fw audit` runs the same validator on every row plus the append-only history check. **What this does NOT claim (T-3581):** every agent here runs as the same user with write access to the repo, so an agent that reads `.context/secrets/review-dispatch.key` can sign a registry row and commit a ledger row under another git identity, and **`fw audit` cannot distinguish a coherently fabricated provenance chain made that way from a genuine one**. What the path DOES catch: an unregistered or badly signed dispatch, a hand-appended or uncommitted row, a row introduced by a producer's commit, a reviewer/worker who is a producer, content changed after commit, deleted or duplicated rows, malformed or torn lines, stale or edited criteria, and a missing validator. **Enforced review strength (T-3580).** `fw reviewer judge` dispatches the reviewers, and the ledger enforces the IW-7 rung at `record` and at every `apply` from the same policy (`lib/review_policy.py`). Low impact needs rung 1: any registered independent review dispatch. Medium needs rung 3: the dispatch is bound at registration, before launch, to a signed review run of that rung. High needs rung 5: a three-seat, three-vendor panel. The required rung is the highest over the task now, at the reviewed revision, every committed version of the task file (side branches included), and the fabric components the task's commits changed, read from git rather than the `components:` field close fills later. The judge plans with the same function, registration refuses a due rung below it, and a history git cannot read (HEAD included) refuses rather than counting as none. Components count only from the task's own commits (subject opening with its id), resolved through the fabric cards as committed at each of those commits as well as at HEAD. A run pins one reviewed revision and one registry blob, and every seat must use them. **What the caller can no longer steer (T-3580 rounds 8–9):** a review worker's prompt is exactly a fixed review preamble plus the judge's brief. It carries no peer-consult text, the consult hook is silent in the worker, and sidecar consult traffic addressed to it is signed into its completion (the first 500 messages per topic). The worker is launched by an absolute binary path resolved at dispatch, with the model the committed backend registry pins for its kind (signed and checked against run.sh; today no kind pins a concrete model, so the pin is the worker's default). It takes no caller `--env` at all and no caller `--model`, `--tools`, `--allowed-tools`, `--permission-mode` or `--mcp-config`. It loads only the user settings source, plus `--settings` naming the ledger's signed copy of the committed `policy/review-worker-settings.json` (cross-session inbound messages refused, nothing else), and `--strict-mcp-config` with no MCP config: no project or local settings file and no MCP server from the working tree. `start` refuses while `CLAUDE.md`, `CLAUDE.local.md`, `.claude/` or `.mcp.json` differ from the reviewed revision, and `complete` re-checks the hashes of the prompt, brief, env and settings files. Its environment is data (a hash-signed env.json) and is never shell-evaluated. **What the caller can still steer:** the dispatcher's own PATH (which resolves the binary; the path is signed, so it is visible); the operator account's user-level Claude configuration, which the user source loads and the same user can edit (`~/.claude/settings.json` with its env, hooks, permissions and enabled plugins, `~/.claude/CLAUDE.md`, user skills and agents); `CLAUDE.md` files in directories above the project; gitignored files under `.claude/` that claude still reads (the start check sees tracked and non-ignored files only); edits to project config made after `start` has passed, between the check and the launch or during the run; and which model actually serves a kind (the vendor is counted from the kind until T-3582). Project config committed at the reviewed revision is loaded, but it is part of the reviewed diff. **Step-down, and its limits:** when the week's judge spend would pass `REVIEWER_JUDGE_WEEKLY_SPEND_CEILING`, the ledger itself decides, at run registration, to grant one rung lower (5→3, 3→1). The spend is read from the committed cost ledger (`.context/costs/reviews.jsonl`, append-only against git). A row counts only when it names a signed run and a dispatch for that run's seat that the runtime actually started, once per dispatch across the whole ledger, capped at the run's per-seat rung cost, and in the week of that dispatch's signed start (the row's own timestamp is ignored). Free-text rows count 0. A ceiling that is not finite, is below the floor of 100, or has malformed spend means no step-down. Raising the ceiling withdraws a step-down. Every step-down is written on the ticked criterion (`STEP-DOWN: rung R granted, rung D due, reason`) and WARNed by `fw audit`. Only two worker kinds can launch today (claude, ollama-loop), so no rung-5 panel can be assembled yet (T-3582). Until it can, a high-impact criterion closes only through a step-down. **What this does NOT prove:** a signed completion proves that the canonical run.sh started, launched the registered binary on the registered brief and signed what it left. It does not prove that the reviewer's judgement was genuine or that the model behind a seat is the vendor its kind maps to. A same-user process can still read the signing key, patch the ledger in its own process, or doctor the dispatcher's own PATH. Separately, and without the key, a step-down can still be bought. The way to do it is to run enough genuinely started review dispatches through the sanctioned dispatcher: each row is capped and counts only in the week its dispatch started, so this takes about sixteen rung-5 panels' worth of that week's dispatches at the floor ceiling of 100, and about 1,666 at the default of 10,000. Every one is visible in the run, dispatch and completion ledgers, and each resulting step-down is WARNed. The path is fail-closed and audited against accidents and unsophisticated forgery — not forgery-resistant, and whether that residual gap is acceptable for render/taste/unclassified criteria is the operator's call (T-3581 Human criterion). amber/red/escalate keep the criterion open and go to the interim refusal ledger `.context/reviews/refusals-interim.jsonl` (T-3555 not yet built). Inception and arc-closure gates are NOT rewired: `apply` skips inception tasks. Every delegation writes a line to `.context/working/delegations.jsonl`. **Start with `--dry-run`** — it prints the class of every criterion and writes nothing. This does not replace the evidence test.

**A recorded operator ruling lifts an operator-only criterion (operator ruling 2026-11-18, question 6, option A; T-5235).** When a Human criterion only records a decision the operator already gave, the operator records that ruling once: `fw reviewer ruling record T-XXX --ac N --ruling "<verbatim>" --ref "<where it was given>"`. It appends to `.context/reviews/recorded-rulings.jsonl`, bound to the criterion's current digest, so editing the criterion voids it. It is refused under agent control even with `--i-am-human` (agents may only `--dry-run`), and the Bash text gate and Write/Edit guard refuse agent writes to the ledger. With a valid ruling an act-in-the-world or `[OPERATOR]`-marked criterion is reviewer-judged ("ruling recorded (RL-…)"), through the same decision point as widenings (`lib/delegation_widening.py`), so `fw task delegate`, `fw reviewer judge` and the verdict ledger agree. The reviewer checks that the box matches the recorded ruling; it does not make the ruling. tier-0-or-bypass and sovereignty criteria stay operator-only whatever is recorded, and a criterion with no recorded ruling is classed exactly as before. A ruling written as free text under a criterion counts for nothing.

**A recorded mention mark lifts a criterion that only mentions a risk word (inception T-5479, GO option C, operator 2026-12-03; T-5480).** When a Human criterion is operator-only because it mentions "Tier 0", "sovereignty", a `--skip-*` name or an act word without asking anyone to perform or approve it, the operator records that once: `fw reviewer mention record T-XXX --ac N --keyword "<the exact hit>" --note "<why it is a mention>"`. It appends to `.context/reviews/mention-marks.jsonl`, bound to the criterion's current digest and to the exact hit `lib/delegation.py risk_hit` reports, so an edit or a different hit voids it. Recording is refused under agent control even with `--i-am-human` (agents may only `--dry-run`), and the Bash text gate and Write/Edit guard refuse agent writes to the ledger. With a valid mark the criterion is classified again without that hit, through the same decision point (`lib/delegation_widening.py`): reviewer-judged ("mention mark (MM-…)") if nothing else holds it, still operator-only if another risk keyword fires. `[OPERATOR]` criteria are never affected; an unmarked criterion is classed exactly as before. `fw reviewer mention candidates [--task T-XXX]` lists the open keyword-routed criteria with the hit in context, a review link, and whether a mark would lift it (read-only).

Why the verb exists rather than the judgement call: the delegation the operator granted reached nothing. 832 measured 0 reviewer-closeable criteria out of 342 open ones, because deterministic Human criteria are written `[REVIEW]` 84 times out of 84 — and `[REVIEW]` means human-only. `fw reviewer surface` reports the corpus counts; `fw audit` and `fw doctor` WARN when reviewer-closeable and reviewer-judges are both zero while operator-only exceeds `FW_DELEGATION_SURFACE_WARN` (default 50).

### Commit Cadence and Check-In
After **every commit**, briefly report what was done and ask if the user wants to continue. Do not chain multiple commits without user interaction.

**Structural enforcement (T-139, T-478, T-596):** The `budget-gate.sh` PreToolUse hook reads actual token usage from the session transcript and **blocks** Write/Edit/Bash tool calls when context reaches critical level (the Stop band: 750K used at the 800K registry default, 925K at this project's 975K — §Context Budget Management, T-4226). At critical, only git commit, fw handover, and read operations are allowed. The hook writes `.context/working/.budget-status` with current level (ok/warn/urgent/critical) for fast caching. PostToolUse `checkpoint.sh` remains as fallback for warnings and auto-handover. Context window size is configurable via `FW_CONTEXT_WINDOW` env var (registry default: 800K).

### Operator Commands Ship as ONE `runme.sh` Line — standing directive (T-3675)

**Operator ruling 2026-10-01, standing:** whenever the operator has to run something —
a command, a sequence, a script, an approval that needs a shell — the agent does NOT
paste a block. It wraps the whole thing in a logged script and hands over **one line**:

```
bin/fw runme new <name> --desc "why" -- '<cmd 1>' '<cmd 2>' …
# prints:   bash /abs/path/.context/runme/<name>/runme.sh
bin/fw runme watch <name>          # run_in_background: true — wait for START, follow to EXIT
```

1. **Generate** with `fw runme new`. The script is `set -euo pipefail`, echoes each command
   before running it, timestamps every output line into `run.log` beside it, and brackets
   the run with `RUNME START` / `RUNME EXIT <code>` markers. Each command is one shell
   line; `cd` into the right project inside the script, not in the handoff.
2. **Hand off** exactly the printed `bash /abs/path/runme.sh` line — full absolute path,
   nothing else to type, works from any directory.
3. **Watch** immediately with `fw runme watch <name>` in the background, so you see it
   start and read the outcome yourself. **Never ask the operator to paste output back.**
4. **"Running" is not proof it ran.** If no `run.log` appears, the script was not started —
   say so with the exact line again.
5. A failed run is diagnosed from the log and answered with a NEW runme (`<name>b`), not
   with ad-hoc instructions.

This supersedes multi-command handoffs below; the copy-paste rules that follow still
govern what goes *inside* the script (`cd` prefix, correct `fw` path). Exception: a
Watchtower URL handoff (task review, inception decision, arc close) stays a URL.
`.context/runme/` is gitignored — logs can hold host detail.

### Copy-Pasteable Commands (T-609, T-1257)
When giving the human a command to run (Tier 0 approvals, inception decisions, verification steps, Human AC instructions), the command MUST be:

1. **Single-line, copy-pasteable** — works when pasted into any terminal, from any directory
2. **Prefixed with `cd`** — always include `cd /path/to/project &&` so directory context is explicit
3. **Use this project's `fw` path, never bare `fw` (T-1257, T-5302):** every printed command is `cd <absolute project root> && <fw path> <args>`.
   - **Framework repo** (contains `FRAMEWORK.md` + `bin/fw` at its root — e.g. `/opt/999-Agentic-Engineering-Framework`): use `bin/fw`
   - **Consumer project** (contains `.agentic-framework/bin/fw` — any project initialised via `fw init`): use `.agentic-framework/bin/fw`
   - **Never bare `fw`**: the `fw` on PATH is not the router on every host, nor on every PATH a worker or hook runs with (T-5302). Code builds the line with `_emit_user_command` / `_fw_cmd` (`lib/fw-command.sh`; Python twin `lib/fw_command.py`, Watchtower global `fw_cmd`) — never spell it by hand.
4. **Verify before suggesting** — before pasting a `fw` command into chat, confirm the chosen path exists in the target project (check for `bin/fw` OR `.agentic-framework/bin/fw`). Don't apply the framework-repo pattern to a consumer.
5. **No bare multi-line** — if multiple commands are needed, chain with `&&` on one line. Never rely on the human copy-pasting multiple separate lines (line breaks cause partial execution errors)

**Good — framework repo:**
```
cd /opt/999-Agentic-Engineering-Framework && bin/fw tier0 approve && bin/fw inception decide T-608 go --rationale "approved"
```

**Good — consumer project:**
```
cd /003-NTB-ATC-Plugin && .agentic-framework/bin/fw inception decide T-006 go --rationale "approved"
```

**Bad — applies framework-repo pattern to a consumer project:**
```
cd /003-NTB-ATC-Plugin && bin/fw inception decide T-006 go
# → bash: bin/fw: No such file or directory   (consumer has NO bin/ at root)
```

**Bad — bare, no cd:**
```
fw tier0 approve
fw inception decide T-608 go --rationale "approved"
```

**Why this exists:**
- **T-609:** User ran `fw inception decide` from `/home/dimitri-mint-dev/` — got "No framework project detected". Three errors from one missing `cd`.
- **T-1257:** Agent on `/003-NTB-ATC-Plugin` (consumer) told user to run `bin/fw` — consumer has no `bin/` at root, only `.agentic-framework/bin/fw`. The generic rule "use `bin/fw`" was correct for the framework repo but wrong for consumers.

**6. Worktree durability (T-2825, G-075):** if the command's `cd` prefix targets a
`.claude/worktrees/<name>` path AND the command outlives the current session (a push,
a Tier 0 approval, a review handoff — anything the human might run minutes, hours, or
days later), use the **durable main-repo path plus an explicit branch ref** instead.
A worktree is ephemeral by construction (`fw worktree remove` / `fw worktree gc` can
delete the directory at any time — see §Release-Train Branch Model); the branch survives
teardown, the directory does not. Handing off a `cd .../.claude/worktrees/<name> && …`
one-liner for anything other than immediate, same-session use bets the command on a
path that may already be gone by the time the human runs it.

- **Bad — worktree cwd for a command that outlives the session:**
  ```
  cd /opt/999-Agentic-Engineering-Framework/.claude/worktrees/livefire-t2389 && git push origin t2353-audit-emit-tasks
  ```
  If the worktree is torn down before the human pastes this, `cd` fails and the push
  never happens — the branch's commits sit unpushed with no surfaced reason why
  (origin: T-2428 — exactly this shape, 6 commits stranded 5 weeks).
- **Good — durable main-repo path, explicit branch ref:**
  ```
  cd /opt/999-Agentic-Engineering-Framework && git push origin t2353-audit-emit-tasks
  ```
  Works whether the worktree still exists or was already removed — `git push
  origin <branch>` only needs the branch ref in the main checkout's repo, not the
  worktree directory.

The distinction is **lifetime**, not location: a command you expect the human to run
in the next few seconds while still inside the worktree (e.g. `fw work-on "…"` right
after `fw worktree create`) may legitimately use the worktree cwd. Anything you are
handing off for *later* — push, Tier 0 approval, `fw task review`, `fw inception
decide` — must not.

### Inception Discipline
When the active task has `workflow_type: inception`:
1. **State the phase** — Say "This is an inception/exploration task" before doing any work
2. **Present the filled template** for review before executing any spikes or prototypes
   - **The recommendation reads `EXPLORING` while you explore (T-5226).** File with a rationale and no verdict (`fw inception start "<question>" --rationale "…"`); agent filings default to `EXPLORING`, meaning *not ready for decision*. While it reads EXPLORING, `fw task review`, `fw task review-batch` and `fw inception decide` refuse the inception, and the Watchtower page shows no decision buttons. When every IW question is disposed, audit and the handover report it as *ready for a recommendation*: you then replace `EXPLORING` with GO, NO-GO or DEFER plus a rationale, and only then hand it off. Lifecycle: `050-Inceptions.md` §Recommendation.
3. **Do not write build artifacts** (production code, full apps) before `fw inception decide T-XXX go`
4. **The commit-msg hook enforces this** — after 2 exploration commits, further commits are blocked until a decision is recorded
5. After a GO decision, **create separate build tasks** for implementation — do not continue building under the inception task ID
6. **Research artifact first (C-001)** — When starting inception work, first file at least one question (`- **IW-1: …**`) under the task's `## Open Questions`: the T-2194 gate blocks every write outside `.tasks/`, `.context/`, `.claude/` and `.git/`, the artifact included, until one exists (T-4272). Then create `docs/reports/T-XXX-*.md` BEFORE conducting research. Update the file incrementally as dialogue produces findings. Commit after each dialogue segment. The thinking trail IS the artifact — conversations are ephemeral, files are permanent. (Origin: T-194 — 7 existing controls for research persistence all failed because none enforced capture at the point research happens.)
7. **Dialogue log (C-001 extension)** — For phases involving human dialogue, include a `## Dialogue Log` section in the research artifact. Record: questions the human posed, answers given, course corrections ("we are not doing X, we are doing Y"), and the outcome/decision that resulted. Structured findings capture WHAT was decided; the dialogue log captures WHY and HOW the reasoning evolved. (Origin: T-194 experiment — 95% of findings captured but conversational reasoning only captured when explicitly logged in Phase 2a.)
8. **Exploratory Conversation Guard (C-002)** — If a substantive conversation on an untracked topic reaches 3+ exchanges without an active task, STOP and:
   1. Create an inception task for the topic
   2. Invoke `/capture` to save the prior dialogue to disk
   3. Continue the conversation under the new task
   Trigger: 3 substantive exchanges (exclude greetings, one-word replies, status checks). Enforcement: agent self-governs; no hook coverage (G-005).

### Web App Startup
When building a web application:
1. **Check port availability** before starting (`ss -tlnp | grep :PORT`)
2. **Start the app** and report the URL to the user
3. **Report access options** — localhost, LAN IP (for other devices), internet (if applicable)
4. Never leave a built web app unstarted without informing the user

### Constraint Discovery
For tasks involving hardware APIs (microphone, camera, GPS, Bluetooth):
1. **Research platform constraints first** before building (e.g., getUserMedia requires HTTPS or localhost)
2. **List constraints in the exploration plan** before writing code
3. **Test the API access path** in a minimal spike before building the full app

### Agent/Human AC Split (T-193)
Tasks may have `### Agent` and `### Human` sections under `## Acceptance Criteria`:
- **Agent ACs:** Criteria the agent can verify (code, tests, commands). P-010 gates on these.
- **Human ACs:** Criteria requiring human verification (UI behavior, subjective quality). Not blocking.
- **NEVER check a `### Human` AC.** Only the human may verify and check these boxes.
  Enforced by `check-human-ac-tick` (T-1731, T-3695): Write/Edit is diffed, and a **Bash** write to `.tasks/**` (`sed -i`, `perl -i`, `tee`, a redirect, `cp`/`mv`/`dd`, `python3 -c`, ...) is refused outright under agent control — use the Edit tool. It is a text gate: a script file or a path built at run time is not inspected (same boundary as Tier 0, T-2742), so `fw audit` also FAILs on any committed Human tick without Watchtower/operator provenance (`lib/human_ac_ticks.py`).
- When agent ACs pass but human ACs remain unchecked, the task enters **partial-complete**: stays in `active/` with `owner: human`.
- The human finalizes by checking their ACs and running `fw task update T-XXX --status work-completed`.

### AC Classification Guidance (T-954)

When writing acceptance criteria, use this risk matrix to decide Human vs Agent:

**Make it a Human AC if ANY apply:**
1. **Strategic authority** — go/no-go decisions, architecture choices, priority calls
2. **Subjective judgment** — quality, tone, UX feel, "is this good enough?"
3. **Irreversible external action** — publishing, deploying to production, sending communications
4. **Cross-project blast radius** — changes affecting multiple consumer projects or external users
5. **Touches a rendering surface** — `web/templates/`, `web/static/` (CSS/JS), `web/blueprints/`, `web/shared.py`, `web/app.py`. Visual layout/typography/spacing cannot be settled by curl/grep; the render-surface gate (T-1766, P-013) refuses `--status work-completed` on a render-touching build task without at least one `[REVIEW]` Human AC. Bypass: `--skip-render-review "rationale"` (logged Tier-2). Origin: T-1763/T-1764/T-1765 — three render fixes shipped with zero Human ACs.
6. **Subject of the judgment is human experience** — the AC's question is asked *about* the operator's perception (does the layout read clean for the human, does the docs section flow right for the operator, does the handover URL make sense to someone reading it cold). If the AC's audience is agents (stderr prose targeted at agents, internal CLI output read by agents, framework gate wording that agents trip and re-read) — route to `### Agent` (self-eval) instead, regardless of how subjective the judgment sounds. Test: read the AC's wording and ask "who is the answer for?" If "the operator" — Human AC. If "the agent that trips this gate" / "the agent that reads this output" — Agent AC. Origin: T-2143 RCA (T-2139's V1 keystone gate-message recursed 4 rounds because tone-of-stderr was routed `[REVIEW]` even though the audience was agents, not the operator).

**Make it an Agent AC (with verification command) if ALL apply:**
1. **Deterministic outcome** — binary pass/fail with clear expected result
2. **Reversible** — can be undone if wrong (git revert, config change)
3. **Internal scope** — affects only development tooling, not external users
4. **Mechanical execution** — no judgment needed, just "run X, check Y"

**When in doubt, make it Human** — false negatives (missing a broken thing) are worse than false positives (asking the human unnecessarily).

**Getting it wrong at author time is now recoverable (D-626, T-3445).** The bias above is the right one to hold while writing, and it will over-route: a criterion whose Expected clause is a shell check does not become the operator's problem just because you filed it under `### Human`. `fw task delegate T-XXX --dry-run` names the class of every open Human criterion on a task and who closes it; reviewer-judged ones close through `fw reviewer judge T-XXX` and a recorded green verdict (T-4916: nothing is converted any more). The classifier's carve-outs are the three risk classes — irreversible external action, tier-0-or-bypass, sovereignty fields — and they outrank every other class (render surfaces and inceptions included), so a grep-able Expected clause never delegates an irreversible act. The external-action carve-out covers secret- or external-account-bound acts only; an already-done act whose outcome is observable read-only goes to the reviewer as `act-outcome-observable` (T-5482), so do not ask the operator to confirm it. Deterministic, render, taste, unclassified and inception-decision criteria are judged by an independent agent reviewer, which may escalate (T-3557, T-3579/T-3580, T-4916). The routing-discipline ladder (T-1878 / T-1947 / T-2143 / T-2147) is still the author-time discipline; delegation is the after-the-fact remedy for the criteria it missed, not a licence to route carelessly.

**RUBBER-STAMP conversion rule:** If a Human AC has `[RUBBER-STAMP]` prefix and its Steps section contains only deterministic shell commands with clear expected output, it SHOULD be an Agent AC with verification commands in `## Verification` instead. The machine is more reliable than a human for pass/fail checks.

**Author-time default (T-1878):** When you are *writing* a Human AC and your Expected clause is grep-able / file-exists / structural (deterministic shell check), default to `[REVIEWER]` and move the AC to `### Agent` with the reviewer command in `## Verification`. Only keep `[REVIEW]` if verification genuinely needs human taste (tone, layout rhythm, blast-radius judgment). T-1878 found a 412:7 `[REVIEW]:[REVIEWER]` adoption gap and 13% mis-classification rate on partial-completes — the prefix existed, the author-time nudge didn't. T-1894 manually re-classed 4 such ACs across arc-grooming; T-1896 (the static-scan catch) closes the gap structurally for the next round. Reasoning: `docs/reports/T-1878-routing-default-bias.md`.

**Three Human-AC prefixes (T-1811):** The classification above is binary at the Agent/Human level, but Human ACs themselves have three sub-classes by who *can* verify them:

| Prefix | When to use | Verifier |
|--------|-------------|----------|
| `[RUBBER-STAMP]` | Mechanical step with deterministic shell-command verification | Shell (Tier 1/2/3) — convert to Agent AC + `## Verification` |
| `[REVIEWER]` | Pattern / wording / convention check that the static-scan reviewer agent handles (anti-pattern detection, block-message conformance, naming consistency) | `fw reviewer T-XXX` — convert to Agent AC + Verification command `bin/fw reviewer T-XXX 2>&1 \| grep -q "Overall:.*PASS"` |
| `[REVIEW]` | Genuine human judgment — quality, tone, UX feel, strategic call, blast-radius assessment | Human only |

**`[OPERATOR]` — only the operator closes it, in any language (T-4359, GitHub #102).** The risk carve-outs (tier-0, sovereignty, act-in-the-world) are recognised by English keywords, so a criterion written in another language falls through to an AI reviewer. Put `[OPERATOR]` at the start of the criterion (alone or beside another prefix, e.g. `[REVIEW] [OPERATOR] …`) and it is classed `operator-marked`, OPERATOR-ONLY, before any keyword test. Use it for irreversible or outward acts written in any language, and wherever you want the operator and nobody else to decide.

**Audience axis (T-2143):** `[REVIEW]` and `[REVIEWER]` both presume the **operator** is the verifier. If the AC subject is *agent* experience — the tone of stderr prose agents read, the wording of an internal CLI output, the rhythm of a framework gate message that agents trip and re-read — the audience is wrong for any Human prefix. Route to `### Agent` (self-eval) instead. Author-time test before reaching for a Human prefix: "If I read this AC as an operator I have never seen the system before, am I the one who can answer it?" If the answer requires having tripped an agent gate / read framework stderr / been mid-handoff — that's the agent's job, not the operator's. Origin: T-2143 RCA (T-2139's V1 keystone task recursed the same Human AC four rounds because the agent's single-axis routing heuristic — *is the answer subjective? → Human* — has no audience check; subjective + agent-audience routes wrong every time).

**REVIEWER conversion rule (T-1811):** If a Human AC has `[REVIEW]` prefix but its check would be satisfied by `fw reviewer T-XXX` returning PASS + needs_human=no, it SHOULD be re-classified as `[REVIEWER]` and converted to an Agent AC with the reviewer command in `## Verification`. The reviewer agent (T-1443) is a static-scan surface — pattern conformance, anti-pattern detection, block-message presence — that complements but does not replace `[REVIEW]` for taste/judgment calls.

**Test:** "Could a deterministic static scan of the task file (or referenced source) answer the AC's yes/no?" If yes → `[REVIEWER]`. If no → `[REVIEW]`.

**`[REVIEWER]` does not cover prose quality (T-1947, L-409):** The reviewer agent checks structural patterns only — it does not read prose for tone, clarity, or rhythm. If your AC asks "does this read clearly?" or "is the tone right?", use `[REVIEW]`, not `[REVIEWER]`. Otherwise the scanner skips your AC silently and still emits a verdict on the task's other ACs — which looks identical to success.

**Signal vocabulary** (any of these in the Expected clause means `[REVIEW]`, not `[REVIEWER]`): *reads clearly, tone, voice, rhythm, intuitive, feels right, cohesive, cleanly, unambiguous, actionable, layout reads clean.*

The detector `reviewer-prose-mismatch` (T-1947) flags `[REVIEWER]` ACs that contain this vocabulary and emits CONCERN at task close.

**Worked example (origin: T-1811):** The Human AC *"Confirm focus-drift block message is actionable"* on T-1730 was filed as `[REVIEW]`. The Reviewer agent's static scan (`fw reviewer T-1730`) returned CONCERN on `mock-only-integration` — a finding the AC text would never have caught. The AC should have been `[REVIEWER]` with `fw reviewer T-1730` in Verification, *plus* a separate `[REVIEW]` AC only if the wording's *feel* genuinely needed human judgment.

**Worked example — audience mismatch (origin: T-2143 / T-2139 round 4):** T-2139 (the V1 keystone blocking gate) recursed the same Human AC across 4 author rounds. Round 4 reached:

> `- [ ] [REVIEW] Block-message stderr reads cleanly to a tripping agent` (paraphrased)
>
> **Steps:** Trigger the gate. Read stderr. Verify wording reads clear, actionable, names the bypass mechanisms.
> **Expected:** stderr makes the agent unblock itself without operator help.

The agent reflexively reached for `[REVIEW]` because the question (*is the wording good?*) is subjective. The static-scan T-1947 prose-mismatch detector would have agreed — its job is to push prose-tone questions *toward* `[REVIEW]`. But the **audience disqualifies any Human prefix at all** — the operator has no operational context for what reading framework stderr feels like mid-handoff. The correct routing was `### Agent` (agent self-eval against the prose) — *not* any Human prefix. The fix (T-2143 leg A) deleted the AC entirely, since the gate's effectiveness is verifiable by integration test, not by reading stderr.

**Routing-discipline ladder (T-2143):** Four rules now compose into the author-time discipline:
- **T-1878** — default-bias for grep-able Expected → `[REVIEWER]` not `[REVIEW]`
- **T-1947** — prose vocabulary in Expected (*reads clearly, tone, voice, rhythm*) → `[REVIEW]` not `[REVIEWER]`
- **T-2143 (this rule)** — agent-audience subject → `### Agent` not any Human prefix
- **T-2147** — reviewer detector flags `[REVIEW]`/`[REVIEWER]` ACs whose subject is agent experience

Read together: T-1878 routes *between* Human prefixes by check-shape; T-1947 routes *between* `[REVIEW]` and `[REVIEWER]` by Expected vocabulary; T-2143 routes *out of* Human prefixes entirely when the audience is agents; T-2147 catches author-time misses. The first three are author-time; T-2147 is reviewer-time backstop.

**Reviewer auto-tick (v1.5, T-1985; narrowed by T-4778):** `[REVIEWER]`-prefixed Agent ACs are automatically ticked by the reviewer scanner only when every evidence condition holds: (1) overall verdict PASS, (2) the verdict's `needs_human` is false — any escalation or declared risk blocks every tick, (3) zero per-AC findings for that AC's index, (4) AC is currently unticked, (5) no active suppress override targets that AC index, (6) `[REVIEWER]` prefix present, and (7) **positive evidence**: the AC names a catalogue check this scan actually ran (a pattern id in `SCANNED_PATTERN_IDS`, e.g. "no findings on `tautology`") and the scan raised no finding, kept or suppressed, for it. An empty findings list alone is never evidence — it means no anti-pattern matched, not that the criterion holds (origin: 010-termlink reverted 14 of 18 ticks on acts in the world, taste criteria, and a destructive criterion the same scan flagged `needs_human`). The scanner runs no shell, so a criterion whose check is a command, an observation or a judgement is left unticked with "route to fw reviewer judge" (the verdict-ledger path). Every `[REVIEWER]` decision — ticked or not, with its reason — is listed under **Auto-tick decisions** in the `## Reviewer Verdict` block. The tick and verdict block are written in a single atomic `os.replace` pass. **Sovereignty rail:** every auto-tick writes a digest-keyed entry `auto_tick:<task_id>:<ac_index>:<digest>` to `.context/working/feedback-stream.yaml`. If a human manually un-ticks the AC (changes `[x]` back to `[ ]`), the feedback-stream entry blocks re-ticking — the reviewer will NOT re-tick it unless the AC text itself changes (new digest = fresh consent). Note: wildcard pattern overrides (`ac_index=None`) suppress findings for a pattern but do NOT block auto-tick of unrelated ACs. Auto-tick only runs on `active/` tasks; `completed/` files are never mutated.

**Verification tiers for Agent ACs:**
- **Tier 1 (programmatic):** Shell commands, curl, grep, file checks — for deterministic, reversible checks
- **Tier 2 (TermLink E2E):** Spawn process, inject commands, check output — for integration/CLI workflows
- **Tier 3 (Playwright):** Browser automation via `tests/playwright/` — for interactive UI verification. Run with `fw test playwright`.

**UI AC split:** When verifying UI features, split into two criteria:
- Agent AC for functional check: "page returns HTTP 200 and contains key element" (Tier 1)
- Human AC only if aesthetic judgment is genuinely needed: "layout is clean and intuitive" (`[REVIEW]`)

**Playwright test generation rule (T-971):** When writing an Agent AC for a UI feature (Tier 3), also write or update a Playwright test in `tests/playwright/`. The AC verifies the feature once; the test guards it forever. Pattern:

| AC pattern | Test pattern |
|------------|-------------|
| `curl -sf URL` → 200 | `page.goto(url)` + `assert resp.status == 200` |
| `curl URL \| grep -q "X"` | `page.goto(url)` + `assert "X" in page.content()` |
| "page shows element X" | `expect(page.locator("X")).to_be_visible()` |
| "click X, verify Y appears" | `page.click("X")` + `expect(page.locator("Y")).to_be_visible()` |
| `[RUBBER-STAMP]` with deterministic steps | Convert to Agent AC + Playwright test |
| `[REVIEWER]` with reviewer-verifiable pattern | Convert to Agent AC + `fw reviewer T-XXX` in Verification |
| `[REVIEW]` with subjective judgment | Keep as Human AC (not automatable) |

### Human AC Format Requirements (T-325)
When writing `### Human` acceptance criteria, each criterion MUST include:
- **Steps:** block with numbered, copy-pasteable instructions (no placeholders the human must figure out)
- **Expected:** what success looks like (exact text, status code, or observable outcome)
- **If not:** diagnostic steps or fallback action

Optionally prefix the criterion with a confidence marker:
- `[RUBBER-STAMP]` — mechanical action, no judgment needed (publish, deploy, click) — convert to Agent AC + `## Verification`
- `[REVIEWER]` — static-scan-verifiable (pattern / wording / convention) — convert to Agent AC + `bin/fw reviewer T-XXX` in `## Verification` (T-1811, T-1878)
- `[REVIEW]` — genuine human judgment required (tone, UX, architecture decisions, blast-radius)

**Example:** `- [ ] [REVIEW] Voice/tone matches writing style` with **Steps:** (read N paragraphs, compare to reference, check anti-patterns), **Expected:** (reads like peer discussion, not product pitch), **If not:** (note paragraphs for revision).

**Prerequisite awareness (T-358):** Steps must start from the human's actual environment, not the agent's dev context. If the feature requires deployment, upgrade, or setup before testing (e.g., `brew upgrade fw`, restart a service, push config), include those steps first. Ask: "What must the human do before step 1 is possible?" If the answer isn't "nothing," add prerequisite steps.

**Full-path commands (T-609, T-1257):** Every command in Steps MUST be copy-pasteable from any directory. Include `cd /path/to/project &&` prefix. Use the project's `fw` path per T-5302: `bin/fw` in the framework repo, `.agentic-framework/bin/fw` in consumer projects, never bare `fw` (the builder `_emit_user_command` / `_fw_cmd` in `lib/fw-command.sh` produces exactly this line). Chain multiple commands with `&&` on one line — never assume the human will paste lines separately. See §Copy-Pasteable Commands.

**Page links are literal full URLs — `$(bin/fw watchtower url)` is for machines (T-4624, G-123):** `$(bin/fw watchtower url)` belongs only in `## Verification`, where the gate runs it. In `### Human` Steps/Expected/If-not and in `## Recommendation` the operator clicks what you write, so every page reference is a literal `http(s)://` URL. Run `bin/fw watchtower url` once yourself and paste the result (e.g. `http://192.168.10.107:3000/review/T-4607`). Never write a `$(…)` expression, a bare `/route`, or "URL from `bin/fw watchtower url`". `lib/review_link_validator.py` enforces this as an allowlist at task-file Write/Edit (hook `check-review-links`), at the partial-complete transition and at `fw task review`. Bypass, operator only: `FW_ALLOW_REVIEW_LINK_HOMEWORK=1`, logged Tier-2.

If a human AC cannot be made specific (e.g., "code quality is acceptable"), replace it with a measurable proxy or remove it. Vague ACs that nobody acts on are worse than no AC.

**Rendered-content guarantees (T-1575):** the framework's Markdown renderer (`web/blueprints/tasks.py:_render_md_inline` / `_render_md_block`, `web/shared.py:render_markdown_safe`) emits clickable anchors for *every* URL — bare, in `[md](url)` syntax, OR wrapped in `\`backticks\``. Rule: **any URL appearing in rendered task content (AC Steps, Expected, If-not, Recommendation, Rationale, Evidence) is clickable, regardless of how the agent wrote it.** This is the rendering contract — agent need not remember to avoid backticks around URLs. Pinned by `tests/unit/test_extract_recommendation.py:test_render_markdown_safe_makes_backticked_urls_clickable`. Same guarantee applies to bare `T-NNNN` references → `/tasks/T-NNNN`.

### Verification Before Completion
Before setting any task to `work-completed`:
1. Run all commands in the task's `## Verification` section
2. Check every `### Agent` acceptance criterion checkbox (or all ACs if no split headers)
3. If tests exist for the changed code, run them
4. Report results to user with pass/fail evidence
5. Do NOT call `fw task update --status work-completed` until all agent ACs pass
6. The verification gate (P-011) enforces this structurally — this rule makes you check BEFORE hitting the gate

**Progressive AC ticking (T-1831 C-4):** Tick each Agent AC checkbox `- [ ]` → `- [x]` **as soon as the corresponding content/work is in place**, NOT after-the-fact when the gate fires. The completion gate (P-010) and the inception-decide preflight count `[x]` markers — they cannot read body content. Writing the RCA/candidates/recommendation in the body does NOT tick the boxes; you have to do it explicitly. After-the-fact ticking (only after the gate refuses) is the exact pattern the gate exists to prevent — and the user has caught it. Treat each AC as a milestone: when you complete the work for AC #N, your very next edit ticks that box. Origin: S-2026-0514 errors 1-3 in fw-upgrade-incident-2026-05-14 cluster — same antifragility class as T-1828 (gate measures proxy that diverged from reality).

### Consumer-Facing Command Hygiene (T-1633, T-1635)

Any change to `fw upgrade`, `fw vendor`, or `fw init` (the three consumer-facing setup commands) MUST keep `tests/unit/upgrade_fresh_machine_simulation.bats` green. The simulation builds a synthetic consumer (vendored `.agentic-framework/` + `file://` upstream) and runs the consumer's vendored fw under `env -i` with minimal PATH — catching the class where a command silently depends on the framework developer's local filesystem layout.

**Why this rule exists:** T-1633 origin — `fw upgrade` worked on the framework developer's `/opt/999-Agentic-Engineering-Framework` but crashed on every consumer in the wild because path knowledge was implicitly hard-coded. Every consumer-facing flow must run from a clean environment with no developer artifacts; the bats simulation is the cheapest enforcement (no docker dependency, runs in any CI/dev environment). A docker-container variant remains a release-gate follow-up for higher-confidence "true fresh machine" coverage.

### Hook Bypass Contract Parity (T-1890, L-399)

When a PreToolUse hook introduces a bypass contract — e.g. "append `--switch-focus`" or "prefix `FW_X=1`" — the downstream consumers of **every command pattern the hook gates** must honour that contract. A hook that recommends a flag whose downstream parser rejects it as "Unknown option" is a silent governance failure: the agent's workaround (direct-invoke, env-strip, or a different command shape) escapes the regex and bypasses the gate with no audit trail.

**Authoring rule** — when adding a bypass mechanism to a hook:

1. **Identify every command pattern the hook gates.** Each pattern routes to a different downstream consumer (a fw sub-script, an external tool like `git`, etc.).
2. **For each consumer under our control** (fw sub-scripts), add a silent no-op branch that consumes the flag without rejection.
3. **For consumers NOT under our control** (`git commit`, third-party CLIs) — flags fundamentally cannot work, because the external parser rejects unknown options. Use an **env-var prefix** mechanism (`FW_X=1 <command>`) which is invisible to downstream parsers.
4. **Ship both mechanisms when the hook gates a mix of internal + external patterns** (the focus-drift gate is the canonical case: fw commands work with the flag, `git commit` only with the env var).
5. **Pin the contract with an end-to-end bats test** that exercises hook-allow → consumer-accepts → log-entry-written, **per mechanism, per gated pattern**. Unit-testing the hook in isolation is not sufficient; the bug lives at the join, not in either side alone.
6. **Block message must name every mechanism** with one-line guidance on when to pick which, so the agent doesn't fall back to a workaround.

**Why this rule exists:** T-1890 origin — T-1730 shipped the `--switch-focus` bypass contract for the focus-drift gate, but `update-task.sh`, `lib/{learning,pattern,decision}.sh`, and `git commit` all rejected the flag. The agent worked around via direct-invoke `bash agents/task-create/update-task.sh` — a path the hook's regex didn't match. Result: the gate was silently circumvented for ~3 weeks across multiple sessions, with the bypass log showing entries for command lines that never actually completed (the flag-rejection happened *after* the hook logged). Producer/consumer split: the contract shipped on one side only. See L-399 for the broader class.

**The test:** when adding a bypass mechanism, ask: "Can I reach the post-mechanism path *end-to-end* in a real session?" If the answer is "only after I patch four other files and add the env-var fallback", do all of that in the same task. If you can't ship end-to-end in one commit, the contract is incomplete.

### Presenting Work for Human Review (T-679)
When agent ACs are complete and human ACs remain:

1. **Write your recommendation into the task file** — Add a `## Recommendation` section (Watchtower reads this) with:
   - **Recommendation:** GO / NO-GO / DEFER
   - **Rationale:** Why (cite evidence: what was fixed, what was proven, what remains)
   - **Evidence:** Bullet list of concrete proof (test results, file paths, metrics)
   You are the advisory. The human is the decision-maker. Never present a blank decision for them to fill in — always tell them what you recommend and why.
   For an inception, this is the step that replaces `EXPLORING` (T-5226): write the verdict only after every IW question is disposed. An inception still at `EXPLORING` cannot be handed off.

2. **Present via the standardized review command:**
   ```bash
   fw task review T-XXX
   ```
   This emits the Watchtower URL, QR code, and links to research artifacts. **NEVER** give raw CLI commands (`fw inception decide`, `fw task update --status work-completed --force`) for human approvals.

**DEFER is for evidence gaps, NOT for confidence gaps (T-2144, T-2145, T-2146):** DEFER is a verdict, not "still exploring": while IW questions are open the recommendation reads `EXPLORING` (T-5226). Use `DEFER` only when you genuinely don't yet have evidence to recommend GO or NO-GO — e.g. a spike is needed, a dependency is unresolved, an external party must respond. Do **NOT** use DEFER as a hedge when your research artifact is already complete (5-Whys done, candidates analysed, dialogue logged). If you have walked the evidence and still don't want to commit, that's a **confidence-calibration failure, not a knowledge gap** — recommend `GO` or `NO-GO` with the rationale you actually have. The operator needs your advisory weight, not a placeholder. **Reviewer-time backstop:** `lib/reviewer/static_scan.py` detector `defer-as-hedge` (T-2145) fires CONCERN on inception tasks where `Recommendation: DEFER` co-occurs with ≥2 evidence indicators (5-Whys, Dialogue Log, candidate matrix) and a substantive rationale (>300 chars). At-write-time, ask yourself: *if a peer reviewer walked the artifact, would they agree the evidence is incomplete?* If not, DEFER is wrong.

**Worked example (origin: T-2143, RCA in T-2144):** T-2143 was filed with `Recommendation: DEFER` on the meta-RCA of routing failure. The artifact contained a complete 5-Whys, a multi-round dialogue log, and a candidate matrix with effort estimates. Operator pushed back with one question: *"why do you reccomed defer ??"* — direct hit. The agent had the evidence to recommend `GO — Candidate D`; DEFER was a hedge against confidence-calibration in the thread, not a knowledge gap. Self-correction: T-2143 was re-filed `GO — Candidate D` with explicit reframe note; T-2144 RCA captured the class; T-2145 shipped the static-scan rail; this paragraph is the author-time teach.

**Why this rule exists:** The agent defaults to (a) pasting CLI commands instead of using Watchtower, and (b) leaving the rationale blank for the human to figure out. Both were corrected 3 times in the same session (T-679). The agent has all the evidence — the human needs a recommendation to confirm or override, not a blank form. T-2144 added a third failure mode: filing a recommendation that *looks* like a decision (DEFER) but reads as a placeholder once the operator opens the artifact.

**Pending lists come from live state (T-4095):** any list of things waiting on the operator ("waiting on you", session-end queues) is the verbatim output of `bin/fw operator pending` run just before sending — never composed from memory of earlier asks. Decided inceptions are excluded by construction, and `fw task review`/`review-batch` print `already decided: …` instead of a decide link. Origin: T-4023 re-asked 25 minutes after its recorded GO.

**Structural enforcement (T-1259, T-1260):** `lib/inception.sh do_inception_decide` refuses when `$CLAUDECODE=1` and points agents at `fw task review T-XXX`. Override flag `--i-am-human` exists for script/test contexts; `--from-watchtower` is the Flask-backend exemption.

**Recommendation-completeness gate (T-2204, all 4 producer legs + consumer + cron):** When an agent files a task with `workflow_type: inception` under `$CLAUDECODE=1`, the framework refuses the filing unless `--rationale "..."` is supplied. The recommendation defaults to `EXPLORING` (not ready for decision, T-5226); `--recommendation EXPLORING|GO|NO-GO|DEFER` sets it explicitly, and the operator's own filings (`--i-am-human`) may give a verdict. Every leg accepts `EXPLORING` as a filled recommendation. The gate fires at **every plausible filing path** plus the handoff verb, and a cron backstop catches anything that slips past:

| Leg | Surface | Origin | Bypass |
|-----|---------|--------|--------|
| Producer 1 | `fw inception start` | T-1715/T-1716 (`do_inception_start`) | `--i-am-human` / `FW_ALLOW_EMPTY_RECOMMENDATION=1` |
| Producer 2 | `fw work-on --type inception` | Routes through `do_inception_start` | (same as Producer 1) |
| Producer 3 | `fw task create --type inception` | T-2207 (`create-task.sh` CLI) | `--i-am-human` / `FW_ALLOW_EMPTY_RECOMMENDATION=1` / `FW_INCEPTION_PRE_GATED=1` (silent internal trusted-caller signal from `do_inception_start`) |
| Producer 4 | Direct Write/Edit on `.tasks/active/T-*.md` | T-2205 (PreToolUse hook `check-inception-recommendation`) | `FW_ALLOW_EMPTY_RECOMMENDATION=1` (env-only — Write tool has no flag surface) |
| Consumer | `fw task review` / `fw task review-batch` (emit) | T-2206 (`emit_review` / `emit_review_batch` BLOCK); T-5226 also refuses an `EXPLORING` inception, as does `fw inception decide` | `FW_ALLOW_EMPTY_RECOMMENDATION=1` (empty block only; `EXPLORING` has no bypass — write the verdict) |
| Backstop | Hourly cron `inception-retrofit-rec-hourly` | T-2208 (calls `fw inception retrofit-recommendations --apply`) | n/a — preventive sweep, idempotent on clean state |

The unified bypass-env name `FW_ALLOW_EMPTY_RECOMMENDATION=1` per L-399 / T-1890 producer/consumer parity discipline; each agent-initiated bypass writes a Tier-2 entry to `.context/working/.gate-bypass-log.yaml`. The trusted-caller signal `FW_INCEPTION_PRE_GATED=1` is silent (not logged) — it routes between `do_inception_start` and `create-task.sh` without double-firing the gate. The cron entry sweeps every hour at minute :19 and injects `EXPLORING` stubs (T-5226) into any active inception with an empty / template-only `## Recommendation` block — catching the three paths the producer gates cannot reach (direct YAML writes, post-hoc `fw task update --workflow-type inception` flips, the window before the operator wires T-2205's hook into `.claude/settings.json`).

**Two decision classes, one CLI verb (T-2141):** `fw task review` looks like one handoff but is two structurally distinct decisions. **Inception go/no-go** decides whether a `workflow_type: inception` task should produce build slices — recorded via `fw inception decide` (agent-blocked under `$CLAUDECODE=1`, see Structural enforcement below); the human GOes/NO-GOes/DEFERs the candidate. **Partial-complete review** decides whether a build task's unchecked `### Human` ACs are satisfied — recorded by the human ticking the box(es) and running `fw task update --status work-completed`. The two classes route to different Watchtower pages (`/inception/<id>` vs `/review/<id>`), produce different audit records, and answer different operator questions. Conflating them in chat handoffs ("review T-2143's inception decision at /review/T-2143") was the T-2125 origin slip.

**Per-class URL mapping (T-2125, T-2129):** `fw task review` emits a *class-correct* URL — `/inception/<id>` for inceptions, `/review/<id>` for partial-complete task reviews, etc. When listing handoffs in chat, **never synthesise the handoff URL from memory** — run `fw task review T-XXX` and quote the URL it emits, verbatim. The table below is for awareness; the CLI is the source of truth.

| Decision class | Correct URL |
|----------------|-------------|
| Inception go/no-go | `/inception/<id>` (or `/approvals` for the queue view) |
| Task partial-complete (Human ACs) | `/review/<id>` |
| Tier-0 approval | `/approvals` |
| Arc close | `/arcs/<slug>/close` |

**Why this rule exists (T-2125 origin):** the agent typed `/review/T-XXX` for four consecutive inception handoffs in one chat, because the four prior memories ([[feedback_use_fw_task_review]], [[feedback_human_review_links]], [[feedback_review_concrete_links]], [[feedback_post_grill_governance]]) all said "use `fw task review`" without disambiguating that the *URL it emits* is class-dependent. The user feedback was unambiguous: *"inception decisions are not in review, they should be in approval properly filed."* The fix has three legs — render-side 302 forgiveness (build slice A, separate task), this codification (slice B, T-2129), and re-issuing the backlog with class-correct URLs (slice D, done in T-2125 narrative).

**Multi-task chat handoffs — use `fw task review-batch` (T-2182, T-2181):** When summarising 2+ tasks for [REVIEW] in chat (session-end queues, mid-thread handoffs, post-grill governance closure tables), **paste the verbatim output of `fw task review-batch T-A T-B T-C …`** rather than hand-typing the table. The batch helper emits a class-correct markdown table:

```
| Task | Workflow | Link |
|------|----------|------|
| T-A  | build | http://<host>/review/T-A |
| T-B  | inception | http://<host>/inception/T-B |
```

Reading from the same task-file source of truth as the single-task `fw task review T-XXX` form, so the per-task URL routing is identical (inception → `/inception/<id>`, build/refactor/test → `/review/<id>`). **Never hand-type a `| Task | Link |` table** — the 2026-06-02 chat-output regression class (T-2181 RCA) was bare `/review/T-XXX` paths in hand-typed session-summary tables, despite three sibling memories forbidding it. Brevity in the summary slot is the regression slot; the helper output IS the structural counter — quote it verbatim. Single-task handoffs continue to use `fw task review T-XXX` (unchanged).

### Hypothesis-Driven Debugging
When encountering errors or unexpected behavior:
1. **State the symptom** in one sentence
2. **Form one hypothesis** for the root cause
3. **Design one test** to prove or disprove it (a command, a log check, a code read)
4. Run the test and report the result
5. If disproved, form the next hypothesis — max **3 hypotheses** before escalating to user
6. Never shotgun-debug (trying random fixes without understanding the cause)
7. After resolution, record the pattern: `fw healing resolve T-XXX --mitigation "what fixed it"`

### Bug-Fix Learning Checkpoint
When fixing a bug discovered through real-world usage (user testing, production incident, cross-platform failure):
1. **Classify the bug** — Is this a new failure class, or a repeat of a known pattern?
2. **Check learnings.yaml** — Does a learning already exist for this class?
3. If new class: `fw context add-learning "description" --task T-XXX --source P-001`
4. If systemic (same class hit 2+ times): register in `concerns.yaml`, consider tooling fix (Level C/D)

**Trigger:** Any fix cycle addressing a bug found by someone other than the agent (user report, CI failure, production monitoring, cross-platform testing).

**Not triggered by:** Fixes for bugs found during development (pre-commit). Those are normal development, not field discoveries.

**The test:** "If another agent encounters this same class of bug in 6 months, would a learning entry help them fix it faster?" If yes, capture it now.

**Evidence:** 72% of bugfix tasks (31/43) produced zero learnings. T-030 (portability fix) and T-344 (same class, 23 days later) had no learning connecting them. See G-016.

### Post-Fix Root Cause Escalation (G-019)
After fixing any problem discovered by the human (not found during development):
1. **Fix the symptom** — make it work (Level A/B/C)
2. **Ask: "Why did the framework allow this?"** — not "why did the code break" but "what structural omission let this go undetected?"
3. **If the framework was blind for >7 days:** register a gap in `concerns.yaml` — even if it's a single incident, sustained blindness reveals a systemic flaw
4. **Do not close the gap until prevention exists** — mitigation (cleaned up the mess) is not prevention (can't happen again). Ask: "Did I fix the symptom, or did I fix the reason the framework couldn't detect it?"
5. **The human test:** If you're about to close a gap or complete a fix, and you can't explain what structural change prevents recurrence, the gap is not closed.

**Trigger:** Human corrects the agent's escalation level, or agent discovers a problem that existed undetected for >7 days.

**Evidence:** G-018 required 3 human corrections to escalate from symptom (handover TODOs) to root cause (no guard against silent quality decay). See G-019.

**Structural enforcement (T-1550):** Bug-class tasks (workflow_type ∉ {inception, specification, design} AND tag/title matches bug/fix/error/regression/etc.) cannot reach `--status work-completed` without a substantive `## RCA` section. `--skip-rca` bypasses with logged Tier-2 entry. Origin: T-1549 spike showed 99% of bug-class tasks (315/317) shipped without RCA capture — this rule was advisory text for months while the template never asked.

### Arc Completion Discipline (G-062)

Enforced structurally. `fw arc create` requires `--headline-mechanic "<who> <does what> <observes what user-visible result>"` and rejects substrate-only phrasing. `fw arc close` requires `--demo <path|url|none>` — a wire-level artefact (meta.json, stream-json, screencast, live URL) traceable to the arc, or `none` with a `--justification` logged to `.context/audits/arc-bypass.jsonl`. The gates fire before any closure narrative; substrate-vs-deliverable conflation cannot bypass them.

**Trigger:** any time you are about to write `## Recommendation` on an arc-parent task or run `fw arc close`. The mandatory question is whether the captured `--demo` artefact shows the `headline_mechanic` firing — not whether substrate / tests / AC checkboxes ship. The phrases "forward work, not a closure blocker" and "substrate is in place" are §ACD violations in plain text.

**Default-to-OPEN:** if ≥2 human pushbacks on the same arc have not been resolved by a captured headline-mechanic instance, the arc is OPEN regardless of new evidence filed since. The pattern is the signal. **Gated structurally (T-1671):** `fw arc close` refuses under `$CLAUDECODE=1`; closure belongs to the human via `fw task review <anchor>` + Watchtower (overrides: `--i-am-human`, `--from-watchtower`).

**Evidence:** T-1626, T-1633, T-1641 (origin); T-1667 (3rd-incident RCA → demo+headline-mechanic gates); T-1670 (4th-incident agent auto-close → T-1671 closure-decision gate).

**Spec-conformance register gate (T-3691):** Arc design docs may carry a requirement register (YAML `register:` block with {id, text, owner_task, status}). Build tasks on that arc cannot close while deferring a spec requirement without naming an EXISTING owner task — structural prevention for the sidecar pattern where 7 requirements were deferred with no owner. Override via `--skip-register-requirements "rationale"` (logged Tier-2).

### Arc Action Handoffs — surface URLs, not CLI (T-2347)

When surfacing an arc-mutating action to the operator — `fw arc close`, `fw arc approve-driver`, `fw arc abandon`, `fw arc set-scoped-weight`, `fw arc remove-driver` — paste the **Watchtower URL**, not the CLI command. The same rule that T-679 establishes for task review (`fw task review T-XXX` → URL) extends to arc actions because every arc-mutating verb has a Watchtower endpoint that wraps it (`web/blueprints/arcs.py:919-1322`).

| Action | Watchtower surface | Underlying verb (CLI is fallback) |
|--------|--------------------|-----------------------------------|
| Close arc | `/arcs/<slug>/close` (form + §ACD prompt + demo modes) | `fw arc close <slug> --demo <…> --from-watchtower` |
| Review proposed driver (no human needed) | Verdict column on `/arcs/<slug>` | `fw arc review-driver <slug> "<name>" [--all] [--dry-run]` (T-3429) |
| Approve proposed driver | Button on `/arcs/<slug>` (proposed_scoped_drivers table) | `fw arc approve-driver <slug> "<name>" --weight N` — **default path, reviewer-gated, no flag** (T-3429) |
| Approve `--none` | Form on `/arcs/<slug>` | `fw arc approve-driver <slug> --none --justification "…" --from-watchtower` |
| Add ad-hoc driver | Form on `/arcs/<slug>` | `fw arc approve-driver <slug> "<name>" --weight N --rationale "…" --scoring-file <path>` — reviewer-gated; the Watchtower form still posts `--from-watchtower` (an ad-hoc driver has no proposal to carry a `scoring:` spec, so give it one with `--scoring-file` or use the override) |
| Remove scoped driver | Button on `/arcs/<slug>` | `fw arc remove-driver <slug> "<name>" --rationale "…" --from-watchtower` |
| Adjust scoped weight | Slider on `/arcs/<slug>` | `fw arc set-scoped-weight <slug> "<name>" <N> --from-watchtower` |

**The rule:** when handing off an arc action, the **primary** affordance is the URL (`{watchtower_url}/arcs/<slug>` or `{watchtower_url}/arcs/<slug>/close`). The CLI block is the **fallback**, only for headless / no-Watchtower contexts (cron, SSH, scripted), and only when explicitly asked. CLI handoffs in chat re-introduce the `--from-watchtower` vs `--i-am-human` complexity the Watchtower path was built to absorb.

**Discovery surfaces (operator-side, no CLI needed):**
- `/arcs` → list of in-progress arcs with completion-ratio badges
- `/arcs/<slug>` → arc detail with proposed-driver approve buttons + (when ≥80% complete with anchor Recommendation) close button (T-2347a slice)
- `/approvals` → "Arc Closure" section auto-surfaces close-ready arcs (T-2347b slice closes the constituent-count parity gap)

**Why this rule exists (T-2347 origin, 2026-06-12):** the agent surfaced CLI for both arc-011 approve-driver and arc-006 close in one session despite the Watchtower buttons + close form existing (`web/blueprints/arcs.py:1253`). Operator pushed back: *"why can this not be done through teh watchtower"*. The class is sibling to T-679 but distinct in scope — task review URLs were memorised; arc action URLs were not. RCA at `docs/reports/T-2347-arc-closure-ux-rca.md` (5-Whys, three defects A/B/C).

### Arc-Scoped Driver Suggestion Workflow (T-1925, arc-006)

When a new arc is created (via `fw arc create` or `fw work-on` of an arc anchor task), the primary agent runs this 5-step workflow **after the arc's anchor-task body is filled** but **before any driver is approved**. The goal is to surface arc-specific drivers that would distinguish the arc from the global D1-D4 directives. **Addition is the default; the external value-driver reviewer holds quality, not the operator** (T-3429, D-586 — this supersedes the "approval stays with the human (M6, D8)" rule this section carried from T-1926). The human still owns the *negative* ruling (`--none`) and the override.

**Steps (D5 — timing matters):**

1. **Read the arc anchor-task body in full** (Problem Statement, Scope Fence, Risks, Decisions). Do **not** propose drivers from the arc name alone.
2. **List 2-3 candidate drivers**, each with a one-line rationale of what the driver distinguishes that the four constitutional directives (D1-D4) do not, **and a `scoring:` spec for each** (T-3428 schema; check it with `fw bvp driver --validate-scoring <file>`). If you cannot articulate the distinction in one line, the candidate is not worth proposing; if you cannot write a scoring spec for it, the reviewer will refuse it at step 4 and you have lost nothing by finding out now.
3. **Write the candidates to `proposed_scoped_drivers:` in the arc YAML** (each as `{name, rationale, source: agent, ts}`, plus a `scoring:` block or `scoring_file:` — see step 4). This is a *proposal*, not an assignment — `scoped_drivers:` only mutates via `fw arc approve-driver`.
4. **Run `fw arc approve-driver <arc-id> --all-reviewed`.** This is the default next step (T-3429, D-586 — operator ruling 2026-09-22: *"per default just create them and add them; if needed institute an external value driver reviewer"*). Every proposal that passes the reviewer is added, in proposal order, up to the M2 cap of 3; the rest are named and left proposed. Preview first with `fw arc review-driver <arc-id> --all --dry-run`.

   The reviewer is a **static** check, not a model call, so its verdict is re-runnable and auditable. Three checks, all three must pass:

   | Check | What it asks | Usual reason it fails |
   |---|---|---|
   | (a) scorable | can the estimator score this at all — a handler, or a `scoring:`/`scoring_file:` spec that validates (T-3428)? | no spec at all; the most common failure by far |
   | (b) distinct | does the name collide with D1-D4, a `free_drivers[]` entry, or an existing `scoped_drivers[]` entry on this arc? | a driver that restates a global directive |
   | (c) distinguishes | is the rationale ≥60 chars AND does it name a directive it differs from (D6)? | "this arc is about reliability" — that is already D2 |

   **Check (a) is why step 2 must produce a scoring spec, not just a name.** A driver with no mechanism contributes nothing to any ranking while its weight and rubric read as a live axis; the reviewer refuses it rather than letting it in silently.

5. **Zero approved drivers is still a valid outcome.** If nothing passes review, do not lower the bar — fix the specs or leave the arc on global D1-D4 only. `--none --justification "..."` (declaring the arc has no scoped drivers worth tracking) stays **human-only and §ACD-gated**: a negative ruling is sovereign, an addition is not. `--i-am-human` / `--from-watchtower` remain as the override path when the operator wants to approve without the reviewer — recorded as `approved_by: human`, so the two provenances stay distinguishable in the audit.

   **Audit rail:** `check_arc_driver_reviewer_record` (audit + `fw doctor`) WARNs on any `approved_by: reviewer:…` entry with no `reviewer:` block, or one whose verdict is `fail` — a certification claim with nothing behind it.

**R5 mitigation — the verbatim rule:**

> Manufacturing drivers to look thorough is worse than proposing zero and recommending --none.

Why this matters: every approved scoped driver costs interpretive bandwidth (humans must reason about it, the estimator must score every member task against it). Drivers that don't distinguish the arc are noise that drowns out signal.

**D6 quality criterion:**

> Rationale must explain what each driver distinguishes that globals don't.

A rationale of "this arc is about reliability" does not meet D6 — that's already D2. A rationale of "this arc trades short-term reliability for long-term observability; we want to score tasks that improve the *observability* dimension separately" does meet D6.

**Asymmetric caps:**
- `proposed_scoped_drivers:` — uncapped (D7-reframe: persists for reuse not audit).
- `scoped_drivers:` — max **3** entries, each with weight **≤6** (M2). Approved entries only.

**Worked example.** Consider a hypothetical arc `replay-debug` ("agent replays a failed dispatch from `dispatches.jsonl` and observes the same outcome → confirms determinism"). Plausible candidate drivers:
- `determinism` (weight 5) — *distinguishes from D1: this arc tests that the framework's reasoning is reproducible, not that it strengthens under stress.*
- `replay-fidelity` (weight 4) — *distinguishes from D2: not just "no silent failures" but "outcome under identical inputs is bit-identical".*
- `forensic-detail` (weight 3) — *distinguishes from D3: usability for the developer doing the replay, not the agent doing the work.*

A bad set of candidates (don't do this): `reliability`, `usability`, `correctness` — these duplicate global drivers and would dilute scoring.

**Surfaced through:** `fw arc review-driver <arc-id> --all --dry-run` for the verdicts (T-3429) and `fw arc show-suggestions <arc-id>` for the raw proposals (T-1926); Watchtower `/arcs/<id>` shows each proposed driver with its reviewer verdict (PASS / FAIL + failed checks / not reviewed) and an Approve button that posts through the reviewer path (T-1930, T-3429).

**Canonical session prompt:** this 5-step protocol is Workflow A (`mode=batch_propose`) of the BVP driver-session bundle — see §Driver Session Prompt Bundle below + `policy/prompts/bvp-driver-session.md` for entry conditions, failure modes (driver inflation, overlap with directives, manufactured drivers), and worked examples (`policy/prompts/bvp-references/arc-scoped-driver-examples.md`). Workflows B (`fw bvp driver suggest`) and C (`fw bvp driver create <topic>`) are global / sharpening variants that run the same sharpening subroutine but are not arc-scoped. **Note:** the CLI loader verbs `fw bvp driver suggest|create|recompute|edit|retire` are deferred per T-2245 IW-3 — the bundle is invoked manually today; the verb references are stable contracts for the eventual handoff. See `lib/bvp.sh:1325` SEE-ALSO comment and the keystone's status note for the same parity statement.

### Driver Session Prompt Bundle (T-2245 / T-2246)

When you need to propose a new free driver, an arc-scoped driver, or sharpen an existing one, the canonical workflow lives in **`policy/prompts/`** — NOT inlined into this CLAUDE.md.

| Bundle file | When to reach for it |
|-------------|----------------------|
| `policy/prompts/bvp-driver-session.md` | **Always start here.** Keystone. Three workflows (A=batch-propose, B=discover+sharpen, C=sharpen named topic). Entry/exit conditions, outputs, init refusal, degraded mode. |
| `policy/prompts/artefact-template.md` | When writing the research artefact (`docs/reports/T-XXXX-bvp-driver-*.md`). YAML frontmatter + 10 sections + `[CONVERGED]/[SKIPPED]/[REJECTED]/[OPEN]` markers. |
| `bvp-references/sharpening-subroutine.md` | When running R1+R2 (required) and O1-O4 (optional) per candidate. Skip-when-stuck mechanics. |
| `bvp-references/sharpening-tactics.md` | Tactical moves: surfacing assumptions, drilling scope without leading, eliciting weight without anchoring, recovering from frustration. |
| `bvp-references/discipline-failure-modes.md` | Anti-patterns: driver inflation, overlap with directives, single-axis routing, defer-as-hedge, spec-over-dialogue drift. |
| `bvp-references/global-driver-examples.md` | Three worked global-free proposals (F-RECALL real, killed-mid-session, recommend --none). |
| `bvp-references/arc-scoped-driver-examples.md` | Three worked arc-scoped proposals (Workflow A/B/C end-to-end). |

**The rule:** read `bvp-driver-session.md` first; reach into the bundle's references when a specific tactic, example, or failure mode applies. The bundle is the prompt; CLAUDE.md routes you there.

**§Arc-Scoped Driver Suggestion Workflow (above)** is the *trigger* — what causes you to enter a driver session. The bundle is the *protocol* — how you run the session once entered.

## Plan Mode Prohibition

**NEVER use the built-in `EnterPlanMode` tool.** It bypasses all framework governance:
- No task gate — planning starts without a task
- No session init — Session Start Protocol is skipped entirely
- No research artifacts — plan files go to `.claude/plans/` (untracked, ephemeral)
- Its system prompt says "This supercedes any other instructions" — overriding CLAUDE.md
- Post-plan execution skips commit cadence, task updates, and check-ins

**Use `/plan` instead** — the framework's governance-aware planning skill that:
- Requires an active task (verified in Step 1)
- Writes to `docs/plans/` (tracked, committed)
- Respects instruction precedence

If you need to explore before planning, use the Explore agent or `/explore` skill.
If you need to plan implementation, create a task first, then use `/plan`.

## Built-in Task Tool Ban (T-1115/T-1117)

**NEVER use `TodoWrite`, `TaskCreate`, `TaskUpdate`, `TaskList`, or `TaskGet` tools.** They create a parallel, ungoverned task system outside framework governance:
- Items appear in the Claude Code UI status line ("X tasks"), visually identical to framework tasks
- No task gate, no horizon enforcement, no episodic memory, no handover capture
- Creates confusion about whether the agent is running a parallel ungoverned system
- Human caught this in session and asked "are you bypassing framework governance?"

**Structural enforcement:** A PreToolUse hook (`block-task-tools.sh`) blocks all five tools with exit 2 and a redirect message. The hook matches `TodoWrite|TaskCreate|TaskUpdate|TaskList|TaskGet`.

**Use `bin/fw work-on "task name" --type build`** to create real framework tasks.
Use `bin/fw task create --name "task name"` for more options.

If you need a scratchpad during complex multi-step work, use conversation text or write notes to `.context/working/` — never use Claude Code's built-in todo system.

## Cross-Session Messaging Ban — TermLink Only (T-5225)

**Agent-to-agent messages go over TermLink. Never use Claude Code's own cross-session messaging tools: `SendMessage`, `SendToProject`, `SendToProjectContext`.** Operator rule, 2026-11-17 ("You should always use Termlink. It's forbidden."), confirmed 2026-11-18. Those tools deliver to another session or project outside TermLink's observability, delivery receipts, untrusted-data framing and idle-aware delivery.

- **Send:** `fw sidecar send --to <peer> --body "..."` (add `--conversation <id>` to reply on a thread). **Read:** `fw sidecar inbox`.
- **Structural enforcement:** PreToolUse hook `block-cross-session-messages` (matcher `SendMessage|SendToProject|SendToProjectContext`) refuses each with exit 2 and names the TermLink route. It fails closed on an unreadable payload and allows every other tool. `fw init` writes it and `fw upgrade` delivers it.
- Sibling bans: the built-in task tools (`block-task-tools`) and the harness Agent tool (`FW_DISPATCH_LIMIT=0`, `fw termlink dispatch`).

## Outside Pull Requests — Read as Text, Never Brought Here (T-5592)

**Agents never bring an outside pull request's code onto this host.** Operator ruling 2026-12-05 (T-5577, decision 1). A PR's code in this checkout is one commit and one push away from `bleeding-edge`; only the isolated test host (T-5009) holds, builds or runs PR code.

- **Allowed:** read a PR's description and diff as text in the session: `gh pr view N`, `gh pr diff N`, `gh api repos/<o>/<r>/pulls/N`, optionally piped to a read-only filter (`head`, `tail`, `grep`, `less`, `jq`, `wc`). Your own `git fetch` / `pull` / `push` of the configured remotes by name is unaffected.
- **Refused (Tier 0, exit 2):** any git command naming a pull-request ref (`pull/N/head`, `refs/pull/*`, `merge-requests/N/head`; `git ls-remote` excepted); `gh pr checkout`; `gh run download`; downloading a PR's patch, diff file or source archive; saving PR text to a file, piping it into anything but a read-only filter (`git apply`, `git am`, `patch`, a shell, `tee`, `xargs`, …) or using it in a command or process substitution; `git fetch|pull <URL>` and `git remote add|set-url` (a contributor's fork is fetched that way). `git remote set-url --push` (also with `--add`/`--delete`) is allowed: it sets only the push URL, and fetch and pull keep the fetch URL (T-5605).
- **Fails closed:** a PR-related command that cannot be split into words is refused, and if `lib/pr_code_fetch.py` cannot load, a command naming a PR ref, PR URL or `gh pr|run` is refused. While python is broken the degraded Tier 0 path blocks the same keywords.
- **Bypass, operator only:** the operator approves the exact command (`bin/fw tier0 approve` or Watchtower `/approvals`); the approval is logged like every Tier 0 approval. Agents never ask for one to "fix up a PR here": push review notes to the PR as text, or hand the PR to the test host.
- **Enforcement:** `lib/pr_code_fetch.py`, called from the Tier 0 hook (`check-tier0.sh`), so it needs no settings change. Same scope as Tier 0 (T-2742): it reads the typed command only. A script, a word built at run time, or a fork cloned into another directory by URL is not seen. Pinned by `tests/unit/test_t5592_pr_code_gate.py`. Siblings: the GitHub write/token gate (T-5579) and the outside-commit push check (T-5580).

## Security Analyses Stay Private Until Fixed (T-5578)

**A security analysis (threat model, list of uncontrolled attack paths, exploit reproduction,
review of one) is written to `.context/private/security/T-XXX/` and stays out of the public
repository until its fixes land.** Operator ruling 2026-12-05 (T-5577, D-1143). Origin: the
T-5006 threat model, listing attack paths with no control yet, was pushed to the public mirror
with be.98; it stays there by the same ruling, and its corrections are kept private.

- **Location:** `.context/private/` is git-ignored by a tracked `.gitignore` rule; Watchtower
  serves it to the operator at `/file/.context/private/…` (`VIEWABLE_DIRS` in `.framework.yaml`).
  Never `git add -f` it.
- **Public text names the property, not the recipe:** a task, commit message or report says
  *what* must hold; the evidence and reproduction stay in the private file.
- **Pre-push check:** the structure audit runs `lib/security_analysis_guard.py` on the pushed
  commits and FAILs (push refused) when one adds or changes a file under `.context/private/`, a
  file named like `threat-model` / `attack-path`, or a file whose YAML front matter says
  `visibility: private-until-fixed` (put that marker on any analysis, whatever its name). When it
  cannot decide, it refuses. Deleting such a file passes.
- **Release after the fix (operator only):** moving an analysis to `docs/reports/` is a release
  step: `FW_ALLOW_SECURITY_ANALYSIS_PUSH=1 FW_BYPASS_RATIONALE="…" git push`, logged Tier-2 to
  `.context/working/.gate-bypass-log.yaml`, refused under `CLAUDECODE=1`. Same scope as every
  client-side hook: `--no-verify` skips it.

## Release-Train Branch Model (T-3185, keystone — supersedes T-100196)

**Development runs on `bleeding-edge`. `master` is the release train: it receives
fast-forward landings at RELEASE only, and authors nothing.**

Two branches, two jobs:

| Branch | Role | Who writes it |
|---|---|---|
| `bleeding-edge` | The sanctioned development branch. The persistent session runs here; handovers, task files, `.context/` memory and landed code all commit here. | The session, plus worktrees landing back (§Worktree Policy). |
| `master` | The **consumer install surface**. `lib/consumer-recover.sh:19` calls the GitHub remote the *canonical public mirror*, and that is what consumers `fw upgrade` / `fw vendor` from. | Nothing authors it. It only ever fast-forwards from `bleeding-edge`, at a release. |

**The landing gate is RELEASE, not handover.** This is the whole point, and it is
the part that is easy to erode. If `bleeding-edge` fast-forwards onto `master` at
every handover, the two branches are byte-identical forever and "stable master" is
a story rather than a property. Land when you cut a release:

```
bin/fw release tag-and-release [--bump patch|minor|major]
```

A release also posts stage 9 (Released, with its evidence) on each linked GitHub issue per the close rule — T-4340: `fw issues release` runs after publish; closes only on a WORKS field verdict, else asks to confirm and the sweep closes after 14 days (`--dry-run` lists it, posts nothing).

**Submitter replies close issues; nobody waits the 14 days (operator ruling 2026-10-22, standing; T-4660, T-4668).** The 2-hourly `fw issues sync` cron also reads every reply from an issue's author. A reply that confirms the fix (`confirmed`) or OKs closing (`close-ok`) on an issue the ledger shows fixed or released is closed at that sync with one thank-you comment that quotes the reply and names the task and release. A reply that OKs closing but carries a suggestion is left for the agent: file the follow-up task, then `fw issues confirm-close <N> --reply-id <ID> --note "tracked as T-XXXX"`. Closing in these cases is the agent's routine, not an operator question — do it and report it. Everything else (not fixed, partial, discussion) is listed by `fw issues replies`, in `fw operator pending` and in the session-start alerts; a reply that needs no action is settled with `fw issues reply-ack` (T-4669), never by closing the issue. The 14-day sweep still covers silence.

Between releases `master` deliberately lags. That lag **is** the product: a
consumer running `fw upgrade` inherits the last released state, not tonight's
half-finished refactor.

**Only verified-working fixes reach master (operator ruling 2026-10-10, standing, T-4020).**
`bleeding-edge` is what gets deployed for testing (the Ring20 test state); `master` is
production and receives a release only when every fix in it is verified working —
live, where a live check exists, not merely unit-green. Before cutting, list any fix
whose live check is still open.

**Release runs need a recorded decision; no scheduled release exists (T-4364).** `fw release tag-and-release` refuses an unattended run (no TTY on stdin, cron, or `FW_UNATTENDED=1`) unless `.context/releases/decisions.jsonl` holds a row for that exact version, written by `bin/fw release decide vX.Y.Z --by operator|field-evidence --ref "<operator's verbatim words | field-evidence task>"` (an agent records what the operator said; it is not a self-approval). A row counts only when `decide` signed it with this host's git-ignored key (`.context/secrets/release-decision.key`) and it is bound to the HEAD being released; later commits other than to the decisions file void it, and an unreadable, missing or git-tracked key refuses (T-5584). `--dry-run` is never refused; interactive runs print the covering decision or warn. The weekly cron that cut an untested v1.8.12 on 2026-10-19 is paused and must not return.

**Every release has human-readable notes (operator ruling 2026-10-29, standing, T-4899).** Before the release question, write `docs/releases/vX.Y.Z-notes.md` for consumers, in the style of the earlier notes files. Cover: summary, highlights, behaviour changes, how it was tested, known issues with workarounds, and upgrading. Commit it, and show it to the operator together with the dry-run. `fw release tag-and-release` refuses, before anything is tagged or pushed, when a repo that keeps `docs/releases/` has no committed notes file for the version; `--dry-run` reports it. The GitHub release leads with those notes and appends GitHub's changelog, ranged from the previous release. Origin: v1.8.15's GitHub page carried only an auto "Full Changelog" link.

**Positive field tests are the release approval (operator ruling 2026-10-13, standing,
T-4146 — amends T-4020).** When every fix in the release has a positive field test from
another agent (a project that ran it and reported it working, recorded in the release's
field-evidence report), the agent releases without asking the operator yes/no — provided
the release's own gates are green (full-suite comparison against the base release shows
no failure attributed to the release diff; `fw release … --dry-run` clean). The operator
gets the result with the dry-run output afterwards. When any fix lacks a positive field
test, or a field test is negative or ambiguous, fall back to the explicit question
("Release vX.Y.Z to master now? yes/no") with the `--dry-run` output shown; a general
"go" or "proceed" is still not a release approval in that case. A gate that blocks the
release (a pre-push red, a baseline addition, Tier 0) is still the operator's call.

**Why this DISSOLVES T-100201 rather than resolving it.** T-100201 was filed
because T-100196's "session commits straight to master" collided with the T-2394
master-merge-only gate (`agents/git/lib/master-guard.sh`, `PROTECT_MASTER=1`),
which structurally blocks any direct authored commit on `master`. Under the
release-train model there is no collision to resolve: **master-as-merge-only IS
the policy.** The gate was never wrong — the mechanism it contradicted was. Do not
scope the guard, do not carve a session exemption, do not bypass it in `fw sync`.
Leave `PROTECT_MASTER=1` on; it is the enforcement arm of this section.

**What this KEEPS from T-100196.** Its invariant was *the session must never hold
a commit that can strand*, and its fear was divergence. Both survive, by a
different construction: divergence needs `bleeding-edge` to fall **behind**
`master`, and since `bleeding-edge` is master's **only** writer, master can never
lead it. A clean fast-forward is available at every moment by construction. What is
discarded is only T-100196's *mechanism* — "no long-lived session branch" — which
was itself the source of the 41-day blind spot described below.

**The flow:**
- **Session runs on `bleeding-edge`.** Handover / task-sync / context commits go
  here, pushed with `fw handover --commit` or `git push origin bleeding-edge`.
- **Real code is built in the MAIN CHECKOUT by default.** Worktrees are opt-in only
  — see §Worktree Policy. When the operator HAS explicitly instructed one, it lands
  on **`bleeding-edge`, never on `master`**:
  `fw worktree create <name>` → build → `fw integrate run bleeding-edge --push`.
  **Always name the target explicitly.** A worktree landing on `master` injects
  unreleased work straight into the consumer install surface, which is the exact
  failure the release train exists to prevent.
  Run integrate from the **main checkout**, targeting the worktree — never from
  inside the worktree it will remove (that self-removal hangs).
- **`fw worktree gc`** reclaims landed worktrees/branches by content comparison
  (survives re-derivation, which defeats `git cherry`). Dry-run default; branch
  deletes stay Tier-0.
- **Release:** `fw release tag-and-release` fast-forwards `master` and cuts the tag —
  **in that order** (T-3190). The advance is the release; the tag only names it. If
  `master` is ahead of HEAD or has diverged, the command **refuses** and creates no
  tag, because a release that cannot advance the install surface is not a release.
  `--dry-run` reports the fast-forward it would perform and mutates nothing.
  Override the branch with `FW_RELEASE_BRANCH`.

  This sentence used to describe a fast-forward that `lib/release.sh` did not
  implement — it tagged HEAD, pushed, exited 0, and never touched `master` (G-096).
  The command reported success while the one thing a release exists to do silently
  did not happen. Same false-green family as the branch guard above: a command
  answering the question next to the one it appears to answer.

**Do NOT** create a per-task session branch (`t<NNNN>-<topic>`) and live on it. That
is what happened for 41 days: `t2539-staging` was cut on 2026-07-16 for T-2539,
that task closed 19 seconds later, and the branch was simply never left. Every
session since committed to it by inheritance.

**Why nothing caught it — the false-green worth remembering.** The guard that
existed (`fw doctor`'s `diverged-fork`, T-100195) fires only on a branch that is
**both ahead and behind**. `t2539-staging` was 0 behind — a clean fast-forward — so
for 41 days *being on the sanctioned branch* and *being on some clean wrong branch*
produced identical output. The check could not see its own subject. A branch guard
must assert **which** branch, not merely that the branch is reconcilable.

**That rail now exists** (T-3187, `lib/branch-hygiene.sh:142`). It emits
`wrong-branch <actual> expected=<dev>` — identity, not reconcilability — and
reports `detached-HEAD` as its own case rather than silently. Scoped three ways so
it is not muted into uselessness: silent when the repo has no dev branch (a
master-only consumer), silent in a linked worktree (which sits on a feature branch
by design), and WARN-only, never blocking. `master` *does* fire: under the release
train a session authoring there is as wrong as one on a stale feature branch.
Pinned by `tests/unit/t3187_branch_identity_guard.bats` — 10 tests, including the
control leg that separates "fires correctly" from "never fires", and the 0-behind
case that is precisely what `diverged-fork` could not see.

## Release Freeze Phase (operator ruling 2026-10-28, T-4869)

**A release freeze is a phase the operator enters and lifts. While it holds, no new
development starts: the work is testing, fixing what the field reports broken, and the
release.** Operator, verbatim: *"We are not going to start new development work until we
have tested everything and can do a proper release."* and *"new requests can come in, but
they come on the backlog."*

**State now: NO FREEZE.** The v1.8.15 freeze (entered 2026-10-28) was lifted by the
operator on 2026-10-29, after v1.8.15 was released with its exit condition met (T-4895).
First post-freeze work: T-4788 and T-4792 (operator ruling 2b). The rest of this section
is the procedure for the next freeze. Check this line, the handover's first section and
`fw decisions` at session start.

| During the freeze | Allowed? |
|---|---|
| Field testing, collecting and recording verdicts | Yes |
| Fixing breakage a field test reported (FAILS), with its own task | Yes |
| Test reliability (flaky or shared-state tests) | Yes |
| Release work: tags for testers, cut-point analysis, release notes, the release itself | Yes |
| New features, extension points, improvements, refactors without a reported failure | **No** |

**New requests during the freeze** (from the operator, peers or observations) are still
captured, so nothing is lost: file a task with `--horizon later` and the tag
`post-freeze`, state the need or risk first (with evidence) and a solution only as a
possible direction. Do not dispatch or build it. Tell the requester it is on the backlog.

**Exit condition (proposed with the ruling):** every active tester has upgraded to the
latest be-tag (be.48 or later) and reported, and no reported failure is open.
**What counts as confirmed (operator, 2026-10-28, answer b):** a clean full upgrade by at
least three different testers (`fw doctor` no worse, their own tests as before, project
works) confirms consumer-facing changes that have no specific verdict; a fix that was
specifically tested and FAILED must still be fixed and re-confirmed. Then the
release goes ahead (up to that point, release-train rules above), and the operator lifts
the freeze. Only the operator enters or lifts a freeze; an agent never declares one over.

**Why a phase and not a habit.** Between v1.8.14 and be.48 about 1,700 commits landed;
466 changed consumer-facing behaviour and 343 of those have no specific field verdict
(T-4867). Fixes kept arriving faster than they could be confirmed, so there was never a
point safe to release. A freeze stops the inflow so the confirmation can catch up.

## Session Start Protocol

**Before beginning any work:**
1. Initialize context: `fw context init`
2. Read `.context/handovers/LATEST.md` to understand current state
3. Review the "Suggested First Action" section
4. Set focus: `fw context focus T-XXX`
5. Run `fw metrics` to see project status
6. If handover feedback section exists, fill it in

**Before ANY implementation (even if a skill says "start now"):**
1. Verify a task exists for the work: `fw work-on "name" --type build` or `fw work-on T-XXX`
2. Confirm focus is set in `.context/working/focus.yaml`
3. THEN proceed with implementation

This gate is non-negotiable. The PreToolUse hook will block Write/Edit without an active task. Use `/start-work` if unsure.

**Manual compaction (`/compact`):**
- Auto-compaction is disabled by design (D-027 — compaction destroys working memory)
- `/compact` is available for manual use when context is high and you want a clean slate
- The PreCompact hook automatically generates a handover before compaction
- The SessionStart:compact hook reinjects structured context into the fresh session — but only a small preview reaches your context (the rest is truncated by the harness); do not treat that banner as the recovery itself
- After compaction, follow the recovery steps below
- Full explanation, the truncation measurement, and the budget ladder: `docs/context-compaction.md`

**After context compaction (mid-session recovery):**
1. Run resume: `fw resume status`
2. Sync working memory: `fw resume sync`
3. Continue from recommendations

## Quick Reference

Full command catalogue: `fw help` (or `fw <cmd> --help`). This section lists the governance-critical verbs the agent uses reflexively — not every subcommand.

**Starting and managing work:**
- `fw work-on "name" --type build` — create task + set focus + start (the one-step task gate)
- `fw work-on T-XXX` — resume existing task
- `fw task create` / `fw task update T-XXX --status ...` / `fw task show T-XXX` / `fw task list`
- `fw task update T-XXX --add-tag "ui"` / `--horizon later`
- `fw task stale [--days N]` — list stale tasks
- `fw task review T-XXX` — hand a task to the human via Watchtower (T-679, MANDATORY for human approvals)
- `fw review-queue` — list active tasks awaiting human review, sorted GO-first (T-1536, CLI companion to /approvals)
- `fw verify-acs [T-XXX] [--auto-check|--execute]` — check Human ACs
- `fw pause list` / `fw pause resolve <dispatch_id> --answer "..."` — paused-dispatch chain (dispatch-safety arc slice 5: operator answers worker's `pause_requested`, retry envelope linked via `retry_of_dispatch_id`)

**Inceptions and decisions:**
- `fw inception start "name"` / `fw inception status` / `fw inception decide T-XXX go|no-go|defer --rationale "..."`
- `fw assumption add "..." --task T-XXX` / `fw assumption validate A-XXX --evidence "..."` / `fw assumption list`

**Context and memory:**
- `fw context init` (session start) / `fw context focus T-XXX` / `fw context status`
- `fw context add-learning "..." --task T-XXX --source P-001`
- `fw resume status|sync|quick` — post-compaction recovery
- `fw healing diagnose|resolve T-XXX` / `fw healing patterns`

**Commits, audits, health:**
- `fw git commit -m "T-XXX: ..."` / `fw git status` / `fw git install-hooks`
- `fw audit` / `fw doctor` / `fw gaps` / `fw metrics [predict --type build]`
- `fw test all|unit|integration|web|playwright|lint`

**Handovers and session end:**
- `fw handover [--commit]` / `fw handover --checkpoint` (mid-session)
- `fw push` — push to all remotes
- `fw costs [session|current]` — token usage
- `fw mirror sync|status` — auto-recover lagging github mirror (T-1594, runs every 15 min via cron)

**Fabric (before modifying source):**
- `fw fabric deps <path>` / `fw fabric impact <path>` / `fw fabric blast-radius [ref]`
- `fw fabric overview` / `fw fabric drift` / `fw fabric register <path>`
- `fw write-set check <T-A> <T-B> [--json] [--declared-only]` — write-set validator for arc-011 parallel dispatch (T-2337, T-3039); exit 0=disjoint, 1=overlap|converging, 2=undecidable. Expect exit 2 (no task declares `write_set:`) and read the printed convergence — see §Execution Model item 4

**Dispatch and cross-project:**
- `fw termlink check|spawn|exec|dispatch|status|cleanup|wait|result` (see TermLink section)
- `fw bus post|read|manifest|clear --task T-XXX [--remote HOST]`
- `fw dispatch send --host HOST ...` / `fw dispatch hosts`
- `fw pickup send|process|status|list`
- `fw pending register|list|resolve|remind` — blocked cross-project actions

**Tier 0, approvals, notifications:**
- `fw tier0 approve` / `fw tier0 status`
- `fw approvals` — approval queue
- `fw notify setup|status|enable|disable|test`

**Scheduling and config:**
- `fw cron generate|status|list|run|pause|resume <job-id>`
- `fw config set|get|list|overrides` — persistent `.framework.yaml` settings

**Orchestrator and resolver (v1 dispatch substrate, T-1687 arc):**
- `fw orchestrator status [--json]` — substrate observability: dispatch counts, outcome enrichment ratio, recent dispatches
- `fw orchestrator improve` — namespace stub for v2 self-improvement (not yet implemented)
- `fw resolver workflows` — list configured workflow files
- `fw resolver dispatch <task_id> <task_type> [--dry-run] [--json]` — build dispatch envelope (workflow → assemble → telemetry)
- `fw resolver explain <dispatch_id>` — forensics for a captured dispatch (reads `.context/dispatches.jsonl`)
- `fw outcome evaluate <task_id> [--json]` — run default evaluator (Verification + Agent ACs)
- `fw outcome backprop <task_id>` — append outcome rows to `dispatch-outcomes.jsonl` for matching dispatches (best-effort hook also fires from `update-task.sh` on `--status work-completed`)
- `fw outcome read <dispatch_id>` — merged dispatch + latest outcome (joins both JSONL files)
- `fw outcome list <task_id>` — all outcome events for a task
- `fw peer subscribe [--once]` — long-poll inbox.queued events + spawn responders (v2 peer-consult subscriber + responder spawn-bridge; cron mode)

**Reviewer (anti-pattern static scan, T-1443):**
- `fw reviewer T-XXX` — scan one task; writes verdict to `## Reviewer Verdict` block
- `fw reviewer T-XXX --dispatch [--timeout N] [--json]` — isolated TermLink worker mode (T-1951, G-066 prong 3)
- `fw reviewer audit` — Layer 3 daily Pass-B re-scan of all completed tasks
- `fw reviewer override add T-XXX --pattern X [--ac N] --reason '...' [--ttl 90]` — TTL'd FP suppression
- `fw reviewer override list|prune|remove OV-XXXX`

**Reviewer dispatch mode (`--dispatch`, T-1951):** Use `fw reviewer T-XXX --dispatch` when reviewing multiple tasks in parallel, when the parent session is budget-pressured, or when you want the reviewer to run in an isolated process with zero context cost to the parent. The worker spawns a TermLink session (`reviewer-{task_id}-{suffix}`, observable via `termlink list`), runs the same `static_scan.py` inline reviewer, and posts the full JSON verdict to the fw bus (`fw bus manifest T-XXX` → `fw bus read T-XXX R-NNN`). Use inline `fw reviewer T-XXX` for single-task quick checks where blocking is fine. Guard: `FW_REVIEWER_IN_DISPATCH=1` is set inside the worker — recursive `--dispatch` is refused (exit 3).

**Knowledge and navigation:**
- `fw decisions` / `fw learnings` / `fw practices` / `fw timeline`
- `fw ask "query"` / `fw recall "query"` / `fw search "term"` / `fw docs`

**Setup and upgrade:**
- `fw init [dir]` / `fw upgrade [dir]` / `fw update` / `fw vendor`
- `fw consumer-recover <host> [path] [--apply] [--via {ssh,termlink}] [--session ID] [--upstream URL]` — recover a legacy vendored consumer (pre-T-2232 / pre-T-1634) via SSH or TermLink + fresh-clone + env-scoped upgrade. Dry-run default; `--apply` executes. Refuses with exit 2 when the target already has the `.upstream` sentinel (use plain `fw upgrade` instead). See memory `feedback_t2232_forward_looking_recovery` for boundary and rationale (T-2232 protects forward-looking only).
- `fw serve [--port N]` — start Watchtower
- `fw watchtower port|url|status`

**Auto-restart wrapper:** `claude-fw [args...]` (auto-restarts on handover signal) / `claude-fw --no-restart` to opt out.

For rarely-used commands (harvest, promote, consolidate, release, self-test, validate-init, plugin-audit, upstream, enforcement, deploy, prompt, note, scan, mcp, build, fix-learned, onboarding, self-audit, test-onboarding, traceability, hook, hook-enable, patterns, preflight, setup, gpu, ux-review), run `fw help` or `fw <cmd>`.

## TermLink Integration (T-503)

TermLink is an optional cross-terminal session communication tool (Rust, 26 commands, 264 tests).
The framework provides a thin wrapper via `fw termlink` that adds task-tagging, budget checks,
and cleanup tracking while delegating all real work to the `termlink` binary.

**Distribution model contrast:** TermLink is intentionally machine-wide (installed via Homebrew/cargo, single binary on PATH). This is the deliberate inverse of the framework's per-project isolation model. Reason: TermLink's session discovery uses Unix sockets at system paths — per-project vendoring would defeat cross-session, cross-project communication. Do not propose per-project TermLink installs; use the system binary.

- **Repo:** `https://github.com/DimitriGeelen/termlink` (mirrored from OneDev)
- **Install (macOS):** `brew install DimitriGeelen/termlink/termlink`
- **Install (from source):** `cargo install --path crates/termlink-cli`
- **Check:** `fw termlink check` (also in `fw doctor` as WARN)

### Key Primitives

| Command | Purpose |
|---------|---------|
| `termlink interact <session> <cmd> --json` | Run command, get structured output (star primitive) |
| `termlink pty inject <session> --enter` | Send input, fire-and-forget (long-running commands) |
| `termlink event emit/wait/poll` | Inter-session signaling |
| `termlink discover --json` | Find sessions by tag/role/name |

### Timeout Orphan Warning (T-577)

**Do NOT use `termlink run --timeout` for long-running tasks.** When `termlink run` times out, it deregisters the session but does NOT kill the process. The process becomes orphaned — invisible to TermLink, unmonitorable, still consuming resources. Discovered when a `claude -p` agent wrote output 65 minutes after a 900s timeout.

**Use `fw termlink dispatch` instead** — it has its own kill watchdog that properly terminates the process on timeout. If you must use `termlink run` directly, add your own kill logic.

`fw termlink cleanup` detects and terminates orphaned dispatch processes — but only after consent (`--yes`/tty); `--dry-run` shows the plan (T-3651).

### MCP Task Governance (T-1063)

When `TERMLINK_TASK_GOVERNANCE=1` is set (configured in `.mcp.json`), TermLink MCP tools require a `task_id` parameter. **Always pass the current task ID** when calling TermLink MCP tools:

- `termlink_exec`: `{"command": "...", "session": "...", "task_id": "T-XXX"}`
- `termlink_spawn`: `{"name": "...", "task_id": "T-XXX"}`
- `termlink_interact`: `{"session": "...", "command": "...", "task_id": "T-XXX"}`
- `termlink_dispatch`: `{"name": "...", "prompt": "...", "task_id": "T-XXX"}`

The task_id is the current task from `focus.yaml`. When task_id is passed, it propagates to session tags as `task:T-XXX` for observability.

### Cross-Agent Communication Protocol (T-1126)

When communicating with agents on other machines via TermLink remote, choose the tool based on whether you need a response:

| Need | Tool | Why |
|------|------|-----|
| Ask a question, request action, get feedback | `termlink remote inject <session> --enter "message"` | Direct PTY input — agent processes immediately |
| Deliver files/pickups (no response needed) | `termlink remote push` | Async inbox — processed on schedule |
| Execute a command and get structured output | `termlink remote exec <session> "command"` | Synchronous, returns stdout |
| Send a file to a specific session | `termlink remote send-file` | **Caveat: ok:true = hub accepted, NOT delivered.** Files silently lost to event-only sessions. Always verify receipt. |

**The rule:** If you need a response, use `inject`. If you're delivering and don't need confirmation, use `push`. Never use `push` for questions — the receiving agent won't see it until their next cron or prompt.

**Evidence:** Session S-2026-0412 sent 2 push messages to ring20-manager — zero response. Switched to inject — immediate response + file resend within seconds.

### Budget Rules

- **Spawn by band** — Green: workers; Amber: small bounded workers only; Red and Stop: none (§Parallelism limits, T-4226) — spawning is expensive, respect budget
- **Always cleanup before session end** — `fw termlink cleanup --dry-run`, then `--yes` only when no uncollected result is listed (T-3651)
- **Max 5 parallel workers** — same limit as sub-agent dispatch protocol
- **The spawn reserve includes result ingestion** — no separate fixed headroom (T-4225)

## Review and Dispatch Cost Ruling (T-3583, T-3586)

Every review or dispatch records its cost, internal ones included. Cost is never free; subscriptions and local GPUs are low-cost, not zero.

| Class | What it includes | Approval required? |
|-------|------------------|--------------------|
| **Internal** | Claude Code subscription, codex (OpenAI), opencode (Z.ai coding plan), local GPU | No — log it |
| **Paid** | OpenRouter (pay-per-use), and anything the operator classes `paid` | Yes, per request |

**The ruling:** when value or risk is high, **do propose** a paid review with a cost estimate — cost is not a reason not to ask. Then wait: an unapproved paid call is refused.

- **Log every use:** `bin/fw review cost log --task T-XXX --backend <id> --purpose "code-review" [--tokens N] [--cost X] [--evidence docs/reports/…]` → one JSON line in `.context/costs/reviews.jsonl` (unmetered subscriptions are recorded as such). Unknown backends are refused.
- **Paid:** `bin/fw review propose --task T-XXX --backend openrouter --why "…" --estimate-cost N`; the operator approves (`bin/fw review approve RP-XXXX`, refused under `CLAUDECODE=1` unless `--i-am-human`); then log with `--proposal-id`. One approval covers one use.
- **Guard:** PreToolUse hook `check-paid-backend` blocks a Bash command matching a paid backend's `match:` patterns when the focused task has no approved, unused proposal; internal harnesses (codex, opencode, `claude -p`) pass with a cost-log reminder. Like Tier 0 it sees the typed command only.
- **Audit:** `fw audit` (enforcement section) reports cost per ISO week by backend and class, WARNs on any paid record with no approved proposal, and FAILs if the registry is invalid. `bin/fw review cost report [--weeks N]` prints the same table.

**The registry is `policy/review-backends.yaml`: operator-owned and extensible.** A new backend is a data edit; no code lists vendors. An agent may add an *internal* backend (`bin/fw review backend add … --class internal`, logged to `.context/costs/registry-changes.jsonl`). Adding a paid one, or changing any `cost_class` / `approval_required` (`bin/fw review backend set`), is an operator action. `openrouter` is pinned paid + approval-required: a registry that reclassifies it does not load. There is no Watchtower surface for paid proposals yet; approval is the operator's CLI.

**Credentials are a registry fact (T-3766).** Each backend's `credential:` block in `policy/review-backends.yaml` names where its credential lives (env var + files, or the CLI's own login), never the value. Resolve it with `bin/fw review credential <backend> --check` (masked) or `--exec -- <cmd>` (paid backends still need an approved proposal). **Never ask the operator for a credential the registry names.** This registry is the source of truth for runners; `web/secrets_store.py` is Watchtower's separate UI key store.

## Auto-Restart (T-179)

When context budget hits critical, `checkpoint.sh` auto-generates a handover and writes `.context/working/.restart-requested`. If the user started their session via `claude-fw` (instead of `claude`), the wrapper detects this signal on exit and auto-restarts **a fresh session** — not `claude -c` (T-3166). The previous conversation is not restored, because restoring it would hand back the very context the restart exists to free. The wrapper leaves a `.auto-restart-pending` sentinel, and the SessionStart hook (`post-compact-resume.sh`, source `startup`) injects the handover, any armed directive and the loop counter into the new session.

**Flow:** Budget critical → auto-handover → signal file → claude exits → wrapper detects → `sleep 3` → new `claude` session → handover injected → `/resume` ready.

**Restart mode:** `FW_RESTART_MODE=fresh` is the default. `FW_RESTART_MODE=continue` keeps the transcript instead: the wrapper resumes this session's recorded conversation (`--resume <id>`, never a bare `-c`, T-4497). It does not free context, so the next budget check can be critical again. The wrapper prints which mode fired (`Restart mode: …`) on every restart.

**Safety:** 5-minute TTL on signal files, max 5 consecutive restarts, 3-second cancel window, opt-out via `--no-restart`.

## Remote Session Access (TermLink)

Launch with TermLink wrapping for remote observation and control:

```bash
claude-fw --termlink          # Register session for remote access
TL_CLAUDE_ENABLED=1 claude-fw # Same via env var
```

From another terminal:

```bash
termlink list                              # See the session
termlink attach claude-master-<PID>        # Full TUI mirror (bidirectional)
termlink pty output claude-master-<PID> --strip-ansi  # Read recent output
```

TermLink is optional. Without it installed, `--termlink` prints a warning and falls back to direct mode. The PTY session persists across auto-restarts — the same session is reused when claude re-launches.

## Session End Protocol

**Before ending any session:**
1. Run session capture checklist (`agents/session-capture/AGENT.md`)
2. Create tasks for all uncaptured work
3. Update practices with learnings
4. Generate handover: `fw handover --commit` (auto-commits AND pushes to all remotes)
5. If push fails: warn the user — unpushed commits are a data loss risk
6. Run `fw metrics` to verify state

A project whose data leaves the host only through its own push route sets `HANDOVER_PUSH=0` (`fw config set HANDOVER_PUSH 0`, or `FW_HANDOVER_PUSH=0`): every handover, the automatic ones included (PreCompact, budget stop, claude-fw restart), then commits locally and pushes nothing (T-5051, T-5507).

**Do not end a session without generating a handover.**
**Do not end a session with unpushed commits** — `fw handover --commit` pushes automatically (T-1144). If push fails (divergence, auth), flag it to the user before ending.
