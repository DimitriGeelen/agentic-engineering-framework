# Agentic Engineering Framework

> Provider-neutral operating guide for AI agents working in this repository.

## How to Use This Document

This document defines how any AI agent (Claude, GPT-4, Gemini, Llama, or others) should operate within this project. Provider-specific integration files may exist alongside this document:

- **Claude Code:** Reads `CLAUDE.md` (auto-loaded)
- **Cursor/Copilot:** Can read this file directly or create `.cursorrules`
- **Other LLMs:** Read this file as your operating guide

## Project Overview

The **Agentic Engineering Framework** is a governance framework for systematizing how AI agents work within engineering projects. This is not a traditional code library — it's a set of structural rules, patterns, and enforcement mechanisms for agentic workflows.

**Works with:** Any file-based, CLI-capable AI agent environment.

## Core Principle

**Nothing gets done without a task.** This is enforced structurally by the framework, not by agent discipline.

## Four Constitutional Directives (Priority Order)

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

## Task System

### File Structure

```
.tasks/
  active/      # In-progress tasks (e.g., T-042-add-oauth.md)
  completed/   # Finished tasks
  templates/   # Task templates (default.md, inception.md)
```

### Task File Format

Tasks are Markdown with YAML frontmatter. Use `default.md` as template.

**Required frontmatter fields:**
- `id`, `name`, `description`, `status`, `workflow_type`, `owner`, `created`, `last_update`

**Body sections:**
- Context (design docs, specs, predecessor tasks), Updates (chronological log)

### Task Lifecycle

```
Captured → Started Work ↔ Issues → Work Completed
```

Four statuses: `captured`, `started-work`, `issues`, `work-completed`.

### Workflow Types

| Type | Purpose |
|------|---------|
| Specification | Define what to build |
| Design | Determine how to build |
| Build | Create implementation |
| Test | Verify correctness |
| Refactor | Improve existing code |
| Decommission | Remove obsolete code |
| Inception | Explore problem space, validate assumptions, go/no-go decision |

## Arc System

An **arc** is a multi-task workspace grouping work by theme — the
longitudinal narrative around multiple tasks pursuing one
user-observable mechanic. Where a task answers "what are we doing
right now," an arc answers "what is the whole thing this row of
tasks is in service of, and how will we know when it's done?"

Arcs are **optional**. Standalone tasks remain first-class. Use an
arc when work spans more than ~3 tasks with a shared headline mechanic.

### Arc File Structure

Arcs live as YAML files in `.context/arcs/`. The filename stem is
the *slug* (human-readable); the YAML `id:` field is the *immutable
numeric id* (`arc-NNN`, allocated sequentially at create-time).
Either form routes to the same arc.

### Arc Lifecycle (Four States)

```
draft  ──── fw arc start ────► in-progress ──── fw arc close ────► closed
   │                                │
   └── fw arc abandon ──┐  ┌── fw arc abandon ┘
                        ▼  ▼
                    abandoned
```

| State | Meaning |
|-------|---------|
| `draft` | Created, not yet active. Use for arcs spec'd ahead of pickup. |
| `in-progress` | Active work. Default after `fw arc start`. |
| `closed` | Shipped. `demo_evidence` captured. Terminal. |
| `abandoned` | No longer pursued. `abandonment_reason` captured. Terminal. |

Terminal transitions (`close`, `abandon`) are refused under
`$CLAUDECODE=1` — closure decisions belong to the human via Watchtower
review (T-1671 §ACD/G-062 Default-to-OPEN gate).

### Task ↔ Arc Membership

A task joins an arc via `arc_id:` in its frontmatter (slug or arc-NNN
form). A PreToolUse hook refuses edits to tasks whose `arc_id:` does
not resolve to a registered arc (bypass: `FW_ALLOW_ARC_ID_DRIFT=1`).

### D-Immutability

Arc identifiers are append-only: no renumber, no reuse, no delete.
Slug rename is permitted but rare. The historical record is the
artefact. See `012-ArcSystem.md` for the full invariant.

For the complete reference (fields, audit checks, Watchtower surface,
CLI verbs), see **[012-ArcSystem.md](012-ArcSystem.md)**.

## Enforcement Tiers

| Tier | Description | Bypass | Implementation |
|------|-------------|--------|----------------|
| 0 | Consequential actions (force push, hard reset, rm -rf /, DROP TABLE) | Human approval via `fw tier0 approve` | PreToolUse hook on Bash (check-tier0.sh) |
| 1 | All standard operations (default) | Create task or escalate to Tier 2 | PreToolUse hook on Write/Edit (check-active-task.sh) |
| 2 | Human situational authorization | Single-use, mandatory logging | Git --no-verify + bypass log |
| 3 | Pre-approved categories (health checks, status queries, git-status) | Configured | Defined in 011-EnforcementConfig.md |

**Tier 0 inspects the command string only (T-2742).** The hook matches the literal text
of the command it gates; it never opens a file that command refers to. `bash ./build.sh`,
`make clean` and `python3 deploy.py` therefore pass regardless of what they do inside.
**The moment a command becomes a file, Tier 0 stops seeing it** — a script is governed at
write time by Tier 1 and not at run time by Tier 0. Do not read "the gate did not fire"
as "the action was safe"; it means only that the destructive part was not in the text you
typed. This is a scope boundary rather than a defect, documented because its absence
reads as coverage. Origin: a consumer project lost a working tree to a `rm -rf "$OUT"`
inside a build script, with the variable pointing at the repo root.

**Approvals name the action (T-3593).** A blocked command that maps to actions
(force-push, branch-delete, hard-reset, recursive-delete — each with its target) is
approved per action, once, for a bounded time, so a retry in the same plain shape (flag
order, spacing, a `cd` prefix) still matches while a different target does not. A push ref
is keyed as pre-push sees it (a branch by short name, a tag as `refs/tags/<t>`), and a short
name that local refs cannot resolve to exactly one of the two is not mapped. A local
`git branch -D` name is kept literal (`+victim` and `refs/heads/victim` are not `victim`),
and an `rm` path keeps its trailing `/` (on a symlink, `link/` is the target, `link` the
link).

**Only these exact shapes map to actions; every detected destructive command outside the
grammar needs approval of the exact text.** A spelling the detector does not recognise is
not blocked at all: the grammar decides mapping, not detection. The classifier is a grammar, not a list of dangerous spellings: zero or more
`cd PATH &&`, then one `git` segment (optionally `-C PATH`, `-P`, `--no-pager`, then the
subcommand and plain options and refspecs) or one `rm` segment (`-r`/`-R`/`-f`/`-v`,
`--recursive`/`--force`/`--verbose`, then paths). Every word is plain
(`[A-Za-z0-9._/:=@+%,-]+`); a path has no `..` component. Not one quote, backslash, `$`,
backtick, brace, glob, `~`, `#`, redirection, pipe, `;`, `||`, `&`, newline, subshell,
here-doc, wrapper (`sudo`, `env`, `command`, `nohup`) or variable assignment anywhere in the
command, and nothing after the action. The cost is deliberate: `| tail -3`, `2>&1`,
`HEAD~1`, `rm -rf *` and `git status && …` all take the exact-text path. Within the
grammar: a push from a repository other than the project is unmapped, a pattern the action
does not cover (`--no-verify` on a force push) is unmapped, and a bare relative `cd` (not
`./`-anchored) while `CDPATH` is set in the hook's environment is unmapped; `cd ./sub` stays
mapped because bash does not consult `CDPATH` for it. An admitted push approval not consumed
by pre-push within 60 s expires. A hook registered twice is deduplicated by the tool call's
`tool_use_id`, not by time, so an approved command runs once per tool call; this trusts the
harness to give each call a unique id. The exact-text path consumes an approval only under
its lock, and refuses (blocks) when the lock cannot be taken — except for the same-call
duplicate fire, which consumes nothing and is admitted even when the lock could not be taken.

**Approving is the operator's.** Any typed command whose text, with quotes, backslashes and
the `$` of `$'…'` removed and ANSI-C escapes (`\xHH`, `\NNN`, `\uHHHH`, `\cX`, …) decoded,
contains the word `tier0` is Tier 0 unless it is a plainly spelled bare `fw tier0` or
`fw tier0 status|list|help|--help|-h` — `sudo`, `su`, `runuser`, `tmux`, `screen`, `setsid`,
`nohup`, `env -i`, `bash -c` and reassembled spellings (`` `echo approve` ``, `appr{o,}ve`,
`tier""0`, `X=tier0; … $X approve`) included — as is executing or importing
`tier0_action`. The module also refuses an agent session unless overridden, and records the
override as `agent-override`. **Not seen:** anything inside a script or other file; a word
built at run time from pieces the text does not contain (`printf`, `eval` of a computed
string, a command substitution); and a record written straight into the approval store by a same-user
process, which cannot be told apart from a genuine one. This does not widen what the text
gate sees.

Force-push, tag moves and ref deletion are additionally enforced at git pre-push, for any
push that runs that hook. Any path that skips client-side hooks skips it too — `git push
--no-verify`, a `core.hooksPath` set through `-c`, `--config-env`, an included file, a
config file chosen by `HOME`, `XDG_CONFIG_HOME`, `GIT_CONFIG_GLOBAL`, `GIT_CONFIG_SYSTEM` or
`GIT_CONFIG`, or `GIT_CONFIG_PARAMETERS`/`GIT_CONFIG_COUNT`; another repository's own
configuration (`-C`, `--git-dir`, `GIT_DIR`); plumbing (`git send-pack`) or forge-API ref
updates. Typed, the text gate labels as a hook bypass: `--no-verify` and `git commit -n`;
git's own `-c`/`--config-env` setting `core.hooksPath`, `include.path` or `includeIf.*`;
`git config` setting any of those three (so a persistent include is labelled when it is
written); and the environment forms when a hook-running git command follows. It does not
label an include that is already in a config file, another repository's own configuration,
`sudo`, or git aliases. Server-side branch and tag protection remains the stronger control.

**Agent-to-agent messages go over TermLink only (T-5225).** Operator rule 2026-11-17, confirmed
2026-11-18: an agent never messages another session or project through its harness's own
messaging tools (in Claude Code: `SendMessage`, `SendToProject`, `SendToProjectContext`).
Those bypass TermLink's observability, delivery receipts, untrusted-data framing and
idle-aware delivery. Use `fw sidecar send --to <peer> --body "..."`; read with
`fw sidecar inbox`. In Claude Code a PreToolUse hook (`block-cross-session-messages`,
delivered by `fw init` and `fw upgrade`) refuses those tools with exit 2, beside the
built-in task tool ban (`block-task-tools`).

## Working with Tasks

When starting work (**BEFORE reading code, editing files, or invoking external workflows**):
1. Check for existing task or create new one following `default.md` template
2. Set status to `started-work`
3. Set focus on the task: `fw context focus T-XXX`
4. THEN proceed with implementation
5. Log every action in Updates section with: action, output, context snapshot

When the operator must run a command (standing directive, T-3675):
1. Never hand over a block of commands. Wrap them: `fw runme new <name> --desc "why" -- '<cmd>' …`
2. Hand over the single printed line, `bash /abs/path/.context/runme/<name>/runme.sh`
3. Watch it yourself: `fw runme watch <name>` (waits for START, follows `run.log` to EXIT). Never ask for output to be pasted back; no `run.log` means it never started.

When encountering issues:
1. Set status to `issues`
2. Log error reference and healing loop suggestions
3. Record resolution when fixed for pattern learning

When completing:
1. Verify all acceptance criteria met
2. Set status to `work-completed`
3. Generate episodic summary for future reference

## Context Integration

Tasks feed three memory types:
- **Working Memory** — Active task status and pending actions
- **Project Memory** — Patterns across all tasks (failure modes, effective approaches)
- **Episodic Memory** — Completed task histories for future reference

## Error Escalation Ladder

1. **A** — Don't repeat the same failure
2. **B** — Improve technique
3. **C** — Improve tooling
4. **D** — Change ways of working

## Agents

Each agent has a bash script (mechanical) and AGENT.md (intelligence/guidance).

| Agent | Location | Purpose | Command |
|-------|----------|---------|---------|
| Task Create | `agents/task-create/` | Create new tasks | `fw task create --name "..." --type build` |
| Task Update | `agents/task-create/` | Change task status | `fw task update T-XXX --status ...` |
| Audit | `agents/audit/` | Check compliance | `fw audit` |
| Session Capture | `agents/session-capture/` | Ensure nothing lost | See `AGENT.md` checklist |
| Git | `agents/git/` | Enforce traceability | `fw git commit -m "T-XXX: ..."` |
| Handover | `agents/handover/` | Session continuity | `fw handover --commit` |
| Context | `agents/context/` | Manage memory fabric | `fw context init` |
| Healing | `agents/healing/` | Error recovery | `fw healing diagnose T-XXX` |
| Resume | `agents/resume/` | Post-compaction recovery | `fw resume status` |
| Observe | `agents/observe/` | Capture anomalies | `fw note "description"` |
| Dispatch | `agents/dispatch/` | Sub-agent prompt templates | Read templates before dispatching |

## Session Protocols

### Session Start
1. Initialize context: `fw context init`
2. Read `.context/handovers/LATEST.md` to understand current state
3. Review the "Suggested First Action" section
4. Set focus: `fw context focus T-XXX`
5. Run `fw metrics` to see project status

### Mid-Session Recovery (after context compaction)
1. Run resume: `fw resume status`
2. Sync working memory: `fw resume sync`
3. Continue from recommendations

### Session End
1. Run session capture checklist (`agents/session-capture/AGENT.md`)
2. Create tasks for all uncaptured work
3. Update practices with learnings
4. Generate handover: `fw handover --commit`
5. Fill in the [TODO] sections in the handover document
6. Run `fw metrics` to verify state

**Do not end a session without generating a handover.**

### Launch Modes (Claude Code wrapper `claude-fw`)
`claude-fw` starts Claude Code with auto-restart and peer-mail delivery. Pick the mode by who needs to see the session (`claude-fw --help` prints the same):

| Mode | Use when | Behaviour |
|------|----------|-----------|
| default (tmux wrap) | a person works in a terminal window | Runs in a private tmux session that behaves like the terminal, so peer messages can be typed in. **Closing the window ends Claude** (no hidden Claude, T-4003). Watch read-only from another terminal with `tmux -L fw-agents-<id> attach -r` (`tmux -L fw-agents-<id> ls`). Not visible to TermLink viewers. |
| `--termlink` | a fleet viewer must see or reach it (TermLink list/attach/output), or it must outlive the window | Registers as a TermLink session; same as `TL_CLAUDE_ENABLED=1`. |
| `FW_CLAUDE_FW_NO_TMUX=1` | you do not want the wrap | Plain terminal; peer mail waits for your next prompt. |

**Why a session ended** is one line per end in `.context/working/continuous-run.jsonl` (`"event": "exit"`). The reason is, for example, `no-signal` (Claude exited normally), `signal-hup` (the window was closed or its last tmux client left) or `signal-term` (killed, service stop, shutdown) (T-5060).

## fw CLI

The `fw` command is the single entry point for all framework operations:

```bash
fw help              # Show all commands
fw version           # Show version and paths
fw doctor            # Check framework health
fw audit             # Run compliance audit
fw metrics           # Show project metrics
fw context init      # Initialize session
fw context focus T-XXX
fw git commit -m "T-XXX: description"
fw handover --commit # Generate and commit handover
fw task create --name "Fix bug" --type build --owner human
fw work-on "name" --type build  # Create task + set focus + start
fw healing diagnose T-XXX
fw promote suggest   # Check graduation candidates
fw tier0 approve     # Approve a blocked destructive command
```

## Quick Reference

| Action | Command |
|--------|---------|
| **Start work** | `fw work-on "name" --type build` |
| Resume task | `fw work-on T-XXX` |
| Create task | `fw task create --name "..." --type build` |
| Update status | `fw task update T-XXX --status ...` |
| Commit changes | `fw git commit -m "T-XXX: description"` |
| Install git hooks | `fw git install-hooks` |
| Run audit | `fw audit` |
| View metrics | `fw metrics` |
| Initialize session | `fw context init` |
| Set focus | `fw context focus T-XXX` |
| Add learning | `fw context add-learning "..." --task T-XXX` |
| Diagnose issue | `fw healing diagnose T-XXX` |
| Resume state | `fw resume status` |
| Generate handover | `fw handover --commit` |
| Read last handover | `cat .context/handovers/LATEST.md` |
| Approve Tier 0 | `fw tier0 approve` |
| Project health | `fw doctor` |
| Create arc | `fw arc create <slug> --name "..." --headline-mechanic "..." --anchor T-XXXX` |
| Start arc (draft → in-progress) | `fw arc start <slug>` |
| Close arc (ship) | `fw arc close <slug> --demo <path\|url\|none> --decision "..."` |
| Abandon arc (no longer pursued) | `fw arc abandon <slug> --reason "<≥30 chars>"` |
| Focus arc | `fw arc focus <slug>` |
| List arcs | `fw arc list` |
| Show arc detail | `fw arc show <slug>` |
| Rank tasks by BVP | `fw bvp` |
| Show per-driver detail for a task | `fw bvp T-XXX` |
| Filter ranking by quadrant | `fw bvp --quadrant {hv-lc\|hv-hc\|lv-lc\|lv-hc}` |
| Change driver weight (§ACD) | `fw bvp weight --set Dn=N --rationale "..."` |
| Confirm task scores | `fw bvp confirm T-XXX` |
| Approve arc-scoped driver (§ACD) | `fw arc approve-driver <arc> "<name>" [--weight N]` |
| Surface estimator-proposed scoped drivers | `fw arc show-suggestions <arc>` |
| Driver-session prompts (propose/sharpen) | `policy/prompts/bvp-driver-session.md` (keystone — three workflows A/B/C) |
| Recover legacy consumer (pre-T-2232) | `fw consumer-recover <host> [path] [--apply] [--via {ssh,termlink}]` |

## Glossary

| Term | Definition |
|------|------------|
| **Agent** | The acting AI in a session. In the authority model it has initiative: it proposes, requests and suggests, and never decides. The task owner value `agent` and the mechanical scripts under `agents/` are separate uses of the word. |
| **Agent profile** | A named configuration of an agent: its identity and role (the T-3287 meaning). Narrower than Agent. |
| **Antifragility** | Constitutional directive #1. The system strengthens under stress — failures become learning events that improve future behavior, not just errors to recover from. |
| **Arc** | A multi-task workspace grouping work by theme. Holds the longitudinal narrative around several tasks pursuing one user-observable mechanic. Has a four-state lifecycle (`draft → in-progress → closed/abandoned`), an immutable `arc-NNN` id, and a human-readable slug. Optional — tasks without an arc remain first-class. See `012-ArcSystem.md`. |
| **D-Immutability** | The arc-system axiom that identifiers are append-only: no renumber, no reuse, no delete. Slug rename is permitted but rare. The historical record (including closed and abandoned arcs) is the artefact. |
| **Blast Radius** | The set of downstream components affected by a change. Computed by the Component Fabric via `fw fabric blast-radius`. |
| **Context Fabric** | The persistent memory system managed by the Context Agent. Stores working memory (session state), project memory (patterns, decisions), and episodic memory (task histories). Lives in `.context/`. |
| **Dispatch config** | The human-curated configuration that maps a task type to a Delegation envelope template: one YAML file per task type in `.context/project/workflows/`. Called Workflow before 2026-12-11; the path is unchanged. |
| **Enforcement Tiers** | Four levels of action governance. Tier 0: human-approved destructive actions. Tier 1: standard operations (require active task). Tier 2: human situational overrides. Tier 3: pre-approved safe operations. |
| **Episodic Memory** | Condensed history of completed tasks — what was done, what worked, what failed. Auto-generated on task completion. Stored in `.context/episodic/`. Used by agents to learn from past experience. |
| **Healing Loop** | The antifragile error-recovery cycle: classify failure, look up similar patterns, suggest recovery, log resolution. Triggered when a task enters `issues` status. See `fw healing`. |
| **Horizon** | Priority scheduling field on tasks. `now` = ready to work on, `next` = ready after current work, `later` = parked/backlog. Controls handover suggestions and task ordering. |
| **Inception** | A workflow type for exploring a problem space before committing to build. Produces a go/no-go decision with evidence. While it is being explored its recommendation reads `EXPLORING` (not ready for decision); the agent writes GO, NO-GO or DEFER only once every open question is disposed, and only then can it be handed to the human. Build tasks are created separately after a GO decision. See `050-Inceptions.md` for the lifecycle, disposition gate, scoring exception (`target_blast_radius` + VoI), three-tier adjudication, and park-state semantics. |
| **Project Memory** | Patterns, decisions, and learnings accumulated across all tasks. Persists between sessions. Stored in `.context/project/`. |
| **Sovereignty** | The human's absolute authority in the Authority Model. Humans can override anything but are accountable for the outcome. Structural gates enforce sovereignty — agents cannot bypass them. |
| **Working Memory** | Active session state: current focus, pending actions, recent context. Lives in `.context/working/`. Refreshed each session via `fw context init`. |
| **Workflow** | A process map: the BPMN maps the Workflow Designer draws, kept in a designer corpus (for example `aef-task-lifecycle`, read with `fw corpus explain`). Not the dispatch configuration (see Dispatch config). |
| **BVP (Business Value Points)** | A directive-weighted score on tasks/arcs: `Σ(driver_weight × driver_score)` where score is 0–5 and weight is 0–9. Surfaces high-value/low-cost work in the quadrant view. Adapted from Geelen 2019; see `040-ValueDrivers.md`. |
| **Value Driver** | A named dimension along which work is scored. Carries a weight (integer 0–9). Total drivers (protected + free) ≤ 9. Used alone, "driver" means value driver. See `040-ValueDrivers.md`. |
| **Free Driver** | A project-level value driver beyond the four constitutional directives. Up to 5 per project; adding a 6th triggers M1 add-one-drop-one. Managed via `fw bvp driver --add/--remove` (§ACD). |
| **Arc-Scoped Driver** | A driver registered on a single arc, distinguishing what the global directives don't capture. Cap 3 per arc, weight ≤ 6 (M2). Managed via `fw arc approve-driver` (§ACD). |
| **Driver Scoring** | The per-task act of assigning 0–5 to each driver. Calibrated to ±1 across independent scorers; rubric in `policy/bvp-scoring-rubric.md`. |
| **Quadrant** | The split of the task list on median BVP × median cost (`hv-lc`, `hv-hc`, `lv-lc`, `lv-hc`). Medians are recomputed live each invocation — no calibration thresholds to set. |

## Installation

### Quick install

```bash
curl -fsSL https://raw.githubusercontent.com/DimitriGeelen/agentic-engineering-framework/master/install.sh | bash
```

This checks prerequisites, clones to `~/.agentic-framework`, links `fw` to PATH, and runs `fw doctor`.

Set `INSTALL_DIR` to customize: `INSTALL_DIR=/opt/framework curl -fsSL .../install.sh | bash`

### Manual install

```bash
git clone https://github.com/DimitriGeelen/agentic-engineering-framework.git ~/.agentic-framework
sudo ln -sf ~/.agentic-framework/bin/fw /usr/local/bin/fw
fw doctor
```

### Verify

```bash
fw version
fw doctor
```

## Isolation Model (T-1189/G-031)

The framework supports two canonical isolation patterns:

| Pattern | Mechanism | Use case |
|---------|-----------|----------|
| **Vendored dir** | `fw init` / `fw vendor` copies framework into `.agentic-framework/` | Consumer projects (default) |
| **Shim dispatch** | `bin/fw-shim` detects project, routes to vendored copy | Multi-project environments |

**How it works:** `fw init /path/to/project` calls `do_vendor()` which copies `bin/`, `lib/`, `agents/`, `web/`, `docs/`, `.tasks/templates/`, `FRAMEWORK.md`, and `metrics.sh` into the project's `.agentic-framework/` directory. The project is then self-contained. The shim (`~/.local/bin/fw`) detects which project you're in and routes to that project's vendored copy.

**Upgrading:** `fw upgrade /path/to/project` syncs the vendored copy from the framework repo. It delegates to the same `do_vendor()` function, ensuring the same files are synced.

**Legacy patterns to avoid:**
- Manual `cp` from framework to project — use `fw vendor` instead
- Symlinks into framework repo — breaks project isolation
- Oversized global install at `~/.agentic-framework` — the shim obsoletes this

`fw doctor` checks for problematic patterns (nested vendored dirs, oversized global installs).

## Setting Up a New Project

```bash
# Initialize project (auto-detects interactive mode)
fw init /path/to/project

# Then:
cd /path/to/project
fw doctor           # Verify setup
fw context init     # Start first session
fw work-on "First task" --type build
```

### Updating the framework

From within any project that uses the framework:

```bash
fw update            # pulls latest changes into your framework installation
```

Or manually update the framework repo:

```bash
cd /path/to/agentic-engineering-framework
git pull
```

Projects reference the framework via `framework_path` in `.framework.yaml`. After updating the framework installation, all projects pointing to it will use the new version on their next `fw` invocation.
