#!/bin/bash
# Shared human review output — deterministic review info at every layer (T-634)
#
# Emits: Watchtower URL, QR code, research artifacts, Human AC count.
# Called by: fw task review, update-task.sh (partial-complete), inception.sh (decide).
#
# Usage:
#   source "$FRAMEWORK_ROOT/lib/review.sh"
#   emit_review T-XXX [task_file]
#

# Ensure _fw_cmd/_emit_user_command are available (T-1143)
declare -F _emit_user_command >/dev/null 2>&1 || source "$(dirname "${BASH_SOURCE[0]}")/fw-command.sh" 2>/dev/null || true  # printed-command builder (T-5304)
[[ -z "${_FW_PATHS_LOADED:-}" ]] && source "${FRAMEWORK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}/lib/paths.sh" 2>/dev/null || true
# Requires: PROJECT_ROOT, BOLD, NC, CYAN (from colors.sh/paths.sh chain)

# Source watchtower helper for URL detection (T-1154: single source of truth)
source "${FRAMEWORK_ROOT:-.}/lib/watchtower.sh"

# T-5517 (G-141): refuse an arc handoff while the arc has no close recommendation.
# Returns 1 (after printing what to write) when $1 is the close-out task (close_task:,
# else a non-inception anchor_task:) of an in-progress arc whose close task carries no
# **Recommendation:** CLOSE | KEEP-OPEN. The decision is lib/arc_close_recommendation.py,
# the same one /approvals and the arc close page use. Same bypass as the other
# recommendation gates: FW_ALLOW_EMPTY_RECOMMENDATION=1 (logged Tier-2).
_arc_close_rec_gate() {
    local task_id="$1" caller="${2:-emit_review}" _out
    local _py="${FRAMEWORK_ROOT:-${PROJECT_ROOT:-.}}/lib/arc_close_recommendation.py"
    [ -f "$_py" ] || return 0
    if _out=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "$_py" check-task "$task_id" 2>&1); then
        return 0
    fi
    if [ "${FW_ALLOW_EMPTY_RECOMMENDATION:-}" = "1" ]; then
        _log_empty_recommendation_bypass "$task_id" "${caller}:arc_close" ""
        echo "NOTE: $task_id is an arc close-out task with no close recommendation — emitting anyway (FW_ALLOW_EMPTY_RECOMMENDATION=1, logged)." >&2
        return 0
    fi
    printf '%s\n' "$_out" >&2
    echo "  Bypass (logged Tier-2): cd $(_fw_quote_word "$PROJECT_ROOT") && FW_ALLOW_EMPTY_RECOMMENDATION=1 $(_fw_cmd) task review $task_id" >&2
    return 1
}

# T-1657: G-062 mechanism #3 — arc-parent gate.
# When `fw task review T-XXX` is invoked on a task that anchors an arc OR
# carries an explicit arc-parent tag, print the three §Arc Completion Discipline
# questions BEFORE the Watchtower URL. Non-blocking — last visible reminder.
_arc_parent_gate() {
    local task_id="$1"
    local task_file="$2"
    local arcs_dir="$PROJECT_ROOT/.context/arcs"

    # Detection 1: task_id is the anchor of an in-progress arc.
    local anchor_arc=""
    if [ -d "$arcs_dir" ]; then
        for af in "$arcs_dir"/*.yaml; do
            [ -f "$af" ] || continue
            local anchor status
            anchor=$(awk -F': ' '/^anchor_task:/ {print $2; exit}' "$af" | tr -d ' "')
            status=$(awk -F': ' '/^status:/ {print $2; exit}' "$af")
            if [ "$anchor" = "$task_id" ] && [ "$status" = "in-progress" ]; then
                anchor_arc=$(awk -F': ' '/^id:/ {print $2; exit}' "$af" | tr -d ' "')
                break
            fi
        done
    fi

    # Detection 2: explicit arc-parent tag on the task.
    local has_tag=0
    if [ -n "$task_file" ] && [ -f "$task_file" ]; then
        if grep -qE "^tags:.*arc-parent" "$task_file"; then
            has_tag=1
        fi
    fi

    if [ -z "$anchor_arc" ] && [ "$has_tag" = "0" ]; then
        return 0  # not an arc-parent — skip gate
    fi

    local label="${anchor_arc:-arc-parent}"
    cat <<BANNER
${YELLOW:-}=== ARC COMPLETION CHECK (T-1657 / G-062 mechanism #3) ===${NC:-}
This task anchors arc: ${label}
Before recommending GO, you MUST be able to answer all three:

  1. Did the integrated system run end-to-end on a fresh substrate?
     (Wire-level observation, not "tests pass" or "AC checked".)

  2. Did any silently-defaulted constants escape human review?
     (Routing thresholds, taxonomies, fallback chains, retry counts...)

  3. Does the framework that built the arc actually USE the arc?
     (Framework-side dispatch/audit/handover paths exercise the substrate.)

See CLAUDE.md §Arc Completion Discipline for the full test.
${YELLOW:-}========================================================${NC:-}

BANNER
    return 0
}

# T-4095: prints "already decided: <VERDICT> on <date> (<source>)" and returns 0 when the task file
# is an inception with a recorded Decision (file, or a decision commit at HEAD); returns 1 otherwise.
_inception_already_decided() {
    python3 "${FRAMEWORK_ROOT:-.}/lib/operator_pending.py" decided "$1" 2>/dev/null
}

# _inception_handoff_readiness <task_id> <task_file> [caller]
#
#   T-5215 (G-133): the ONE inception handoff-readiness decision, shared by
#   emit_review (single task) and emit_review_batch (chat handoff table). It
#   was inline in emit_review (T-3279, T-3549, T-3641, T-4949) and the batch
#   path never ran it, so the path CLAUDE.md prescribes for 2+ tasks handed
#   the operator decide links for unready inceptions (T-5211, T-5212).
#   Producer/consumer parity class (L-399): keep every path that emits an
#   /inception/ link on THIS function, never on a copy.
#
#   Messages go to stderr. Returns 1 when the handoff must be refused (no
#   link), 0 otherwise — including the FW_ALLOW_UNREADY_HANDOFF=1 bypass,
#   which is logged Tier-2 with <caller> (default emit_review).
#   Sets _FW_HANDOFF_UNDERDISPOSED to the under-disposed question list (empty
#   when none) so a caller that emits under the bypass can say so.
_inception_handoff_readiness() {
    local task_id="${1:-}"
    local task_file="${2:-}"
    local caller="${3:-emit_review}"
    _FW_HANDOFF_UNDERDISPOSED=""
    # T-3279 (G-102): decision-readiness warning at the INVITATION surface.
    # The review handoff invites a go/no-go; if the T-2190 disposition gate
    # would refuse the completion that decision triggers, say so NOW — to the
    # agent emitting the handoff — instead of letting the human discover it
    # as a half-failed decide (T-3278 origin incident). Warn-only: dialogue
    # on the review page is a legitimate way to reach dispositions, so
    # emission is not blocked.
    source "$FRAMEWORK_ROOT/lib/inception-readiness.sh" 2>/dev/null || true
    if command -v inception_underdisposed_questions >/dev/null 2>&1; then
        local _underdisposed
        # `|| true` is load-bearing (T-3539). This function returns 1 to mean
        # "I FOUND under-disposed questions" — a finding signal, not an error —
        # and emit_review's callers run under `set -euo pipefail`. Without the
        # guard the assignment propagates that 1 and kills the command HERE,
        # before the warning below can print: `fw task review T-3532` exited 1
        # with zero output, and Watchtower rendered the resulting empty stderr
        # as "Unknown error from fw inception decide". The diagnostic destroyed
        # the thing it was diagnosing. Only the OUTPUT is used below; the return
        # code is never read, so discarding it loses nothing.
        #
        # T-3641: `|| true` also swallowed a CRASHED predicate (rc>1, or
        # rc!=0 with no report), which then read as "ready". Capture the rc
        # and say so. Warn-only here; the decide preflight and close gate
        # refuse on the same condition.
        local _ud_rc=0
        _underdisposed=$(inception_underdisposed_questions "$task_file") || _ud_rc=$?
        if [ "$_ud_rc" -gt 1 ] || { [ "$_ud_rc" -ne 0 ] && [ -z "$_underdisposed" ]; }; then
            echo "" >&2
            echo "WARNING: decision-readiness could NOT be checked — inception_underdisposed_questions" >&2
            echo "  failed (rc=$_ud_rc) without a report. fw inception decide will refuse until it works." >&2
        fi

        # T-3549: auto-adjust SHAPE first, then ask the ONE handoff predicate.
        # Repair is bounded to structure (a missing ## Recommendation
        # scaffold); it never supplies a disposition value or a verdict,
        # because auto-filling those manufactures readiness — the failure
        # class this refusal exists to remove.
        local _repairs="" _blockers=""
        source "$FRAMEWORK_ROOT/lib/task-audit.sh" 2>/dev/null || true
        if command -v inception_repair_shape >/dev/null 2>&1; then
            _repairs=$(inception_repair_shape "$task_file") || true
            [ -n "$_repairs" ] && printf '  auto-adjusted: %s\n' "$_repairs" >&2
        fi
        if command -v inception_handoff_blockers >/dev/null 2>&1; then
            # Safe unguarded: this predicate ALWAYS returns 0 and carries its
            # finding in stdout (OBS-566's own recommendation), unlike its
            # sibling above which needs the `|| true`.
            _blockers=$(inception_handoff_blockers "$task_file")
        fi
        # T-5226: an EXPLORING recommendation is "not ready for decision". No
        # handoff link, and no bypass: the remedy is the agent writing GO,
        # NO-GO or DEFER once the questions are disposed.
        local _exploring
        _exploring=$(printf '%s\n' "$_blockers" | awk -F'\t' '$1 == "exploring" || $1 == "ready-for-recommendation"' | head -1)
        if [ -n "$_exploring" ]; then
            local _ex_kind _ex_detail _ex_fix
            IFS=$'\t' read -r _ex_kind _ex_detail _ex_fix <<< "$_exploring"
            echo "" >&2
            if [ "$_ex_kind" = "exploring" ]; then
                echo "NOT READY: $task_id is EXPLORING, not ready for decision." >&2
            else
                echo "READY FOR A RECOMMENDATION: $task_id is still EXPLORING." >&2
            fi
            echo "  $_ex_detail" >&2
            echo "  Next: $_ex_fix" >&2
            echo "" >&2
            echo "  No handoff link has been emitted. The operator only sees an inception" >&2
            echo "  once its recommendation is GO, NO-GO or DEFER (T-5226)." >&2
            echo "" >&2
            _FW_HANDOFF_UNDERDISPOSED="${_underdisposed:-}"
            return 1
        fi
        # T-4949 (L-399 parity): FW_ALLOW_EMPTY_RECOMMENDATION=1 is the documented bypass
        # for an empty Recommendation (T-2206). Leave that one finding to the T-2206 gate
        # below, which honours and logs it; every other finding still needs
        # FW_ALLOW_UNREADY_HANDOFF.
        if [ "${FW_ALLOW_EMPTY_RECOMMENDATION:-}" = "1" ] && [ -n "$_blockers" ]; then
            _blockers=$(printf '%s\n' "$_blockers" | awk -F'\t' '$1 != "empty-recommendation"')
        fi

        if [ -z "$_underdisposed" ] && [ -n "$_blockers" ]; then
            echo "" >&2
            echo "BLOCKED: this inception is not handoff-ready:" >&2
            printf '%s\n' "$_blockers" | awk -F'\t' '{printf "    - [%s] %s\n      fix: %s\n", $1, $2, $3}' >&2
            echo "" >&2
            echo "  No handoff link has been emitted." >&2
            echo "  Bypass: FW_ALLOW_UNREADY_HANDOFF=1 (logged Tier-2)" >&2
            echo "" >&2
            if [ "${FW_ALLOW_UNREADY_HANDOFF:-0}" != "1" ]; then
                _FW_HANDOFF_UNDERDISPOSED="${_underdisposed:-}"
                return 1
            fi
        fi

        if [ -n "$_underdisposed" ]; then
            # ── T-3549: REFUSE. This was a WARN from T-3279 through T-3540. ──
            #
            # Both reasons the WARN was kept are falsified by observation, and
            # they were this file's own reasons, so they are corrected here
            # rather than left standing:
            #
            #  1. "Refusing would strand a task whose only problem is that
            #     nobody has answered its questions yet" — FALSE. `deferred`
            #     is ALWAYS an available disposition, so no question is ever
            #     undisposable and nothing can be stranded by requiring one.
            #     The stranded task that justified the WARN cannot exist.
            #
            #  2. "The blocker travels WITH the handoff, so an agent pasting
            #     this output cannot hand the decision over unaware" — TRUE
            #     AND IRRELEVANT. On T-3548 the agent read this warning and
            #     relayed it to the operator with a justification attached
            #     ("disposing them IS the discussion"). Awareness was never
            #     the failure mode. A WARN that still permits the action is
            #     an invitation to explain the action.
            #
            # Third operator-facing instance (T-3532, T-3535, T-3548), the
            # second after an explicit escalation. The decide-time gate
            # (T-2190) stays exactly as it is — it worked correctly every
            # time; the defect was that it fired AFTER the handoff, so the
            # operator was the one who discovered it.
            echo "" >&2
            echo "BLOCKED: this inception is NOT decision-ready — $(printf '%s\n' "$_underdisposed" | grep -c .) Open Question(s) lack disposition/rationale:" >&2
            printf '%s\n' "$_underdisposed" | sed 's/^/    - /' >&2
            echo "" >&2
            echo "  No handoff link has been emitted. A go/no-go recorded now would be" >&2
            echo "  refused by the disposition gate (T-2190), so this would be a handoff" >&2
            echo "  artefact that CANNOT become a decision — it looks like a decision" >&2
            echo "  request and is not one." >&2
            echo "" >&2
            echo "  Fix: give every IW-N a disposition and a one-line rationale in" >&2
            echo "  $task_file" >&2
            echo "" >&2
            echo "    disposition: answered | deferred | dissolved" >&2
            echo "" >&2
            echo "  'deferred' is ALWAYS available and is a real disposition, not an" >&2
            echo "  evasion — a question you are deliberately not answering yet is" >&2
            echo "  disposed by saying so and saying why. There is no question that" >&2
            echo "  cannot be disposed, which is why refusing here strands nothing." >&2
            echo "" >&2
            echo "  Bypass: FW_ALLOW_UNREADY_HANDOFF=1 (logged Tier-2)" >&2
            echo "" >&2
            if [ "${FW_ALLOW_UNREADY_HANDOFF:-0}" = "1" ]; then
                # Written inline rather than via log_gate_bypass(), which is
                # defined in agents/task-create/update-task.sh and is NOT in
                # this file's scope — calling it here with `|| true` would
                # have skipped the Tier-2 record silently, which is the same
                # silent-failure class this task exists to remove. Shape
                # matches lib/inception.sh:139's sibling logger.
                local _bp_log="${PROJECT_ROOT}/.context/working/.gate-bypass-log.yaml"
                local _bp_ts
                _bp_ts=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
                mkdir -p "$(dirname "$_bp_log")" 2>/dev/null || true
                {
                    echo "- timestamp: '$_bp_ts'"
                    echo "  task: '${task_id//\'/\'\'}'"
                    echo "  flag: 'FW_ALLOW_UNREADY_HANDOFF'"
                    echo "  caller: '${caller//\'/\'\'}'"
                    echo "  reason: 'decision handoff emitted with under-disposed Open Questions (T-3549)'"
                } >> "$_bp_log"
                echo "  FW_ALLOW_UNREADY_HANDOFF=1 — emitting anyway, logged Tier-2." >&2
                echo "" >&2
            else
                _FW_HANDOFF_UNDERDISPOSED="${_underdisposed:-}"
                return 1
            fi
        fi
    else
        # T-3641 (055 P-001): the library did not load, or did not define
        # the predicate. Warn-only at this invitation surface — the decide
        # preflight and the close gate refuse on the same condition.
        echo "" >&2
        echo "WARNING: decision-readiness could NOT be checked — $FRAMEWORK_ROOT/lib/inception-readiness.sh" >&2
        echo "  did not load or did not define inception_underdisposed_questions." >&2
        echo "  fw inception decide will refuse until it does." >&2
    fi
    _FW_HANDOFF_UNDERDISPOSED="${_underdisposed:-}"
    return 0
}

emit_review() {
    local task_id="${1:-}"
    local task_file="${2:-}"

    if [ -z "$task_id" ]; then
        return 1
    fi

    # T-1509: Treat task_file arg as a HINT, not a hard requirement. Callers
    # may pass a path that became stale (e.g. inception decide passes the
    # active/ path, but update-task.sh has since moved the file to completed/).
    # Fall back to discovery when the hint is empty OR points at a missing file.
    if [ -z "$task_file" ] || [ ! -f "$task_file" ]; then
        task_file=""
        for f in "$PROJECT_ROOT/.tasks/active/$task_id"*.md "$PROJECT_ROOT/.tasks/completed/$task_id"*.md; do
            if [ -f "$f" ]; then
                task_file="$f"
                break
            fi
        done
    fi
    if [ -z "$task_file" ] || [ ! -f "$task_file" ]; then
        return 1
    fi

    # T-4095: an inception that already has a recorded Decision is not a decision to hand off —
    # say so and emit no decide link (the agent re-asked T-4023 after its GO).
    local _decided
    if [ "${FW_REVIEW_POST_DECISION:-0}" != "1" ] && _decided=$(_inception_already_decided "$task_file"); then
        echo "$task_id: $_decided"
        return 0
    fi

    # T-1657: arc-parent gate — print three-question check before the URL.
    _arc_parent_gate "$task_id" "$task_file" || true

    # T-5517 (G-141): the close-out task of an in-progress arc with no close
    # recommendation is not an operator decision yet — refuse, like the inception gate.
    _arc_close_rec_gate "$task_id" "emit_review" || return 1

    # Determine Watchtower URL via shared helper (T-1154: single chokepoint)
    #
    # T-2922: emit_review must survive "no Watchtower running". _watchtower_url
    # fails loud (exit 1, no stdout) by design, and under this script's `set -e`
    # a bare `base_url=$(_watchtower_url ...)` assignment aborts emit_review
    # before it reaches the marker write at the bottom of this function — the
    # ONLY unblock for `fw inception decide`. On a fresh `fw init` project,
    # where nothing has yet told the user to run `fw serve`, that made the first
    # inception uncompletable by any path (T-2862 origin).
    #
    # _watchtower_base_or_placeholder answers in both cases and reports which
    # via exit code (0 live / 2 placeholder). Port resolution stays inside
    # lib/watchtower.sh — T-1155's invariant suite makes inline `fw_config
    # "PORT" 3000` in this file structurally RED, and it is right to: the
    # consumer-port bug it guards against is the same class as this one.
    local base_url watchtower_reachable=true
    base_url=$(_watchtower_base_or_placeholder "$task_id") || watchtower_reachable=false
    # Detect workflow type for URL routing (T-642) — also drives the label below
    local workflow_type=""
    workflow_type=$(grep -m1 'workflow_type:' "$task_file" 2>/dev/null | sed 's/.*workflow_type:[[:space:]]*//' | tr -d '[:space:]')
    # T-2438: route the URL through the shared class-correct helper so emit_review
    # and the notify deep-link (lib/notify.sh) can't diverge. Falls back to the
    # inline form when the helper can't resolve a base — preserves prior behaviour.
    local review_url
    review_url=$(fw_task_review_url "$task_id" "$task_file" 2>/dev/null) || review_url=""
    local review_label
    if [ "$workflow_type" = "inception" ]; then
        [ -n "$review_url" ] || review_url="${base_url}/inception/${task_id}"
        review_label="Inception Review"

        # T-5215: the readiness decision is shared with emit_review_batch.
        local _underdisposed=""
        if ! _inception_handoff_readiness "$task_id" "$task_file" "emit_review"; then
            return 1
        fi
        _underdisposed="${_FW_HANDOFF_UNDERDISPOSED:-}"
    else
        [ -n "$review_url" ] || review_url="${base_url}/review/${task_id}"
        review_label="Human AC Review"
    fi

    # Count Human ACs
    #
    # T-2422 (OBS-079): anchor the counter on `^## Acceptance Criteria` first,
    # then look for `^### Human` start-of-line WITHIN that AC block. The prior
    # form (`grep -q '### Human'`) matched the literal substring anywhere in
    # the file — including the frontmatter `name:`/`description:` fields. Tasks
    # whose title contains the literal string `### Human` (T-2420's name:
    # "PreToolUse hook: detect ### Human outside ## Acceptance Criteria") flipped
    # `in_human=true` while still on frontmatter line 3, then broke at the very
    # next `## ` heading (`## Context`), so the counter never reached the real
    # AC block and Watchtower rendered `Human ACs: 0/0`. Mirror update-task.sh's
    # `sed -n '/^## Acceptance Criteria/,/^## /p'` anchoring discipline.
    #
    # T-2948 (832 rail 570 §3): skip HTML-comment spans before counting.
    #
    # This counter was already comment-*immune*, but by accident: its globs are
    # `"- [ ]"*`, whitespace-intolerant, and default.md's commented example ACs
    # happen to sit indented seven spaces. Nothing recorded that the indentation
    # was load-bearing, so de-indenting those examples — pure formatting, the
    # kind no reviewer stops — would have made this counter see two phantom
    # Human ACs on EVERY task created from the template. Each fresh build task
    # would read as partial-complete 0/2 and trip T-2421's rec-gate below on
    # work nobody had started.
    #
    # Same direction as G-067 (:700) and G-020 (:754) in check-active-task.sh:
    # the span is being DISCARDED as prose, so stripping it is correct. The
    # opposite case — P-011 stripping comments out of text it is about to hand
    # to `eval` — is T-2921, and there the same regex is a defect. The rule is
    # not "strip comments"; it is "strip them where the span is discarded".
    #
    # Fourth site of the comment-boundary class 832 registered as their G-036,
    # and the only one that was getting the right answer for the wrong reason.
    local human_total=0 human_checked=0 in_ac=false in_human=false in_comment=false
    while IFS= read -r line; do
        # Runs BEFORE the heading cases, so a commented `## `/`### ` heading can
        # no longer open or close a block either.
        case "$line" in
            *"<!--"*) in_comment=true ;;
        esac
        if $in_comment; then
            case "$line" in
                *"-->"*) in_comment=false ;;
            esac
            continue
        fi
        case "$line" in
            "## Acceptance Criteria"*)
                in_ac=true
                in_human=false
                continue
                ;;
            "## "*)
                # Any other `## ` heading closes the AC block.
                if $in_ac; then break; fi
                ;;
            "### Human"*)
                if $in_ac; then in_human=true; continue; fi
                ;;
            "### "*)
                # Any other `### ` heading inside the AC block exits human-mode
                # (e.g. another sub-section after Human, defensive — current
                # template has Agent then Human).
                if $in_human; then in_human=false; fi
                ;;
        esac
        if $in_human; then
            case "$line" in
                "- [ ]"*|"- [x]"*|"- [X]"*)
                    human_total=$((human_total + 1))
                    case "$line" in
                        "- [x]"*|"- [X]"*) human_checked=$((human_checked + 1)) ;;
                    esac
                    ;;
            esac
        fi
    done < "$task_file"

    # T-1215 / T-1545 / T-2206 (Slice C): Block emission when inception has no
    # substantive ## Recommendation block — was a WARNING (T-1215/T-1545), now
    # a BLOCK (T-2206) per T-2204 GO. The producer-side hook (T-2205) closes the
    # Write/Edit leaf; this consumer-side gate closes the handoff-emission leaf
    # so the operator never sees a /inception/<id> link pointing at a blank
    # Recommendation card.
    #
    # T-2421 (T-2419 GO): extend the same gate to partial-complete BUILD-class
    # tasks (workflow_type ∈ {build, refactor, test, decommission} with
    # human_total > 0 AND human_checked < human_total). T-2417 surfaced the
    # gap: 10/10 Agent ACs ticked, reviewer PASS, but operator opened
    # /review/T-2417 to "NO-REC" because no Recommendation block was written.
    #
    # Bypass: FW_ALLOW_EMPTY_RECOMMENDATION=1 (env var, T-1890 producer/consumer
    # parity — same env var name as T-2205's Write/Edit hook). Tier-2 logged.
    local _rec_gate_class=""
    local _rec_review_path=""
    if [ "$workflow_type" = "inception" ]; then
        _rec_gate_class="Inception"
        _rec_review_path="/inception/${task_id}"
    elif [ "$human_total" -gt 0 ] && [ "$human_checked" -lt "$human_total" ]; then
        case "$workflow_type" in
            build|refactor|test|decommission)
                _rec_gate_class="Partial-complete ${workflow_type} task"
                _rec_review_path="/review/${task_id}"
                ;;
        esac
    fi

    if [ -n "$_rec_gate_class" ]; then
        if ! declare -F audit_inception_recommendation >/dev/null 2>&1; then
            source "${FRAMEWORK_ROOT:-.}/lib/task-audit.sh" 2>/dev/null || true
        fi
        if declare -F audit_inception_recommendation >/dev/null 2>&1; then
            if ! audit_inception_recommendation "$task_file" 2>/dev/null; then
                if [ "${FW_ALLOW_EMPTY_RECOMMENDATION:-}" = "1" ]; then
                    # Bypass: log Tier-2, emit NOTE, continue.
                    _log_empty_recommendation_bypass "$task_id" "emit_review" "$task_file"
                    echo "" >&2
                    echo -e "  ${YELLOW}NOTE: ${_rec_gate_class} ${task_id} has empty ## Recommendation —${NC}" >&2
                    echo -e "  ${YELLOW}emission allowed via FW_ALLOW_EMPTY_RECOMMENDATION=1 (logged).${NC}" >&2
                    echo "" >&2
                else
                    echo "" >&2
                    echo -e "  ${RED}══════════════════════════════════════════${NC}" >&2
                    echo -e "  ${RED}BLOCKED: ${_rec_gate_class} ${task_id} has empty ## Recommendation${NC}" >&2
                    echo -e "  ${RED}══════════════════════════════════════════${NC}" >&2
                    echo "" >&2
                    echo -e "  Handoff URL refuses emission — operator would see a blank" >&2
                    echo -e "  Recommendation card on ${_rec_review_path}." >&2
                    echo "" >&2
                    echo -e "  Origin: T-679 (governance rule), T-1715/T-1716 (filing-time" >&2
                    echo -e "  gate on fw inception start), T-2204/T-2205/T-2206 (inception" >&2
                    echo -e "  consumer gate), T-2419/T-2421 (partial-complete build leg)." >&2
                    echo "" >&2
                    echo -e "  To proceed, choose ONE:" >&2
                    echo "" >&2
                    echo -e "    1. Edit ${task_file}:" >&2
                    echo -e "       Replace template comment under ## Recommendation with:" >&2
                    echo -e "         **Recommendation:** GO | NO-GO | DEFER" >&2
                    echo -e "         **Rationale:** <evidence-cited reasoning>" >&2
                    echo "" >&2
                    echo -e "    2. Override (logged Tier 2):" >&2
                    echo -e "         cd $(_fw_quote_word "$PROJECT_ROOT") && FW_ALLOW_EMPTY_RECOMMENDATION=1 $(_fw_cmd) task review ${task_id}" >&2
                    echo "" >&2
                    return 1
                fi
            fi
        fi
    fi

    # T-2050: validate Watchtower links the agent wrote in this task body against
    # app.url_map. WARNs on unresolvable paths (/appearance vs /settings/appearance).
    # T-2139 (V1 keystone, T-2138 GO): --enforce mode adds blocking absence-of-URL
    # homework detection. Non-zero exit refuses the handoff; bypass via
    # FW_ALLOW_REVIEW_LINK_HOMEWORK=1 (logged Tier-2). The `|| true` swallow that
    # made T-2050 silent is gone — exit code now propagates.
    if [ -f "${FRAMEWORK_ROOT:-.}/lib/review_link_validator.py" ]; then
        if ! python3 "${FRAMEWORK_ROOT:-.}/lib/review_link_validator.py" "$task_file" "$base_url" --enforce; then
            echo "" >&2
            echo -e "  ${YELLOW}══════════════════════════════════════════${NC}" >&2
            echo -e "  ${YELLOW}BLOCKED: Review-handoff homework detected (T-2139)${NC}" >&2
            echo -e "  ${YELLOW}══════════════════════════════════════════${NC}" >&2
            echo "" >&2
            return 2
        fi
    fi

    echo ""
    echo -e "══════════════════════════════════════════"
    echo -e "  ${BOLD}${review_label}: $task_id${NC}"
    echo -e "  ${CYAN}${human_checked}/${human_total} checked${NC}"
    echo -e ""
    if ! $watchtower_reachable; then
        # T-2922 AC5: name the prerequisite (fw serve) rather than only
        # printing a URL that presumes a server the user hasn't started.
        echo -e "  ${YELLOW}No Watchtower is running for this project yet.${NC}"
        echo -e "  ${YELLOW}Start one with: $(_emit_user_command "serve")${NC}  (then open the link below)"
        echo -e ""
    fi
    echo "  ${review_url}"
    echo -e ""

    # QR code (if python3 qrcode available)
    python3 -c "
import sys
try:
    import qrcode
    qr = qrcode.QRCode(border=1, box_size=1)
    qr.add_data('$review_url')
    qr.make()
    qr.print_ascii(invert=True)
except ImportError:
    print('  (install python3-qrcode for QR code)')
" 2>/dev/null

    # T-2127 (T-2126 slice A): repeat URL below QR — on terminals <37 visible
    # rows (typical 24-30), the URL at the top scrolls off-screen while the
    # 16-row QR is still in the visible frame. Repeating it here keeps the
    # URL reachable from the bottom of the output.
    echo ""
    echo -e "  ${BOLD}Open:${NC} ${review_url}"

    # Research artifacts (T-633, T-1201: show filename only)
    local artifacts_found=false
    local tid_lower
    tid_lower=$(echo "$task_id" | tr '[:upper:]' '[:lower:]' | tr -d '-')
    for artifact in "$PROJECT_ROOT"/docs/reports/"$task_id"-*.md "$PROJECT_ROOT"/docs/reports/fw-agent-"$tid_lower"-*.md; do
        if [ -f "$artifact" ]; then
            if ! $artifacts_found; then
                echo -e "  ${BOLD}Artifacts:${NC} (in docs/reports/)"
                artifacts_found=true
            fi
            echo "    $(basename "$artifact")"
        fi
    done
    if $artifacts_found; then echo ""; fi

    echo -e "  Scan QR or open link above"
    echo ""

    # CLI alternative for inception tasks (T-973, T-1201)
    if [ "$workflow_type" = "inception" ]; then
        # Extract recommendation line for pre-filled rationale.
        # T-1492: widen pattern (indented OK, skip HTML-commented), terminate
        # pipeline with `|| true` so command-substitution exit code cannot
        # propagate under `set -euo pipefail` and abort emit_review mid-flight
        # (which previously left .reviewed-T-XXX uncreated, blocking inception decide).
        local _rec_line=""
        local _rec_raw=""
        _rec_raw=$(grep -m1 '^[[:space:]]*\*\*Recommendation:' "$task_file" 2>/dev/null \
            | grep -v '<!--' || true)
        if [ -n "$_rec_raw" ]; then
            _rec_line=$(echo "$_rec_raw" \
                | sed -e 's/^[[:space:]]*\*\*Recommendation:\*\*[[:space:]]*//' \
                      -e 's/^[[:space:]]*\*\*Recommendation:[[:space:]]*//')
        fi
        if [ -z "$_rec_line" ]; then
            echo -e "  ${YELLOW}Note: No \`**Recommendation:**\` line found in task body — using fallback rationale${NC}" >&2
            _rec_line="your rationale"
        fi
        # T-4726: the verb comes from the Recommendation's verdict, parsed by the
        # same extractor Watchtower's Recommendation card uses — never a fixed
        # `go` (a NO-GO recommendation used to print a ready-to-paste GO).
        # Anything it cannot map prints the inert placeholder DECISION, which cannot be
        # pasted as a decision. T-4994 (050): it used to be `go|no-go|defer`, which
        # bash runs as a pipeline whose first stage is a GO.
        local _rec_verb=""
        _rec_verb=$(FW_TASK_FILE="$task_file" python3 -c "
import os, sys
sys.path.insert(0, sys.argv[1])
from web.shared import extract_recommendation
v = extract_recommendation(open(os.environ['FW_TASK_FILE'], encoding='utf-8', errors='replace').read())['verdict']
print({'GO': 'go', 'NO-GO': 'no-go', 'DEFER': 'defer'}.get(v, ''))
" "${FRAMEWORK_ROOT:-.}" 2>/dev/null || true)
        local _rec_verb_missing=""
        [ -n "$_rec_verb" ] || { _rec_verb="DECISION"; _rec_verb_missing=1; }
        # Truncate to fit terminal (keep under 60 chars)
        _rec_line="${_rec_line:0:58}"
        [ -z "$_rec_verb_missing" ] || \
            echo -e "  ${YELLOW:-}No verdict found in the Recommendation: replace DECISION with go, no-go or defer.${NC:-}"
        echo -e "  ${BOLD}CLI:${NC} cd $PROJECT_ROOT &&"
        echo "    $(_fw_cmd) inception decide $task_id $_rec_verb \\"
        echo "    --rationale \"${_rec_line}\""
        echo ""
    fi

    echo -e "══════════════════════════════════════════"
    echo ""

    # Mark task as reviewed — prerequisite gate for fw inception decide (T-973)
    mkdir -p "$PROJECT_ROOT/.context/working" 2>/dev/null
    touch "$PROJECT_ROOT/.context/working/.reviewed-${task_id}" 2>/dev/null || true
    # T-1090: Announce the marker side effect so the agent can discover the
    # T-973 unblock without having to read source. Previously the marker was
    # an invisible side effect that left agents stuck at the inception-decide
    # gate with no discoverable unblock path.
    echo -e "  ${CYAN}Review marker created:${NC} .context/working/.reviewed-${task_id}"
    echo -e "  ${CYAN}(unblocks${NC} fw inception decide ${task_id}${CYAN} — T-973 gate)${NC}"
    echo ""

    # T-2127 (T-2126 slice C): single-line footer guaranteed visible because
    # terminals scroll to end of output. Even on a 24-row terminal where the
    # header + URL + QR + everything else has scrolled off, this final line
    # is the last thing in the visible frame.
    # T-3540: if this inception is NOT decision-ready, the footer must say so.
    #
    # The warning at the top of emit_review already names the undisposed
    # questions, but on a real terminal it has scrolled off by the time the
    # operator reads the last line — which is precisely why the footer exists
    # (T-2127). Emitting a bare "Decide:" link for a task the gate will refuse
    # produces a handoff artefact that CANNOT become a decision: it looks like a
    # decision request and is not one. That is the false-green family.
    #
    # Emission is still not blocked — the review page is a legitimate route to
    # reaching dispositions, and refusing here would strand a task whose only
    # problem is that nobody has answered its questions yet. But the blocker now
    # travels WITH the handoff, so an agent pasting this output cannot hand the
    # operator a link that will refuse them without saying so first. Measured
    # origin: two inceptions handed over in one session, both refused at the
    # Watchtower, the operator seeing only "Decision not recorded".
    if [ -n "${_underdisposed:-}" ]; then
        local _ud_n
        _ud_n=$(printf '%s\n' "$_underdisposed" | grep -c .)
        echo -e "  ${RED}NOT DECISION-READY${NC} — ${_ud_n} Open Question(s) undisposed."
        echo -e "  A go/no-go at this link will be REFUSED by the T-2190 disposition gate."
        echo -e "  Dispose them first (disposition: + rationale: under each IW-N), then re-run this."
        echo ""
    fi

    echo -e "  → ${BOLD}Decide:${NC} ${review_url}"
    echo ""
}

# emit_review_batch — T-2182 / T-2181 Slice 1.
#
# Emit a markdown table of full Watchtower URLs for N tasks in one go. Lets the
# agent quote a class-correct, copy-pasteable handoff queue verbatim, instead of
# hand-typing a `/review/T-XXXX` table that drops the host:port (chat-output
# regression class — see T-2030 + T-2181 RCA).
#
# Usage: emit_review_batch T-A T-B T-C [...]
# Output: stdout — markdown table with columns | Task | Workflow | Link |
# Returns: 0 on success, 1 if no task IDs supplied.
#
# Class correctness: each URL routes to /inception/<id> for workflow_type=inception,
# /review/<id> otherwise (mirrors emit_review's branch — same source of truth).
# Unknown task IDs render with workflow=? and link=NOT-FOUND, never crash.
emit_review_batch() {
    if [ $# -lt 1 ]; then
        echo "ERROR: emit_review_batch requires ≥1 task ID" >&2
        echo "Usage: emit_review_batch T-A T-B [...]" >&2
        return 1
    fi

    # T-2206 (Slice C): pre-pass — refuse the entire batch when any inception
    # task in it has an empty ## Recommendation block, unless
    # FW_ALLOW_EMPTY_RECOMMENDATION=1. Producer/consumer parity with T-2205
    # Write/Edit hook (same env var, same intent: don't hand off blank pages).
    if ! declare -F audit_inception_recommendation >/dev/null 2>&1; then
        source "${FRAMEWORK_ROOT:-.}/lib/task-audit.sh" 2>/dev/null || true
    fi
    if declare -F audit_inception_recommendation >/dev/null 2>&1; then
        local empty_recs=""
        local tid_check
        for tid_check in "$@"; do
            local tf=""
            for f in "$PROJECT_ROOT/.tasks/active/$tid_check"*.md "$PROJECT_ROOT/.tasks/completed/$tid_check"*.md; do
                if [ -f "$f" ]; then
                    tf="$f"
                    break
                fi
            done
            [ -z "$tf" ] && continue  # NOT-FOUND handled in main loop
            _inception_already_decided "$tf" >/dev/null && continue  # T-4095
            local wt
            wt=$(grep -m1 'workflow_type:' "$tf" 2>/dev/null | sed 's/.*workflow_type:[[:space:]]*//' | tr -d '[:space:]')
            if [ "$wt" = "inception" ]; then
                if ! audit_inception_recommendation "$tf" 2>/dev/null; then
                    empty_recs="${empty_recs} ${tid_check}"
                fi
            fi
        done
        if [ -n "$empty_recs" ]; then
            if [ "${FW_ALLOW_EMPTY_RECOMMENDATION:-}" = "1" ]; then
                local t
                for t in $empty_recs; do
                    _log_empty_recommendation_bypass "$t" "emit_review_batch" "(batch)"
                done
                echo -e "  ${YELLOW}NOTE: batch contains inceptions with empty ## Recommendation:${empty_recs}${NC}" >&2
                echo -e "  ${YELLOW}emission allowed via FW_ALLOW_EMPTY_RECOMMENDATION=1 (logged).${NC}" >&2
            else
                echo "" >&2
                echo -e "  ${RED}══════════════════════════════════════════${NC}" >&2
                echo -e "  ${RED}BLOCKED: batch contains inceptions with empty ## Recommendation${NC}" >&2
                echo -e "  ${RED}══════════════════════════════════════════${NC}" >&2
                echo "" >&2
                echo -e "  Task(s) with empty Recommendation:${empty_recs}" >&2
                echo "" >&2
                echo -e "  Handoff table refuses emission — operator would see blank" >&2
                echo -e "  decision forms on /inception/<id> for those tasks." >&2
                echo "" >&2
                echo -e "  To proceed, choose ONE:" >&2
                echo "" >&2
                echo -e "    1. Edit each listed task's ## Recommendation block:" >&2
                echo -e "         **Recommendation:** GO | NO-GO | DEFER" >&2
                echo -e "         **Rationale:** <evidence-cited reasoning>" >&2
                echo "" >&2
                echo -e "    2. Override (logged Tier 2):" >&2
                echo -e "         cd $(_fw_quote_word "$PROJECT_ROOT") && FW_ALLOW_EMPTY_RECOMMENDATION=1 $(_fw_cmd) task review-batch$* " >&2
                echo "" >&2
                echo -e "  Origin: T-2204 (recommendation-completeness gate has bypass paths)," >&2
                echo -e "  T-2205 (Slice B, Write/Edit hook), T-2206 (this Slice C)." >&2
                echo "" >&2
                return 1
            fi
        fi
    fi

    # T-5215 (G-133): the handoff-readiness gate, through the SAME function
    # emit_review uses. Before this the batch checked only an empty
    # Recommendation, so the multi-task path CLAUDE.md prescribes handed the
    # operator decide links for inceptions with undisposed questions. One
    # unready inception refuses the whole table (T-2206's whole-batch shape):
    # an agent quotes the table verbatim, so a partial table is still a
    # decision request. Decided inceptions keep their T-4095 handling.
    local unready="" tid_r
    for tid_r in "$@"; do
        local tf_r=""
        for f in "$PROJECT_ROOT/.tasks/active/$tid_r"*.md "$PROJECT_ROOT/.tasks/completed/$tid_r"*.md; do
            if [ -f "$f" ]; then
                tf_r="$f"
                break
            fi
        done
        [ -z "$tf_r" ] && continue
        grep -qE '^workflow_type:[[:space:]]*inception' "$tf_r" 2>/dev/null || continue
        _inception_already_decided "$tf_r" >/dev/null && continue
        local msg_r rc_r=0
        msg_r=$(_inception_handoff_readiness "$tid_r" "$tf_r" "emit_review_batch" 2>&1) || rc_r=$?
        if [ -n "$msg_r" ]; then
            echo "── ${tid_r} ──" >&2
            printf '%s\n' "$msg_r" >&2
        fi
        if [ "$rc_r" -ne 0 ]; then unready="${unready} ${tid_r}"; fi
    done
    if [ -n "$unready" ]; then
        echo "" >&2
        echo -e "  ${RED}BLOCKED: batch contains inception(s) that are not handoff-ready:${unready}${NC}" >&2
        echo "  No link has been emitted for ANY task in this batch. Fix the blockers listed" >&2
        echo "  above for each task, or re-run without the unready inception(s)." >&2
        echo "  Bypass: FW_ALLOW_UNREADY_HANDOFF=1 (logged Tier-2)" >&2
        echo "" >&2
        return 1
    fi

    local base_url
    base_url=$(_watchtower_url "$1")

    echo "| Task | Workflow | Link |"
    echo "|------|----------|------|"

    local tid
    for tid in "$@"; do
        local task_file=""
        for f in "$PROJECT_ROOT/.tasks/active/$tid"*.md "$PROJECT_ROOT/.tasks/completed/$tid"*.md; do
            if [ -f "$f" ]; then
                task_file="$f"
                break
            fi
        done
        if [ -z "$task_file" ]; then
            echo "| $tid | ? | NOT-FOUND |"
            continue
        fi

        local wtype
        wtype=$(grep -m1 'workflow_type:' "$task_file" 2>/dev/null | sed 's/.*workflow_type:[[:space:]]*//' | tr -d '[:space:]')
        local _dec
        if _dec=$(_inception_already_decided "$task_file"); then  # T-4095
            echo "| $tid | $wtype | $_dec |"
            continue
        fi
        local url
        if [ "$wtype" = "inception" ]; then
            url="${base_url}/inception/${tid}"
        else
            url="${base_url}/review/${tid}"
        fi
        echo "| $tid | ${wtype:-build} | $url |"
    done
}

# T-2206: log FW_ALLOW_EMPTY_RECOMMENDATION=1 bypass usage to gate-bypass-log
# (mirrors check-inception-recommendation.py log_bypass shape for parity).
_log_empty_recommendation_bypass() {
    local task_id="${1:-unknown}"
    local caller="${2:-emit_review}"
    local file_path="${3:-}"
    local log_dir="${PROJECT_ROOT:-.}/.context/working"
    mkdir -p "$log_dir" 2>/dev/null || return 0
    local log_file="$log_dir/.gate-bypass-log.yaml"
    local ts
    ts=$(date -u +'%Y-%m-%dT%H:%M:%SZ')
    {
        echo "- timestamp: '${ts}'"
        echo "  task: '${task_id}'"
        echo "  flag: 'FW_ALLOW_EMPTY_RECOMMENDATION'"
        echo "  caller: '${caller}'"
        echo "  file: '${file_path}'"
        echo "  reason: 'empty-recommendation bypass'"
    } >> "$log_file" 2>/dev/null || true
}
