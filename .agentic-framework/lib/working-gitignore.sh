#!/bin/bash
# T-4231 — keep runtime state under .context/working/ out of a consumer's git.
#
# Hooks, doctor, audit, Watchtower and the budget gate write counters, locks,
# pid/url files, cursors, logs and telemetry into .context/working/. The
# framework repo ignores some of them in its ROOT .gitignore, which no consumer
# inherits; `fw init` only wrote five names. So a fresh consumer's bootstrap
# commit tracked .verb-counter/.verb-counter.lock/.budget-gate-counter, and the
# rest showed up in the audit's uncommitted-changes rail on every run. Origin:
# 1023 msg cc1a5259 item 6 (their T-126/T-127 re-probe on vendored 1.8.10).
#
# Deliberately NOT listed — these are records a project keeps in git:
# .gate-bypass-log.yaml, feedback-stream.yaml, reviewer-overrides.yaml,
# delegations.jsonl, tier0-action-events.jsonl, tier0-withdrawals.jsonl, happiness.jsonl,
# pending-updates.yaml, arc-focus.yaml, .next-directive.yaml,
# .continuous-mode.yaml, .onboarding-complete, consolidation-report.yaml,
# qa_feedback.db, observations/ (fw_working_keep_tracked below; T-4689).
#
# One list, two writers: init (fresh write) and upgrade (append-missing). The
# rules live in the nested .context/working/.gitignore, so they are relative to
# that directory. Same shape as lib/vec-index-gitignore.sh (T-3861).

FW_WORKING_IGNORE_MARKER="# T-4231: runtime state (counters, locks, pid/url, cursors, logs, telemetry)."

fw_working_ignore_rules() {
    printf '%s\n' \
        '*.lock' \
        '*.pid' \
        '*.log' \
        '*.log.*' \
        '*.tmp' \
        '*.yaml.bak' \
        '*.cursor' \
        '.*-counter' \
        '.session-baseline' \
        '.session-start-ts' \
        '.session-turn-offset' \
        '.session-metrics.yaml' \
        '.session-end-log' \
        '.transcript-path' \
        '.claude-fw-conversation' \
        '.budget-status' \
        '.budget-band-announced' \
        '.restart-requested' \
        '.auto-restart-pending' \
        '.handover-in-progress' \
        '.compact-log' \
        '.loop-detect.json' \
        'evidence-gate-cache.json' \
        '.dispatch-flag' \
        '.dispatch-approval' \
        '.approval-notified' \
        '.stop-next-nudge-at' \
        '.stop-dismissed' \
        '.continuous-halt' \
        '.continuous-mode-state.yaml' \
        '.pre-compact.last-run' \
        '.pre-compact.handover.stderr' \
        '.obs-highwater' \
        '.fabric-describe.last' \
        '.push-state.json' \
        '.verify-queue-state.json' \
        '.bvp-sweep-last.json' \
        '.upstream-issues-sent' \
        '.rail-mcp-label-bypass' \
        '.bare-path-violations.yaml' \
        '.revisits-due.txt' \
        '.revisits-undated.txt' \
        '.reviewed-*' \
        '.tier0-approval' \
        '.tier0-approval.pending' \
        '.tier0-action.pending.json' \
        'tier0-action-approvals.json' \
        'watchtower.url' \
        'watchtower.port' \
        'watchtower.pid.identity' \
        'estate-push-state.json' \
        'recall-telemetry.jsonl' \
        'continuous-run.jsonl' \
        'subagent-returns.jsonl' \
        'focus.*.yaml' \
        'decide/' \
        'episodic-gen/' \
        'litellm/' \
        'ollama-pulls/' \
        '.fleet-failure-state.json' \
        'vector-index-health.json' \
        '.checkpoint.handover.stderr' \
        '.checkpoint.handover.stderr.1' \
        '.checkpoint.handover.capture' \
        'owner-handover' \
        'owner-handover.jsonl' \
        'tier0-read-refusals.jsonl' \
        'vendor-missing-markers.json' \
        '.terminator.handover.out' \
        '.handover-cooldown' \
        '.inception-research-warnings' \
        '.inception-checkpoint-log' \
        'watchtower.firewall' \
        'escalation-drift-LATEST*.yaml' \
        'estate-ingest-audit.jsonl' \
        'estate-push-refused.jsonl' \
        'watchtower-outages.jsonl' \
        'judge-evidence/' \
        'vendor-backup/' \
        'agent-notices.jsonl' \
        'watchtower-extensions.json' \
        'watchtower.host' \
        'mail-waiting/' \
        'aef-path-form-reads.jsonl'
}

# fw_working_keep_tracked
# The records named in the header comment, as data: a project keeps these in
# git, so they must NOT match any rule above. tools/working-ignore-rail.py
# (T-4689) fails when a name the framework writes under .context/working/ is on
# neither list, so a new writer cannot leave a consumer file unclassified.
fw_working_keep_tracked() {
    printf '%s\n' \
        '.gate-bypass-log.yaml' \
        'feedback-stream.yaml' \
        'reviewer-overrides.yaml' \
        'delegations.jsonl' \
        'tier0-action-events.jsonl' \
        'tier0-withdrawals.jsonl' \
        'happiness.jsonl' \
        'pending-updates.yaml' \
        'arc-focus.yaml' \
        '.next-directive.yaml' \
        '.continuous-mode.yaml' \
        '.onboarding-complete' \
        'consolidation-report.yaml' \
        'qa_feedback.db' \
        'observations'
}

# fw_working_ensure_ignored <project_root> [--dry-run]
# Appends any missing rule to <root>/.context/working/.gitignore (created if
# absent). Prints the number of rules added (0 = already complete). Idempotent.
fw_working_ensure_ignored() {
    local root="$1" dry="${2:-}"
    local gi="$root/.context/working/.gitignore"
    local rule missing=()
    while IFS= read -r rule; do
        if [ ! -f "$gi" ] || ! grep -qxF "$rule" "$gi"; then
            missing+=("$rule")
        fi
    done < <(fw_working_ignore_rules)
    if [ "${#missing[@]}" -gt 0 ] && [ "$dry" != "--dry-run" ]; then
        mkdir -p "$root/.context/working"
        {
            # keep the appended block on its own lines even if the file lacks a final newline
            if [ -s "$gi" ] && [ -n "$(tail -c1 "$gi")" ]; then echo; fi
            [ -f "$gi" ] && grep -qxF "$FW_WORKING_IGNORE_MARKER" "$gi" || echo "$FW_WORKING_IGNORE_MARKER"
            printf '%s\n' "${missing[@]}"
        } >> "$gi"
    fi
    echo "${#missing[@]}"
}

# fw_working_tracked_runtime <project_root>
# Prints tracked files under .context/working/ that the rules above ignore —
# an ignore rule does not untrack a file a project already committed.
# T-4701: the rules (plus the vector-index rules, when that lib is loaded) are
# passed to git directly, so the answer does not depend on whether they are on
# disk yet — `fw upgrade --dry-run` sees what the apply run will see.
fw_working_tracked_runtime() {
    local root="$1" rule
    local -a excl=()
    git -C "$root" rev-parse --is-inside-work-tree >/dev/null 2>&1 || return 0
    while IFS= read -r rule; do
        excl+=(-x "$rule")
    done < <(fw_working_ignore_rules
             declare -F fw_vec_index_ignore_rules >/dev/null && fw_vec_index_ignore_rules)
    git -C "$root" ls-files -ci --exclude-standard "${excl[@]}" -- .context/working 2>/dev/null
}

# fw_working_group_tracked
# T-4754: reads the paths fw_working_tracked_runtime printed (stdin) and prints
# one `N x <label>` line per group, largest first, so a long list is reviewable
# before the full `git rm --cached` command. A path in a subdirectory groups as
# `.context/working/<dir>/*`; a top-level file groups under the first glob rule
# it matches (`.context/working/*.log.*`); an exact-name rule, or a group of one,
# shows the path itself.
fw_working_group_tracked() {
    local p rest name rule label
    local -a globs=()
    while IFS= read -r rule; do
        case "$rule" in */) continue ;; *[*?[]*) globs+=("$rule") ;; esac
    done < <(fw_working_ignore_rules
             declare -F fw_vec_index_ignore_rules >/dev/null && fw_vec_index_ignore_rules)
    local -A count=() first=()
    while IFS= read -r p; do
        [ -n "$p" ] || continue
        rest="${p#.context/working/}"
        if [ "$rest" != "${rest#*/}" ]; then
            label=".context/working/${rest%%/*}/*"
        else
            name="$rest" label="$p"
            for rule in "${globs[@]}"; do
                # shellcheck disable=SC2254  # the rule is a glob on purpose
                case "$name" in $rule) label=".context/working/$rule"; break ;; esac
            done
        fi
        count[$label]=$(( ${count[$label]:-0} + 1 ))
        [ -n "${first[$label]:-}" ] || first[$label]="$p"
    done
    for label in "${!count[@]}"; do
        if [ "${count[$label]}" -eq 1 ]; then
            printf '%s\t%s\n' 1 "${first[$label]}"
        else
            printf '%s\t%s\n' "${count[$label]}" "$label"
        fi
    done | LC_ALL=C sort -t "$(printf '\t')" -k1,1nr -k2,2 | sed 's/\t/ x /'
}
