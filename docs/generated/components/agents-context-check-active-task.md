# check-active-task

> Task-First Enforcement Hook — PreToolUse gate for Write/Edit tools

**Type:** script | **Subsystem:** context-fabric | **Location:** `agents/context/check-active-task.sh`

## What It Does

Task-First Enforcement Hook — PreToolUse gate for Write/Edit/Bash tools
Blocks file modifications when no active task is set in focus.yaml.
Exit codes (Claude Code PreToolUse semantics):
0 — Allow tool execution
2 — Block tool execution (stderr shown to agent)
Receives JSON on stdin with tool_name and tool_input.
For Write/Edit: checks tool_input.file_path
For Bash: checks tool_input.command against safe-command allowlist (T-650)
Exempt paths (framework operations that don't need task context):
.context/   — Context fabric management

## Dependencies (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [safe-commands](/docs/generated/agents-context-lib-safe-commands) | calls | Allowlist of safe bash commands for task gate bypass — git status, ls, cat, grep etc. that dont need an active task. |
| [paths](/docs/generated/lib-paths) | calls | Centralized path resolution for the framework. Sets FRAMEWORK_ROOT, PROJECT_ROOT, TASKS_DIR, CONTEXT_DIR. Replaces the 3-line SCRIPT_DIR/FRAMEWORK_ROOT/PROJECT_ROOT pattern previously duplicated across 25+ agent scripts. Also sources lib/compat.sh for cross-platform helpers. |
| [config](/docs/generated/lib-config) | calls | Resolves framework configuration values using 3-tier precedence — explicit argument, FW_* environment variable, then hardcoded default |
| [fw](/docs/generated/bin-fw) | calls | Single entry point for all framework operations. Reads .framework.yaml from the project directory to resolve FRAMEWORK_ROOT, then routes commands to the appropriate agent. Supports both in-repo and shared tooling modes. |
| [section-extract](/docs/generated/lib-section-extract) | calls | lib/section-extract.sh — anchored section extraction for the task-file sections that gate build/inception completion, other than ## Verification |

## Used By (49)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [hook-config](/docs/generated/hook-config) | called_by | Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns. |
| [check-human-ac-tick](/docs/generated/agents-context-check-human-ac-tick-py) | called_by | T-1731: Human-AC tick guard hook. |
| [test-onboarding](/docs/generated/agents-onboarding-test-test-onboarding) | called_by | End-to-end onboarding flow test with 8 checkpoints: scaffold, hooks, first task, task gate, first commit, audit, self-audit, handover. Validates that fw init produces a working project. |
| [hook_parity](/docs/generated/lib-hook_parity) | called_by | Hook-set extraction and comparison — ONE definition, every caller (T-3112/T-3113). |
| [capture_verbs_nulltask](/docs/generated/tests-unit-capture_verbs_nulltask) | called_by | T-2878 — the capture verbs must be reachable in the state that completing work creates. |
| [check_active_task_cwd_resolution](/docs/generated/tests-unit-check_active_task_cwd_resolution) | called_by | T-2463 (OBS-080) — the check-active-task gate must resolve PROJECT_ROOT from the per-call `cwd` Claude Code passes on stdin, NOT from the hook's process cwd. |
| [check_active_task_switch_focus](/docs/generated/tests-unit-check_active_task_switch_focus) | called_by | Pins the focus-drift bypass mechanism contract introduced by T-1730 and fixed by T-1890. The check-active-task.sh PreToolUse hook blocks under CLAUDECODE=1 when a Bash command targets a task ≠ focused task. Two bypass mechanisms exist:   (a) --switch-focus flag — for fw commands whose downstream parsers       (update-task.sh, lib/{learning,pattern,decision}.sh) consume it       as a no-op token.   (b) FW_SWITCH_FOCUS=1 env-var prefix — universal, works for `git       commit ... T-X: ...` where git rejects unknown flags.  Origin: T-1890 — last-session closures of T-1854/T-1855 hit "Unknown option: --switch-focus" from update-task.sh; agent worked around via direct-invoke `bash agents/task-create/update-task.sh` which the hook regex doesn't match → silent bypass, no audit trail. Producer/consumer split: hook shipped the contract; consumers never honoured it.  9 tests: block-without-bypass, --switch-focus flag allow+log, FW_SWITCH_FOCUS=1 allow+log, FW_SWITCH_FOCUS=1 unlocks git commit case, block-message names both mechanisms, four downstream consumers each accept --switch-focus without Unknown-option exit. |
| [drift_gate_not_shadowed_by_safelist](/docs/generated/tests-unit-drift_gate_not_shadowed_by_safelist) | called_by | T-2880 — the safe-list early return must not shadow the focus-drift gate. |
| [focus_drift_gate](/docs/generated/tests-unit-focus_drift_gate) | called_by | T-1730: Focus-target drift gate — unit tests |
| [hook_absolute_paths](/docs/generated/tests-unit-hook_absolute_paths) | called_by | Regression test — .claude/settings.json hook commands must emit absolute paths (canonicalized via cd && pwd at init/upgrade time), because Claude Code resolves hook commands against the session CWD. Relative paths cascade into tool-blocks when CWD drifts. |
| [hook_enable_absolute_path](/docs/generated/tests-unit-hook_enable_absolute_path) | called_by | T-1504: fw hook-enable must emit absolute hook commands. |
| [onboarding_gate_arc_tag_fp](/docs/generated/tests-unit-onboarding_gate_arc_tag_fp) | called_by | T-2881 — the onboarding gate must distinguish an arc tag from set membership. |
| [settings_regenerate_preserves_hooks](/docs/generated/tests-unit-settings_regenerate_preserves_hooks) | called_by | T-2710: a forced .claude/settings.json regenerate must not silently delete hooks that `fw hook-enable` added after init. |
| [t2936_bootstrap_quoted_redirect](/docs/generated/tests-unit-t2936_bootstrap_quoted_redirect) | called_by | T-2936 — the task gate refused both commands its own block message prescribes. |
| [t2987_bootstrap_shape_hint](/docs/generated/tests-unit-t2987_bootstrap_shape_hint) | called_by | T-2987: the task gate advertises an unblock command it then blocks when redirected. |
| [t2988_grouped_command_classification](/docs/generated/tests-unit-t2988_grouped_command_classification) | called_by | T-2988: shell grouping punctuation defeated safe-command classification. |
| [t3038_session_scoped_focus](/docs/generated/tests-unit-t3038_session_scoped_focus) | called_by | T-3038 (OBS-291) — focus is per-session, not per-project, for dispatched workers. |
| [t3050_b005_block_message](/docs/generated/tests-unit-t3050_b005_block_message) | called_by | T-3050 — the B-005 refusal must name the way forward. |
| [t3112_worktree_hook_parity](/docs/generated/tests-unit-t3112_worktree_hook_parity) | called_by | T-3112: fw doctor audits linked worktrees for enforcement drift (R7 leg L3). |
| [t3113_upgrade_worktree_advisory](/docs/generated/tests-unit-t3113_upgrade_worktree_advisory) | called_by | T-3113: `fw upgrade` names which linked worktrees are behind (R7 leg L4). |
| [t3221_commit_exemption_clause](/docs/generated/tests-unit-t3221_commit_exemption_clause) | called_by | Pins the commit-checkpoint exemption in the Bash task gate. Both exemption branches (T-2054 null-focus, T-3179 partial-complete) once admitted any command whose raw text CONTAINED "git commit" — so a trailing `; rm -rf` rode through, a `\| tee` write the gate had already flagged was admitted anyway, and an unknown binary passed because a quoted argument said the words. This suite probes the SHIPPED hook through its real stdin JSON contract rather than re-implementing the predicate, and carries two controls that decide whether a green run means anything: a mutation control that rebuilds the pre-fix hook from live source (so reverting the fix reddens the suite), and a 16-command no-widening sweep asserting the fixed hook admits nothing the pre-fix one blocked. |
| [t3222_fetch_writes_file](/docs/generated/tests-unit-t3222_fetch_writes_file) | called_by | Pins that curl and wget are admitted by the Bash safe-list only when they do not write a file. Both sat in the list unconditionally, so `curl -o FILE` and `wget -O FILE` — which write with no shell redirect, and are therefore invisible to has_bash_write_pattern — ran with no active task. Covers 22 spellings in both directions, including the stdout forms (`-o -`, `-O -`) that must stay safe and the framework's own documented verification idiom `curl -sf "$(bin/fw watchtower url)/page"`. Two legs carry the design decision: one asserts a commit whose MESSAGE mentions `curl -o` is still admitted (why the check is clause-scoped rather than in the whole-string write scanner), and one asserts a commit chained to a fetch-write is now refused with no change to the T-3221 commit predicate. Mutation control restores the unconditional arm from live source; a no-widening sweep asserts the fix admits nothing the pre-fix version blocked. |
| [test_safe_commands_git_commit](/docs/generated/tests-unit-test_safe_commands_git_commit) | called_by | T-2054 — post-completion commit deadlock: `git commit` must be allowed when focus is null, WITHOUT breaking the focus-drift gate (T-1730) when focus exists. |
| [hook-config](/docs/generated/hook-config) | imported_by | Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns. |
| [self-audit](/docs/generated/agents-audit-self-audit) | read_by | Standalone framework integrity check (Layers 1-4) that does not depend on fw CLI. Verifies foundation files, directory structure, Claude Code hooks, and git hooks. |
| [check-onboarding-gate](/docs/generated/agents-context-check-onboarding-gate) | read_by | T-2815 PreToolUse Write/Edit hook — refuses adding an agent-unresolvable task (owner != human but agent-unresolvable: inception workflow_type or an unticked ### Human AC) to the T-532 gated onboarding set. Bash wrapper exec's the real logic in check-onboarding-gate.py. |
| [check-project-boundary](/docs/generated/agents-context-check-project-boundary) | referenced_by | PreToolUse hook that blocks Write/Edit/Bash operations targeting paths outside PROJECT_ROOT. Prevents cross-project edits. Part of the project boundary enforcement gate (T-559). |
| [self-audit](/docs/generated/agents-audit-self-audit) | tested_by | Standalone framework integrity check (Layers 1-4) that does not depend on fw CLI. Verifies foundation files, directory structure, Claude Code hooks, and git hooks. |
| [no-bare-fw-in-gate-scripts](/docs/generated/tests-lint-no-bare-fw-in-gate-scripts) | tested_by | Invariant: gate scripts must not emit bare 'fw' COMMANDS — use bin/fw, or the _emit_user_command/_fw_cmd helpers that resolve the right path per project. Origin: T-1146 GO / T-1203 — bare commands are not copy-pasteable and violate PL-007. |
| [prescribed-commands-are-allowed](/docs/generated/tests-lint-prescribed-commands-are-allowed) | tested_by | T-2702 — a command one gate PRESCRIBES must be one the budget gate ALLOWS. |
| [capture_verbs_nulltask](/docs/generated/tests-unit-capture_verbs_nulltask) | tested_by | T-2878 — the capture verbs must be reachable in the state that completing work creates. |
| [check_active_task_cwd_resolution](/docs/generated/tests-unit-check_active_task_cwd_resolution) | tested_by | T-2463 (OBS-080) — the check-active-task gate must resolve PROJECT_ROOT from the per-call `cwd` Claude Code passes on stdin, NOT from the hook's process cwd. |
| [check_active_task_switch_focus](/docs/generated/tests-unit-check_active_task_switch_focus) | tested_by | Pins the focus-drift bypass mechanism contract introduced by T-1730 and fixed by T-1890. The check-active-task.sh PreToolUse hook blocks under CLAUDECODE=1 when a Bash command targets a task ≠ focused task. Two bypass mechanisms exist:   (a) --switch-focus flag — for fw commands whose downstream parsers       (update-task.sh, lib/{learning,pattern,decision}.sh) consume it       as a no-op token.   (b) FW_SWITCH_FOCUS=1 env-var prefix — universal, works for `git       commit ... T-X: ...` where git rejects unknown flags.  Origin: T-1890 — last-session closures of T-1854/T-1855 hit "Unknown option: --switch-focus" from update-task.sh; agent worked around via direct-invoke `bash agents/task-create/update-task.sh` which the hook regex doesn't match → silent bypass, no audit trail. Producer/consumer split: hook shipped the contract; consumers never honoured it.  9 tests: block-without-bypass, --switch-focus flag allow+log, FW_SWITCH_FOCUS=1 allow+log, FW_SWITCH_FOCUS=1 unlocks git commit case, block-message names both mechanisms, four downstream consumers each accept --switch-focus without Unknown-option exit. |
| [drift_gate_not_shadowed_by_safelist](/docs/generated/tests-unit-drift_gate_not_shadowed_by_safelist) | tested_by | T-2880 — the safe-list early return must not shadow the focus-drift gate. |
| [focus_drift_gate](/docs/generated/tests-unit-focus_drift_gate) | tested_by | T-1730: Focus-target drift gate — unit tests |
| [onboarding_gate_arc_tag_fp](/docs/generated/tests-unit-onboarding_gate_arc_tag_fp) | tested_by | T-2881 — the onboarding gate must distinguish an arc tag from set membership. |
| [t2936_bootstrap_quoted_redirect](/docs/generated/tests-unit-t2936_bootstrap_quoted_redirect) | tested_by | T-2936 — the task gate refused both commands its own block message prescribes. |
| [t2987_bootstrap_shape_hint](/docs/generated/tests-unit-t2987_bootstrap_shape_hint) | tested_by | T-2987: the task gate advertises an unblock command it then blocks when redirected. |
| [t2988_grouped_command_classification](/docs/generated/tests-unit-t2988_grouped_command_classification) | tested_by | T-2988: shell grouping punctuation defeated safe-command classification. |
| [t3038_session_scoped_focus](/docs/generated/tests-unit-t3038_session_scoped_focus) | tested_by | T-3038 (OBS-291) — focus is per-session, not per-project, for dispatched workers. |
| [t3050_b005_block_message](/docs/generated/tests-unit-t3050_b005_block_message) | tested_by | T-3050 — the B-005 refusal must name the way forward. |
| [t3174_partial_complete_edit_matrix](/docs/generated/tests-unit-t3174_partial_complete_edit_matrix) | tested_by | T-3174: partial-complete state revokes a task's authority to commit its own closure artefacts — the residual scope T-3179 left open. |
| [t3179_partial_complete_commit](/docs/generated/tests-unit-t3179_partial_complete_commit) | tested_by | T-3179: partial-complete commit deadlock — the residual half of T-2054. |
| [t3221_commit_exemption_clause](/docs/generated/tests-unit-t3221_commit_exemption_clause) | tested_by | Pins the commit-checkpoint exemption in the Bash task gate. Both exemption branches (T-2054 null-focus, T-3179 partial-complete) once admitted any command whose raw text CONTAINED "git commit" — so a trailing `; rm -rf` rode through, a `\| tee` write the gate had already flagged was admitted anyway, and an unknown binary passed because a quoted argument said the words. This suite probes the SHIPPED hook through its real stdin JSON contract rather than re-implementing the predicate, and carries two controls that decide whether a green run means anything: a mutation control that rebuilds the pre-fix hook from live source (so reverting the fix reddens the suite), and a 16-command no-widening sweep asserting the fixed hook admits nothing the pre-fix one blocked. |
| [t3222_fetch_writes_file](/docs/generated/tests-unit-t3222_fetch_writes_file) | tested_by | Pins that curl and wget are admitted by the Bash safe-list only when they do not write a file. Both sat in the list unconditionally, so `curl -o FILE` and `wget -O FILE` — which write with no shell redirect, and are therefore invisible to has_bash_write_pattern — ran with no active task. Covers 22 spellings in both directions, including the stdout forms (`-o -`, `-O -`) that must stay safe and the framework's own documented verification idiom `curl -sf "$(bin/fw watchtower url)/page"`. Two legs carry the design decision: one asserts a commit whose MESSAGE mentions `curl -o` is still admitted (why the check is clause-scoped rather than in the whole-string write scanner), and one asserts a commit chained to a fetch-write is now refused with no change to the T-3221 commit predicate. Mutation control restores the unconditional arm from live source; a no-widening sweep asserts the fix admits nothing the pre-fix version blocked. |
| [t3231_help_exemption_scope](/docs/generated/tests-unit-t3231_help_exemption_scope) | tested_by | T-3231 — the `--help` exemption must not skip every gate. |
| [t3245_trailer_quote_strip](/docs/generated/tests-unit-t3245_trailer_quote_strip) | tested_by | T-3245 — the mandated Co-Authored-By trailer voided the partial-complete bare-commit allowance. |
| [test_safe_commands_git_commit](/docs/generated/tests-unit-test_safe_commands_git_commit) | tested_by | T-2054 — post-completion commit deadlock: `git commit` must be allowed when focus is null, WITHOUT breaking the focus-drift gate (T-1730) when focus exists. |
| [hook-config](/docs/generated/hook-config) | triggered_by | Claude Code hook wiring. Defines which scripts run on PreToolUse and PostToolUse events, with matcher patterns. |

## Documentation

- [Deep Dive: The Task Gate](docs/articles/deep-dives/01-task-gate.md) (deep-dive)

## Related

### Tasks
- T-821: Hook crash distinguishability — trap handlers + stderr headers for crash vs block

---
*Auto-generated from Component Fabric. Card: `agents-context-check-active-task.yaml`*
*Last verified: 2026-03-01*
