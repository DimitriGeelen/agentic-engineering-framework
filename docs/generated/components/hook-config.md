# hook-config

> Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns.

**Type:** config | **Subsystem:** enforcement | **Location:** `.claude/settings.json`

**Tags:** `hooks`, `enforcement`, `PreToolUse`, `PostToolUse`, `configuration`

## What It Does

## Dependencies (45)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [check-active-task](/docs/generated/agents-context-check-active-task) | triggers | Task-First Enforcement Hook — PreToolUse gate for Write/Edit tools — _PreToolUse hook on Write\|Edit_ |
| [check-tier0](/docs/generated/agents-context-check-tier0) | triggers | Tier 0 Enforcement Hook — PreToolUse gate for Bash tool — _PreToolUse hook on Bash_ |
| [budget-gate](/docs/generated/budget-gate) | triggers | Block Write/Edit/Bash tool execution when context budget reaches critical level (>=170K tokens). Primary enforcement for P-009. — _PreToolUse hook on Write\|Edit\|Bash (budget-gate.sh)_ |
| [checkpoint](/docs/generated/checkpoint) | triggers | Post-tool budget monitoring. Warns at thresholds, auto-triggers handover at critical, detects compaction, manages inception checkpoints. — _PostToolUse hook on all tools (checkpoint.sh)_ |
| [error-watchdog](/docs/generated/agents-context-error-watchdog) | triggers | Error Watchdog — PostToolUse hook for Bash error detection — _PostToolUse hook on Bash_ |
| [check-dispatch](/docs/generated/agents-context-check-dispatch) | triggers | Dispatch Guard — PostToolUse hook for Task/TaskOutput result size. Warns when sub-agent results exceed safe thresholds (G-008 enforcement). — _PostToolUse hook on Task\|TaskOutput_ |
| [pre-compact](/docs/generated/agents-context-pre-compact) | triggers | Pre-Compaction Hook — Save structured context before lossy compaction — _PreCompact lifecycle hook_ |
| [post-compact-resume](/docs/generated/agents-context-post-compact-resume) | triggers | Session Resume Hook — Reinject structured context on session recovery — _SessionStart lifecycle hook (compact, resume)_ |
| [pre-compact](/docs/generated/agents-context-pre-compact) | calls | Pre-Compaction Hook — Save structured context before lossy compaction |
| [post-compact-resume](/docs/generated/agents-context-post-compact-resume) | calls | Session Resume Hook — Reinject structured context on session recovery |
| [block-plan-mode](/docs/generated/agents-context-block-plan-mode) | calls | PreToolUse hook that blocks EnterPlanMode tool calls. Enforces D-027 (plan mode prohibition) by returning exit code 2 when agent attempts to use built-in plan mode. |
| [check-active-task](/docs/generated/agents-context-check-active-task) | calls | Task-First Enforcement Hook — PreToolUse gate for Write/Edit tools |
| [check-human-ac-tick](/docs/generated/agents-context-check-human-ac-tick) | calls | T-1731: Human-AC tick guard hook (bash wrapper for the Python implementation). The fw hook dispatcher (bin/fw:4759) loads .sh files; the actual logic lives in check-human-ac-tick.py for clean diff parsing. |
| [check-arc-id](/docs/generated/agents-context-check-arc-id) | calls | T-1849: arc_id task-frontmatter validation hook (bash wrapper for Python). The fw hook dispatcher (bin/fw:5489) loads .sh files; the actual logic lives in check-arc-id.py to keep YAML parsing + arc resolution clean. |
| [check-inception-decisions](/docs/generated/agents-context-check-inception-decisions) | calls | T-1984: inception_decisions / unlocks_inception_decision validation hook (bash wrapper). The fw hook dispatcher (bin/fw:5639) loads .sh files; actual logic in check-inception-decisions.py. |
| [check-heredoc-cmd-sub](/docs/generated/agents-context-check-heredoc-cmd-sub) | calls | T-1945 — Heredoc-in-command-substitution edit-time guard. |
| [check-inception-schema](/docs/generated/agents-context-check-inception-schema) | calls | T-2188: inception frontmatter schema validation hook (bash wrapper for Python). The fw hook dispatcher loads .sh files; logic lives in check-inception-schema.py. |
| [check-tier0](/docs/generated/agents-context-check-tier0) | calls | Tier 0 Enforcement Hook — PreToolUse gate for Bash tool |
| [check-agent-dispatch](/docs/generated/agents-context-check-agent-dispatch) | calls | Agent Dispatch Gate — PreToolUse hook for Agent tool. Tracks dispatches per session, blocks 3rd+ unless approved or TermLink not installed. |
| [check-project-boundary](/docs/generated/agents-context-check-project-boundary) | calls | PreToolUse hook that blocks Write/Edit/Bash operations targeting paths outside PROJECT_ROOT. Prevents cross-project edits. Part of the project boundary enforcement gate (T-559). |
| [budget-gate](/docs/generated/budget-gate) | calls | Block Write/Edit/Bash tool execution when context budget reaches critical level (>=170K tokens). Primary enforcement for P-009. |
| [block-task-tools](/docs/generated/agents-context-block-task-tools) | calls | PreToolUse hook that blocks Claude Code built-in task/todo tools to prevent bypassing framework task governance |
| [checkpoint](/docs/generated/checkpoint) | calls | Post-tool budget monitoring. Warns at thresholds, auto-triggers handover at critical, detects compaction, manages inception checkpoints. |
| [error-watchdog](/docs/generated/agents-context-error-watchdog) | calls | Error Watchdog — PostToolUse hook for Bash error detection |
| [check-dispatch](/docs/generated/agents-context-check-dispatch) | calls | Dispatch Guard — PostToolUse hook for Task/TaskOutput result size. Warns when sub-agent results exceed safe thresholds (G-008 enforcement). |
| [loop-detect](/docs/generated/agents-context-loop-detect) | calls | PostToolUse hook: detect repetitive tool call patterns — warns when agent appears stuck in a loop (same tool+args repeated). |
| [check-fabric-new-file](/docs/generated/agents-context-check-fabric-new-file) | calls | PostToolUse hook: detect new files created by Write tool — prompts fabric registration for structural tracking. |
| [commit-cadence](/docs/generated/agents-context-commit-cadence) | calls | PostToolUse hook: monitor time since last commit — warns when commit cadence exceeds threshold (P-009 budget management). |
| [audit-task-tools](/docs/generated/agents-context-audit-task-tools) | calls | PostToolUse hook detecting TodoWrite/TaskCreate bypass (T-1115/T-1118). Advisory — warns agent when banned task tools are used. |
| [check-settings-edit](/docs/generated/agents-context-check-settings-edit) | calls | PostToolUse hook (Write\|Edit matcher) that fires an advisory L-398 reminder when .claude/settings.json is written/edited. Reminds the agent to add `bin/fw enforcement baseline` to the active task's Verification block so the canonical hash refreshes at task-close. Strictly advisory (exit 0).  Origin: T-1886 RCA Candidate B — paired with T-1887 Candidate A (template hint). The enforcement-baseline-drift class accumulated for multiple sessions across T-1849/T-1730/T-1731 before T-1886 cleaned up. |
| [check-active-completed-dup-sh](/docs/generated/agents-context-check-active-completed-dup-sh) | calls | Thin wrapper (T-2517) the fw hook dispatcher loads for the active/completed duplicate write-time guard. Execs check-active-completed-dup.py; the shell layer exists only because bin/fw's hook loader globs .sh files. |
| [check-onboarding-gate](/docs/generated/agents-context-check-onboarding-gate) | calls | T-2815 PreToolUse Write/Edit hook — refuses adding an agent-unresolvable task (owner != human but agent-unresolvable: inception workflow_type or an unticked ### Human AC) to the T-532 gated onboarding set. Bash wrapper exec's the real logic in check-onboarding-gate.py. |
| [check-rail-mcp-label](/docs/generated/agents-context-check-rail-mcp-label) | calls | T-2908: PreToolUse label gate for the MCP rail-post producer surface. |
| [check-worktree-governance-write](/docs/generated/agents-context-check-worktree-governance-write) | calls | T-3098 — Refuse governance writes from a linked git worktree. |
| [sidecar-inbox](/docs/generated/agents-context-sidecar-inbox) | calls | sidecar-inbox.sh — UserPromptSubmit hook: surface pending peer consults. |
| [check-active-completed-dup](/docs/generated/agents-context-check-active-completed-dup) | renders | PreToolUse Write\|Edit\|MultiEdit guard (T-2121 prong 1) that blocks creating .tasks/completed/T-N while .tasks/active/T-N already exists (or vice-versa) — the T-2091 active/completed divergence class. Fires only on genuine file creation; git-mv completion path never reaches it. Blocks under agent control; override FW_ALLOW_ACTIVE_COMPLETED_DUP=1 (Tier-2 logged). |
| [pl007-scanner](/docs/generated/agents-context-pl007-scanner) | registers | PostToolUse hook scanning Bash output for bare-command leakage patterns (PL-007); injects reminder when agent risks relaying raw commands to user instead of using fw task review / termlink inject push-channels |
| [check-active-task](/docs/generated/agents-context-check-active-task) | imports | Task-First Enforcement Hook — PreToolUse gate for Write/Edit tools |
| [check-dispatch](/docs/generated/agents-context-check-dispatch) | imports | Dispatch Guard — PostToolUse hook for Task/TaskOutput result size. Warns when sub-agent results exceed safe thresholds (G-008 enforcement). |
| [check-project-boundary](/docs/generated/agents-context-check-project-boundary) | triggers | PreToolUse hook that blocks Write/Edit/Bash operations targeting paths outside PROJECT_ROOT. Prevents cross-project edits. Part of the project boundary enforcement gate (T-559). |
| [check-settings-edit](/docs/generated/agents-context-check-settings-edit) | triggers | PostToolUse hook (Write\|Edit matcher) that fires an advisory L-398 reminder when .claude/settings.json is written/edited. Reminds the agent to add `bin/fw enforcement baseline` to the active task's Verification block so the canonical hash refreshes at task-close. Strictly advisory (exit 0).  Origin: T-1886 RCA Candidate B — paired with T-1887 Candidate A (template hint). The enforcement-baseline-drift class accumulated for multiple sessions across T-1849/T-1730/T-1731 before T-1886 cleaned up. |
| [check-tier0](/docs/generated/agents-context-check-tier0) | imports | Tier 0 Enforcement Hook — PreToolUse gate for Bash tool |
| [error-watchdog](/docs/generated/agents-context-error-watchdog) | imports | Error Watchdog — PostToolUse hook for Bash error detection |
| [post-compact-resume](/docs/generated/agents-context-post-compact-resume) | imports | Session Resume Hook — Reinject structured context on session recovery |
| [pre-compact](/docs/generated/agents-context-pre-compact) | imports | Pre-Compaction Hook — Save structured context before lossy compaction |

## Used By (17)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [enforcement](/docs/generated/web-blueprints-enforcement) | called_by | Flask blueprint: Enforcement |
| [self-audit](/docs/generated/agents-audit-self-audit) | read_by | Standalone framework integrity check (Layers 1-4) that does not depend on fw CLI. Verifies foundation files, directory structure, Claude Code hooks, and git hooks. |
| [audit-task-tools](/docs/generated/agents-context-audit-task-tools) | read_by | PostToolUse hook detecting TodoWrite/TaskCreate bypass (T-1115/T-1118). Advisory — warns agent when banned task tools are used. |
| [hook_absolute_paths](/docs/generated/tests-unit-hook_absolute_paths) | read_by | Regression test — .claude/settings.json hook commands must emit absolute paths (canonicalized via cd && pwd at init/upgrade time), because Claude Code resolves hook commands against the session CWD. Relative paths cascade into tool-blocks when CWD drifts. |
| [hook_producer_site_parity](/docs/generated/tests-unit-hook_producer_site_parity) | read_by | Guards that lib/init.sh:generate_claude_code_config never diverges again from the framework repo's own .claude/settings.json (the cumulative record of every 'fw hook-enable' call) — name-keyed comparison plus an explicit framework-only allowlist and a negative control proving the comparator is non-vacuous. |
| [hook-enable](/docs/generated/bin-hook-enable) | written_by | Register framework hooks in .claude/settings.json idempotently — adds { type "command", command ".agentic-framework/bin/fw hook <name>" } entries under specified event/matcher pair. Built under T-1189 to repair T-977 false-complete (G-015). |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [plugin-audit](/docs/generated/agents-audit-plugin-audit) | read_by | Scans enabled Claude Code plugins for task-system awareness. Classifies each skill/agent/command as TASK-AWARE, TASK-SILENT, or TASK-OVERRIDING based on framework governance integration. |
| [post-compact-resume](/docs/generated/agents-context-post-compact-resume) | read_by | Session Resume Hook — Reinject structured context on session recovery |
| [test-onboarding](/docs/generated/agents-onboarding-test-test-onboarding) | read_by | End-to-end onboarding flow test with 8 checkpoints: scaffold, hooks, first task, task gate, first commit, audit, self-audit, handover. Validates that fw init produces a working project. |
| [audit-yaml-validator](/docs/generated/audit-yaml-validator) | read_by | Validate all project YAML files parse correctly. Part of the audit structure section. Added as regression test after T-206 silent corruption. |
| [fw](/docs/generated/bin-fw) | read_by | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [hook-enable](/docs/generated/bin-hook-enable) | read_by | Register framework hooks in .claude/settings.json idempotently — adds { type "command", command ".agentic-framework/bin/fw hook <name>" } entries under specified event/matcher pair. Built under T-1189 to repair T-977 false-complete (G-015). |
| [sidecar-audit](/docs/generated/lib-sidecar-audit) | read_by | lib/sidecar-audit.sh — arc-011 sidecar slice 8 (T-3420). |
| [upgrade](/docs/generated/lib-upgrade) | read_by | fw upgrade - Sync framework improvements to a consumer project |
| [validate-init](/docs/generated/lib-validate-init) | read_by | Post-init validation — reads #@init: tags from init.sh and validates each creation unit exists and is correct. Called automatically at end of fw init and available as fw validate-init. |
| [arc015_capture](/docs/generated/tests-demo-arc015_capture) | read_by | arc-015 (onboarding-shape-detection) — capture the headline mechanic firing. |

---
*Auto-generated from Component Fabric. Card: `hook-config.yaml`*
*Last verified: 2026-02-20*
