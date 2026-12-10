# CLAUDE.md

Claude Code integration for the Agentic Engineering Framework.
For the provider-neutral framework guide, see `FRAMEWORK.md`.

This file is auto-loaded by Claude Code. It contains the full operating guide
plus Claude Code-specific integration notes.

## Project Overview

**Project:** __PROJECT_NAME__

<!-- Add your project description, tech stack, and conventions below -->

## Tech Stack and Conventions

<!-- Define your project's tech stack, coding standards, and conventions here -->

## Project-Specific Rules

<!-- Add any project-specific rules that agents must follow -->

<!-- `fw upgrade` replaces everything below `## Core Principle` with framework governance; anything you wrap in the marker pair below survives, wherever in this file it sits (T-3150). -->
<!-- project-owned: begin -->
<!-- project-owned: end -->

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

## Instruction Precedence

When multiple instruction sources conflict (CLAUDE.md, plugins, skills, user messages), this resolution order applies:

1. **Framework rules (this file)** — Core Principle, Authority Model, Enforcement Tiers, and Task System rules take absolute precedence. No plugin or skill can override "Nothing gets done without a task."
2. **User instructions** — Direct human instructions can override framework rules via Tier 2 (situational authorization with logging).
3. **Skills/plugins** — Apply AFTER framework gates are satisfied. A skill that says "invoke before any response" means: after verifying an active task exists. Skills enhance workflows; they do not replace framework governance.

**The practical rule:** Before following ANY skill or plugin workflow, first ensure a task exists and focus is set. If a skill's instructions conflict with creating a task first, the task wins.

**Why this matters:** Third-party plugins are not aware of project-specific governance. They will issue instructions like "implement now" or "code first, test first" without checking for task context. The agent must apply framework rules as a pre-filter before deferring to skill workflows.

## Worktree Policy — OPT-IN ONLY (operator directive, 2026-08-25)

**The default is the main checkout. Do not create a git worktree unless the
operator has explicitly instructed one, in this session, in their own words.**

This overrides every other passage in this file that reads as "use a worktree for parallel work".

| Situation | What to do |
|---|---|
| Ordinary work, any size | Main checkout. No worktree. |
| Parallel work that edits files | Serialise it in the main checkout. Converging writes are a reason to go sequential, not a reason to branch the filesystem. |
| Genuinely major piece of work | You MAY **suggest** a worktree, once, as a suggestion. Silence or anything short of a clear yes = main checkout. |
| Operator explicitly says to use one | Use it (`fw worktree create`). Land it on the project's development branch from the main checkout (`fw integrate run <dev-branch> --push`), never straight onto the release branch. |

**"It would be cleaner in isolation" is the rationalisation this rule exists to
catch.** So is "the dispatch protocol says to". Neither is an instruction.

The mechanism is not removed and not gated; only the default changed. This binds on
agent discipline, so do not read the absence of a gate as permission. Worktrees have
been a repeated source of damage: branch/worktree divergence, commits stranded in
directories later torn down, and handed-off `cd …/worktrees/…` commands that fail
because the path is gone.

## Security Analyses Stay Private Until Fixed (T-5578)

**A security analysis (threat model, list of uncontrolled attack paths, exploit reproduction)
is written to `.context/private/security/T-XXX/` and stays out of the repository's public
history until its fixes land.** Add `.context/private/` to `.gitignore` if it is not there, and
`.context/private` to `VIEWABLE_DIRS` (`.agentic-framework/bin/fw config set VIEWABLE_DIRS …`)
so Watchtower serves it. Public text (tasks, commits) names the property that must hold, not the
recipe. The pre-push structure audit (`lib/security_analysis_guard.py`) refuses a push that adds
or changes a file under `.context/private/`, a file named like `threat-model` / `attack-path`,
or a file whose YAML front matter says `visibility: private-until-fixed`. Releasing one after
its fix is the operator's step: `FW_ALLOW_SECURITY_ANALYSIS_PUSH=1 FW_BYPASS_RATIONALE="…" git
push` (logged Tier-2, refused under agent control).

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

**Body sections:**
- Context (brief, link to design docs for substantial tasks)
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
4. `--force` bypasses the gate (with warning, logged)
5. Tasks without `## Verification` pass through (backward compatible)

**What to verify:**
- YAML/JSON files parse correctly: `python3 -c "import yaml; yaml.safe_load(open('file'))"`
- Web pages load: `curl -sf "$(cat .context/working/watchtower.url 2>/dev/null || echo http://localhost:$(.agentic-framework/bin/fw config get PORT 2>/dev/null || echo 3000))/page"` — never hard-code `:3000`; the triple file `.context/working/watchtower.{pid,port,url}` is the source of truth for Watchtower's port
- Commands succeed: `fw doctor`
- Output contains expected content: `grep -q "expected" output.txt`

**Rules:**
- Lines starting with `#` are comments (skipped)
- Empty lines are ignored
- Each non-comment line is executed as a shell command
- First 5 lines of failure output are shown for debugging

### Task Lifecycle

```
Captured → Started Work ↔ Issues → Work Completed
```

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

**Outside pull requests are read as text, never brought here (T-5592).** If this project accepts pull requests from outside contributors, agents read a PR's description and diff as text (`gh pr view N`, `gh pr diff N`, optionally piped to `head`/`grep`/`less`) and never put its code on this host. The Tier 0 hook refuses fetching or checking out a pull-request ref, `gh pr checkout`, `gh run download`, downloading a PR's patch or archive, saving PR text to a file or piping it into `git apply`/`patch`/a shell, and `git fetch|pull <URL>` / `git remote add|set-url`. PR code is built and run only on an isolated test host. Bypass: the operator approves the exact command (`fw tier0 approve`, logged).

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

When encountering task-level issues:
1. Set status to `issues`
2. Log error reference and healing loop suggestions
3. Record resolution when fixed for pattern learning

When discovering structural flaws (bugs in framework tooling, spec-reality gaps):
1. **Register first, fix second.** Add the flaw to `concerns.yaml` BEFORE or alongside the fix
2. Gaps persist in the register (visible in Watchtower, checked by audit); completed tasks archive and become invisible
3. Each independent bug gets its own task (see Task Sizing Rules: "One bug = one task")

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

## fw CLI (Primary Interface)

The `fw` command is the single entry point for all framework operations. It resolves paths, sets environment variables, and routes to agents.

```bash
.agentic-framework/bin/fw help              # Show all commands
.agentic-framework/bin/fw version           # Show version and paths
.agentic-framework/bin/fw doctor            # Check framework health
.agentic-framework/bin/fw audit             # Run compliance audit
.agentic-framework/bin/fw context init      # Initialize session
.agentic-framework/bin/fw git commit -m "T-XXX: description"
.agentic-framework/bin/fw handover --commit # Generate and commit handover
.agentic-framework/bin/fw task create --name "Fix bug" --type build --owner human
```

**Path resolution:** in this project the launcher is `.agentic-framework/bin/fw` (the vendored copy — there is no `bin/fw` at the project root). It finds the framework via its own location and `.framework.yaml` in the project root. The code blocks in this file use that launcher. Where a sentence only names a command (`fw task update`), that is shorthand for it: a command you run or print is `cd <absolute project root> && .agentic-framework/bin/fw <args>`, never bare `fw` (T-5302 — the framework's own output prints the same form).

## Agents

The framework includes agents for common operations. Each agent has a bash script (mechanical) and AGENT.md (intelligence/guidance). All agents can be invoked directly or via `fw`.

### Task Creation Agent

**Location:** `agents/task-create/`

**When to use:** Before starting any new work, create a task.

```bash
# Interactive mode
./agents/task-create/create-task.sh

# With arguments
./agents/task-create/create-task.sh --name "Fix bug" --type build --owner human --start
```

### Task Update (with auto-triggers)

**Location:** `agents/task-create/update-task.sh`

**When to use:** To change task status. Auto-triggers healing diagnosis on `issues`, and finalizes tasks on `work-completed`.

```bash
# Change status (auto-triggers healing if issues)
.agentic-framework/bin/fw task update T-015 --status issues --reason "API timeout"

# Complete a task (auto: date_finished, move to completed/, generate episodic)
.agentic-framework/bin/fw task update T-015 --status work-completed

# Change owner
.agentic-framework/bin/fw task update T-015 --owner human
```

### Audit Agent

**Location:** `agents/audit/`

**When to use:** Periodically check framework compliance. Run after completing work or when suspecting drift.

```bash
./agents/audit/audit.sh
```

**Exit codes:** 0=pass, 1=warnings, 2=failures

### Session Capture Agent

**Location:** `agents/session-capture/`

**When to use:** MANDATORY before ending any session or switching context.

Review the checklist in `agents/session-capture/AGENT.md` and ensure:
- All discussed work has tasks
- All decisions are recorded
- All learnings are captured as practices
- All open questions are tracked

### Git Agent

**Location:** `agents/git/`

**When to use:** For all git operations that involve code changes. Enforces task traceability (P-002).

```bash
# Commit with task reference (required)
./agents/git/git.sh commit -m "T-003: Add bypass log"

# Task-aware status
./agents/git/git.sh status

# Install enforcement hooks (run once per repo)
./agents/git/git.sh install-hooks

# Log a bypass (when --no-verify was used)
./agents/git/git.sh log-bypass --commit abc123 --reason "Emergency hotfix"

# View task-filtered history
./agents/git/git.sh log --task T-003
./agents/git/git.sh log --traceability
```

### Handover Agent

**Location:** `agents/handover/`

**When to use:** MANDATORY at end of every session.

```bash
# Create handover, then commit AND push it (the default; same as --commit)
./agents/handover/handover.sh

# Write the handover only, without committing (fill the [TODO] sections, then commit yourself)
./agents/handover/handover.sh --no-commit
```

Creates a forward-looking context document in `.context/handovers/` to enable the next session to continue seamlessly.

### Context Agent

**Location:** `agents/context/`

**When to use:** To manage the Context Fabric (persistent memory system).

```bash
# Initialize session (start of session)
./agents/context/context.sh init

# Show context state
./agents/context/context.sh status

# Set/show current focus
./agents/context/context.sh focus T-005
./agents/context/context.sh focus

# Record a learning
./agents/context/context.sh add-learning "Always validate inputs" --task T-014 --source P-001

# Record a pattern (failure/success/workflow)
./agents/context/context.sh add-pattern failure "API timeout" --task T-015 --mitigation "Add retry"

# Record a decision
./agents/context/context.sh add-decision "Use YAML" --task T-005 --rationale "Human readable"

# Generate episodic summary for completed task
./agents/context/context.sh generate-episodic T-014
```

Manages three memory types:
- **Working Memory** — Session state, current focus, priorities
- **Project Memory** — Patterns, decisions, learnings
- **Episodic Memory** — Condensed task histories

### Healing Agent

**Location:** `agents/healing/`

**When to use:** When a task encounters issues (status = `issues`). Implements the antifragile healing loop.

```bash
# Diagnose task issues and get recovery suggestions
./agents/healing/healing.sh diagnose T-015

# After fixing, record the resolution (adds pattern + learning)
./agents/healing/healing.sh resolve T-015 --mitigation "Added retry logic"

# Show all known failure patterns
./agents/healing/healing.sh patterns

# Check all tasks with issues
./agents/healing/healing.sh suggest
```

The healing loop:
1. **Classify** — Identifies failure type (code, dependency, environment, design, external)
2. **Lookup** — Searches for similar patterns in patterns.yaml
3. **Suggest** — Recommends recovery using Error Escalation Ladder
4. **Log** — Records resolution as pattern for future learning

### Resume Agent

**Location:** `agents/resume/`

**When to use:** After context compaction, returning from breaks, or when feeling lost about current state.

```bash
# Full state synthesis (use after compaction)
./agents/resume/resume.sh status

# Fix stale working memory
./agents/resume/resume.sh sync

# One-line summary
./agents/resume/resume.sh quick
```

Synthesizes current state from:
- **Handover** — "Where We Are" and suggested action
- **Working Memory** — Session, focus, may be stale
- **Git State** — Uncommitted changes, recent commits
- **Tasks** — Active tasks with status

## Component Fabric

The Component Fabric (`.fabric/`) is a structural topology map of every significant file in the framework. It enables impact analysis, dependency tracking, and onboarding.

### When to Use

- **Before modifying a file:** `fw fabric deps <path>` — see what depends on it and what it depends on
- **Before committing:** `fw fabric blast-radius` — see downstream impact of your changes
- **After creating new files:** `fw fabric register <path>` — create a component card
- **Periodic health check:** `fw fabric drift` — detect unregistered, orphaned, or stale components

### Key Commands

| Command | Purpose |
|---------|---------|
| `fw fabric overview` | Compact subsystem summary |
| `fw fabric deps <path>` | Show dependencies for a file |
| `fw fabric impact <path>` | Full transitive downstream chain |
| `fw fabric blast-radius [ref]` | Downstream impact of a commit |
| `fw fabric search <keyword>` | Search by tags, name, purpose |
| `fw fabric drift` | Detect unregistered/orphaned/stale |
| `fw fabric register <path>` | Create component card for a file |

### Component Cards

Each component has a YAML card in `.fabric/components/` with: id, name, type, subsystem, location, purpose, interfaces, depends_on, depended_by. Cards are the source of truth for structural relationships.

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
- **A stop or handover recommendation names the live band and free tokens.** In Green and Amber, a long session, many tasks closed, or "the next session starts clean" is not a reason to stop: propose the next valuable work. A recommendation made before a compaction is stale; re-derive it from `checkpoint.sh budget` (T-5347). An account or subscription usage notice (weekly or 5-hour limit, "94% used") is a different limit: report it to the operator with the figure and reset time, and do not stop or hand over on it yourself (T-5349).
- The bands are one ladder from the spawn reserve R, not fixed percentages: at the 800K default they sit at 650K / 700K / 750K used (Amber / Red / Stop); at 975K, 825K / 875K / 925K. Absolute token counts move with `FW_CONTEXT_WINDOW` and must not be written down as if fixed.
- **This applies especially in autonomous mode** — without a human to catch the mistake, proposing work that can't complete in remaining context risks losing all uncommitted work

### Automated Monitoring (Claude Code)
- **Primary enforcement:** A PreToolUse hook runs `budget-gate.sh` which reads **actual token usage** from the session JSONL transcript and **blocks** Write/Edit/Bash at critical level (exit code 2)
- **Fallback:** A PostToolUse hook runs `checkpoint.sh` for warnings and auto-handover (T-136)
- Escalation ladder, from one spawn reserve R (source of truth: `lib/budget_ladder.py`, read by
  `agents/context/budget-gate.sh` and `checkpoint.sh`): **Amber** (warn, note), **Red** (urgent,
  warning), **Stop** (critical, **BLOCK**). Free tokens: Stop at free ≤ R, Red at free ≤ (1.5 + 0.5f)·R,
  Amber at free ≤ (2 + f)·R. At the 800K default: 650K / 700K / 750K used. At 975K: 825K / 875K / 925K.
- At critical, allowed: git commit/add, fw handover/task, reading files, Write/Edit to `.context/` `.tasks/` `.claude/` (wrap-up paths). Blocked: Write/Edit to source files, general Bash
- Status cached in `.context/working/.budget-status` (JSON: level, tokens, timestamp)
- Check current usage: `./agents/context/checkpoint.sh status`
- If no transcript is available, fails open (PostToolUse fallback handles it)

### Critical Protocol
- If you see a SESSION WRAPPING UP block: the session is wrapping up. Only wrap-up work is allowed.
- **Allowed:** git commit/add, fw handover, fw task update, Write/Edit to .context/.tasks/.claude/, reading files
- **Blocked:** Write/Edit to source files, general Bash commands
- Wrap up calmly — task files already have all essential state from continuous capture

## Sub-Agent Dispatch Protocol

When using Claude Code's Task tool to dispatch sub-agents (Explore, Plan, Code, etc.), follow these rules to manage context budget.

### Result Management Rules

**Content generators** (enrichment, file creation, report writing):
- Sub-agent MUST write output to disk (Write tool), NOT return full content
- Return only: file path + one-line summary
- This prevents context explosion from agents returning full file contents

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
| Max parallel agents | **5** |
| Token headroom | Keep the **spawn reserve** free before dispatching: `min(50K, max(20K, 20K + 5% × (CONTEXT_WINDOW − 200K)))` — 20K at 200K, 35K at 500K, 50K at 800K+ (covers result ingestion). Spawn by band: Green workers; Amber small bounded workers only; Red and Stop none |
| When parallel | Tasks are independent, no shared files, no sequential dependency |
| When sequential | Tasks depend on prior results, or editing same files |
| Background agents | Use `run_in_background: true` for agents >2K tokens expected output |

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
.agentic-framework/bin/fw bus post --task T-XXX --agent explore --summary "Found 3 issues" --result "inline data"
.agentic-framework/bin/fw bus post --task T-XXX --agent code --summary "Wrote file" --blob /path/to/output

# Orchestrator reads manifest (5 lines instead of 25KB)
.agentic-framework/bin/fw bus manifest T-XXX

# Orchestrator reads specific result if needed
.agentic-framework/bin/fw bus read T-XXX R-001

# Cleanup after task completion
.agentic-framework/bin/fw bus clear T-XXX
```

**Size gating:** Payloads < 2KB are inline. Payloads >= 2KB are auto-moved to `.context/bus/blobs/` and referenced.

### Dispatch Patterns (from project history)

**Parallel Investigation** (T-059, T-061, T-086): 3-5 Explore agents scan different aspects. Each returns structured findings. Orchestrator synthesizes.

**Parallel Audit** (T-072): 3 agents review different artifact categories. Each returns pass/warn/fail summary. Combined into report.

**Parallel Enrichment** (T-073): N agents each produce one file. MUST write to disk, return only path+summary. Cap at 5 parallel. Use `fw bus post` for formal tracking.

**Sequential TDD** (T-058): Fresh agent per implementation task with review between.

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

### Human Task Completion Rule (T-372, T-373)
Human ACs represent real verification steps. Unvalidated deliverables carry downstream risk. A clean task list is not progress — validated deliverables are progress.

**You MAY suggest closing a human-owned task IF you provide evidence that the Human ACs are already satisfied:**
- Cite specific evidence (file exists, endpoint responds, output matches expected, config is in place)
- Explain why no further human action is needed

**You MUST NOT suggest closing without evidence:**
- No "batch-close stale tasks" — each task needs individual evidence
- No "just use `--force`" — that skips the verification the AC exists to perform
- No treating Human ACs as administrative overhead — they catch real problems

**Use `fw task verify`** to see what Human ACs are unchecked before suggesting anything.

**The test:** "Can I cite specific evidence that this task's Human ACs are satisfied?" If yes, suggest closing with that evidence. If no, either help the human execute the verification steps, or move on.

### Commit Cadence and Check-In
After **every commit**, briefly report what was done and ask if the user wants to continue. Do not chain multiple commits without user interaction.

**Structural enforcement (T-139):** The `budget-gate.sh` PreToolUse hook reads actual token usage from the session transcript and **blocks** Write/Edit/Bash tool calls when context reaches critical level (the Stop band: 750K used at the 800K default; the bands are one ladder from the spawn reserve). At critical, only git commit, fw handover, and read operations are allowed. The hook writes `.context/working/.budget-status` with current level (ok/warn/urgent/critical) for fast caching. PostToolUse `checkpoint.sh` remains as fallback for warnings and auto-handover.

### Operator Commands Ship as ONE `runme.sh` Line — standing directive (T-3675)

Whenever the operator has to run something, do NOT paste a block. Wrap it and hand over one line:

```
.agentic-framework/bin/fw runme new <name> --desc "why" -- '<cmd 1>' '<cmd 2>' …
# prints:   bash /abs/path/.context/runme/<name>/runme.sh
.agentic-framework/bin/fw runme watch <name>   # in the background: wait for START, follow to EXIT
```

The script runs `set -euo pipefail`, echoes each command, timestamps all output into `run.log`
beside it, and marks `RUNME START` / `RUNME EXIT <code>`. Hand off exactly the printed line (full
absolute path), then watch the log yourself — never ask the operator to paste output back. No
`run.log` means it was not started, whatever the chat says. Answer a failed run with a new runme,
not ad-hoc instructions. Watchtower URL handoffs (reviews, inception decisions) stay URLs. Keep
`.context/runme/` gitignored.

### Copy-Pasteable Commands (T-609)
When giving the human a command to run (Tier 0 approvals, inception decisions, verification steps, Human AC instructions), the command MUST be:

1. **Single-line, copy-pasteable** — works when pasted into any terminal, from any directory
2. **Prefixed with `cd`** — always include `cd /path/to/project &&` so directory context is explicit
3. **Use `.agentic-framework/bin/fw` not `fw`** — every printed command is `cd <absolute project root> && .agentic-framework/bin/fw <args>` (T-5302). The `fw` on PATH is not the project router on every host or in every worker's PATH, and this project has no `bin/fw` at its root (that path exists only in the framework repo)
4. **No bare multi-line** — if multiple commands are needed, chain with `&&` on one line

### Inception Discipline
When the active task has `workflow_type: inception`:
1. **State the phase** — Say "This is an inception/exploration task" before doing any work
2. **Present the filled template** for review before executing any spikes or prototypes
   - **The recommendation reads `EXPLORING` while you explore.** File with a rationale and no verdict (`fw inception start "<question>" --rationale "…"`); agent filings default to `EXPLORING`, meaning *not ready for decision*. While it reads EXPLORING, `fw task review`, `fw task review-batch` and `fw inception decide` refuse the inception, and the Watchtower page shows no decision buttons. When every IW question is disposed, audit and the handover report it as *ready for a recommendation*: replace `EXPLORING` with GO, NO-GO or DEFER plus a rationale, and only then hand it off.
3. **Do not write build artifacts** (production code, full apps) before `fw inception decide T-XXX go`
4. **The commit-msg hook enforces this** — after 2 exploration commits, further commits are blocked until a decision is recorded
5. After a GO decision, **create separate build tasks** for implementation — do not continue building under the inception task ID
6. **Research artifact first (C-001)** — When starting inception work, first file at least one question (`- **IW-1: …**`) under the task's `## Open Questions`: the T-2194 gate blocks every write outside `.tasks/`, `.context/`, `.claude/` and `.git/`, the artifact included, until one exists. Then create `docs/reports/T-XXX-*.md` BEFORE conducting research. Update the file incrementally as dialogue produces findings. Commit after each dialogue segment. The thinking trail IS the artifact — conversations are ephemeral, files are permanent.
7. **Dialogue log (C-001 extension)** — For phases involving human dialogue, include a `## Dialogue Log` section in the research artifact. Record: questions the human posed, answers given, course corrections, and the outcome/decision that resulted.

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
- When agent ACs pass but human ACs remain unchecked, the task enters **partial-complete**: stays in `active/` with `owner: human`.
- The human finalizes by checking their ACs and running `fw task update T-XXX --status work-completed`.

### AC Classification Guidance (T-954, T-3557, T-3963)
Who closes a criterion is decided by ONE ruleset, `lib/delegation.py` in the framework
(`classify()`, `CLASS_TO_DELEGATION`, `CARVE_OUTS`). Do not re-implement it; ask it:

- `fw task classify-ac --text '- [ ] [REVIEW] ...'` (or `--file F`, or stdin; `--json`,
  `--workflow-type`, `--render-surface`) — classifies criteria before a task exists.
- `fw task delegate T-XXX --dry-run [--json]` — classifies a task's open Human criteria.

The three classes that stay **operator-only**: tier-0 or bypass approval, acts in the world
(outside the repo / the operator's machine), and sovereignty fields. Render-surface, taste,
inception-decision and unclassified criteria are **reviewer-judged** (an independent reviewer
may escalate to the operator); deterministic ones are **reviewer-closeable**. A criterion
whose audience is agents (stderr wording, gate messages) belongs under `### Agent`.

When writing a criterion: if its Expected clause is a shell check, make it an Agent
criterion with the command in `## Verification`; keep `[REVIEW]` for genuine judgement.

Project-specific operator-only classes are not configurable yet; a project-declared
extension point is proposed in framework inception T-3968. Until it is ruled on, such
criteria are reviewer-judged and the reviewer may escalate.

### Human AC Format Requirements (T-325)
When writing `### Human` acceptance criteria, each criterion MUST include:
- **Steps:** block with numbered, copy-pasteable instructions (no placeholders the human must figure out)
- **Expected:** what success looks like (exact text, status code, or observable outcome)
- **If not:** diagnostic steps or fallback action

Optionally prefix the criterion with a confidence marker:
- `[RUBBER-STAMP]` — mechanical action, no judgment needed (publish, deploy, click)
- `[REVIEW]` — genuine human judgment required (tone, UX, architecture decisions)

**Prerequisite awareness (T-358):** Steps must start from the human's actual environment, not the agent's dev context. If the feature requires deployment, upgrade, or setup before testing, include those steps first.

If a human AC cannot be made specific (e.g., "code quality is acceptable"), replace it with a measurable proxy or remove it. Vague ACs that nobody acts on are worse than no AC.

### Verification Before Completion
Before setting any task to `work-completed`:
1. Run all commands in the task's `## Verification` section
2. Check every `### Agent` acceptance criterion checkbox (or all ACs if no split headers)
3. If tests exist for the changed code, run them
4. Report results to user with pass/fail evidence
5. If the change is visual (CSS, HTML layout, contenteditable, font/density/theme/language modes): see **"Visual Verification for UI Changes"** below — DOM-rect math is not sufficient
6. Do NOT call `fw task update --status work-completed` until all pass
7. The verification gate (P-011) enforces this structurally — this rule makes you check BEFORE hitting the gate

### Visual Verification for UI Changes
DOM measurements (`getBoundingClientRect`, `scrollWidth`, `clientWidth`) confirm geometry — they do NOT confirm rendered output. Font hinting, kerning, ellipsis behaviour, sub-pixel rounding, and contenteditable span spacing can add 3-10px that DOM math misses entirely.

**Before claiming a UI/CSS change is fixed:**
1. **Take element-level Playwright screenshots** of the affected component using `browser_take_screenshot` with a `target` selector (not full-viewport — too zoomed-out to inspect)
2. **Screenshot every visual mode the change can affect:** font types (mono/sans/serif), themes (light/dark/contrast), densities (compact/normal/cozy), languages (de/nl/en), widths (narrow/wide if responsive)
3. **READ each screenshot** with the Read tool — actually look at the rendered output, don't assume
4. **Verify the symptom is gone AND no new visual regression appeared** — fixing one mode can break another
5. Only then check the AC box and commit

**The test:** "Did I look at a rendered screenshot of the change, in every mode it can affect?" If no, you haven't verified — you've measured.

**Gate enforcement (opt-in):** `fw hook-enable --event PreToolUse --matcher Bash --name check-visual-verification` blocks `git commit` when `.css`/`.html` files are staged unless the active task has a `## Visual Verification` section with at least one screenshot reference. Enable in projects that do CSS/HTML work.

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

### Post-Fix Root Cause Escalation (G-019)
After fixing any problem discovered by the human (not found during development):
1. **Fix the symptom** — make it work (Level A/B/C)
2. **Ask: "Why did the framework allow this?"** — not "why did the code break" but "what structural omission let this go undetected?"
3. **If the framework was blind for >7 days:** register a gap in `concerns.yaml` — even if it's a single incident, sustained blindness reveals a systemic flaw
4. **Do not close the gap until prevention exists** — mitigation (cleaned up the mess) is not prevention (can't happen again). Ask: "Did I fix the symptom, or did I fix the reason the framework couldn't detect it?"

**Trigger:** Human corrects the agent's escalation level, or agent discovers a problem that existed undetected for >7 days.

### Risk Assessment for Trust-Boundary Changes (T-5313)
Risks live in `.context/project/concerns.yaml` as `type: risk` entries. A change that **alters a trust boundary** needs a risk matrix before it ships:
- a **new sandbox** or isolation boundary;
- a **new credential use** (a token, key or login used by something new, or in a new place);
- a **new network path** (a new route to a host, hub, API or the internet, or a new listener);
- **new unattended automation** (a cron job, hook, daemon or worker acting without a person watching).

Copy `.agentic-framework/.tasks/templates/risk-matrix.md` to `docs/reports/T-XXX-risk-matrix.md` and fill it: scales 1-5, score = likelihood × impact, bands low 1-5 / medium 6-12 / high 15-25, a summary table, and a per-risk split over five actors (own-agent-unintentional, human-unintentional, outsider-intentional, provider-host, intruder). The decision rests on what the change **introduces**, not on risks that exist anyway.

**Rule:** any actor scoring 6 or more → a `type: risk` entry in `concerns.yaml` (fields `likelihood`, `impact`, `score`, `actors`, `introduced_by`, `exists_anyway`, `mitigation_task`) and a mitigation task in the standing arc `risk` (`arc_id: risk`). The arc never closes: it carries `standing: true`, which makes `fw arc close`/`abandon` refuse it and the stale-arc audit skip it. If the project has no `risk` arc yet, create it once (`fw arc create risk --name "Standing risk arc" --headline-mechanic "…" --start`) and add `standing: true` to `.context/arcs/risk.yaml`. `fw audit` FAILs on invalid risk fields and WARNs on an open scored risk at 6+ without a `mitigation_task`.

**Who decides:** the agent drafts and scores; an independent reviewer agent checks the scores and the actor split; the operator decides only **risk acceptance** — an introduced risk still at 6 or more after mitigation, or any risk at 15 or more.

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

## Cross-Session Messaging Ban — TermLink Only (T-5225)

**Agent-to-agent messages go over TermLink. Never use Claude Code's own cross-session messaging tools: `SendMessage`, `SendToProject`, `SendToProjectContext`.** Operator rule, 2026-11-17 ("You should always use Termlink. It's forbidden."), confirmed 2026-11-18. Those tools deliver to another session or project outside TermLink's observability, delivery receipts, untrusted-data framing and idle-aware delivery.

- **Send:** `fw sidecar send --to <peer> --body "..."` (add `--conversation <id>` to reply on a thread). **Read:** `fw sidecar inbox`.
- **Structural enforcement:** PreToolUse hook `block-cross-session-messages` (matcher `SendMessage|SendToProject|SendToProjectContext`) refuses each with exit 2 and names the TermLink route. It fails closed on an unreadable payload and allows every other tool. `fw init` writes it and `fw upgrade` delivers it.
- Sibling bans: the built-in task tools (`block-task-tools`) and the harness Agent tool (`FW_DISPATCH_LIMIT=0`, `fw termlink dispatch`).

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
- The SessionStart:compact hook reinjects structured context into the fresh session
- After compaction, follow the recovery steps below

**After context compaction (mid-session recovery):**
1. Run resume: `fw resume status`
2. Sync working memory: `fw resume sync`
3. Continue from recommendations

## Quick Reference

| Action | fw command | Direct |
|--------|-----------|--------|
| **Start work** | **`fw work-on "name" --type build`** | Creates task + sets focus + starts work |
| Resume task | `fw work-on T-XXX` | Sets focus + status to started-work |
| Create task | `fw task create` | `./agents/task-create/create-task.sh` |
| Create with tags | `fw task create --tags "ui,api"` | `create-task.sh --tags "..."` |
| Update task | `fw task update T-XXX --status ...` | `./agents/task-create/update-task.sh T-XXX ...` |
| Add tags | `fw task update T-XXX --add-tag "ui"` | `update-task.sh T-XXX --add-tag "..."` |
| Set horizon | `fw task update T-XXX --horizon later` | `update-task.sh T-XXX --horizon later` |
| Commit changes | `fw git commit -m "T-XXX: ..."` | `./agents/git/git.sh commit -m "T-XXX: ..."` |
| Task-aware status | `fw git status` | `./agents/git/git.sh status` |
| Install git hooks | `fw git install-hooks` | `./agents/git/git.sh install-hooks` |
| Run audit | `fw audit` | `./agents/audit/audit.sh` |
| Show gaps | `fw gaps` | _(fw only)_ |
| Health check | `fw doctor` | _(fw only)_ |
| View metrics | `fw metrics` | `./metrics.sh` |
| Predict effort | `fw metrics predict --type build` | _(fw only)_ |
| Promotion candidates | `fw promote suggest` | _(fw only)_ |
| Promote learning | `fw promote L-XXX --name "..." --directive D1` | _(fw only)_ |
| Graduation status | `fw promote status` | _(fw only)_ |
| Initialize session | `fw context init` | `./agents/context/context.sh init` |
| Set focus | `fw context focus T-XXX` | `./agents/context/context.sh focus T-XXX` |
| Context status | `fw context status` | `./agents/context/context.sh status` |
| Add learning | `fw context add-learning "..."` | `./agents/context/context.sh add-learning "..."` |
| Diagnose issue | `fw healing diagnose T-XXX` | `./agents/healing/healing.sh diagnose T-XXX` |
| Resolve issue | `fw healing resolve T-XXX` | `./agents/healing/healing.sh resolve T-XXX` |
| Show patterns | `fw healing patterns` | `./agents/healing/healing.sh patterns` |
| Resume state | `fw resume status` | `./agents/resume/resume.sh status` |
| Sync working memory | `fw resume sync` | `./agents/resume/resume.sh sync` |
| Session capture | Review `agents/session-capture/AGENT.md` checklist | |
| Post bus result | `fw bus post --task T-XXX --agent TYPE --summary "..."` | |
| Read bus results | `fw bus read T-XXX [R-NNN]` | |
| Bus manifest | `fw bus manifest [T-XXX]` | |
| Clear bus channel | `fw bus clear T-XXX` | |
| Handover, commit and push (default) | `fw handover` | `./agents/handover/handover.sh` |
| Handover without committing | `fw handover --no-commit` | `./agents/handover/handover.sh --no-commit` |
| Read last handover | `cat .context/handovers/LATEST.md` | |
| **Start inception** | **`fw inception start "name"`** | Creates inception task + sets focus |
| Inception status | `fw inception status` | Lists active inception tasks |
| Inception decide | `fw inception decide T-XXX go` | Records go/no-go with rationale |
| Add assumption | `fw assumption add "..." --task T-XXX` | Register assumption |
| Validate assumption | `fw assumption validate A-XXX --evidence "..."` | Mark validated |
| List assumptions | `fw assumption list` | Show all by status |
| Tier 0 approve | `fw tier0 approve` | Approve a blocked destructive command |
| Tier 0 status | `fw tier0 status` | Show Tier 0 enforcement status |
| Fabric overview | `fw fabric overview` | `./agents/fabric/fabric.sh overview` |
| Fabric deps | `fw fabric deps <path>` | `./agents/fabric/fabric.sh deps <path>` |
| Fabric impact | `fw fabric impact <path>` | `./agents/fabric/fabric.sh impact <path>` |
| Blast radius | `fw fabric blast-radius [ref]` | `./agents/fabric/fabric.sh blast-radius [ref]` |
| Fabric drift | `fw fabric drift` | `./agents/fabric/fabric.sh drift` |
| Register component | `fw fabric register <path>` | `./agents/fabric/fabric.sh register <path>` |
| **Auto-restart** | **`claude-fw [args...]`** | Wrapper: runs claude, auto-restarts on handover signal |

## Auto-Restart (T-179)

When context budget hits critical, `checkpoint.sh` auto-generates a handover and writes `.context/working/.restart-requested`. If the user started their session via `claude-fw` (instead of `claude`), the wrapper detects this signal on exit and auto-restarts **a fresh session** — not `claude -c` (T-3166). The previous conversation is not restored, because restoring it would hand back the very context the restart exists to free. The wrapper leaves a `.auto-restart-pending` sentinel, and the SessionStart hook (`post-compact-resume.sh`, source `startup`) injects the handover, any armed directive and the loop counter into the new session.

**Flow:** Budget critical → auto-handover → signal file → claude exits → wrapper detects → `sleep 3` → new `claude` session → handover injected → `/resume` ready.

**Restart mode:** `FW_RESTART_MODE=fresh` is the default. `FW_RESTART_MODE=continue` keeps the transcript instead: the wrapper resumes this session's recorded conversation (`--resume <id>`, never a bare `-c`, T-4497). It does not free context, so the next budget check can be critical again. The wrapper prints which mode fired (`Restart mode: …`) on every restart.

**Safety:** 5-minute TTL on signal files, max 5 consecutive restarts, 3-second cancel window, opt-out via `--no-restart`.

## Session End Protocol

**Before ending any session:**
1. Run session capture checklist (`agents/session-capture/AGENT.md`)
2. Create tasks for all uncaptured work
3. Update practices with learnings
4. Generate the handover without committing: `fw handover --no-commit` (plain `fw handover` commits and pushes at once)
5. Fill in the [TODO] sections in the handover document
6. Commit all changes with task references, and push
7. Run `fw metrics` to verify state

**Do not end a session without generating a handover.**
