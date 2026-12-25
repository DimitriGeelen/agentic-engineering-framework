#!/bin/bash
# Task Update Agent - Status transitions with auto-triggers
#
# Updates task frontmatter and triggers structural actions:
#   issues/blocked  → auto-diagnose via healing agent
#   work-completed  → set date_finished, move to completed/, generate episodic
#
# Usage:
#   ./agents/task-create/update-task.sh T-XXX --status issues
#   ./agents/task-create/update-task.sh T-XXX --status work-completed
#   ./agents/task-create/update-task.sh T-XXX --owner claude-code
#   ./agents/task-create/update-task.sh T-XXX --status blocked --reason "Waiting on API key"

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
source "$FRAMEWORK_ROOT/lib/paths.sh"

# Colors provided by lib/colors.sh (via paths.sh chain)

# Source enumerations (single source of truth)
source "$FRAMEWORK_ROOT/lib/enums.sh"

# Per-key locking for concurrent task updates (T-587)
source "$FRAMEWORK_ROOT/lib/keylock.sh" 2>/dev/null || true

# Render-surface predicate (T-1766)
source "$FRAMEWORK_ROOT/lib/render_surface.sh" 2>/dev/null || true

# Anchored AC / Recommendation section extraction (T-3148, sibling to
# lib/verification-port.sh:extract_verification_block, T-3134)
source "$FRAMEWORK_ROOT/lib/section-extract.sh"

# === Extracted gate functions (T-415) ===
# Each function accesses outer-scope variables: TASK_FILE, TASK_ID, SKIP_*, colors

# T-2864: stage an active/ -> completed/ move so BOTH sides land in the index.
#
# Why this exists. The archive move prefers `git mv` (T-1523) but falls back to
# a plain `mv` when git refuses. That fallback removes the source from DISK while
# leaving it tracked in the INDEX — a state where the T-1863 post-move guard
# (`[ -e "$source" ]`) passes, because the file really is gone from disk, while
# `dup-task-scan.sh` still refuses the commit, because it reads
# `git ls-files --cached` and sees the same task id under active/ AND completed/.
#
# Disk and index are two different populations, and the guard was watching the
# one where the violation cannot appear. Origin: T-2863's GO decision was recorded
# through Watchtower and then refused at the commit boundary, leaving the decision
# on disk and out of history.
#
# Idempotent and silent on the happy path (`git mv` already staged both sides).
# Best-effort: a staging failure is not fatal here — the T-1863 disk check and
# the pre-commit dup scan both still run behind it.
# T-4777 (peer 832, their T-1313): true only when PROJECT_ROOT is the top of
# its OWN repo. `git -C "$PROJECT_ROOT"` walks upward, so a project dir with no
# .git inside another repo (832's sandboxes under .context/st/) resolves to the
# ENCLOSING repo, and the archive step staged the sandbox's files there. Every
# git write in the close path asks this first; without it, the file still moves.
_t4777_own_repo() {
    command -v git >/dev/null 2>&1 || return 1
    local top
    top=$(git -C "$PROJECT_ROOT" rev-parse --show-toplevel 2>/dev/null) || return 1
    [ -n "$top" ] || return 1
    [ "$(realpath -- "$top" 2>/dev/null || echo "$top")" \
        = "$(realpath -- "$PROJECT_ROOT" 2>/dev/null || echo "$PROJECT_ROOT")" ]
}

_t2864_reconcile_index() {
    local src="$1" dest="$2"
    [ -n "$src" ] && [ -n "$dest" ] && [ "$src" != "$dest" ] || return 0
    _t4777_own_repo || return 0
    # Only act when the source is STILL tracked in the index after the move —
    # i.e. the `|| mv` fallback ran and left a stale index entry behind.
    if git -C "$PROJECT_ROOT" ls-files --error-unmatch -- "$src" >/dev/null 2>&1; then
        git -C "$PROJECT_ROOT" add -A -- "$src" "$dest" >/dev/null 2>&1 || true
    fi
    return 0
}

# T-1032: after `git mv active/ → completed/` runs, the old active/ path no
# longer exists in the working tree. Agents that reason from a pre-move git
# status snapshot construct `git add <old-active-path>` and hit `fatal:
# pathspec did not match any files`. Emit an explicit next-step hint naming
# the invariant (rename staged in index; episodic added separately below and
# untracked). Opt out with FW_QUIET_NEXT_HINT=1 for scripted callers that
# parse stdout.
#
# T-4094: printed once, from the end-of-script staging postcondition, with the
# exact pathspec that was staged — not at the move site, where the episodic did
# not exist yet and the "rename staged" claim was false for a never-committed
# task (plain `mv`, nothing staged). Args: tid, then the paths to commit.
#
# T-4719: the push clause names a remote and HEAD. A bare `git push` fails on a
# branch with no upstream (TermLink be.14, which always pushes `git push origin
# main`). Remote: the branch's upstream remote; else the only remote; else
# `origin` if present, else the first in `git remote` order; no remote at all →
# no push clause. Paths and remote are %q-quoted so the line runs verbatim.
_t4719_push_remote() {
    local br r
    local -a rs=()
    br=$(git -C "$PROJECT_ROOT" symbolic-ref --quiet --short HEAD 2>/dev/null) || br=""
    if [ -n "$br" ]; then
        r=$(git -C "$PROJECT_ROOT" config --get "branch.$br.remote" 2>/dev/null) || r=""
        # "." is a local upstream, not something to push to.
        if [ -n "$r" ] && [ "$r" != "." ]; then printf '%s' "$r"; return 0; fi
    fi
    while IFS= read -r r; do [ -n "$r" ] && rs+=("$r"); done \
        < <(git -C "$PROJECT_ROOT" remote 2>/dev/null)
    [ "${#rs[@]}" -gt 0 ] || return 0
    for r in "${rs[@]}"; do
        [ "$r" = "origin" ] && [ "${#rs[@]}" -gt 1 ] && { printf 'origin'; return 0; }
    done
    printf '%s' "${rs[0]}"
}

_print_move_next_hint() {
    [ "${FW_QUIET_NEXT_HINT:-0}" = "1" ] && return 0
    local tid="$1"; shift
    local remote push="" p q=""
    for p in "$@"; do q+=" $(printf '%q' "$p")"; done
    # T-4738: CLOSE_HINT_PUSH=0 drops the push clause (at some consumers a push
    # deploys production).
    type fw_config &>/dev/null || source "$FRAMEWORK_ROOT/lib/config.sh" 2>/dev/null
    if [ "$(fw_config CLOSE_HINT_PUSH 1 2>/dev/null)" != "0" ]; then
        remote=$(_t4719_push_remote)
        [ -n "$remote" ] && push=" && git push $(printf '%q' "$remote") HEAD"
    fi
    printf '  \xe2\x86\xb3 close staged in index: %s\n' "$*"
    printf "  \xe2\x86\xb3 next: git commit -m '%s: close ...' --%s%s\n" "$tid" "$q" "$push"
}

# T-4094: remember what the archive move started from, so the postcondition
# knows whether the old active/ path belongs in the commit pathspec. Only a path
# present at HEAD does: a never-committed file has no deletion to record, and
# naming it makes `git commit -- <path>` fail with "pathspec did not match".
_t4094_note_move_source() {
    _T4094_SRC="$1"
    _T4094_SRC_AT_HEAD=0
    local rel="${1#"$PROJECT_ROOT"/}"
    _t4777_own_repo || return 0
    if [ -n "$(git -C "$PROJECT_ROOT" ls-tree --name-only HEAD -- "$rel" 2>/dev/null)" ]; then
        _T4094_SRC_AT_HEAD=1
    fi
    return 0
}

# Bypass policy (T-3586). Runs at the moment a --skip-* flag is CONSUMED — i.e. a gate
# would have refused and the flag is what lets the call through — not at parse time,
# so a flag an internal caller passes on a path where its gate never fires stays inert.
#
# Two rules:
#   1. Every consumed --skip-* needs a non-empty reason (--reason "..." or the flag's
#      own argument). Humans included: an unexplained bypass is not auditable.
#   2. A flag whose gate protects a criterion or ownership is refused under
#      CLAUDECODE=1 (agent sessions and dispatched workers) unless --i-am-human.
#      Origin: T-3583's worker closed with --skip-acceptance-criteria and reason ''
#      leaving two criteria unbuilt, against its prompt.
# Agent-usable with a reason: the flags whose skip is a ruled agent path
# (--skip-render-review under T-3557 until T-3580 lands) or whose gate guards an
# artefact's shape rather than a criterion or ownership. Table: T-3586 task file.
# Env-var bypasses (FW_*) are unchanged: they have no reason surface.
_BYPASS_AGENT_REFUSED=" --skip-acceptance-criteria --skip-verification --skip-sovereignty --skip-human-ownership --skip-rca --skip-recommendation --skip-inception-decision --skip-self-deferral --skip-reviewer-severe --skip-vendor-sync "
_BYPASS_REASON_REQUIRED=" --skip-acceptance-criteria --skip-verification --skip-sovereignty --skip-human-ownership --skip-rca --skip-recommendation --skip-inception-decision --skip-render-review --skip-evolution --skip-disposition-gate --skip-inception-scope-trace --skip-register-requirements --skip-self-deferral --skip-reviewer-severe --skip-vendor-sync "
enforce_bypass_policy() {
    local flag="$1" reason="$2"
    case "$_BYPASS_REASON_REQUIRED" in *" $flag "*) ;; *) return 0 ;; esac
    if [ -z "${reason//[[:space:]]/}" ]; then
        echo -e "${RED}ERROR: $flag needs a reason — an unexplained bypass is refused (T-3586)${NC}" >&2
        echo "  Add --reason \"why this gate should not apply\" (logged to .context/working/.gate-bypass-log.yaml)." >&2
        exit 1
    fi
    case "$_BYPASS_AGENT_REFUSED" in *" $flag "*) ;; *) return 0 ;; esac
    if [ "${CLAUDECODE:-}" = "1" ] && [ "$I_AM_HUMAN" != true ]; then
        echo -e "${RED}ERROR: $flag is refused in an agent session (CLAUDECODE=1) — T-3586${NC}" >&2
        echo "  This gate protects a criterion or the operator's ownership; an agent does not waive it." >&2
        echo "  Instead:" >&2
        echo "    1. Finish the work, tick each criterion as it is met, and retry." >&2
        echo "    2. If part of it genuinely belongs elsewhere: file it as its own task" >&2
        echo "       ($(_emit_user_command "task create --name \"...\"")), then ask the operator to rule on" >&2
        echo "       narrowing this one. Do not narrow it yourself." >&2
        echo "    3. Otherwise stop and report what refused and why — that is a valid outcome." >&2
        echo "  The operator can pass --i-am-human with --reason from their own terminal." >&2
        exit 1
    fi
}

# Gate bypass audit log (T-1142)
log_gate_bypass() {
    local flag="$1" caller="${2:-manual}"
    local _policy_reason="$REASON"
    [ "$flag" = "--skip-render-review" ] && _policy_reason="${SKIP_RENDER_REVIEW_REASON:-$REASON}"
    enforce_bypass_policy "$flag" "$_policy_reason"
    if [ "$I_AM_HUMAN" = true ] && [ "${CLAUDECODE:-}" = "1" ]; then
        caller="$caller [--i-am-human under CLAUDECODE=1]"
    fi
    local log_file="$PROJECT_ROOT/.context/working/.gate-bypass-log.yaml"
    local timestamp
    timestamp=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    # T-1861: escape embedded single quotes per YAML single-quoted-scalar rule
    # (' → ''). Reason is user-controlled text; without escaping, any apostrophe
    # or single-quoted snippet inside reason breaks yaml.safe_load (audit-data
    # corruption surfaced 2026-05-15 on log line 390).
    local _esc_ts="${timestamp//\'/\'\'}"
    local _esc_task="${TASK_ID//\'/\'\'}"
    local _esc_flag="${flag//\'/\'\'}"
    local _esc_caller="${caller//\'/\'\'}"
    local _esc_reason="${REASON//\'/\'\'}"
    echo "- timestamp: '$_esc_ts'" >> "$log_file"
    echo "  task: '$_esc_task'" >> "$log_file"
    echo "  flag: '$_esc_flag'" >> "$log_file"
    echo "  caller: '$_esc_caller'" >> "$log_file"
    echo "  reason: '${_esc_reason:-}'" >> "$log_file"
}

# Reviewer-verdict application (T-3579, T-3557 slice 2)
# An independent reviewer's GREEN verdict, recorded in .context/reviews/verdicts.jsonl
# for the current text of a REVIEWER-JUDGES Human criterion, ticks that criterion and,
# when nothing is left for the operator to answer, hands ownership to the agent. This is
# the NORMAL path — no flag, no bypass. The closer only reads the ledger; verdicts are
# written by `fw reviewer verdict record`, by a reviewer who is not the producer.
# Runs BEFORE the R-033 sovereignty gate so an all-green task reaches it as owner: agent.
apply_reviewer_verdicts() {
    [ "$NEW_STATUS" = "work-completed" ] || return 0
    # T-3581: a missing validator is a REFUSAL, never a skip — a tick this module wrote earlier
    # would otherwise survive with nothing left to revalidate it.
    if [ ! -f "$FRAMEWORK_ROOT/lib/verdict_ledger.py" ]; then
        echo -e "${RED}ERROR: lib/verdict_ledger.py is missing — reviewer-derived ticks cannot be revalidated; refusing to close${NC}" >&2
        echo "  Restore it (bin/fw vendor self / fw upgrade) and retry." >&2
        exit 1
    fi
    local applied
    # T-3581: runs at EVERY close attempt and also WITHDRAWS reviewer-derived ticks whose
    # verdict no longer validates. A crash here must refuse the close, not skip the check:
    # a stale tick that survives a broken revalidation is the hole this closes.
    if ! applied=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" apply "$TASK_ID" 2>&1); then
        echo -e "${RED}ERROR: reviewer-verdict revalidation failed — refusing to close${NC}" >&2
        echo "$applied" | tail -5 >&2
        exit 1
    fi
    if echo "$applied" | grep -q '"withdrawn": \[{'; then
        echo -e "${YELLOW}Reviewer verdict WITHDRAWN (no longer valid): $applied${NC}"
    fi
    if echo "$applied" | grep -q '"verdict_id"'; then
        echo -e "${GREEN}Reviewer verdict applied: $applied${NC}"
    fi
    # T-5117: a verdict that exists but does not count is named, never silent — 055's
    # partial-complete re-run printed "Update Complete" with the green quietly judged stale.
    local _na
    _na=$(printf '%s\n' "$applied" | grep '^NOT APPLIED:' || true)
    if [ -n "$_na" ]; then
        echo -e "${YELLOW}${_na}${NC}"
    fi
}

# Human Sovereignty Gate (R-033/T-198)
# Block agent from completing human-owned tasks without human interaction.
check_human_sovereignty() {
    local current_owner
    current_owner=$({ grep "^owner:" "$TASK_FILE" 2>/dev/null || true; } | head -1 | sed 's/owner:[[:space:]]*//')
    if [ "$current_owner" = "human" ]; then
        if [ "$SKIP_SOVEREIGNTY" = true ]; then
            echo -e "${YELLOW}WARNING: Completing human-owned task (--skip-sovereignty bypass)${NC}"
            log_gate_bypass "--skip-sovereignty" "check_human_sovereignty"
        else
            echo -e "${RED}ERROR: Cannot complete human-owned task${NC}" >&2
            echo "Sovereignty gate (R-033): owner is human." >&2
            # T-4199: with no Human criteria, /review/<id> shows 0/0 and has no close
            # control — name the route that closes this class (T-4156) instead.
            local _route=""
            _route=$(PYTHONPATH="$FRAMEWORK_ROOT" python3 "$FRAMEWORK_ROOT/lib/run_module.py" lib.unclosable_misfiled route "$TASK_FILE" 2>/dev/null || true)
            if [ "$_route" = "delegate" ]; then
                echo "This task has no Human criteria and every Agent AC is ticked, so the" >&2
                echo "review page has nothing to approve. Route it to the reviewer ladder (T-4156):" >&2
                echo "  $(_emit_user_command "task delegate $TASK_ID") && $(_fw_cmd) reviewer judge $TASK_ID" >&2
                echo "A green verdict closes it on the next --status work-completed (owner unchanged)." >&2
                exit 1
            elif [ "${_route%%$'\t'*}" = "operator" ]; then
                echo "This task has no Human criteria, but it stays with the operator (${_route#*$'\t'})." >&2
                echo "Operator, from your own terminal:" >&2
                echo "  $(_emit_user_command "task update $TASK_ID --status work-completed --skip-sovereignty --reason \"<why it is done>\"")" >&2
            fi
            echo "The human must review and approve via Watchtower:" >&2
            # T-1156: Show Watchtower review link instead of bare commands (PL-007)
            source "$FRAMEWORK_ROOT/lib/review.sh" 2>/dev/null
            emit_review "$TASK_ID" "$TASK_FILE" >&2 2>/dev/null || true
            exit 1
        fi
    fi
}

# Acceptance Criteria Gate (P-010)
# T-193: Supports ### Agent / ### Human AC split.
# Sets PARTIAL_COMPLETE=true if human ACs remain unchecked.
check_acceptance_criteria() {
    local ac_section has_agent_header has_human_header
    local agent_acs ac_total ac_checked ac_unchecked ac_label
    local human_acs placeholder_acs placeholder_count

    # T-3148: anchored, FIRST-WINS extraction (see lib/section-extract.sh header
    # for why AC is first-wins while Recommendation, below, is last-wins).
    ac_section=$(extract_ac_section "$TASK_FILE")
    # Strip HTML comments — template examples contain checkbox patterns that get miscounted.
    # T-1967 (L-414 root cause): sed range matching does NOT close on the same line where
    # it opens — `/<!--/,/-->/d` on a one-line `<!-- ... -->` enters delete-mode at that
    # line and stays there until the NEXT `-->` later in the file, swallowing Agent ACs.
    # Fix: strip one-line comments first, then run the range strip for genuine multi-line.
    # T-2554 (832 G-009): [^>]* stopped at the first '>' INSIDE a comment (e.g. a
    # cited <tag>), so the range strip swallowed down to a later '-->'. Minimal
    # POSIX match to the first '-->' instead — tolerates '>' in comment text.
    # T-5188: the range strip `sed '/<!--/,/-->/d'` still opened on a MID-line `<!--` (deleting
    # that criterion) and, unclosed, ran to the end of the section — P-010 counted 0 and passed.
    # The structural rule (lib/comment_strip.py, T-2954; lib/inception.sh since T-3696) replaces
    # it, and an unclosed span inside the section refuses the close.
    local _strip_err _strip_rc
    _strip_err=$(mktemp)
    ac_section=$(printf '%s\n' "$ac_section" | sed -E 's/<!--([^-]|-[^-]|--[^>])*-->//g' \
        | python3 "$FRAMEWORK_ROOT/lib/comment_strip.py" --lenient --fail-unclosed 2>"$_strip_err") \
        && _strip_rc=0 || _strip_rc=$?
    if [ "$_strip_rc" -ne 0 ]; then
        echo -e "${RED}ERROR: Cannot complete — acceptance criteria UNVERIFIED:${NC}" >&2
        sed 's/^/  /' "$_strip_err" >&2
        [ "$_strip_rc" -eq 3 ] && echo "  Close the comment with --> (or remove it) so every criterion after it is counted." >&2
        rm -f "$_strip_err"
        exit 1
    fi
    rm -f "$_strip_err"
    [ -z "$ac_section" ] && return 0

    has_agent_header=$(echo "$ac_section" | grep -c '^### Agent' || true)
    has_human_header=$(echo "$ac_section" | grep -c '^### Human' || true)

    # T-3029 (origin: T-2417/T-2418/T-2420): the ac_section extraction above
    # closes at the FIRST `## ` heading following `## Acceptance Criteria`. A
    # `### Human` block placed after an intervening `## ` heading (e.g.
    # `## Measured Result`) is invisible to has_human_header, and the code
    # below would silently treat HUMAN_AC_TOTAL as 0 — the exact defect that
    # let T-3028 archive to completed/ with an unticked [REVIEW] AC still in
    # the body. T-2420's PreToolUse hook prevents this at write-time, but
    # only once wired into .claude/settings.json, and only for agent-driven
    # writes — this is the close-time backstop for every other path (manual
    # edits, pre-existing offenders, the bypass window). Detect a `### Human`
    # heading anywhere in the file that fell outside the extracted section
    # and refuse rather than silently reporting zero.
    #
    # The raw-file grep this originally used had a ~10% false-positive rate: a
    # `### Human` line quoted inside an HTML comment (the AC-routing guidance in
    # the default template does exactly that) tripped it on 6 of 60 task files
    # that have no misplaced heading at all. Strip comments the same way
    # ac_section is stripped above, so both sides of the comparison see the same
    # document. Measured before and after — 60 raw hits, 54 real.
    # T-5188: structural strip (whole file, so no --fail-unclosed: a comment left open in
    # another section is not this check's business; it can only hide headings, never add one).
    _acs_body=$(sed -E 's/<!--([^-]|-[^-]|--[^>])*-->//g' "$TASK_FILE" 2>/dev/null \
        | python3 "$FRAMEWORK_ROOT/lib/comment_strip.py" --lenient)
    if [ "$has_human_header" -eq 0 ] && echo "$_acs_body" | grep -qE '^### Human\b'; then
        if [ "${FW_ALLOW_AC_STRUCTURE_DRIFT:-0}" = "1" ]; then
            echo -e "${YELLOW}WARNING: \`### Human\` heading found outside \`## Acceptance Criteria\` — Human ACs reported as 0 (FW_ALLOW_AC_STRUCTURE_DRIFT=1 bypass)${NC}"
            log_gate_bypass "FW_ALLOW_AC_STRUCTURE_DRIFT=1" "check_acceptance_criteria"
        else
            echo -e "${RED}ERROR: \`### Human\` heading found but positioned outside \`## Acceptance Criteria\` — an intervening \`## \` heading (e.g. \`## Measured Result\`) closed the block before reaching it.${NC}" >&2
            echo "Human ACs would silently be reported as 0/0 and this task would archive as fully complete." >&2
            echo "" >&2
            echo "Fix: move the ### Human section so it directly follows ### Agent, with no ## heading in between." >&2
            echo "Bypass: FW_ALLOW_AC_STRUCTURE_DRIFT=1 (logged Tier-2, same override as the T-2420 PreToolUse hook)." >&2
            exit 1
        fi
    fi

    # T-5181 (T-5152 GO): every one-character box is a criterion. `\[[ x]\]` ignored `[~]`
    # and any other character, so a criterion rewritten to `[~]` vanished from the count and
    # the task closed. Met = [x]/[X]. An accepted miss (`[~]` + matching ledger row,
    # lib/accepted_miss.py) is RESOLVED, never met. Anything else is unchecked.
    # T-5181 review #2: ONE source of truth — the helper judges exactly the text counted here
    # (stdin), so a miss can only resolve a box this gate counted; a `[~]` that a comment
    # hides from one parser but not the other can no longer cancel a different open box.
    local _am_counted _am_flag=""
    if [ "$has_agent_header" -gt 0 ]; then
        agent_acs=$(echo "$ac_section" | awk '/^### Agent/{f=1; next} /^### /{f=0} f')
        _am_counted=$agent_acs; _am_flag="--agent"
    else
        _am_counted=$ac_section
    fi
    _am_gate_out=$(printf '%s\n' "$_am_counted" | python3 "$FRAMEWORK_ROOT/lib/accepted_miss.py" gate "$TASK_FILE" --stdin $_am_flag 2>&1) || {
        echo -e "${RED}ERROR: accepted-miss check could not run — acceptance criteria UNVERIFIED${NC}" >&2
        echo "$_am_gate_out" | tail -3 | sed 's/^/  /' >&2
        exit 1
    }
    ACCEPTED_MISSES=$(echo "$_am_gate_out" | grep '^MISS	' || true)
    local ac_missed=0
    [ -n "$ACCEPTED_MISSES" ] && ac_missed=$(echo "$ACCEPTED_MISSES" | wc -l | tr -d ' ')
    local _am_bad
    _am_bad=$(echo "$_am_gate_out" | grep '^BAD	' || true)

    if [ "$has_agent_header" -gt 0 ]; then
        ac_total=$(echo "$agent_acs" | grep -cE '^\s*-\s*\[.\]' || true)
        ac_checked=$(echo "$agent_acs" | grep -cE '^\s*-\s*\[[xX]\]' || true)
        ac_unchecked=$((ac_total - ac_checked - ac_missed))
        ac_label="agent AC"

        HUMAN_AC_TOTAL=0
        HUMAN_AC_CHECKED=0
        if [ "$has_human_header" -gt 0 ]; then
            human_acs=$(echo "$ac_section" | awk '/^### Human/{f=1; next} /^### /{f=0} f')
            HUMAN_AC_TOTAL=$(echo "$human_acs" | grep -cE '^\s*-\s*\[.\]' || true)
            HUMAN_AC_CHECKED=$(echo "$human_acs" | grep -cE '^\s*-\s*\[[xX]\]' || true)
        fi
    else
        ac_total=$(echo "$ac_section" | grep -cE '^\s*-\s*\[.\]' || true)
        ac_checked=$(echo "$ac_section" | grep -cE '^\s*-\s*\[[xX]\]' || true)
        ac_unchecked=$((ac_total - ac_checked - ac_missed))
        ac_label="acceptance criteria"
        HUMAN_AC_TOTAL=0
        HUMAN_AC_CHECKED=0
    fi

    # Gate: unchecked ACs block completion
    if [ "$ac_total" -gt 0 ] && [ "$ac_unchecked" -gt 0 ]; then
        if [ "$SKIP_AC" = true ]; then
            echo -e "${YELLOW}WARNING: $ac_unchecked/$ac_total $ac_label unchecked (--skip-acceptance-criteria bypass)${NC}"
            log_gate_bypass "--skip-acceptance-criteria" "check_acceptance_criteria"
        else
            echo -e "${RED}ERROR: Cannot complete — $ac_unchecked/$ac_total $ac_label unchecked:${NC}" >&2
            # T-5181: `|| true` — the open criteria may all be non-[ ] boxes now (listed below).
            if [ "$has_agent_header" -gt 0 ]; then
                { echo "$agent_acs" | grep -E '^\s*-\s*\[ \]' || true; } | sed 's/^/  /' >&2
            else
                { echo "$ac_section" | grep -E '^\s*-\s*\[ \]' || true; } | sed 's/^/  /' >&2
            fi
            # T-5181: name each non-[ ] box that does not resolve, and why.
            if [ -n "$_am_bad" ]; then
                echo "$_am_bad" | awk -F'\t' '{printf "  %s\n      ↳ AC#%s: %s\n", $4, $2, $3}' >&2
                echo "  An accepted miss is the operator's: fw task accept-miss T-XXX --ac N --reason \"...\"" >&2
            fi
            echo "" >&2
            # T-1836 (T-1831 C-3): surface body-vs-checkbox drift hint.
            # Detect whether the task has a filled (non-template) ## Recommendation
            # block — strong signal that substantive content was written. When
            # present, prompt agent to tick boxes that correspond to completed work
            # rather than re-doing the work. CLAUDE.md §Progressive AC ticking is
            # the procedural rule; this message surfaces it at the point of refusal.
            local _rec_block _rec_filled=false
            # T-3148: anchored, LAST-WINS extraction — the template ships a
            # stub here and real content is appended after it (T-3144).
            _rec_block=$(extract_recommendation_block "$TASK_FILE")
            if [ -n "$_rec_block" ] && echo "$_rec_block" | grep -qE '^\*\*(Recommendation|Rationale|Evidence)(:\*\*|\*\*:)'; then
                _rec_filled=true
            fi
            if [ "$_rec_filled" = true ]; then
                echo -e "${YELLOW}Hint:${NC} task body has a filled \`## Recommendation\` block — AC content likely present." >&2
                echo "  Tick the [x] boxes for each AC whose work is in place." >&2
                echo "  Re-doing the work is not the answer; this is the body-vs-checkbox drift class." >&2
                echo "  See CLAUDE.md §Verification Before Completion → Progressive AC ticking (T-1831 C-4)." >&2
                echo "" >&2
            else
                echo -e "${YELLOW}Hint:${NC} if you wrote AC content in the body but didn't tick boxes, see" >&2
                echo "  CLAUDE.md §Verification Before Completion → Progressive AC ticking (T-1831 C-4)." >&2
                echo "" >&2
            fi
            echo "Options:" >&2
            echo "  1. Check the criteria in the task file, then retry" >&2
            echo "  2. Operator only: --skip-acceptance-criteria --reason \"...\" (refused for agents, T-3586)" >&2
            # T-2624 read-value wiring: this gate IS the tl_archive edge of the
            # task-lifecycle map — point the tripping agent at the process picture.
            if [ -f "$PROJECT_ROOT/.context/designer/projects/aef-task-lifecycle/meta.json" ]; then
                echo "Map: aef-task-lifecycle node tl_archive enforces this — $(_emit_user_command "corpus explain aef-task-lifecycle")" >&2
            fi
            exit 1
        fi
    elif [ "$ac_total" -gt 0 ]; then
        # Placeholder detection: reject skeleton/template ACs
        placeholder_acs=""
        if [ "$has_agent_header" -gt 0 ]; then
            placeholder_acs=$(echo "$agent_acs" | grep -iE '^\s*-\s*\[x\]\s*\[(First|Second|Third|Fourth|Fifth) criterion\]' || true)
            [ -z "$placeholder_acs" ] && placeholder_acs=$(echo "$agent_acs" | grep -iE '^\s*-\s*\[x\]\s*\[Criterion [0-9]+\]' || true)
        else
            placeholder_acs=$(echo "$ac_section" | grep -iE '^\s*-\s*\[x\]\s*\[(First|Second|Third|Fourth|Fifth) criterion\]' || true)
            [ -z "$placeholder_acs" ] && placeholder_acs=$(echo "$ac_section" | grep -iE '^\s*-\s*\[x\]\s*\[Criterion [0-9]+\]' || true)
        fi

        if [ -n "$placeholder_acs" ]; then
            if [ "$SKIP_AC" = true ]; then
                echo -e "${YELLOW}WARNING: Skeleton/placeholder ACs detected (--skip-acceptance-criteria bypass)${NC}"
                log_gate_bypass "--skip-acceptance-criteria" "placeholder_detection"
            else
                placeholder_count=$(echo "$placeholder_acs" | wc -l)
                echo -e "${RED}ERROR: Cannot complete — $placeholder_count $ac_label are skeleton placeholders:${NC}" >&2
                # shellcheck disable=SC2001 # multi-line prefix — can't use ${//}
                echo "$placeholder_acs" | sed 's/^/  /' >&2
                echo "" >&2
                echo "Replace placeholder text with real, specific acceptance criteria." >&2
                echo "Options:" >&2
                echo "  1. Edit the task file with real ACs, then retry" >&2
                echo "  2. Use --skip-acceptance-criteria to bypass (logged)" >&2
                exit 1
            fi
        elif [ "$ac_missed" -gt 0 ]; then
            # T-5181: resolved, never met — say so every time.
            echo -e "${YELLOW}Acceptance criteria: $ac_checked/$ac_total met, closed with $ac_missed accepted miss(es):${NC}"
            echo "$ACCEPTED_MISSES" | awk -F'\t' '{printf "  %s  AC#%s %s\n      reason: %s\n", $3, $2, $4, $5}'
        else
            echo -e "${GREEN}Acceptance criteria: $ac_checked/$ac_total checked ✓${NC}"
        fi
    fi

    # Report human AC status if split mode (T-193)
    if [ "$has_agent_header" -gt 0 ] && [ "$HUMAN_AC_TOTAL" -gt 0 ]; then
        local human_ac_unchecked=$((HUMAN_AC_TOTAL - HUMAN_AC_CHECKED))
        if [ "$human_ac_unchecked" -gt 0 ]; then
            echo -e "${YELLOW}Human: $HUMAN_AC_CHECKED/$HUMAN_AC_TOTAL checked (not blocking)${NC}"
            PARTIAL_COMPLETE=true
        else
            echo -e "${GREEN}Human: $HUMAN_AC_CHECKED/$HUMAN_AC_TOTAL checked ✓${NC}"
        fi
    fi
}

# Recommendation Gate (T-679 / T-1529 / T-1572 F6)
# Fires when ANY needs-human signal is true:
#   1. PARTIAL_COMPLETE=true (Human ACs remain — original T-679 trigger)
#   2. Frontmatter `human_signoff: required`
#   3. Frontmatter `risk: high` or `risk: medium`
#   4. Prior `## Reviewer Verdict` block declares `Needs Human: yes`
# This aligns the artefact gate with the reviewer's classification
# (lib/reviewer/static_scan.py:668). T-1565 audit F6: a task with
# `human_signoff: required` and no Human ACs in body could complete silently
# with no Recommendation written — the reviewer flagged it; the gate didn't.
# OBS-031: 19/22 awaiting-review tasks were blank because T-679 was advisory only.
# L-293: uses H2+ terminator to avoid false-positives from appended Updates entries.
check_recommendation_for_review() {
    # T-1572 F6: compute unified needs_human flag (PARTIAL_COMPLETE OR
    # frontmatter signals OR prior reviewer verdict).
    local needs_human="false"
    if [ "${PARTIAL_COMPLETE:-false}" = true ]; then
        needs_human="true"
    else
        needs_human=$(python3 - "$TASK_FILE" <<'PYNH' 2>/dev/null || echo false
import sys, re
try:
    text = open(sys.argv[1]).read()
except OSError:
    print("false"); sys.exit(0)
fm_m = re.match(r"^---\s*\n(.*?)\n---", text, re.DOTALL)
fm = fm_m.group(1) if fm_m else ""
if re.search(r"^human_signoff:\s*[\"']?required\b", fm, re.MULTILINE):
    print("true"); sys.exit(0)
if re.search(r"^risk:\s*[\"']?(high|medium)\b", fm, re.MULTILINE | re.IGNORECASE):
    print("true"); sys.exit(0)
v_m = re.search(r"^## Reviewer Verdict \(v[0-9.]+\)[^\n]*\n(.*?)(?=^#{2,} |\Z)",
                text, re.MULTILINE | re.DOTALL)
if v_m and re.search(r"^- \*\*Needs Human:\*\*\s*yes\b",
                     v_m.group(1), re.MULTILINE | re.IGNORECASE):
    print("true"); sys.exit(0)
print("false")
PYNH
)
    fi
    [ "$needs_human" = "true" ] || return 0

    local rec_state
    rec_state=$(python3 - "$TASK_FILE" <<'PYREC' 2>/dev/null || echo "error"
import sys, re
try:
    text = open(sys.argv[1]).read()
except OSError:
    print("error"); sys.exit(0)
m = re.search(r'^## Recommendation\s*$(.*?)(?=^#{2,} |\Z)', text, re.MULTILINE | re.DOTALL)
if not m:
    print("missing"); sys.exit(0)
body = re.sub(r'<!--.*?-->', '', m.group(1), flags=re.DOTALL)
if re.search(r'^\s*[-*]?\s*\*\*Recommendation:\*\*\s*\S', body, re.MULTILINE):
    print("ok")
else:
    print("empty")
PYREC
)

    case "$rec_state" in
        ok)
            echo -e "${GREEN}Recommendation: substantive ✓${NC}"
            return 0 ;;
        error)
            return 0 ;;
        missing|empty)
            if [ "$SKIP_RECOMMENDATION" = true ]; then
                echo -e "${YELLOW}WARNING: Recommendation $rec_state (--skip-recommendation bypass)${NC}"
                log_gate_bypass "--skip-recommendation" "check_recommendation_for_review"
                return 0
            fi
            # T-2421 (T-2419 GO, sibling of T-2204): unified env-var bypass
            # FW_ALLOW_EMPTY_RECOMMENDATION=1 per T-1890 producer/consumer parity.
            if [ "${FW_ALLOW_EMPTY_RECOMMENDATION:-}" = "1" ]; then
                echo -e "${YELLOW}WARNING: Recommendation $rec_state (FW_ALLOW_EMPTY_RECOMMENDATION=1 bypass)${NC}"
                log_gate_bypass "FW_ALLOW_EMPTY_RECOMMENDATION" "check_recommendation_for_review"
                return 0
            fi
            echo -e "${RED}ERROR: Cannot complete — task needs human review but ## Recommendation is $rec_state.${NC}" >&2
            echo "" >&2
            echo "T-679 (CLAUDE.md): never present a blank decision to the human." >&2
            echo "Reviewers will see /review/$(basename "$TASK_FILE" .md | grep -oE '^T-[0-9]+') with no agent advisory." >&2
            echo "" >&2
            echo "Add a ## Recommendation block to $TASK_FILE with:" >&2
            echo "  **Recommendation:** GO / NO-GO / DEFER" >&2
            echo "  **Rationale:** <why — cite evidence>" >&2
            echo "  **Evidence:** <bullets — file paths, test results, metrics>" >&2
            echo "" >&2
            echo "Options:" >&2
            echo "  1. Add the Recommendation block, then retry" >&2
            echo "  2. Operator only: --skip-recommendation --reason \"...\" (refused for agents, T-3586)" >&2
            echo "  3. Bypass via env var (logged Tier 2, T-1890 parity):" >&2
            echo "       cd $(_fw_quote_word "$PROJECT_ROOT") && FW_ALLOW_EMPTY_RECOMMENDATION=1 $(_fw_cmd) task update T-XXX --status work-completed" >&2
            exit 1
            ;;
    esac
}

# Review-link Gate (T-4624, G-123): on the partial-complete transition the operator
# is about to be sent to /review/<id>. Refuse BEFORE the flip when Human Steps or the
# Recommendation hand them a shell expression or bare route instead of a literal URL.
# emit_review runs the same check later, but after the flip and with its exit ignored.
# Bypass: FW_ALLOW_REVIEW_LINK_HOMEWORK=1 (the validator logs it Tier-2).
check_review_links_for_partial() {
    [ "${PARTIAL_COMPLETE:-false}" = true ] || return 0
    local validator="$FRAMEWORK_ROOT/lib/review_link_validator.py"
    [ -f "$validator" ] || return 0
    local base_url
    base_url=$(cat "$PROJECT_ROOT/.context/working/watchtower.url" 2>/dev/null || true)
    [ -n "$base_url" ] || base_url="http://localhost:3000"
    if ! python3 "$validator" "$TASK_FILE" "$base_url" --enforce --links-only; then
        echo -e "${RED}ERROR: Cannot reach partial-complete — review links are not literal full URLs (T-4624).${NC}" >&2
        echo "Fix the findings above in $TASK_FILE, then retry." >&2
        exit 1
    fi
}

# T-679: Auto-emit review on partial-complete transition
# Called after work-completed transition when human ACs remain.
# Also available standalone: fw task review T-XXX
auto_emit_review_if_partial() {
    if [ "${PARTIAL_COMPLETE:-false}" = true ]; then
        echo ""
        echo -e "${BOLD}Present this to the human for review:${NC}"
        if [ -f "$FRAMEWORK_ROOT/lib/review.sh" ]; then
            source "$FRAMEWORK_ROOT/lib/review.sh"
            emit_review "$TASK_ID" "$TASK_FILE"
        else
            echo "  $(_emit_user_command "task review $TASK_ID")"
        fi
    fi
}

# RCA Gate (T-1550, structural remediation for G-019)
# Fires on --status work-completed for bug-class tasks. Requires non-empty
# `## RCA` body content so root cause is captured at the source, not lost.
# Bug-class = workflow_type ∉ {inception, specification, design} AND
#             (tags match bug|bugfix|hotfix|rca|incident OR title matches
#              fix|bug|rca|broken|crash|error|regression|fail|hotfix).
# Origin: T-1549 spike showed 99% (315/317) of bug-class tasks lacked RCA —
# template + gate gap, not behavior. CLAUDE.md §"Post-Fix Root Cause Escalation"
# previously advisory only.
check_rca_for_bugfix() {
    [ "$NEW_STATUS" = "work-completed" ] || return 0

    local task_title task_type task_tags is_bug
    # T-3301: '|| true' on each — a missing frontmatter key makes grep exit 1,
    # and under set -euo pipefail that killed the whole close mid-flight
    # (observed: tags-less task file died right after the AC-count print).
    task_title=$(grep '^name:' "$TASK_FILE" | head -1 | sed 's/name:[[:space:]]*//' | tr -d '"' || true)
    task_type=$(grep '^workflow_type:' "$TASK_FILE" | head -1 | sed 's/workflow_type:[[:space:]]*//' | tr -d '"' | tr -d "'" || true)
    task_tags=$(grep '^tags:' "$TASK_FILE" | head -1 | sed 's/tags:[[:space:]]*//' || true)

    # Non-bug workflow types never gate on RCA, regardless of title keywords.
    # Only declared types (status-transitions.yaml) belong here (T-5634); the
    # "feature request" / "fix request" wording is handled by the tag rule and
    # title stripping below (T-2132). Pinned by tests/unit/t5634_rca_exempt_types.bats.
    case "$task_type" in
        inception|specification|design|decommission) return 0 ;;
    esac

    # Explicit feature/request tags also suppress bug-class (T-2132).
    if echo "$task_tags" | grep -qiE '\b(feature|request|enhancement)\b'; then
        return 0
    fi

    # Strip request/ask/proposal/feature contexts before keyword classification
    # so "fix request", "feature request", etc. don't trip the "fix" substring
    # match (T-2132). Order matters: longer phrases first.
    local title_for_classify
    title_for_classify=$(echo "$task_title" | sed -E 's/\b(upstream )?(fix request|request to fix|ask to fix|fix proposal|proposal to fix|feature request|enhancement request|feature[^.]*fix)\b//gi')

    is_bug=false
    if echo "$task_tags" | grep -qiE '\b(bug|bugfix|hotfix|rca|incident)\b'; then
        is_bug=true
    # T-4276: a keyword inside a hyphenated compound ("auth-fail display") is not
    # a defect word. \b treats '-' as a boundary, so match on explicit non-[alnum_-] edges.
    elif echo "$title_for_classify" | grep -qiE '(^|[^[:alnum:]_-])(fix|bug|rca|broken|crash|error|regression|fail|hotfix)([^[:alnum:]_-]|$)'; then
        is_bug=true
    fi
    [ "$is_bug" = true ] || return 0

    local rca_state
    rca_state=$(python3 - "$TASK_FILE" <<'PYRCA' 2>/dev/null || echo "error"
import sys, re
try:
    text = open(sys.argv[1]).read()
except OSError:
    print("error"); sys.exit(0)
m = re.search(r'^## RCA\s*$(.*?)(?=^#{2,} |\Z)', text, re.MULTILINE | re.DOTALL)
if not m:
    print("missing"); sys.exit(0)
body = re.sub(r'<!--.*?-->', '', m.group(1), flags=re.DOTALL)
real = [l for l in body.splitlines() if l.strip() and not l.strip().startswith('#')]
substantive = [l for l in real if len(l) > 30]
print("ok" if substantive else "empty")
PYRCA
)

    case "$rca_state" in
        ok)
            echo -e "${GREEN}RCA: substantive ✓${NC}"
            return 0 ;;
        error)
            return 0 ;;
        missing|empty)
            if [ "$SKIP_RCA" = true ]; then
                echo -e "${YELLOW}WARNING: RCA $rca_state (--skip-rca bypass)${NC}"
                log_gate_bypass "--skip-rca" "check_rca_for_bugfix"
                return 0
            fi
            echo -e "${RED}ERROR: Cannot complete bug-class task — ## RCA section is $rca_state.${NC}" >&2
            echo "" >&2
            echo "G-019 (CLAUDE.md): bug-fixes must capture root cause, not just the patch." >&2
            echo "T-1549 spike showed 99% of bug-class tasks shipped without RCA capture." >&2
            echo "" >&2
            echo "Add a ## RCA block to $TASK_FILE with:" >&2
            echo "  **Symptom:** what was observed" >&2
            echo "  **Root cause:** why it happened (specific structural/logical gap)" >&2
            echo "  **Why structurally allowed:** what let this go undetected" >&2
            echo "  **Prevention:** what catches the next instance (test/lint/gate/doc/learning)" >&2
            echo "" >&2
            echo "Options:" >&2
            echo "  1. Add the RCA block, then retry" >&2
            echo "  2. Operator only: --skip-rca --reason \"...\" (refused for agents, T-3586)" >&2
            exit 1
            ;;
    esac
}

# Render-surface Human-AC Gate (T-1766, P-013)
# Fires on --status work-completed for build tasks whose components or body
# references touch a render surface (web/templates, web/static, web/blueprints,
# web/shared.py, etc.). Requires at least one Human AC prefixed with
# [REVIEW] — visual/UX correctness is inherently subjective and cannot
# be settled by curl/grep alone.
#
# Origin: T-1763, T-1764, T-1765 — three render-surface bug fixes shipped
# with zero Human ACs. Each fix verified technically (HTTP code, computed
# style, regex) but no human looked at the rendered output. The user caught
# the omission and asked for RCA + structural fix.
#
# Predicate lives in lib/render_surface.sh (single source of truth for
# RENDER_SURFACE_PATTERNS). [RUBBER-STAMP] does NOT satisfy the gate —
# rubber-stamp is mechanical; render judgment is what makes Human ACs
# load-bearing here.
check_render_surface_human_ac() {
    [ "$NEW_STATUS" = "work-completed" ] || return 0

    # Library may have failed to source (defensive — should not happen in normal flow).
    if ! declare -F task_touches_render_surface >/dev/null 2>&1; then
        return 0
    fi

    local task_type
    task_type=$(grep '^workflow_type:' "$TASK_FILE" | head -1 | sed 's/workflow_type:[[:space:]]*//' | tr -d '"' | tr -d "'")
    case "$task_type" in
        inception|specification|design|decommission) return 0 ;;
    esac
    [ "$task_type" = "build" ] || [ "$task_type" = "refactor" ] || [ "$task_type" = "test" ] || return 0

    if ! task_touches_render_surface "$TASK_FILE"; then
        return 0
    fi

    # T-1901: scan ALL `### Human` blocks (not just the first). T-3288 (OBS-373):
    # tolerate heading suffixes — `### Human (Slice 1)` is a Human block; the
    # prior exact-match regex saw only the empty template stub and false-blocked
    # T-1719's close. Logic lives in lib/human_review_state.py so bats can pin it.
    local review_state
    review_state=$(python3 "$FRAMEWORK_ROOT/lib/human_review_state.py" "$TASK_FILE" 2>/dev/null || echo "error")

    # T-3579: a green verdict from an independent reviewer satisfies the gate in place of
    # an unticked [REVIEW]. No bypass flag — this is the normal path. The gate names the
    # verdict that satisfied it.
    local verdict_line
    if verdict_line=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/verdict_ledger.py" check-render "$TASK_ID" 2>/dev/null); then
        echo -e "${GREEN}Render-surface gate: satisfied by ${verdict_line} ✓${NC}"
        return 0
    fi

    case "$review_state" in
        has_review)
            echo -e "${GREEN}Render-surface gate: [REVIEW] Human AC present ✓${NC}"
            return 0 ;;
        error)
            return 0 ;;
        *)
            if [ "$SKIP_RENDER_REVIEW" = true ]; then
                echo -e "${YELLOW}WARNING: render-surface task without [REVIEW] Human AC (--skip-render-review bypass)${NC}"
                log_gate_bypass "--skip-render-review" "check_render_surface_human_ac: $SKIP_RENDER_REVIEW_REASON"
                return 0
            fi
            local matched
            # T-1900: was `... | head -3 | sed`. Under set -eo pipefail, head's
            # stdin-close after 3 lines sent SIGPIPE upstream → exit 141 →
            # set -e killed the script BEFORE printing the error below.
            # awk reads to EOF and never closes its stdin early, so no SIGPIPE.
            matched=$(render_surface_files_in "$TASK_FILE" 2>/dev/null | awk 'NR<=3 { print "    - " $0 }')
            echo -e "${RED}ERROR: Cannot complete build task — touches render surface but has no [REVIEW] Human AC.${NC}" >&2
            echo "" >&2
            echo "T-1766 (P-013): Visual/UX changes need eyes, not only tests." >&2
            echo "Origin: T-1763/T-1764/T-1765 — three render fixes shipped without any human" >&2
            echo "looking at the rendered output. Subjective judgment cannot be deferred to curl/grep." >&2
            echo "" >&2
            echo "This task touches:" >&2
            echo "$matched" >&2
            echo "" >&2
            echo "Add a [REVIEW] Human AC to $TASK_FILE describing what the human should look at," >&2
            echo "for example:" >&2
            echo "  - [ ] [REVIEW] Rendered output on /review/T-XXX looks correct (no layout break, no orphan inline code)" >&2
            echo "    **Steps:** 1. Open the URL  2. Compare with the screenshot in Evidence" >&2
            echo "    **Expected:** Element renders as inline block, no wrap, no stray punctuation" >&2
            echo "    **If not:** Note the diff and reopen for follow-up" >&2
            echo "" >&2
            echo "Options:" >&2
            echo "  1. Add the [REVIEW] Human AC, then retry" >&2
            echo "  2. Use --skip-render-review \"rationale\" to bypass (logged Tier-2, T-1766)" >&2
            exit 1 ;;
    esac
}

# Inception-decision Gate (T-1626, structural remediation for G-052)
# Fires on --status work-completed for inception tasks. Requires a
# `**Decision**: GO|NO-GO|DEFER` line in the task body — i.e. the operator
# has run `fw inception decide T-XXX <go|no-go|defer>`.
#
# Origin: G-052 (2026-04-30). T-1448 inception got silently moved active->completed
# during an unrelated heartbeat-script commit. The commit-msg inception gate is
# only a BLOCK-on-commit; it does not catch the lifecycle path that finalizes
# tasks via update-task.sh. Without this gate, an inception decision queue can
# silently empty - operator visibility into pending decisions is lost.
check_inception_decision() {
    [ "$NEW_STATUS" = "work-completed" ] || return 0

    local task_type
    task_type=$(grep '^workflow_type:' "$TASK_FILE" | head -1 | sed 's/workflow_type:[[:space:]]*//' | tr -d '"' | tr -d "'")
    [ "$task_type" = "inception" ] || return 0

    if grep -qE '^\*\*Decision\*\*:[[:space:]]*(GO|NO-GO|DEFER)\b' "$TASK_FILE"; then
        echo -e "${GREEN}Inception decision: recorded \xE2\x9C\x93${NC}"
        return 0
    fi

    if [ "$SKIP_INCEPTION_DECISION" = true ]; then
        echo -e "${YELLOW}WARNING: inception decision missing (--skip-inception-decision bypass)${NC}"
        log_gate_bypass "--skip-inception-decision" "check_inception_decision"
        return 0
    fi

    echo -e "${RED}ERROR: Cannot complete inception task - no decision recorded.${NC}" >&2
    echo "" >&2
    echo "G-052 (CLAUDE.md Inception Discipline): inception tasks must produce a" >&2
    echo "go/no-go/defer decision. Silent completion empties the operator's" >&2
    echo "decision queue and loses visibility into pending exploration outcomes." >&2
    echo "" >&2
    echo "Options:" >&2
    echo "  1. Record the decision: $(_emit_user_command "inception decide $(basename "$TASK_FILE" .md | grep -oE '^T-[0-9]+') go|no-go|defer --rationale '...'")" >&2
    echo "  2. Operator only: --skip-inception-decision --reason \"...\" (refused for agents, T-3586)" >&2
    exit 1
}

# Inception GO-scope Trace Gate (T-1984, structural prevention for G-066)
# Fires on --status work-completed for workflow_type: inception tasks that
# have a non-empty inception_decisions: frontmatter field.
# Parses each decision's ships_in: referent and validates reachability:
#   - file path        → PROJECT_ROOT/<path> must exist
#   - module.function  → symbol grepped in lib/ / agents/ / bin/
#   - path::test_func  → file exists + function in it
#   - T-XXX            → task in .tasks/completed/
#   - deferred:T-YYYY  → task in .tasks/{active,completed}/
#
# Grandfathering: if inception_decisions: is empty/missing, gate is silent.
# Bypass parity (L-399, T-1890):
#   Direct invocation:  --skip-inception-scope-trace "rationale"
#   Indirect/git-hook:  FW_SKIP_INCEPTION_SCOPE_TRACE=1
#
# Origin: T-1983 GO — closes G-066 (T-1442/T-1443 drifted 26 days after
# inception close; no gate existed for GO-scope vs shipped deliverables).
check_inception_scope_trace() {
    [ "$NEW_STATUS" = "work-completed" ] || return 0

    local task_type
    task_type=$(grep '^workflow_type:' "$TASK_FILE" | head -1 \
        | sed 's/workflow_type:[[:space:]]*//' | tr -d '"' | tr -d "'")
    [ "$task_type" = "inception" ] || return 0

    # Grandfather: if python3 unavailable, skip silently (don't block on missing toolchain)
    if ! command -v python3 >/dev/null 2>&1; then
        echo -e "${YELLOW}WARN: python3 not found — skip inception-scope-trace check${NC}"
        return 0
    fi

    # Grandfather: if lib/inception_decisions.py unavailable, skip silently
    local lib_py="$FRAMEWORK_ROOT/lib/inception_decisions.py"
    [ -f "$lib_py" ] || return 0

    # Run reachability check via Python helper
    # Returns: "OK" or one failure per line prefixed with "FAIL:"
    local py_output failures
    py_output=$(python3 - "$TASK_FILE" "$PROJECT_ROOT" "$FRAMEWORK_ROOT" <<'PYEOF'
import sys, os
# T-2734: the framework root arrives as argv[3]. It must NOT be derived from
# __file__ here: this script is read from STDIN, so __file__ is the literal
# string '<stdin>', abspath() resolves it against the CWD, and three dirname()s
# later the result was always '/'. The import then succeeded only when CWD
# happened to be the framework root — Python prepends the CWD to sys.path for a
# stdin script — and raised ModuleNotFoundError everywhere else, which is every
# consumer project (they run .agentic-framework/bin/fw from their own root).
framework_root = sys.argv[3] if len(sys.argv) > 3 else os.environ.get("FRAMEWORK_ROOT", "")
if framework_root:
    sys.path.insert(0, framework_root)
task_file = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("TASK_FILE", "")
project_root = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("PROJECT_ROOT", ".")

from pathlib import Path
from lib.inception_decisions import parse_inception_decisions, check_ships_in_reachable

try:
    content = Path(task_file).read_text()
except Exception as e:
    print(f"IOERR: {e}")
    sys.exit(0)

result = parse_inception_decisions(content)
if not result.decisions:
    print("OK_EMPTY")
    sys.exit(0)

failures = []
for dec in result.decisions:
    if not dec.ships_in:
        continue
    err = check_ships_in_reachable(dec.ships_in, dec.id, Path(project_root))
    if err:
        failures.append(f"FAIL:{err}")

if failures:
    for f in failures:
        print(f)
else:
    print("OK")
PYEOF
    2>&1) || true

    # Parse output
    if echo "$py_output" | grep -q "^IOERR:"; then
        echo -e "${YELLOW}WARN: inception-scope-trace: could not read task file — skipping${NC}"
        return 0
    fi

    if echo "$py_output" | grep -q "^OK"; then
        echo -e "${GREEN}Inception GO-scope trace: all decisions have reachable ships_in \xE2\x9C\x93${NC}"
        return 0
    fi

    # Collect failures
    failures=$(echo "$py_output" | grep "^FAIL:" | sed 's/^FAIL://')

    # Check overrides (L-399 parity — both flag and env-var accepted)
    if [ "$SKIP_INCEPTION_SCOPE_TRACE" = true ]; then
        echo -e "${YELLOW}WARNING: inception-scope-trace bypassed (--skip-inception-scope-trace)${NC}"
        log_gate_bypass "--skip-inception-scope-trace" "check_inception_scope_trace"
        return 0
    fi

    if [ "${FW_SKIP_INCEPTION_SCOPE_TRACE:-0}" = "1" ]; then
        echo -e "${YELLOW}WARNING: inception-scope-trace bypassed (FW_SKIP_INCEPTION_SCOPE_TRACE=1)${NC}"
        log_gate_bypass "FW_SKIP_INCEPTION_SCOPE_TRACE" "check_inception_scope_trace"
        return 0
    fi

    local task_id_short
    task_id_short=$(basename "$TASK_FILE" | grep -oE '^T-[0-9]+')

    # T-5512: one wording, lib/inception_decisions.py:format_block_message —
    # one paragraph under 8 lines (T-1984 Human AC#1). Failures go in as argv.
    local -a failure_args=()
    local line
    while IFS= read -r line; do
        [ -n "$line" ] && failure_args+=("$line")
    done <<< "$failures"
    local block_msg
    block_msg=$(python3 -c '
import sys
sys.path.insert(0, sys.argv[1])
from lib.inception_decisions import format_block_message
print(format_block_message(sys.argv[3:], sys.argv[2]))
' "$FRAMEWORK_ROOT" "$task_id_short" "${failure_args[@]}" 2>/dev/null) || block_msg=""
    if [ -z "$block_msg" ]; then
        # Fallback keeps the gate fail-closed and still names both bypasses.
        block_msg="INCEPTION-SCOPE-TRACE gate (T-1984, G-066): inception $task_id_short cannot close; unreachable ships_in: $(printf '%s; ' "${failure_args[@]}")
To override (Tier-2 logged, both accepted): --skip-inception-scope-trace \"rationale\" when calling fw task update directly; FW_SKIP_INCEPTION_SCOPE_TRACE=1 <command> through git commit or another wrapper."
    fi
    printf '%bERROR:%b %s\n' "$RED" "$NC" "$block_msg" >&2
    exit 1
}

# Evolution-log Gate (T-1718, structural counter to §ACD/G-062 family)
# Fires on --status work-completed for arc-tagged build tasks IF the task
# body already contains a `## Evolution` section (template opt-in: tasks
# created before T-1718 don't have the section, aren't gated). Requires
# at least one substantive (≥30 chars, comment-stripped, non-heading) line
# in the section body.
#
# Origin: T-1717 grill Q4 — "the understanding of what we need and want
# evolves with the process of materialisation." Same shape as T-1550 RCA
# gate: advisory CLAUDE.md text → structural enforcement.
check_evolution_log() {
    [ "$NEW_STATUS" = "work-completed" ] || return 0

    local task_type
    task_type=$(grep '^workflow_type:' "$TASK_FILE" | head -1 | sed 's/workflow_type:[[:space:]]*//' | tr -d '"' | tr -d "'")

    # Only build tasks
    [ "$task_type" = "build" ] || return 0

    # Source detection helper (provides task_has_arc_membership + log helpers)
    local lib_path="$FRAMEWORK_ROOT/lib/evolution_log.sh"
    [ -f "$lib_path" ] || return 0
    # shellcheck source=/dev/null
    source "$lib_path"

    # T-1879 (T-NEW-14): Only arc-member tasks — recognize both arc_id
    # (T-1849 canonical, T-1850 migrated) AND legacy arc:<slug> tag.
    # Pre-T-1879 grep on the tags line missed 162 migrated tasks.
    task_has_arc_membership "$TASK_FILE" || return 0

    # Backward-compat: if section absent, no-op
    has_evolution_section "$TASK_FILE" || return 0

    # Section exists — must be substantive
    if has_real_evolution_log "$TASK_FILE"; then
        echo -e "${GREEN}Evolution log: substantive ✓${NC}"
        return 0
    fi

    if [ "$SKIP_EVOLUTION" = true ]; then
        echo -e "${YELLOW}WARNING: Evolution log empty/template-only (--skip-evolution bypass)${NC}"
        log_gate_bypass "--skip-evolution" "check_evolution_log"
        return 0
    fi

    echo -e "${RED}ERROR: Cannot complete arc-tagged build task — ## Evolution section is empty/template-only.${NC}" >&2
    echo "" >&2
    echo "T-1718 (CLAUDE.md / T-1717 grill Q4): arc-tagged build tasks must capture how" >&2
    echo "understanding evolved during build. Spec-vs-build drift must be visible, not silent." >&2
    echo "" >&2
    echo "Add an entry to the ## Evolution section in $TASK_FILE:" >&2
    echo "" >&2
    echo "  ### YYYY-MM-DD — [topic]" >&2
    echo "  - **What changed:** [what we learned that we didn't know at filing]" >&2
    echo "  - **Plan impact:** [what in the plan no longer fits]" >&2
    echo "  - **Triggered:** [new sub-task / pivot / scope cut, with task ID]" >&2
    echo "" >&2
    echo "At least one substantive entry (≥30 chars on at least one line) is required." >&2
    echo "" >&2
    echo "Options:" >&2
    echo "  1. Add the Evolution entry, then retry" >&2
    echo "  2. Use --skip-evolution to bypass (logged Tier-2, T-1718)" >&2
    exit 1
}

# Design-conformance register gate (T-3691, structural prevention for T-3682)
# Fires on --status work-completed for build tasks whose arc_id references a design
# with a requirement register (structured YAML block with {id, text, owner_task, status}).
# Checks that any scope fence deferring a register requirement names an EXISTING owner_task.
#
# Register lives in the design doc as a fenced YAML block listing R1-R15 with owner tasks.
# If a task body mentions "deferred:R-id" or quotes the requirement text without naming
# an owner_task that exists, the gate refuses: a spec requirement cannot be left unowned.
#
# Bypass policy (T-1890 parity):
#   --skip-register-requirements "rationale"  (direct CLI, logged Tier-2)
#   FW_SKIP_REGISTER_REQUIREMENTS=1           (env-var for git hooks, logged Tier-2)
#
# Origin: T-3682 audit found 6 slices deferring the same 7 sidecar requirements with NO
# task ever assigned to build them. This gate prevents the pattern from reoccurring.
check_register_requirements() {
    [ "$NEW_STATUS" = "work-completed" ] || return 0

    local task_type
    task_type=$(grep '^workflow_type:' "$TASK_FILE" | head -1 | sed 's/workflow_type:[[:space:]]*//' | tr -d '"' | tr -d "'")

    # Only build tasks; inceptions/specs/designs are not slices
    [ "$task_type" = "build" ] || return 0

    # T-3694: one predicate (lib/design_register.py close-check), shared with
    # fw audit, fw doctor and /approvals. The T-3691 inline version resolved the
    # arc by FILENAME only, so arc-011 (parallel-execution-aef.yaml, id: arc-011)
    # was never found and the gate was inert for the very arc it was built for.
    # The module resolves by id/slug too, reads register_docs: as well as
    # design_doc:, and also refuses a closing task that still owns an unbuilt
    # row (the T-3561 shape).
    local register_entries
    register_entries=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/design_register.py" \
        close-check "$TASK_FILE" --root "$PROJECT_ROOT" 2>&1) || true

    # If any deferred requirements have no valid owner, refuse
    if [ -n "$register_entries" ]; then
        if [ "$SKIP_REGISTER_REQUIREMENTS" = true ]; then
            echo -e "${YELLOW}WARNING: Register requirements deferred without valid owners (--skip-register-requirements bypass)${NC}"
            log_gate_bypass "--skip-register-requirements" "check_register_requirements"
            return 0
        fi

        if [ "${FW_SKIP_REGISTER_REQUIREMENTS:-0}" = "1" ]; then
            echo -e "${YELLOW}WARNING: Register requirements deferred without valid owners (FW_SKIP_REGISTER_REQUIREMENTS=1 bypass)${NC}"
            log_gate_bypass "FW_SKIP_REGISTER_REQUIREMENTS" "check_register_requirements"
            return 0
        fi

        local task_id
        task_id=$(basename "$TASK_FILE" | grep -oE '^T-[0-9]+')

        echo -e "${RED}ERROR: Cannot complete — register requirements without a live owner (deferred here, or owned by this task and not built).${NC}" >&2
        echo "" >&2
        echo "T-3691 (T-3682 origin): this slice's scope fences items from the design's requirement" >&2
        echo "register, but does not name an EXISTING owner task for each. The sidecar spec had" >&2
        echo "7 deferred requirements and no owner — this gate prevents reoccurrence." >&2
        echo "" >&2
        echo "Failing requirement(s):" >&2
        while IFS= read -r line; do
            echo "  - $line" >&2
        done <<< "$register_entries"
        echo "" >&2
        echo "To resolve:" >&2
        echo "  1. For each deferred requirement, point owner_task at an ACTIVE task that will build it" >&2
        echo "  2. For a row this task owns: build it (status: built), or re-point owner_task" >&2
        echo "  3. Or remove the deferred item from this task's scope fence" >&2
        echo "" >&2
        echo "To override (Tier-2 logged):" >&2
        echo "  --skip-register-requirements \"rationale\"  (direct fw task update)" >&2
        echo "  FW_SKIP_REGISTER_REQUIREMENTS=1 <cmd>    (env-var for git hooks)" >&2
        exit 1
    fi

    return 0
}

# Self-deferral gate (T-3694 — the hole T-3691 closed through)
# A task's own result (ACs, Recommendation, Evolution, Decisions, scope fence —
# not Context/RCA/Updates, which describe other tasks) must not defer its own
# work to a task id that does not exist, is not active, or never mentions the
# closing task. T-3691 closed with "deferred to separate tasks (T-3692, T-3693)":
# T-3693 did not exist and T-3692 was an unrelated bug. A deferral the target
# does not acknowledge is a deferral to nobody.
# Predicate: lib/design_register.py self-deferral (shared with its tests).
# Bypass: --skip-self-deferral --reason "..." (operator only; refused under
# CLAUDECODE=1 without --i-am-human, logged Tier-2). No env-var form: the gate
# guards a criterion, and an env var has no reason surface (T-3586).
check_self_deferral() {
    [ "$NEW_STATUS" = "work-completed" ] || return 0
    local found
    found=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/design_register.py" \
        self-deferral "$TASK_FILE" --root "$PROJECT_ROOT" 2>&1) || true
    [ -n "$found" ] || return 0
    if [ "$SKIP_SELF_DEFERRAL" = true ]; then
        echo -e "${YELLOW}WARNING: deferral to an unowned target (--skip-self-deferral bypass)${NC}"
        log_gate_bypass "--skip-self-deferral" "check_self_deferral"
        return 0
    fi
    echo -e "${RED}ERROR: Cannot complete — this task defers its own work to a task that cannot own it.${NC}" >&2
    echo "" >&2
    echo "T-3694 (T-3691 origin): a deferral target must exist, be active, and mention this" >&2
    echo "task (so the owner knows it inherited the work)." >&2
    echo "" >&2
    while IFS= read -r line; do
        echo "  - $line" >&2
    done <<< "$found"
    echo "" >&2
    echo "To resolve:" >&2
    echo "  1. File the follow-up task (fw task create ...) and reference this task in it" >&2
    echo "  2. Or add a line naming this task to the existing target's body" >&2
    echo "  3. Or do the work here and drop the deferral" >&2
    echo "  4. If the id is another project's task, qualify it so it is not looked up here" >&2
    echo "     (T-4698): 'AEF T-0404', 'TermLink T-0404', 'framework T-0404'," >&2
    echo "     'upstream T-0404' (possessive 's ok), or '<project>#T-0404'." >&2
    echo "     An id /-chained after a qualified one ('AEF's T-1/T-2') is qualified too." >&2
    echo "" >&2
    echo "Operator override (Tier-2 logged): --skip-self-deferral --reason \"...\"" >&2
    exit 1
}

# Severe-reviewer-finding gate (T-4197, 832 OBS-454 — operator ruling 2026-10-13, 2b)
# A finding that is FAIL-level by severity AND deterministic blocks the close;
# heuristic or lower-severity findings stay advisory (the measurement pass above).
# Predicate: lib/reviewer/static_scan.py --severe-gate (exit 0 none, 5 blocking).
# Any other exit means the reviewer itself failed: the gate fails OPEN, audibly —
# a reviewer bug must not freeze every close in every project; the WARNING names it.
# FW_REVIEWER_DISABLED=1 does not reach this gate (it would be an unlogged bypass).
# Bypass: --skip-reviewer-severe "reason" or FW_SKIP_REVIEWER_SEVERE=1, logged Tier-2;
# both refused under CLAUDECODE=1 without --i-am-human (T-3586).
check_reviewer_severe() {
    [ "$NEW_STATUS" = "work-completed" ] || return 0
    local py="${FW_REVIEWER_PYTHON:-python3}"
    if ! command -v "$py" >/dev/null 2>&1 || [ ! -f "$FRAMEWORK_ROOT/lib/reviewer/static_scan.py" ]; then
        echo -e "${YELLOW}WARNING: reviewer severe-finding gate could not run (no $py or static_scan.py) — not enforced on this close (T-4197)${NC}" >&2
        return 0
    fi
    local found rc=0 _tid
    _tid=$(basename "$TASK_FILE" | grep -oE '^T-[0-9]+')
    found=$(cd "$FRAMEWORK_ROOT" && PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
        "$py" -m lib.reviewer.static_scan "$_tid" --severe-gate 2>&1) || rc=$?
    if [ "$rc" -eq 0 ]; then
        return 0
    fi
    if [ "$rc" -ne 5 ]; then
        echo -e "${YELLOW}WARNING: reviewer severe-finding gate could not run (exit $rc) — not enforced on this close (T-4197)${NC}" >&2
        printf '%s\n' "$found" | head -5 | sed 's/^/  /' >&2
        return 0
    fi
    local _env_skip=false
    [ "${FW_SKIP_REVIEWER_SEVERE:-0}" = "1" ] && _env_skip=true
    if [ "$SKIP_REVIEWER_SEVERE" = true ]; then
        echo -e "${YELLOW}WARNING: severe reviewer finding(s) waived (--skip-reviewer-severe bypass)${NC}"
        log_gate_bypass "--skip-reviewer-severe" "check_reviewer_severe"
        return 0
    fi
    if [ "$_env_skip" = true ]; then
        if [ "${CLAUDECODE:-}" = "1" ] && [ "$I_AM_HUMAN" != true ]; then
            echo -e "${RED}ERROR: FW_SKIP_REVIEWER_SEVERE=1 is refused in an agent session (CLAUDECODE=1) — T-3586, T-4197${NC}" >&2
            echo "  A severe deterministic reviewer finding is a criterion an agent does not waive." >&2
            echo "  Fix the finding, or stop and report it; the operator can override from their own terminal." >&2
            exit 1
        fi
        echo -e "${YELLOW}WARNING: severe reviewer finding(s) waived (FW_SKIP_REVIEWER_SEVERE=1 bypass)${NC}"
        log_gate_bypass "FW_SKIP_REVIEWER_SEVERE" "check_reviewer_severe"
        return 0
    fi
    echo -e "${RED}ERROR: Cannot complete — the reviewer found a severe, deterministic problem.${NC}" >&2
    echo "" >&2
    echo "T-4197 (832 OBS-454): severe + deterministic reviewer findings block work-completed." >&2
    echo "" >&2
    local _pat _loc _ev
    while IFS=$'\t' read -r _pat _loc _ev; do
        [ -n "$_pat" ] || continue
        echo "  - $_pat at $_loc" >&2
        [ -n "$_ev" ] && echo "      $_ev" >&2
    done <<< "$found"
    echo "" >&2
    echo "To resolve: fix the line named above (e.g. make the Verification command assert" >&2
    echo "something), or suppress a false positive: $(_emit_user_command "reviewer override add $_tid --pattern <id> --reason '...'")" >&2
    echo "" >&2
    echo "Operator override (Tier-2 logged, refused under CLAUDECODE=1 without --i-am-human):" >&2
    echo "  --skip-reviewer-severe \"reason\"   (direct fw task update)" >&2
    echo "  FW_SKIP_REVIEWER_SEVERE=1 <cmd>     (env-var for git hooks / wrappers)" >&2
    exit 1
}

# Vendor-sync gate (T-4791, OBS-452)
# A task whose own commits changed a vendored source (bin/fw, lib/, agents/, policy/,
# web/, tools/, .tasks/templates/, root data files) cannot close while the copy under
# .agentic-framework/ is out of sync. P-011 runs only the lines the author wrote, so a
# worker that never heard of `fw vendor self` closed green (T-3412) and only pre-push
# caught it. The verdict is `fw vendor self --check --task <id>` itself (T-4419): it
# scopes to the task's commits and names other workers' drift as in flight, not ours.
# Framework repo only: a consumer (or the vendored copy running) has no self-vendor.
# Bypass: --skip-vendor-sync "reason" or FW_SKIP_VENDOR_SYNC=1, logged Tier-2; both
# refused under CLAUDECODE=1 without --i-am-human (the fix is one command).
check_vendor_sync() {
    [ "$NEW_STATUS" = "work-completed" ] || return 0
    [ -d "$FRAMEWORK_ROOT/.agentic-framework/lib" ] || return 0
    [ "$(cd "$FRAMEWORK_ROOT" && pwd -P)" = "$(cd "$PROJECT_ROOT" && pwd -P)" ] || return 0
    [ -x "$FRAMEWORK_ROOT/bin/fw" ] || [ -f "$FRAMEWORK_ROOT/bin/fw" ] || return 0
    # Cheap pre-filter (the check costs seconds): skip when the task's commits touched
    # nothing outside paths that are never vendored. Same commit grep as --check --task.
    local _paths
    _paths=$(git -C "$FRAMEWORK_ROOT" log --format= --name-only -E \
        --grep="^(T-[0-9]+[, ]+)*${TASK_ID}([^0-9]|\$)" 2>/dev/null | sort -u \
        | grep -vE '^(\.tasks/(active|completed)/|\.context/|\.agentic-framework/|docs/|tests/)' || true)
    [ -n "$_paths" ] || return 0
    local out rc=0
    out=$(FRAMEWORK_ROOT="$FRAMEWORK_ROOT" PROJECT_ROOT="$PROJECT_ROOT" \
        bash "$FRAMEWORK_ROOT/bin/fw" vendor self --check --task "$TASK_ID" 2>&1) || rc=$?
    [ "$rc" -eq 0 ] && return 0
    if [ "$rc" -ne 1 ]; then
        echo -e "${YELLOW}WARNING: vendor-sync gate could not run (exit $rc) — not enforced on this close (T-4791)${NC}" >&2
        printf '%s\n' "$out" | tail -5 | sed 's/^/  /' >&2
        return 0
    fi
    if [ "$SKIP_VENDOR_SYNC" = true ]; then
        echo -e "${YELLOW}WARNING: vendored copy out of sync (--skip-vendor-sync bypass)${NC}"
        log_gate_bypass "--skip-vendor-sync" "check_vendor_sync"
        return 0
    fi
    if [ "${FW_SKIP_VENDOR_SYNC:-0}" = "1" ]; then
        if [ "${CLAUDECODE:-}" = "1" ] && [ "$I_AM_HUMAN" != true ]; then
            echo -e "${RED}ERROR: FW_SKIP_VENDOR_SYNC=1 is refused in an agent session (CLAUDECODE=1) — T-3586, T-4791${NC}" >&2
            echo "  The fix is one command: $(_emit_user_command "vendor self")" >&2
            exit 1
        fi
        echo -e "${YELLOW}WARNING: vendored copy out of sync (FW_SKIP_VENDOR_SYNC=1 bypass)${NC}"
        log_gate_bypass "FW_SKIP_VENDOR_SYNC" "check_vendor_sync"
        return 0
    fi
    echo -e "${RED}ERROR: Cannot complete — this task changed vendored files and .agentic-framework/ is out of sync.${NC}" >&2
    echo "" >&2
    echo "T-4791 (OBS-250, T-3236): sync BEFORE work-completed; after close no task can run it." >&2
    echo "" >&2
    printf '%s\n' "$out" | grep "would sync" | sed -e 's/\x1b\[[0-9;]*m//g' -e 's/^ */  /' >&2
    # Hint only (the verdict above is the check's): this task's files whose copy differs.
    local _p
    while IFS= read -r _p; do
        [ -f "$FRAMEWORK_ROOT/$_p" ] || continue
        case "$_p" in
            bin/fw|lib/*|agents/*|policy/*|web/*|tools/*|.tasks/templates/*) ;;
            *) [ -f "$FRAMEWORK_ROOT/.agentic-framework/$_p" ] || continue ;;
        esac
        cmp -s "$FRAMEWORK_ROOT/$_p" "$FRAMEWORK_ROOT/.agentic-framework/$_p" 2>/dev/null \
            || echo "    $_p" >&2
    done <<< "$_paths"
    echo "" >&2
    echo "To resolve:" >&2
    echo "  $(_emit_user_command "vendor self") && $(_fw_cmd) vendor self --check --task $TASK_ID" >&2
    echo "  (a new file: cd $(_fw_quote_word "$PROJECT_ROOT") && FW_VENDOR_ONLY=\"path1 path2\" $(_fw_cmd) vendor self), commit, and retry." >&2
    echo "" >&2
    echo "Operator override (Tier-2 logged, refused under CLAUDECODE=1 without --i-am-human):" >&2
    echo "  --skip-vendor-sync \"reason\"   (direct fw task update)" >&2
    echo "  FW_SKIP_VENDOR_SYNC=1 <cmd>     (env-var for git hooks / wrappers)" >&2
    exit 1
}

# Disposition-completeness gate (T-2190, T-2186 Slice 4)
# Inception tasks must dispose every declared question in the ## Open Questions
# body section. Each question gets answered / dissolved / deferred with cited
# evidence — never a bare checkbox. Refuses on under-disposed inceptions.
#
# Bypass family per T-1890 producer/consumer parity:
#   --skip-disposition-gate "rationale"  (direct CLI invocations)
#   FW_SKIP_DISPOSITION_GATE=1           (git/wrapper / env-only callers)
# Both logged Tier-2 to .context/working/.gate-bypass-log.yaml.
check_disposition_gate() {
    # T-3279 (G-102): the parsing predicate moved to lib/inception-readiness.sh so
    # the decide preflight (lib/inception.sh) and review emission (lib/review.sh)
    # run the SAME implementation — parity by construction. This function keeps
    # the enforcement-point policy: messaging, bypass contract, Tier-2 logging.
    #
    # T-3641 (ported from 055 P-001): fail CLOSED for inceptions. A library that
    # cannot load, a predicate that is undefined after sourcing, or a predicate
    # that crashed (rc>1, or rc!=0 with no report) used to read as "ready" and let
    # every inception complete unchecked. Non-inceptions are exempt by contract,
    # so they still pass when the library is unavailable.
    local _wf
    _wf=$(grep -m1 -E '^workflow_type:' "$TASK_FILE" 2>/dev/null | awk '{print $2}' | tr -d "\"'") || true
    local _ir_lib="$FRAMEWORK_ROOT/lib/inception-readiness.sh"
    if ! source "$_ir_lib" 2>/dev/null || ! command -v inception_underdisposed_questions >/dev/null 2>&1; then
        [ "$_wf" = "inception" ] || return 0
        echo -e "${RED}ERROR: Cannot complete inception — disposition gate could not load.${NC}" >&2
        echo "  $_ir_lib did not load, or did not define inception_underdisposed_questions" >&2
        echo "  (FRAMEWORK_ROOT=$FRAMEWORK_ROOT). Refusing rather than completing unchecked." >&2
        exit 1
    fi

    local underdisposed missing=0 missing_list="" _ud_rc=0
    # T-3539: rc 1 is a FINDING signal, so capture it instead of letting `set -e`
    # kill the gate. T-3641: anything else non-zero, or rc 1 with no report, is
    # a crashed predicate and must refuse — `|| true` used to swallow it.
    underdisposed=$(inception_underdisposed_questions "$TASK_FILE") || _ud_rc=$?
    if [ "$_ud_rc" -gt 1 ] || { [ "$_ud_rc" -ne 0 ] && [ -z "$underdisposed" ]; }; then
        echo -e "${RED}ERROR: Cannot complete — disposition predicate failed (rc=$_ud_rc) without a report.${NC}" >&2
        echo "  inception_underdisposed_questions from $_ir_lib crashed; refusing rather than completing unchecked." >&2
        exit 1
    fi
    if [ -n "$underdisposed" ]; then
        local q_id q_disp q_rat
        while IFS=' ' read -r q_id q_disp q_rat; do
            [ -n "$q_id" ] || continue
            missing=$((missing + 1))
            missing_list="$missing_list\n    - $q_id (${q_disp} ${q_rat})"
        done <<< "$underdisposed"
    fi

    if [ "$missing" -eq 0 ]; then
        echo -e "${GREEN}Disposition gate: all Open Questions disposed ✓${NC}"
        return 0
    fi

    if [ "$SKIP_DISPOSITION_GATE" = true ]; then
        echo -e "${YELLOW}WARNING: $missing Open Question(s) under-disposed (--skip-disposition-gate / FW_SKIP_DISPOSITION_GATE bypass)${NC}"
        log_gate_bypass "--skip-disposition-gate" "check_disposition_gate"
        return 0
    fi

    echo -e "${RED}ERROR: Cannot complete inception — $missing Open Question(s) under-disposed.${NC}" >&2
    echo "" >&2
    echo "T-2190 (T-2186 Slice 4): every IW-N question in ## Open Questions must carry" >&2
    echo "  disposition: answered|deferred|dissolved" >&2
    echo "  rationale: <evidence>" >&2
    echo "Never binary. See 050-Inceptions.md §Disposition Gate." >&2
    echo "" >&2
    echo "Missing:" >&2
    echo -e "$missing_list" >&2
    echo "" >&2
    echo "Options:" >&2
    echo "  1. Add disposition + rationale lines per missing question" >&2
    echo "  2. --skip-disposition-gate \"rationale\"  (direct, logged Tier-2)" >&2
    echo "  3. FW_SKIP_DISPOSITION_GATE=1 <command>  (env-var, logged Tier-2)" >&2
    exit 1
}

# Task-pair §ACD Gate (P-012, T-1762, structural remediation for G-066)
# Fires on --status work-completed for build tasks whose `related_tasks`
# chain references an inception with `**Recommendation:** GO` AND that
# inception has an explicit `**Decomposition (follow-up build tasks
# after GO):**` heading enumerating promised follow-ups.
#
# For each promised deliverable, checks via lib/task_pair_acd.py whether
# any task in the related_tasks chain has a title matching the
# deliverable. Refuses on missing != [].
#
# Conservative on purpose: silent on inceptions without the explicit
# Decomposition heading (single-deliverable inceptions, T-1713 itself,
# T-1715 etc.). Forward-only — historic completed builds are never
# re-checked.
#
# Origin: T-1442/T-1443 closed work-completed clean while 2/3 GO scope
# items silently dropped. T-1711 registered G-066. T-1713 inception GO'd
# the per-task gate but build was never filed (the very pattern G-066
# documents, recurring on its own deliverable). T-1762 closes the loop.
check_task_pair_acd() {
    [ "$NEW_STATUS" = "work-completed" ] || return 0

    # Load library if not already sourced
    if ! type extract_deliverables >/dev/null 2>&1; then
        # shellcheck source=/dev/null
        source "$FRAMEWORK_ROOT/lib/task_pair_acd.sh" 2>/dev/null || return 0
    fi

    local task_type
    task_type=$(grep '^workflow_type:' "$TASK_FILE" | head -1 \
        | sed 's/workflow_type:[[:space:]]*//' | tr -d '"' | tr -d "'")

    # Only build tasks gate on this. Inceptions/specs/designs are the
    # things being checked AGAINST, not checked themselves.
    [ "$task_type" = "build" ] || return 0

    local task_id
    task_id=$(basename "$TASK_FILE" | grep -oE '^T-[0-9]+')
    [ -z "$task_id" ] && return 0

    # Read related_tasks (YAML list, possibly multi-line)
    local related_ids
    related_ids=$(python3 - "$TASK_FILE" <<'PYRELATED' 2>/dev/null || true
import re, sys
with open(sys.argv[1]) as f:
    head = f.read(4000)
m = re.search(r'^related_tasks:\s*(\[[^\]]*\]|\n(?:\s+-\s+\S+\n?)+)',
              head, re.MULTILINE)
if m:
    for tid in re.findall(r'T-\d+', m.group(1)):
        print(tid)
PYRELATED
)
    [ -z "$related_ids" ] && return 0

    # Find an inception in related_tasks with GO + Decomposition heading.
    # Skip on first match — there should be at most one parent inception.
    local inception_id="" inception_file
    while IFS= read -r tid; do
        [ -z "$tid" ] && continue
        inception_file=$(find "$PROJECT_ROOT/.tasks" -maxdepth 2 \
            -name "${tid}-*.md" -type f 2>/dev/null | head -1)
        [ -z "$inception_file" ] && continue
        # Only inceptions with GO + Decomposition produce non-empty deliverables
        local deliverables
        deliverables=$(python3 "$FRAMEWORK_ROOT/lib/task_pair_acd.py" \
            extract "$inception_file" 2>/dev/null || true)
        if [ -n "$deliverables" ]; then
            inception_id="$tid"
            break
        fi
    done <<< "$related_ids"

    [ -z "$inception_id" ] && return 0

    # Run the verify pass.
    #
    # NOTE: `set -e` is in effect for this script. A plain command-substitution
    # assignment (`var=$(cmd)`) to a variable that was declared `local` on
    # a previous line is a REGULAR assignment, so set -e triggers exit on a
    # non-zero exit of `cmd` — silently bypassing the error-reporting block
    # below. Origin bug: gate fired exit-4 in production but no stderr ever
    # reached the user; observed on T-1762 itself when the gate refused its
    # own transition. Fix: capture exit code via `|| rc=$?` idiom so set -e
    # does not see a failing command.
    local verify_json="" verify_rc=0
    verify_json=$(python3 "$FRAMEWORK_ROOT/lib/task_pair_acd.py" verify \
        "$inception_id" "$task_id" "$PROJECT_ROOT" 2>/dev/null) || verify_rc=$?

    if [ "$verify_rc" -eq 0 ]; then
        echo -e "${GREEN}Task-pair §ACD: all promised deliverables shipped ✓ (P-012, vs $inception_id)${NC}"
        return 0
    fi

    if [ "$verify_rc" -ne 4 ]; then
        # 2/3/etc — gate no-op (no Recommendation, not GO)
        return 0
    fi

    # Missing detected
    if [ -n "$SCOPE_REDUCTION_ACK" ]; then
        echo -e "${YELLOW}WARNING: Task-pair §ACD: missing deliverables (--scope-reduction-acknowledged bypass)${NC}"
        log_gate_bypass "--scope-reduction-acknowledged" "check_task_pair_acd: $SCOPE_REDUCTION_ACK"
        return 0
    fi

    echo -e "${RED}ERROR: Task-pair §ACD gate (P-012): inception $inception_id promised deliverables that did not ship.${NC}" >&2
    echo "" >&2
    echo "G-066 (CLAUDE.md): substrate-vs-deliverable conflation at task-pair level." >&2
    echo "Inception's '## Recommendation' enumerates follow-up build tasks under" >&2
    echo "'**Decomposition (follow-up build tasks after GO):**' but at least one" >&2
    echo "promised item has no shipped counterpart in related_tasks chain." >&2
    echo "" >&2
    echo "Verify report:" >&2
    echo "$verify_json" | sed 's/^/  /' >&2
    echo "" >&2
    echo "Options:" >&2
    echo "  1. File the missing build task(s) and link via related_tasks, then retry" >&2
    echo "  2. Update inception Decomposition list to reflect a real scope reduction, then retry" >&2
    echo "  3. Use --scope-reduction-acknowledged \"<rationale>\" to acknowledge and bypass (logged, T-1762)" >&2
    exit 1
}

# Watchtower port-literal guard (T-2732)
#
# CLAUDE.md §Watchtower Port has banned a literal port-3000 URL in verification
# examples since T-1376 — the port is per-project (triple-file → fw config PORT →
# 3000) and a literal cannot track a per-project value. The rule was prose only:
# nothing read the ## Verification block looking for it, least of all this
# function, which executes those very lines.
#
# Measured 2026-08-02: 371 such lines across 277 tasks. On that host :3000 was a
# DIFFERENT PROJECT's Watchtower (832's), and because both projects run the same
# Flask app, the 224 lines asserting only reachability returned 200 from the wrong
# server. Task IDs collide at low numbers, so even /tasks/T-152 answered 200. The
# failure mode is a false green, which is why it reached 371 instead of 3.
#
# Predicate: a URL literal on port 3000 with NO port resolution on the same line.
# The sanctioned defensive fallback documented in CLAUDE.md —
#   WT_URL=$(bin/fw watchtower url 2>/dev/null || echo "http://localhost:3000")
# — resolves on the same line and passes. "Mentions 3000" is not the predicate;
# "reaches for 3000 without asking where it actually is" is.
#
# Deliberately fixed on 3000 rather than "the currently-resolved port": a gate
# whose verdict depends on which port happens to be live today is the same class
# of defect it exists to catch (a check asserting a property of the host at this
# moment rather than of the task).
check_verification_port_literals() {
    local cmds="$1" offenders

    [ "${FW_ALLOW_HARDCODED_PORT:-0}" = "1" ] && {
        log_gate_bypass "FW_ALLOW_HARDCODED_PORT" "check_verification_port_literals"
        return 0
    }

    # Predicate lives in lib/verification-port.sh so the regression suite runs
    # THIS expression over the real corpus rather than a re-typed copy (L-533).
    if ! declare -F find_port_literals >/dev/null 2>&1; then
        source "${FRAMEWORK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}/lib/verification-port.sh"
    fi
    offenders=$(find_port_literals "$cmds")

    [ -z "$offenders" ] && return 0

    echo -e "${RED}ERROR: Cannot complete — hard-coded Watchtower port in ## Verification:${NC}" >&2
    printf '%s\n' "$offenders" | while IFS= read -r line; do
        echo "    $line" >&2
    done
    echo "" >&2
    echo "  Port 3000 is the framework default, not this project's port. It is" >&2
    echo "  frequently ANOTHER project's Watchtower — such a line can pass while" >&2
    echo "  asserting nothing about this project (T-1376, T-2732)." >&2
    echo "" >&2
    echo "  Resolve the port instead of assuming it:" >&2
    echo "    WT_URL=\$(bin/fw watchtower url); curl -sf \"\$WT_URL/<path>\"" >&2
    echo "" >&2
    echo "  Current resolution: $("$FW_BIN" watchtower url 2>/dev/null || echo '<unresolved>')" >&2
    echo "" >&2
    echo "  Bypass: FW_ALLOW_HARDCODED_PORT=1 (logged Tier-2)" >&2
    exit 1
}

# T-2738: a pass-marker verdict on an unjudged test run is green while tests fail.
#
# This gate runs each line as `if ( eval "$cmd" ); then` under `set -euo pipefail`.
# pipefail survives into the condition, so pipelines are judged correctly — but
# `set -e` does NOT, so in a sequence (`cmd1; cmd2`) only cmd2's status is the
# verdict. Capture a pytest run into a variable and assert `grep -q "9 passed"`
# on it, and a suite printing "3 failed, 9 passed" closes GREEN.
#
# Not a ban on the capture idiom — CLAUDE.md prescribes it as the L-387 SIGPIPE
# remedy and 821 corpus lines use it soundly. The predicate is narrow by design;
# see lib/verification-verdict.sh for what it does and does not fire on.
check_verification_unjudged_test_runs() {
    local cmds="$1" offenders

    [ "${FW_ALLOW_UNJUDGED_TEST_RUN:-0}" = "1" ] && {
        log_gate_bypass "FW_ALLOW_UNJUDGED_TEST_RUN" "check_verification_unjudged_test_runs"
        return 0
    }

    # Predicate lives in lib/verification-verdict.sh so the regression suite runs
    # THIS expression over the real corpus rather than a re-typed copy (L-533).
    if ! declare -F find_unjudged_test_runs >/dev/null 2>&1; then
        source "${FRAMEWORK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}/lib/verification-verdict.sh"
    fi
    offenders=$(find_unjudged_test_runs "$cmds")

    [ -z "$offenders" ] && return 0

    echo -e "${RED}ERROR: Cannot complete — unjudged test run in ## Verification:${NC}" >&2
    printf '%s\n' "$offenders" | while IFS= read -r line; do
        echo "    $line" >&2
    done
    echo "" >&2
    echo "  The test runner's exit code is discarded by the capture, and the" >&2
    echo "  pass marker you assert instead is still printed by a partially" >&2
    echo "  failing run. A suite reporting \"3 failed, 9 passed\" satisfies" >&2
    echo "  grep -q \"9 passed\" — so the line reports success for a red suite." >&2
    echo "  Generalising the count does not help: grep -qE \"[0-9]+ passed\"" >&2
    echo "  matches the same output (T-2738)." >&2
    echo "" >&2
    echo "  Either keep the exit code as the verdict:" >&2
    echo "    python3 -m pytest <file> -q > /tmp/.out 2>&1 && grep -q \"passed\" /tmp/.out" >&2
    echo "" >&2
    echo "  or add the absence-of-failure guard the exit code used to supply:" >&2
    echo "    out=\$(python3 -m pytest <file> -q 2>&1); echo \"\$out\" | grep -q passed && ! echo \"\$out\" | grep -q failed" >&2
    echo "    out=\$(bats <file> 2>&1); echo \"\$out\" | grep -q '^ok 1 ' && ! echo \"\$out\" | grep -q '^not ok'" >&2
    echo "" >&2
    echo "  Bypass: FW_ALLOW_UNJUDGED_TEST_RUN=1 (logged Tier-2)" >&2
    exit 1
}

# T-4024: empty-verification enforcement for build/refactor/decommission tasks.
# Called only from the "heading present, 0 commands" branch. Returns 0 to allow
# (declaration or bypass), exits 1 to refuse; other workflow types fall through.
_t4024_ledger_append() {
    local source="$1" reason="$2" wf="$3"
    local ledger="$PROJECT_ROOT/.context/audits/verification-servicing.jsonl"
    mkdir -p "$(dirname "$ledger")" 2>/dev/null || true
    T4024_TASK="$TASK_ID" T4024_SRC="$source" T4024_REASON="$reason" T4024_WF="$wf" \
    T4024_LEDGER="$ledger" T4024_ROOT="$PROJECT_ROOT" T4024_FW="$FRAMEWORK_ROOT" python3 -c '
import json, os, sys, datetime
t = os.environ["T4024_TASK"]
try:
    # T-3189: commits that BELONG to the task (subject prefix); git anchors "^" per message line.
    sys.path.insert(0, os.environ["T4024_FW"])
    from lib import task_commits
    files = []
    unknown = ""
    for _, _, paths in task_commits.owned_commits(os.environ["T4024_ROOT"], t, all_refs=False, timeout=30):
        for l in paths:
            if l not in files:
                files.append(l)
except Exception as e:
    files, unknown = [], "%s: %s" % (type(e).__name__, e)
row = {"task": t, "source": os.environ["T4024_SRC"], "reason": os.environ["T4024_REASON"],
       "workflow_type": os.environ["T4024_WF"], "files": files[:200],
       "ts": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "state": "open"}
if unknown:
    row["files_unknown"] = unknown[:300]  # T-5892: git could not say; not the same as no files
with open(os.environ["T4024_LEDGER"], "a") as f:
    f.write(json.dumps(row) + "\n")
' 2>/dev/null || echo -e "  ${YELLOW}WARNING: could not append to verification-servicing.jsonl (close continues).${NC}"
}

_t4024_enforce_empty_verification() {
    local wf reason
    wf=$(grep -m1 '^workflow_type:' "$TASK_FILE" | sed 's/workflow_type:[[:space:]]*//' | tr -d '"' | tr -d "'" || true)
    case "$wf" in build|refactor|decommission) ;; *) return 0 ;; esac
    # Raw section (comments kept): heading to next heading.
    reason=$(awk '/^## Verification/{f=1;next} f&&/^## /{exit} f{print}' "$TASK_FILE" \
        | sed -nE 's/^#[[:space:]]*[Vv]erification:[[:space:]]*[Nn]one[[:space:]]*(—|-{1,2})[[:space:]]*([^[:space:]].*)$/\2/p' | head -1 || true)
    # The template hint shows the line with a <placeholder>; copying it verbatim
    # declares nothing, so a reason that is still the placeholder does not count.
    case "$reason" in "<"*">") reason="" ;; esac
    if [ -n "$reason" ]; then
        echo -e "  ${YELLOW}Verification: declared none — \"$reason\" (serviced: queued in .context/audits/verification-servicing.jsonl).${NC}"
        _t4024_ledger_append declaration "$reason" "$wf"
        return 0
    fi
    if [ "${FW_ALLOW_EMPTY_VERIFICATION:-0}" = "1" ]; then
        log_gate_bypass "FW_ALLOW_EMPTY_VERIFICATION" \
            "empty ## Verification block on $wf task" 2>/dev/null || true
        _t4024_ledger_append bypass bypass "$wf"
        return 0
    fi
    echo "" >&2
    echo -e "${RED}BLOCKED: ## Verification yields 0 commands on a $wf task (T-4024).${NC}" >&2
    echo "" >&2
    echo "  The block holds only comments, so closing would verify nothing." >&2
    echo "  Either:" >&2
    echo "    1. Add a real command to ## Verification, or" >&2
    echo "    2. If nothing can be run, add this line inside the block:" >&2
    echo "         # verification: none — <why nothing can be run>" >&2
    echo "       Every declaration is serviced: it enters a review queue where it gets" >&2
    echo "       a check added, other evidence, or an explicit accept" >&2
    echo "       (docs/reports/T-4024-servicing-loop.md)." >&2
    echo "" >&2
    echo "  Bypass: FW_ALLOW_EMPTY_VERIFICATION=1 (logged Tier-2)" >&2
    exit 1
}

# Verification Gate (P-011)
# Runs shell commands from ## Verification section before allowing work-completed.
run_verification_commands() {
    local verify_cmds verify_total verify_pass verify_fail verify_failures
    local cmd display_cmd exit_code

    # T-2921: extraction lives in lib/verification-port.sh so this gate and
    # `fw verify-queue` cannot drift — same argument as find_port_literals two
    # functions up (L-533: run THIS expression, not a re-typed copy). The copy
    # that used to live here stripped `<!-- ... -->` over the whole block with a
    # DOTALL regex, which corrupted any command carrying those delimiters as
    # argument text and — worse — silently deleted every command between a
    # mid-line `<!--` and the next `-->` below it, shrinking the population the
    # gate then reported N/N green over. See the extractor's own comment.
    if ! declare -F extract_verification_block >/dev/null 2>&1; then
        source "${FRAMEWORK_ROOT:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}/lib/verification-port.sh"
    fi
    # T-3232 (arc-012 review C3): capture the extractor's STATUS, not just its
    # output. `|| extract_rc=$?` rather than a bare assignment because this file
    # runs `set -euo pipefail` — an unguarded rc=2 would abort the script here
    # with no message, which is a different silent failure, not a fix.
    local extract_rc=0
    verify_cmds=$(extract_verification_block "$TASK_FILE") || extract_rc=$?

    # rc=2 means the extractor could not READ the block. That is NOT the same as
    # the task not having one, and until T-3232 both produced empty output and
    # exit 0 — so the gate below returned green having run nothing. Refuse.
    #
    # This deliberately does NOT re-check whether the file contains a
    # `## Verification` heading. A guard that reimplements the code it guards
    # cannot detect that code being fixed or re-broken (the G-072 class peer
    # 577-CashWeb raised). The exit code is the entire contract.
    if [ "$extract_rc" -eq 2 ]; then
        if [ "${FW_ALLOW_UNEXTRACTABLE_VERIFICATION:-0}" = "1" ]; then
            log_gate_bypass "FW_ALLOW_UNEXTRACTABLE_VERIFICATION" \
                "verification block could not be extracted from $TASK_FILE" 2>/dev/null || true
        else
            echo "" >&2
            echo -e "${RED}BLOCKED: the ## Verification block could not be extracted.${NC}" >&2
            echo "" >&2
            echo "  File: $TASK_FILE" >&2
            echo "" >&2
            echo "  The extractor failed — it did not report an ABSENT section, it reported" >&2
            echo "  that it could not read the section that is there. Completing now would" >&2
            echo "  run zero verification commands and print a pass (T-3232, arc-012 C3)." >&2
            echo "" >&2
            echo "  Most likely cause: a byte in the block is not valid UTF-8, so" >&2
            echo "  lib/comment_strip.py cannot decode it. Find it with:" >&2
            echo "    python3 -c \"import sys;d=open('$TASK_FILE','rb').read();d.decode('utf-8')\"" >&2
            echo "" >&2
            echo "  Bypass: FW_ALLOW_UNEXTRACTABLE_VERIFICATION=1 (logged Tier-2)" >&2
            exit 1
        fi
    fi

    # T-3546 / OBS-565: SAY the zero. This used to be a bare `return 0`, so a
    # close that verified nothing printed exactly what a close with nothing to
    # verify printed — nothing — and the two are the same text.
    #
    # Measured on T-3545: a splice put its `## Verification` heading mid-sentence
    # inside the Human-AC template comment (whose own text contains the phrase
    # "added to ## Verification"), so no heading existed at line start, the
    # extractor returned empty, and the task closed with `6/6 checked ✓` and no
    # gate section at all. T-3544 eleven minutes earlier printed
    # `Verification: 18/18 passed ✓`. One absent line was the whole difference,
    # and nobody notices an absence. Worse, `work-completed → started-work` is
    # not a valid transition, so that task can never have the gate run on it.
    #
    # REPORTING, NOT GUARDING — the distinction is load-bearing. An empty block
    # is legitimate: CLAUDE.md documents tasks without `## Verification` as
    # backward-compatible, and refusing here would break every one of them. The
    # rc=2 leg above already refuses when the block cannot be READ (T-3232).
    # The heading probe below therefore only chooses WORDING; it never gates,
    # never refuses, and never touches the exit code. That keeps intact the
    # deliberate decision at the rc=2 branch not to re-derive the heading — a
    # guard that reimplements the code it guards cannot detect that code being
    # fixed or re-broken (the G-072 class 577-CashWeb raised).
    #
    # T-4024 (option D, operator 2026-10-10): the "REPORTING, NOT GUARDING"
    # decision above held for the three-way wording, but not for the first
    # branch on work that ships code. 238 build/refactor/decommission tasks
    # closed on a present-but-empty block (template comments only), and the rate
    # stayed flat after the T-3546 warning shipped — a warning nobody must answer
    # is not a control. So that ONE case (heading at line start, 0 commands,
    # workflow_type build|refactor|decommission) now refuses, unless the block
    # carries `# verification: none — <reason>` (allowed, and queued for
    # servicing in .context/audits/verification-servicing.jsonl) or the Tier-2
    # bypass FW_ALLOW_EMPTY_VERIFICATION=1. Every other shape stays report-only.
    # See docs/reports/T-4024-servicing-loop.md.
    if [ -z "$verify_cmds" ]; then
        echo ""
        echo -e "${CYAN}=== Verification Gate (P-011) ===${NC}"
        if grep -q '^## Verification' "$TASK_FILE" 2>/dev/null; then
            echo -e "  ${YELLOW}Verification: 0 commands — the section is present but yielded none.${NC}"
            echo "  Nothing was verified. Most likely the block holds only comments."
            # T-4681: T-4024 is an authoring gate for the first close. At
            # finalization (partial-complete re-run, T-4653) the task already
            # passed or was grandfathered past it; refusing here leaves the task
            # un-archivable. Red commands still refuse below; empty only notes.
            if [ "${_T4681_FINALIZING:-0}" = "1" ]; then
                echo "  Finalization: empty block not refused (T-4024 applies at the first close, T-4681)."
            else
                _t4024_enforce_empty_verification
            fi
        elif grep -q '## Verification' "$TASK_FILE" 2>/dev/null; then
            # T-3545's exact shape, and the reason this branch exists: the file
            # visibly contains '## Verification', so telling the reader there is
            # "no section" sends them looking for something they can already see.
            # The heading is simply not at the start of a line — spliced into the
            # Human-AC template comment, whose own text carries that phrase.
            echo -e "  ${YELLOW}Verification: 0 commands — '## Verification' appears in this file but NOT at the start of a line.${NC}"
            echo "  Nothing was verified. The heading is embedded in another line, so the"
            echo "  extractor never saw a section (T-3545: spliced into the Human-AC"
            echo "  template comment, which itself contains that phrase)."
            echo "  Localise it with: grep -n '## Verification' $TASK_FILE"
        else
            echo -e "  ${YELLOW}Verification: skipped — no '## Verification' section in this task.${NC}"
            echo "  Nothing was verified. That is allowed and may be correct; it is printed"
            echo "  so an unverified close cannot look identical to a verified one."
        fi
        echo "  Note: work-completed → started-work is not a valid transition, so this"
        echo "  gate cannot be re-run on this task once it closes."
        return 0
    fi

    # T-2991: refuse an unparseable block BEFORE the read loop below evals any
    # line of it. Order is the whole point — a multi-line `python3 -c "` block's
    # Python body is eval'd as bash by that loop, which is how 56MB of
    # ImageMagick PostScript reached this repo's root (T-2990). Checking after
    # the loop would report the same finding and prevent nothing.
    if ! check_verification_parseable "$verify_cmds"; then
        exit 1
    fi
    if [ "${FW_ALLOW_UNPARSEABLE_VERIFICATION:-0}" = "1" ]; then
        log_gate_bypass "FW_ALLOW_UNPARSEABLE_VERIFICATION" "verification block has unparseable line(s)" 2>/dev/null || true
    fi
    # T-2958: a backtick outside single quotes parses fine and is substituted by
    # the eval below — "``" collapses to "" and the line passes emptily.
    if ! check_verification_backticks "$verify_cmds"; then
        exit 1
    fi
    if [ "${FW_ALLOW_BACKTICK_VERIFICATION:-0}" = "1" ] && [ -n "$(find_unquoted_backtick_lines "$verify_cmds")" ]; then
        log_gate_bypass "FW_ALLOW_BACKTICK_VERIFICATION" "verification block has backtick substitution" 2>/dev/null || true
    fi

    check_verification_port_literals "$verify_cmds"
    check_verification_unjudged_test_runs "$verify_cmds"

    verify_total=$(echo "$verify_cmds" | wc -l)
    verify_pass=0
    verify_fail=0
    verify_failures=""

    echo ""
    echo -e "${CYAN}=== Verification Gate (P-011) ===${NC}"
    echo "Running $verify_total verification command(s)..."
    echo ""

    # T-4846: verification lines run bats, pytest and mktemp under a TMPDIR this
    # gate owns, removed after the loop. A line killed mid-run (bats SIGKILLed by
    # a worker's time limit) used to leave bats-run-* in the shared /tmp (2.6 GB on
    # 2026-10-27); now it stays in aef-verify-<pid>-*, which the next gate run or
    # `fw test` sweeps once this pid is gone.
    local _verify_tmp="" _verify_tmp_env=""
    if [ -f "$FRAMEWORK_ROOT/lib/tmp-hygiene.sh" ]; then
        # shellcheck source=/dev/null
        source "$FRAMEWORK_ROOT/lib/tmp-hygiene.sh"
        fw_tmp_sweep >/dev/null 2>&1 || true
        _verify_tmp=$(fw_tmp_own_dir verify 2>/dev/null) || _verify_tmp=""
        [ -n "$_verify_tmp" ] && _verify_tmp_env="export TMPDIR=$(printf '%q' "$_verify_tmp") BATS_TMPDIR=$(printf '%q' "$_verify_tmp");"
    fi

    while IFS= read -r cmd; do
        cmd=$(echo "$cmd" | sed 's/^[[:space:]]*//' | sed 's/[[:space:]]*$//')
        [ -z "$cmd" ] && continue

        display_cmd="$cmd"
        if [ ${#display_cmd} -gt 80 ]; then
            display_cmd="${display_cmd:0:77}..."
        fi

        # Run in subshell with framework path derivatives unset so child
        # processes re-derive TASKS_DIR/CONTEXT_DIR from their own PROJECT_ROOT.
        # Prevents bats tests from inheriting the parent's stale TASKS_DIR (T-739).
        # T-1317: cd to PROJECT_ROOT first so relative paths in verification
        # commands resolve consistently regardless of caller CWD (Watchtower
        # launches from FRAMEWORK_ROOT, CLI from PROJECT_ROOT).
        # T-1493: close inherited keylock FDs in the subshell so daemons
        # spawned by the verification command (.NET VBCSCompiler, gradle,
        # etc.) cannot inherit the lock FD and block future fw task ops.
        # T-3219: `< /dev/null` is load-bearing, not tidiness. This loop is fed
        # by `done <<< "$verify_cmds"`, so the command list IS the loop's stdin.
        # Without this redirect a verification command that reads stdin — `cat`,
        # `read`, an interactive tool, a `while read` — consumes the REMAINING
        # verification lines, which then never run. The gate counted them before
        # the loop, so it reports e.g. "2/4 passed" and, because nothing failed,
        # calls it green. Measured on the real gate before the fix:
        #     Running 4 verification command(s)...
        #       PASS: echo one
        #       PASS: cat > /dev/null
        #     Verification: 2/4 passed ✓        <- exit 0, task completed
        # A false green in the gate whose whole purpose is preventing false
        # greens. Reported independently by 832-Workflow-designer and confirmed
        # in a vendored copy by 577-CashWeb-integration (their G-072).
        local _close_locks_cmd
        _close_locks_cmd=$(type keylock_subshell_close_cmd >/dev/null 2>&1 && keylock_subshell_close_cmd || true)
        if (unset TASKS_DIR CONTEXT_DIR _FW_PATHS_LOADED; eval "$_close_locks_cmd"; eval "$_verify_tmp_env"; cd "$PROJECT_ROOT" && eval "$cmd") > /tmp/verify-$$.out 2>&1 < /dev/null; then
            echo -e "  ${GREEN}PASS${NC}: $display_cmd"
            verify_pass=$((verify_pass + 1))
        else
            exit_code=$?
            echo -e "  ${RED}FAIL${NC}: $display_cmd (exit $exit_code)"
            head -5 /tmp/verify-$$.out 2>/dev/null | sed 's/^/    /'
            verify_fail=$((verify_fail + 1))
            verify_failures="${verify_failures}\n  - $display_cmd (exit $exit_code)"
        fi
        rm -f /tmp/verify-$$.out
    done <<< "$verify_cmds"
    [ -n "$_verify_tmp" ] && rm -rf -- "$_verify_tmp"

    echo ""

    # T-3219: RECONCILE THE COUNT BEFORE JUDGING IT.
    #
    # The verdict below asks only "did anything fail?". That is green whenever
    # verify_fail is 0 — including when the loop never reached most of the
    # block. The fraction was already printed on the success line, and nothing
    # compared its two halves: a denominator is evidence only if something
    # compares it to the numerator.
    #
    # DELIBERATELY NOT BYPASSABLE BY --skip-verification. That flag means "I
    # have seen these failures and I accept them". An unreconciled count is not
    # a failure anyone can accept — it is the runner reporting that it does not
    # know what it ran. Those are different speech acts and one flag must not
    # cover both. If this fires, the block did not execute as written and the
    # right response is to fix the block, not to wave it through.
    #
    # Cannot false-positive on blank or comment lines: extract_verification_block
    # already strips `^\s*$`, `^\s*#` and fences, so every counted line is a
    # command the loop is expected to run.
    if [ "$((verify_pass + verify_fail))" -ne "$verify_total" ]; then
        echo -e "${RED}ERROR: Cannot complete — verification count does not reconcile.${NC}" >&2
        echo -e "  ran $((verify_pass + verify_fail)) of $verify_total command(s): ${verify_pass} passed, ${verify_fail} failed." >&2
        echo -e "  $(( verify_total - verify_pass - verify_fail )) command(s) never ran, so this block was NOT verified." >&2
        echo -e "" >&2
        echo -e "  Most likely cause: a command in the block reads stdin and consumed the" >&2
        echo -e "  remaining lines. Redirect it — e.g. 'somecmd < /dev/null' — or remove it." >&2
        echo -e "  --skip-verification does NOT bypass this: it accepts failures, and an" >&2
        echo -e "  unreconciled count is not a failure, it is an unknown." >&2
        # `exit`, not `return` — and NOT because a return would be discarded.
        # Measured (T-3220): a `return 1` here blocks exactly as hard today.
        # The call site is a bare statement and `set -euo pipefail` is live at
        # line 14, so errexit aborts the script on a non-zero return.
        #
        # `exit` is chosen because that teeth-giving `set -e` is 1700 lines away
        # and invisible from here. Wrap the call in `if`/`||`/`&&`, or drop the
        # `-e`, and every `return`-based guard in this function silently becomes
        # a no-op with no diff to any guard. `exit` survives all of that. The two
        # sibling failure paths (the malformed-block guard above, the
        # "N verifications failed" path below) both `exit 1` — this matches them.
        #
        # An earlier revision of this comment claimed the caller discarded a
        # non-zero return. It did not, and the caller it named did not exist.
        # `tests/unit/t3220_verification_gate_exits.bats` pins the choice so the
        # reason cannot drift from the mechanism again.
        exit 1
    fi

    if [ "$verify_fail" -gt 0 ]; then
        if [ "$SKIP_VERIFICATION" = true ]; then
            echo -e "${YELLOW}WARNING: $verify_fail/$verify_total verification(s) failed (--skip-verification bypass)${NC}"
            log_gate_bypass "--skip-verification" "run_verification_commands"
        else
            echo -e "${RED}ERROR: Cannot complete — $verify_fail/$verify_total verification(s) failed:${NC}" >&2
            echo -e "$verify_failures" >&2
            echo "" >&2
            echo "Options:" >&2
            echo "  1. Fix the issues and retry" >&2
            echo "  2. Update ## Verification commands if they are wrong" >&2
            echo "  3. Operator only: --skip-verification --reason \"...\" (refused for agents, T-3586)" >&2
            exit 1
        fi
    else
        echo -e "${GREEN}Verification: $verify_pass/$verify_total passed ✓${NC}"
    fi
}

# Check for help before positional args
case "${1:-}" in
    -h|--help) set -- "--help" ;; # normalize
esac

# Parse arguments
TASK_ID=""
NEW_STATUS=""
NEW_OWNER=""
NEW_TAGS=""
ADD_TAGS=""
ADD_RELATED=""   # T-4192: --related T-YYY[,..] appends to related_tasks:
ADD_UNLOCKS=""   # T-4192: --unlocks T-AAA:decision-id[,..] appends to unlocks_inception_decision:
WRITE_SET_OP=""  # T-5889: set | clear — the write_set: field
WRITE_SET=""
NEW_HORIZON=""
NEW_TYPE=""
REASON=""
FORCE=false
SKIP_SOVEREIGNTY=false
SKIP_AC=false
SKIP_VERIFICATION=false
SKIP_HUMAN_OWNERSHIP=false
SKIP_RECOMMENDATION=false
SKIP_RCA=false
SKIP_EVOLUTION=false
# T-3691: register-requirements gate (--skip-register-requirements / FW_SKIP_REGISTER_REQUIREMENTS=1)
SKIP_REGISTER_REQUIREMENTS=false
if [ "${FW_SKIP_REGISTER_REQUIREMENTS:-0}" = "1" ]; then
    SKIP_REGISTER_REQUIREMENTS=true
fi
SKIP_SELF_DEFERRAL=false  # T-3694: flag only, no env-var form
# T-4197: severe-reviewer-finding gate (--skip-reviewer-severe "reason" / FW_SKIP_REVIEWER_SEVERE=1)
SKIP_REVIEWER_SEVERE=false
# T-4791: vendor-sync close gate (--skip-vendor-sync "reason" / FW_SKIP_VENDOR_SYNC=1)
SKIP_VENDOR_SYNC=false
# T-2190: disposition-completeness gate (--skip-disposition-gate / FW_SKIP_DISPOSITION_GATE=1)
SKIP_DISPOSITION_GATE=false
if [ "${FW_SKIP_DISPOSITION_GATE:-0}" = "1" ]; then
    SKIP_DISPOSITION_GATE=true
fi
SKIP_INCEPTION_DECISION=false
SKIP_INCEPTION_SCOPE_TRACE=false
SKIP_RENDER_REVIEW=false
SKIP_RENDER_REVIEW_REASON=""
I_AM_HUMAN=false  # T-3586: operator override for agent-refused --skip-* flags
FROM_WATCHTOWER=false  # T-4969: an owner hand-over made in Watchtower's ownership field
SCOPE_REDUCTION_ACK=""  # T-1762/P-012: --scope-reduction-acknowledged "rationale"
# T-1719 A2: retrieval-happiness signal. Feeds the embeddings routing loop —
# the rating is the outcome half of "recall returned chunks → was that useful?".
HAPPINESS=""
HAPPINESS_REASON=""

while [[ $# -gt 0 ]]; do
    case $1 in
        --status|-s) NEW_STATUS="$2"; shift 2 ;;
        --owner|-o) NEW_OWNER="$2"; shift 2 ;;
        --tags) NEW_TAGS="$2"; shift 2 ;;
        --add-tag) ADD_TAGS="$2"; shift 2 ;;
        --related) ADD_RELATED="${ADD_RELATED:+$ADD_RELATED,}$2"; shift 2 ;;
        --unlocks) ADD_UNLOCKS="${ADD_UNLOCKS:+$ADD_UNLOCKS,}$2"; shift 2 ;;
        --write-set|--clear-write-set)
            if [ -n "$WRITE_SET_OP" ]; then
                echo "ERROR: give --write-set or --clear-write-set once, not both" >&2; exit 1
            fi
            if [ "$1" = "--clear-write-set" ]; then
                WRITE_SET_OP=clear; shift
            else
                [ $# -ge 2 ] || { echo "ERROR: --write-set needs a value (globs, or none)" >&2; exit 1; }
                WRITE_SET_OP=set; WRITE_SET="$2"; shift 2
            fi ;;
        --horizon) NEW_HORIZON="$2"; shift 2 ;;
        --type|-t) NEW_TYPE="$2"; shift 2 ;;
        --reason|-r) REASON="$2"; shift 2 ;;
        --happiness) HAPPINESS="$2"; shift 2 ;;
        --happiness-reason) HAPPINESS_REASON="$2"; shift 2 ;;
        --skip-sovereignty) SKIP_SOVEREIGNTY=true; shift ;;
        --skip-acceptance-criteria) SKIP_AC=true; shift ;;
        --skip-verification) SKIP_VERIFICATION=true; shift ;;
        --skip-human-ownership) SKIP_HUMAN_OWNERSHIP=true; shift ;;
        --skip-recommendation) SKIP_RECOMMENDATION=true; shift ;;
        --skip-rca) SKIP_RCA=true; shift ;;
        --skip-evolution) SKIP_EVOLUTION=true; shift ;;
        --skip-register-requirements) SKIP_REGISTER_REQUIREMENTS=true; shift ;;
        --skip-self-deferral) SKIP_SELF_DEFERRAL=true; shift ;;
        --skip-reviewer-severe)
            SKIP_REVIEWER_SEVERE=true
            if [ -n "${2:-}" ] && [[ "${2:-}" != --* ]] && [[ "${2:-}" != T-* ]]; then
                REASON="${REASON:-$2}"
                shift
            fi
            shift ;;
        --skip-vendor-sync)
            SKIP_VENDOR_SYNC=true
            if [ -n "${2:-}" ] && [[ "${2:-}" != --* ]] && [[ "${2:-}" != T-* ]]; then
                REASON="${REASON:-$2}"
                shift
            fi
            shift ;;
        --skip-disposition-gate)
            SKIP_DISPOSITION_GATE=true
            if [ -n "${2:-}" ] && [[ "${2:-}" != --* ]]; then
                REASON="${REASON:-$2}"
                shift
            fi
            shift ;;
        --skip-inception-decision) SKIP_INCEPTION_DECISION=true; shift ;;
        --skip-inception-scope-trace)
            SKIP_INCEPTION_SCOPE_TRACE=true
            if [ -n "${2:-}" ] && [[ "${2:-}" != --* ]]; then
                REASON="${REASON:-$2}"
                shift
            fi
            shift ;;
        --skip-render-review)
            SKIP_RENDER_REVIEW=true
            # T-3586: no "no rationale" default — a missing reason is refused when consumed.
            if [ -n "${2:-}" ] && [[ "${2:-}" != --* ]] && [[ "${2:-}" != T-* ]]; then
                SKIP_RENDER_REVIEW_REASON="$2"
                shift
            fi
            shift ;;
        --i-am-human) I_AM_HUMAN=true; shift ;;
        --from-watchtower) FROM_WATCHTOWER=true; shift ;;  # T-4969: verified against Watchtower's own record
        --scope-reduction-acknowledged)
            SCOPE_REDUCTION_ACK="$2"
            if [ -z "$SCOPE_REDUCTION_ACK" ]; then
                echo "ERROR: --scope-reduction-acknowledged requires a rationale string" >&2
                exit 1
            fi
            shift 2 ;;
        --force|-f)
            echo -e "${YELLOW}DEPRECATED: --force will be removed. Use narrow flags instead:${NC}" >&2
            echo "  --skip-sovereignty          Bypass human ownership completion gate (R-033)" >&2
            echo "  --skip-acceptance-criteria   Bypass AC gate (P-010)" >&2
            echo "  --skip-verification          Bypass verification gate (P-011)" >&2
            echo "  --skip-recommendation        Bypass recommendation gate (T-679)" >&2
            echo "  --skip-rca                   Bypass RCA gate for bug-class (T-1550, G-019)" >&2
            echo "  --skip-evolution             Bypass Evolution-log gate for arc-tagged builds (T-1718)" >&2
            echo "  --skip-register-requirements \"...\"  Bypass design-conformance register gate (T-3691)" >&2
            echo "  --skip-self-deferral         Bypass self-deferral gate (T-3694; operator only, needs --reason)" >&2
            echo "  --skip-vendor-sync \"...\"     Bypass vendor-sync gate (T-4791; operator only)" >&2
            echo "  --skip-reviewer-severe \"...\" Bypass severe reviewer-finding gate (T-4197; operator only)" >&2
            echo "  --skip-inception-decision    Bypass inception decision gate (T-1626, G-052)" >&2
            echo "  --skip-inception-scope-trace \"...\"  Bypass GO-scope trace gate (T-1984, G-066)" >&2
            echo "  --skip-render-review \"...\" Bypass render-surface Human AC gate (T-1766)" >&2
            echo "  --scope-reduction-acknowledged \"...\"   Bypass task-pair §ACD gate (P-012, T-1762, G-066)" >&2
            echo "  --skip-human-ownership       Bypass human ownership reassignment" >&2
            FORCE=true; SKIP_SOVEREIGNTY=true; SKIP_AC=true; SKIP_VERIFICATION=true; SKIP_HUMAN_OWNERSHIP=true; SKIP_RECOMMENDATION=true; SKIP_RCA=true; SKIP_EVOLUTION=true; SKIP_REGISTER_REQUIREMENTS=true; SKIP_SELF_DEFERRAL=true; SKIP_REVIEWER_SEVERE=true; SKIP_INCEPTION_DECISION=true; SKIP_INCEPTION_SCOPE_TRACE=true; SKIP_RENDER_REVIEW=true; SKIP_RENDER_REVIEW_REASON="--force bypass"; SCOPE_REDUCTION_ACK="--force bypass"
            shift ;;
        -h|--help)
            echo "Usage: update-task.sh T-XXX [options]"
            echo ""
            echo "Options:"
            echo "  --status, -s  New status ($VALID_STATUSES)"
            echo "  --owner, -o   New owner"
            echo "  --type, -t    Workflow type ($VALID_TYPES)"
            echo "  --tags        Replace tags (comma-separated)"
            echo "  --add-tag     Add tag(s) to existing (comma-separated)"
            echo "  --related T-YYY[,..]   Append to related_tasks (refuses ids that do not resolve; T-4192)"
            echo "  --unlocks T-AAA:id[,..] Append to unlocks_inception_decision (refuses unknown decisions; T-4192). Bare T-AAA only for a GO inception without inception_decisions (T-5886)"
            echo "  --write-set \"g1,g2\"    Set or replace write_set (globs relative to the project root); none = writes nothing (T-5889)"
            echo "  --clear-write-set      Remove write_set (back to undeclared)"
            echo "  --horizon     Priority horizon: now, next, later"
            echo "  --reason, -r  Reason for status change (logged in Updates)"
            echo "  --happiness N Retrieval-happiness signal, -5..-1 or +1..+5 (T-1719 A2)"
            echo "                Appends to .context/working/happiness.jsonl. 0 is rejected —"
            echo "                the scale has no neutral, so a 0 is a mis-typed rating."
            echo "  --happiness-reason \"...\"  Optional free-text alongside --happiness"
            echo "  --skip-sovereignty          Bypass human ownership completion gate (R-033)"
            echo "  --skip-acceptance-criteria   Bypass AC gate (P-010)"
            echo "  --skip-verification          Bypass verification gate (P-011)"
            echo "  --skip-recommendation        Bypass recommendation gate (T-679)"
            echo "  --skip-rca                   Bypass RCA gate for bug-class (T-1550, G-019)"
            echo "  --skip-evolution             Bypass Evolution-log gate for arc-tagged builds (T-1718)"
            echo "  --skip-reviewer-severe \"...\" Bypass severe+deterministic reviewer-finding gate (T-4197; operator only)"
            echo "  --skip-inception-decision    Bypass inception decision gate (T-1626, G-052)"
            echo "  --skip-inception-scope-trace \"...\"  Bypass GO-scope trace gate (T-1984, G-066)"
            echo "  --scope-reduction-acknowledged \"...\"   Bypass task-pair §ACD gate (P-012, T-1762, G-066)"
            echo "  --skip-human-ownership       Bypass human ownership reassignment"
            echo "  --i-am-human  Operator override: allows the criterion/ownership --skip-* flags"
            echo "                under CLAUDECODE=1 (T-3586). Every consumed --skip-* needs --reason."
            echo "  --force, -f   (DEPRECATED) Sets all --skip-* flags"
            echo "  -h, --help    Show this help"
            echo ""
            echo "Auto-triggers:"
            echo "  issues           → healing agent diagnose"
            echo "  work-completed   → AC gate + verification gate, date_finished, move to completed/, episodic generation"
            exit 0
            ;;
        T-*) TASK_ID="$1"; shift ;;
        --switch-focus) shift ;;  # T-1890: focus-drift hook sentinel; consumed silently
        *) echo -e "${RED}Unknown option: $1${NC}"; exit 1 ;;
    esac
done

# Validate task ID
if [ -z "$TASK_ID" ]; then
    error "Task ID required"
    die "Usage: fw task update T-XXX --status <status>"
fi

# Find task file
TASK_FILE=""
TASK_FILE=$(find "$TASKS_DIR/active" -maxdepth 1 -name "${TASK_ID}-*.md" -type f 2>/dev/null | head -1)
if [ -z "$TASK_FILE" ]; then
    TASK_FILE=$(find "$TASKS_DIR/completed" -maxdepth 1 -name "${TASK_ID}-*.md" -type f 2>/dev/null | head -1)
fi

if [ -z "$TASK_FILE" ] || [ ! -f "$TASK_FILE" ]; then
    echo -e "${RED}ERROR: Task $TASK_ID not found${NC}" >&2
    exit 1
fi

# ── T-3306: close-gate reentry guard (OBS-372) ──────────────────────────────
# A work-completed transition exports FW_TASK_UPDATE_IN_CLOSE=<id> around its
# P-011 verification run. A nested `fw task update` on the SAME id from that
# subtree would block forever on the per-task keylock the close already holds
# (origin: T-1719's happiness suite — 3h+ silent hang). Fail fast, name the
# remedy. A nested update on a DIFFERENT id is legitimate and proceeds.
if [ -n "${FW_TASK_UPDATE_IN_CLOSE:-}" ] && [ "$FW_TASK_UPDATE_IN_CLOSE" = "$TASK_ID" ]; then
    echo -e "${RED}ERROR: reentry — this 'fw task update $TASK_ID' was invoked from inside $TASK_ID's own close (P-011 verification subtree).${NC}" >&2
    echo "The close holds $TASK_ID's keylock; proceeding would deadlock (OBS-372, T-3306)." >&2
    echo "Fix: point the verification/test at a throwaway fixture task instead of the task under close" >&2
    echo "(pattern: tests/unit/t1719_happiness_signal.bats setup/teardown fixture)." >&2
    exit 1
fi

# T-5889: a bad --write-set refuses the whole invocation before anything is written.
if [ "$WRITE_SET_OP" = set ]; then
    if ! python3 "$FRAMEWORK_ROOT/lib/write_set.py" validate "$WRITE_SET"; then
        echo -e "${RED}Refused: nothing written to $TASK_ID (T-5889).${NC}" >&2
        exit 1
    fi
fi

# ── T-1719 A2: retrieval-happiness signal ────────────────────────────────────
# Validated BEFORE any mutation (L-286: body-mutation gates must validate before
# mutating). A rejected rating must not leave a half-updated task behind.
if [ -n "$HAPPINESS" ]; then
    if ! [[ "$HAPPINESS" =~ ^[+-]?[0-9]+$ ]]; then
        echo -e "${RED}ERROR: --happiness must be an integer, got '$HAPPINESS'${NC}" >&2
        exit 1
    fi
    _hv=$((HAPPINESS))
    # Range is -5..-1 and +1..+5. Zero is deliberately excluded: the scale has no
    # neutral, so a 0 is a mis-typed rating rather than an opinion.
    if [ "$_hv" -eq 0 ] || [ "$_hv" -lt -5 ] || [ "$_hv" -gt 5 ]; then
        echo -e "${RED}ERROR: --happiness must be in -5..-1 or +1..+5 (got $_hv)${NC}" >&2
        echo "  The scale has no neutral — 0 is rejected as a mis-typed rating." >&2
        exit 1
    fi

    _happiness_file="$PROJECT_ROOT/.context/working/happiness.jsonl"
    mkdir -p "$(dirname "$_happiness_file")"
    # source: agent when running under an agent harness, else human.
    _hsource="human"
    if [ "${CLAUDECODE:-0}" = "1" ] || [ -n "${FW_AGENT_SOURCE:-}" ]; then
        _hsource="agent"
    fi
    HAPPINESS_JSON_LINE=$(TASK_ID="$TASK_ID" HV="$_hv" HSRC="$_hsource" \
        HREASON="$HAPPINESS_REASON" python3 -c '
import json, os, datetime
row = {
    "task_id": os.environ["TASK_ID"],
    "ts": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
    "source": os.environ["HSRC"],
    "value": int(os.environ["HV"]),
}
reason = os.environ.get("HREASON", "").strip()
if reason:
    row["reason"] = reason
print(json.dumps(row, sort_keys=True))
') || {
        echo -e "${RED}ERROR: failed to build happiness record${NC}" >&2
        exit 1
    }
    printf '%s\n' "$HAPPINESS_JSON_LINE" >> "$_happiness_file"
    echo -e "${GREEN}Happiness recorded:${NC} $_hv → .context/working/happiness.jsonl"
fi

# ── T-4192: --related / --unlocks — validated BEFORE any mutation (L-286) ────
# An id that does not resolve refuses the whole invocation with the file untouched.
if [ -n "$ADD_RELATED" ] || [ -n "$ADD_UNLOCKS" ]; then
    if ! python3 "$FRAMEWORK_ROOT/lib/task_link_fields.py" validate "$TASK_FILE" "$PROJECT_ROOT" "$ADD_RELATED" "$ADD_UNLOCKS"; then
        echo -e "${RED}Refused: nothing written to $TASK_ID (T-4192).${NC}" >&2
        exit 1
    fi
fi

# Acquire per-task lock to prevent concurrent modifications (T-587).
# T-3306: bounded (120s) — an unguarded reentry path (a child process the
# close-guard env didn't reach) must degrade to a loud timeout error, never
# the unbounded silent hang OBS-372 measured at 3h+.
if type keylock_acquire &>/dev/null; then
    if ! keylock_acquire "$TASK_ID" 120; then
        echo -e "${RED}ERROR: could not acquire $TASK_ID's task lock within 120s.${NC}" >&2
        echo "Another 'fw task update $TASK_ID' holds it — possibly this task's own" >&2
        echo "in-flight close, if this command runs inside its verification (OBS-372, T-3306)." >&2
        exit 1
    fi
    trap 'keylock_release "$TASK_ID" 2>/dev/null' EXIT
fi

# Read current state
OLD_STATUS=$({ grep "^status:" "$TASK_FILE" 2>/dev/null || true; } | head -1 | sed 's/status:[[:space:]]*//')
TASK_NAME=$({ grep "^name:" "$TASK_FILE" 2>/dev/null || true; } | head -1 | sed 's/name:[[:space:]]*//')
TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

echo -e "${CYAN}=== Task Update ===${NC}"
echo "Task:    $TASK_ID ($TASK_NAME)"
echo "File:    $TASK_FILE"

# Track what changed
CHANGES=()

# T-4192: append related_tasks / unlocks_inception_decision before the status
# gates, so a close in the same invocation sees the links (GO-scope gate reads
# related_tasks). Re-validated under the task lock.
if [ -n "$ADD_RELATED" ] || [ -n "$ADD_UNLOCKS" ]; then
    if ! _link_out=$(python3 "$FRAMEWORK_ROOT/lib/task_link_fields.py" apply "$TASK_FILE" "$PROJECT_ROOT" "$ADD_RELATED" "$ADD_UNLOCKS"); then
        echo -e "${RED}Refused: nothing written to $TASK_ID (T-4192).${NC}" >&2
        exit 1
    fi
    while IFS= read -r _link_line; do
        [ -z "$_link_line" ] && continue
        echo "Links:   $_link_line"
        CHANGES+=("$_link_line")
    done <<< "$_link_out"
fi

# Update status
if [ -n "$NEW_STATUS" ]; then
    # Validate status
    if ! is_valid_status "$NEW_STATUS"; then
        error "Invalid status '$NEW_STATUS'"
        die "Valid: $VALID_STATUSES"
    fi

    if [ "$OLD_STATUS" = "$NEW_STATUS" ]; then
        if [ "$OLD_STATUS" = "work-completed" ] && [ "$(dirname "$TASK_FILE")" = "$TASKS_DIR/active" ]; then
            # T-193: Partial-complete re-run — check if human ACs now satisfied
            echo -e "${CYAN}Re-checking partial-complete status...${NC}"
            # T-4465: read the verdict ledger here too, as the first close does (T-3579) —
            # a green recorded after partial-complete ticks its criterion, and a tick whose
            # verdict no longer validates is withdrawn (T-3581) before the count below.
            apply_reviewer_verdicts
            # T-3148: anchored, FIRST-WINS extraction (lib/section-extract.sh).
            AC_SECTION=$(extract_ac_section "$TASK_FILE")
            # Strip HTML comments — template examples contain checkbox patterns.
            # T-1967: one-line comments first; T-5188: then the structural strip (same as
            # check_acceptance_criteria), and an unclosed span refuses instead of hiding boxes.
            if ! AC_SECTION=$(printf '%s\n' "$AC_SECTION" | sed -E 's/<!--([^-]|-[^-]|--[^>])*-->//g' \
                    | python3 "$FRAMEWORK_ROOT/lib/comment_strip.py" --lenient --fail-unclosed); then
                echo -e "${RED}ERROR: acceptance criteria UNVERIFIED (comment strip failed — see above); task stays in active/${NC}" >&2
                exit 1
            fi
            # T-5181: any box counts; a valid accepted miss (Agent only) is resolved, not met.
            ALL_TOTAL=$(echo "$AC_SECTION" | grep -cE '^\s*-\s*\[.\]' || true)
            ALL_CHECKED=$(echo "$AC_SECTION" | grep -cE '^\s*-\s*\[[xX]\]' || true)
            # T-5181 review #2: judge exactly the boxes counted above (stdin), never the raw file.
            _all_missed=$(printf '%s\n' "$AC_SECTION" | python3 "$FRAMEWORK_ROOT/lib/accepted_miss.py" gate "$TASK_FILE" --stdin 2>/dev/null | grep -c '^MISS	' || true)
            ALL_UNCHECKED=$((ALL_TOTAL - ALL_CHECKED - ${_all_missed:-0}))

            # T-1559: SKIP_AC must bypass the recheck too. The auth flag is the
            # marker of authorization — semantically equivalent on both branches.
            # Without this guard, partial-complete tasks become un-archivable
            # except by hand-editing checkboxes (P-016 evidence: 20 tasks closed
            # via that workaround in a single session).
            if [ "$ALL_UNCHECKED" -eq 0 ] || [ "$SKIP_AC" = true ]; then
                if [ "$ALL_UNCHECKED" -eq 0 ]; then
                    echo -e "${GREEN}All ACs checked (including human) ✓${NC}"
                else
                    echo -e "${YELLOW}WARNING: $ALL_UNCHECKED/$ALL_TOTAL ACs unchecked (--skip-acceptance-criteria bypass)${NC}"
                    log_gate_bypass "--skip-acceptance-criteria" "partial_complete_recheck"
                fi
                # T-4653: finalizing is a close — re-run P-011 before archiving. The
                # first transition's pass says nothing about the state at finalization.
                export FW_TASK_UPDATE_IN_CLOSE="$TASK_ID"
                _T4681_FINALIZING=1
                run_verification_commands
                _T4681_FINALIZING=0
                unset FW_TASK_UPDATE_IN_CLOSE
                # T-4791: same for the vendor-sync gate.
                check_vendor_sync
                DEST="$TASKS_DIR/completed/$(basename "$TASK_FILE")"
                # T-1523: use `git mv` when tracked so both rename sides land
                # in the index together — avoids leaving the active/* deletion
                # as an unstaged working-tree change that pollutes subsequent
                # commits and requires a cleanup follow-up.
                _t1863_orig="$TASK_FILE"
                _t4094_note_move_source "$TASK_FILE"
                if _t4777_own_repo && git -C "$PROJECT_ROOT" ls-files --error-unmatch "$TASK_FILE" >/dev/null 2>&1; then
                    git -C "$PROJECT_ROOT" mv "$TASK_FILE" "$DEST" 2>/dev/null \
                        || mv "$TASK_FILE" "$DEST"
                else
                    mv "$TASK_FILE" "$DEST"
                fi
                TASK_FILE="$DEST"
                # T-3744: null the horizon AT the move, not only in the end-of-
                # script invariant — a caller timeout (Watchtower decide, 30 s)
                # killed the script between here and there three times.
                _sed_i "s/^horizon:.*/horizon: null/" "$TASK_FILE"
                # T-2864: reconcile the INDEX, not just the disk. The `|| mv`
                # fallback above leaves the source tracked in the index while
                # removing it from disk — so the `[ -e ]` check below passes
                # and dup-task-scan.sh (which reads `git ls-files --cached`)
                # still sees the id under active/ AND completed/. Disk and index
                # are two different populations; the guard was watching the one
                # where the violation cannot appear. Stage the rename so both
                # sides land together, exactly as `git mv` would have.
                _t2864_reconcile_index "$_t1863_orig" "$DEST"
                # T-1863: post-move sanity — if source still exists, the move
                # is incomplete and we'd land in a G-052 orphan state. Refuse
                # so the agent fixes it before --status work-completed commits.
                if [ -e "$_t1863_orig" ] && [ "$_t1863_orig" != "$DEST" ]; then
                    echo -e "${RED}ERROR: post-move orphan detected (T-1863)${NC}" >&2
                    echo "  Source still exists: $_t1863_orig" >&2
                    echo "  Destination:         $DEST" >&2
                    echo "  Both versions would create a G-052 duplicate-task-ID violation." >&2
                    echo "  Fix: git rm '$_t1863_orig' (the destination is canonical)" >&2
                    exit 1
                fi
                # T-5118: record WHEN the task was finalised. date_finished keeps the
                # first transition's time (the agent-side finish metrics read); a
                # task that sat partial-complete for a day was otherwise outside the
                # T-4182 closure-commit window the moment it was finalised (055 T-645).
                # Replaces an existing line, else inserts before the closing '---'.
                # T-5122: mktemp, never a $$-only name (invariant T-5067).
                if _t5118_tmp=$(mktemp "$TASK_FILE.t5118.XXXXXX") && awk -v ts="$TIMESTAMP" '
                    BEGIN { n = 0; done = 0 }
                    /^---[[:space:]]*$/ { n++; if (n == 2 && !done) { print "date_finalised: " ts; done = 1 } }
                    n == 1 && /^date_finalised:/ { if (!done) { print "date_finalised: " ts; done = 1 }; next }
                    { print }
                ' "$TASK_FILE" > "$_t5118_tmp"; then
                    cat "$_t5118_tmp" > "$TASK_FILE"
                fi
                rm -f "$_t5118_tmp"
                echo -e "${GREEN}Moved to completed/${NC}"
                # T-4094: next-step hint is printed by the staging postcondition at the end.

                # T-2345: clean orphan review marker — marker exists to unblock
                # fw inception decide (T-973), moot once task is in completed/.
                # Idempotent; sibling cleanup at lib/inception.sh:731.
                rm -f "$PROJECT_ROOT/.context/working/.reviewed-$TASK_ID" 2>/dev/null || true

                # Generate episodic if not already present
                if [ ! -f "$CONTEXT_DIR/episodic/$TASK_ID.yaml" ]; then
                    echo ""
                    echo -e "${YELLOW}=== Auto-trigger: Episodic Generation ===${NC}"
                    CONTEXT_AGENT="$FRAMEWORK_ROOT/agents/context/context.sh"
                    if [ -x "$CONTEXT_AGENT" ]; then
                        PROJECT_ROOT="$PROJECT_ROOT" "$CONTEXT_AGENT" generate-episodic "$TASK_ID" || true
                        # Verify episodic was created (T-1169: silent failure detection)
                        EPISODIC_FILE="$CONTEXT_DIR/episodic/$TASK_ID.yaml"
                        if [ ! -f "$EPISODIC_FILE" ]; then
                            echo -e "  ${YELLOW}WARNING: Episodic not created for $TASK_ID — generation may have failed silently${NC}" >&2
                            echo -e "  Run manually: $(_emit_user_command "context generate-episodic $TASK_ID")" >&2
                        fi
                    fi
                fi

                # T-1697: outcome back-prop into dispatch-outcomes.jsonl (best-effort).
                # Skips verification because the P-011 gate already ran the same
                # commands above; --skip-verification just counts AC ticks. Failure
                # of this hook never blocks task completion (decoupled by design).
                FW_BIN="$FRAMEWORK_ROOT/bin/fw"
                if [ -x "$FW_BIN" ] && [ -f "$PROJECT_ROOT/.context/dispatches.jsonl" ]; then
                    PROJECT_ROOT="$PROJECT_ROOT" "$FW_BIN" outcome backprop "$TASK_ID" --skip-verification >/dev/null 2>&1 || true
                fi
                # T-5555: BVP telemetry `close` row (branch 1 of 2). Never blocks.
                if [ -f "$FRAMEWORK_ROOT/lib/bvp_telemetry.py" ]; then
                    PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
                        python3 "$FRAMEWORK_ROOT/lib/bvp_telemetry.py" close "$TASK_ID" >/dev/null || true
                fi

                # T-3169 (arc-012 S3): advance the TASK-keyed continuous-run counter.
                # Branch 1 of 2 — see the T-1698 note on the Trigger 2 path; both
                # completion branches must carry this or the counter is half-wired
                # in exactly the way that shipped T-1697 broken. No-op when the
                # loop is disarmed, and never blocks a close.
                if [ -f "$FRAMEWORK_ROOT/lib/continuous-mode.sh" ]; then
                    # shellcheck source=/dev/null
                    . "$FRAMEWORK_ROOT/lib/continuous-mode.sh"
                    fw_continuous_note_task_completed "$TASK_ID" "$PROJECT_ROOT" || true
                fi
            else
                echo -e "${YELLOW}Still $ALL_UNCHECKED/$ALL_TOTAL ACs unchecked — task stays in active/${NC}"
                echo "Check human ACs in the task file, then re-run this command."
            fi
        else
            echo -e "${YELLOW}Status already '$NEW_STATUS' — no change${NC}"
        fi
    else
        # Validate transition using centralized state machine (lib/enums.sh)
        if ! is_valid_transition "$OLD_STATUS" "$NEW_STATUS"; then
            echo -e "${RED}ERROR: Invalid transition '$OLD_STATUS' → '$NEW_STATUS'${NC}" >&2
            echo "Valid transitions:" >&2
            for from_status in $VALID_STATUSES; do
                targets="$(valid_transitions_for "$from_status")"
                [[ -n "$targets" ]] && echo "  $from_status → ${targets// / | }" >&2
            done
            exit 1
        fi

        # === Template Placeholder Warning (T-137) ===
        # Warn when starting work if AC section still has placeholder text
        if [ "$NEW_STATUS" = "started-work" ]; then
            if grep -q '<!-- Replace with specific' "$TASK_FILE" 2>/dev/null; then
                echo ""
                echo -e "${YELLOW}WARNING: Acceptance Criteria still has placeholder text${NC}"
                echo "  Fill in real criteria before completing this task."
                echo "  The completion gate (P-010) will check them."
                echo ""
            fi
        fi

        # === L-387 SIGPIPE Advisory at started-work (T-2059) ===
        # Non-blocking heuristic: warn if the task's ## Verification block
        # already contains a `<streaming-cmd> | grep -q "..."` shape. P-011
        # runs verification under set -eo pipefail; SIGPIPE on grep early-match
        # makes the upstream exit 141 → pipefail fails the verification even
        # though the pattern was present. Captured 7+ times (T-1716, T-1838,
        # T-1862, T-1863, T-2008, T-1701, T-1707). The safer form is documented
        # in CLAUDE.md and policy/anti-patterns.yaml#l387-sigpipe-risk.
        #
        # Bypass: FW_SKIP_L387_ADVISORY=1 (advisory anyway — does NOT block).
        # Skipping is logged Tier-2 only for tracking adoption; not punitive.
        if [ "$NEW_STATUS" = "started-work" ] && [ -z "${FW_SKIP_L387_ADVISORY:-}" ]; then
            if command -v python3 >/dev/null 2>&1; then
                _l387_findings=$(python3 - "$TASK_FILE" "$FRAMEWORK_ROOT" 2>/dev/null <<'PY' || true
import sys
from pathlib import Path
# T-5373: the framework root arrives as argv[2]. This script is read from stdin,
# so sys.argv[0] is '-' and walking up from it walked the CWD: in a consumer it
# found no lib/reviewer and the advisory silently never ran.
_fw = Path(sys.argv[2]) if len(sys.argv) > 2 else None
if not _fw or not (_fw / "lib" / "reviewer" / "static_scan.py").exists():
    sys.exit(0)
sys.path.insert(0, str(_fw))
try:
    from lib.reviewer import static_scan as ss
except Exception:
    sys.exit(0)
tf = sys.argv[1]
try:
    text = Path(tf).read_text()
except Exception:
    sys.exit(0)
verif = ss.extract_section(text, "Verification") or ""
if not verif:
    sys.exit(0)
findings = ss.detect_l387_sigpipe_risk(verif)
for f in findings:
    print(f"  - {f.location}: {f.evidence}")
PY
                )
                if [ -n "$_l387_findings" ]; then
                    echo ""
                    echo -e "${YELLOW}ADVISORY (L-387 SIGPIPE risk): Verification contains pipe-to-grep-q shape${NC}"
                    echo "$_l387_findings"
                    echo "  Safe pattern: out=\$(cmd 2>&1); echo \"\$out\" | grep -q \"PATTERN\""
                    echo "  Or:           cmd > /tmp/.out 2>&1; grep -q \"PATTERN\" /tmp/.out"
                    echo "  Suppress (does not block):  cd $(_fw_quote_word "$PROJECT_ROOT") && FW_SKIP_L387_ADVISORY=1 $(_fw_cmd) task update ..."
                    echo "  Reviewer pattern: l387-sigpipe-risk (policy/anti-patterns.yaml)"
                    echo ""
                fi
            fi
        fi

        # === Decaying .tasks/active/ verification reference advisory (T-3274) ===
        # Non-blocking heuristic, sibling of the L-387 advisory above. Warns when
        # the ## Verification block pins another task by its `.tasks/active/<T-XXXX>`
        # path AND that task is no longer in active/. Such a reference passes at
        # close and turns into a permanent false-red the moment the referenced task
        # completes — nothing fires at the moment of decay, because the referenced
        # task's own close breaks a DIFFERENT task's verification block and no gate
        # looks sideways. CTL-013 re-runs only a rotating window, so the population
        # stays latent: 79 completed tasks pinned such a path when this landed, 54
        # already decayed (T-3274, round 5 of the T-3265 audit sweep).
        #
        # Bypass: FW_SKIP_DECAY_ADVISORY=1 (advisory anyway — does NOT block).
        if [ "$NEW_STATUS" = "started-work" ] && [ -z "${FW_SKIP_DECAY_ADVISORY:-}" ]; then
            if command -v python3 >/dev/null 2>&1; then
                _decay_findings=$(python3 - "$TASK_FILE" "$FRAMEWORK_ROOT" 2>/dev/null <<'PY' || true
import sys
from pathlib import Path
# T-5373: the framework root arrives as argv[2]. This script is read from stdin,
# so sys.argv[0] is '-' and walking up from it walked the CWD: in a consumer it
# found no lib/reviewer and the advisory silently never ran.
_fw = Path(sys.argv[2]) if len(sys.argv) > 2 else None
if not _fw or not (_fw / "lib" / "reviewer" / "static_scan.py").exists():
    sys.exit(0)
sys.path.insert(0, str(_fw))
try:
    from lib.reviewer import static_scan as ss
except Exception:
    sys.exit(0)
tf = sys.argv[1]
try:
    text = Path(tf).read_text()
except Exception:
    sys.exit(0)
verif = ss.extract_section(text, "Verification") or ""
if not verif:
    sys.exit(0)
for f in ss.detect_decaying_task_path_ref(verif, tf):
    print(f"  - {f.location}: {f.evidence}")
PY
                )
                if [ -n "$_decay_findings" ]; then
                    echo ""
                    echo -e "${YELLOW}ADVISORY (T-3274): Verification pins a .tasks/active/ path that has decayed${NC}"
                    echo "$_decay_findings"
                    echo "  These lines can no longer pass — the task they name has moved to completed/."
                    echo "  Safe form (matches either tray):  grep -l PATTERN .tasks/*/T-XXXX-*.md"
                    echo "  Suppress (does not block):  cd $(_fw_quote_word "$PROJECT_ROOT") && FW_SKIP_DECAY_ADVISORY=1 $(_fw_cmd) task update ..."
                    echo "  Reviewer pattern: decaying-task-path-ref (policy/anti-patterns.yaml)"
                    echo ""
                fi
            fi
        fi

        # BVP Estimator Trigger (T-1922) moved below the Updates append (T-4534):
        # it used to fire here, in the background, BEFORE the status sed.

        # === Concurrent Started-Work Advisory (T-554) ===
        # Warn when starting work if other tasks are already started-work.
        # Advisory only — does not block. Helps maintain single-task focus.
        if [ "$NEW_STATUS" = "started-work" ]; then
            _other_started=""
            _other_count=0
            for _tf in "$PROJECT_ROOT"/.tasks/active/T-*.md; do
                [ -f "$_tf" ] || continue
                [ "$_tf" = "$TASK_FILE" ] && continue
                if grep -q "^status: started-work" "$_tf" 2>/dev/null; then
                    _other_count=$((_other_count + 1))
                    if [ "$_other_count" -le 5 ]; then
                        _tid=$({ grep "^id:" "$_tf" 2>/dev/null || true; } | head -1 | awk '{print $2}')
                        _other_started="${_other_started}  ${_tid}\n"
                    fi
                fi
            done
            if [ "$_other_count" -gt 0 ]; then
                echo ""
                echo -e "${YELLOW}CONCURRENT TASKS: ${_other_count} other task(s) already in started-work${NC}"
                echo -e "$_other_started"
                if [ "$_other_count" -gt 5 ]; then
                    echo "  ... and $((_other_count - 5)) more"
                fi
                echo "  Consider pausing tasks you're not actively working on:"
                echo "    $(_emit_user_command "task update T-XXX --status captured")"
                echo ""
            fi
        fi

        # === Human Sovereignty Gate (R-033/T-198) ===
        if [ "$NEW_STATUS" = "work-completed" ]; then
            apply_reviewer_verdicts
            check_human_sovereignty
        fi

        # === Acceptance Criteria Gate (P-010) ===
        PARTIAL_COMPLETE=false
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_acceptance_criteria
        fi

        # === Verification Gate (P-011) ===
        if [ "$NEW_STATUS" = "work-completed" ]; then
            # T-3306: mark the verification subtree so a nested `fw task update`
            # on this same task fails fast instead of deadlocking on our keylock.
            export FW_TASK_UPDATE_IN_CLOSE="$TASK_ID"
            run_verification_commands
            unset FW_TASK_UPDATE_IN_CLOSE
        fi

        # === Vendor-sync Gate (T-4791, OBS-452) ===
        # The task's own vendored changes must be synced into .agentic-framework/.
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_vendor_sync
        fi

        # === Recommendation Gate (T-679 / T-1529) ===
        # Only fires when PARTIAL_COMPLETE=true (Human ACs remain).
        # Reviewers see /review/T-XXX — it must surface an agent advisory.
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_recommendation_for_review
            check_review_links_for_partial
        fi

        # === RCA Gate (T-1550, G-019 structural remediation) ===
        # Bug-class tasks must capture root cause before completion.
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_rca_for_bugfix
        fi

        # === Disposition Gate (T-2190, T-2186 Slice 4) ===
        # Inception tasks with ## Open Questions must dispose every question.
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_disposition_gate
        fi

        # === Render-surface Human-AC Gate (T-1766, P-013) ===
        # Build/refactor/test tasks touching web render surfaces must
        # carry at least one [REVIEW] Human AC — visual verification
        # cannot be automated.
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_render_surface_human_ac
        fi

        # === Inception-decision Gate (T-1626, G-052 structural remediation) ===
        # Inception tasks must record a go/no-go/defer decision before completion.
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_inception_decision
        fi

        # === Inception GO-scope Trace Gate (T-1984, G-066 prevention) ===
        # Inception tasks with inception_decisions: populated must have all
        # ships_in: referents reachable before the inception archives.
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_inception_scope_trace
        fi

        # === Evolution-log Gate (T-1718, T-1717 grill Q4 remediation) ===
        # Arc-tagged build tasks with a ## Evolution section must capture
        # spec-vs-build drift before completion. Backward-compat: tasks
        # without the section aren't gated.
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_evolution_log
        fi

        # === Register Requirements Gate (T-3691, T-3682 prevention) ===
        # Build tasks on arcs with a design-conformance register must not defer
        # spec requirements without naming an existing owner task. Prevents the
        # sidecar pattern where 7 requirements were deferred with no owner.
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_register_requirements
        fi

        # === Self-deferral Gate (T-3694) ===
        # The closing task's own result must not defer its work to a task that
        # does not exist, is not active, or does not mention it.
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_self_deferral
        fi

        # === Task-pair §ACD Gate (P-012, T-1762, G-066 prong 2) ===
        # Build tasks completing under an inception that explicitly
        # enumerated follow-up build tasks must show the full set shipped.
        # Conservative: silent on inceptions without `**Decomposition
        # (follow-up build tasks after GO):**` heading.
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_task_pair_acd
        fi

        # === Reviewer Static-Scan (T-1443 v1.0) ===
        # Non-blocking measurement pass: catalogues anti-patterns and writes
        # verdict to task body. Skipped if FW_REVIEWER_DISABLED=1 or python3
        # missing. v1.1+ adds escalation; v1.2+ adds blocking on configured tasks.
        if [ "$NEW_STATUS" = "work-completed" ] && [ "${FW_REVIEWER_DISABLED:-0}" != "1" ]; then
            if command -v python3 >/dev/null 2>&1 && [ -f "$FRAMEWORK_ROOT/lib/reviewer/static_scan.py" ]; then
                echo ""
                echo "Reviewer static-scan (T-1443 v1.0, non-blocking)..."
                # Capture exit but never propagate — v1.0 is measurement only
                _task_id_short=$(basename "$TASK_FILE" | grep -oE '^T-[0-9]+')
                ( cd "$FRAMEWORK_ROOT" && \
                    PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
                    python3 -m lib.reviewer.static_scan "$_task_id_short" 2>&1 | sed 's/^/  /' ) || true
            fi
        fi

        # === Severe Reviewer-Finding Gate (T-4197, 832 OBS-454) ===
        # Blocking leg of the pass above: severe + deterministic findings only.
        if [ "$NEW_STATUS" = "work-completed" ]; then
            check_reviewer_severe
        fi

        _sed_i "s/^status:.*/status: $NEW_STATUS/" "$TASK_FILE"
        echo "Status:  $OLD_STATUS → $NEW_STATUS"
        CHANGES+=("status: $OLD_STATUS → $NEW_STATUS")

        # === Arc journal event (T-5250, T-5224 IW-2) ===
        # Appends {task, from, to} to .context/arcs/<slug>.journal.jsonl when the
        # task's arc_id resolves to an arc whose YAML has `journal: true`. Arcs
        # without the field: nothing. Never blocks the status change: any
        # failure is one stderr line.
        if [ -f "$FRAMEWORK_ROOT/lib/arc_journal.py" ] && grep -q "^arc_id:[[:space:]]*[^[:space:]#]" "$TASK_FILE" 2>/dev/null; then
            if ! _aj_err=$(PROJECT_ROOT="$PROJECT_ROOT" timeout 20 python3 "$FRAMEWORK_ROOT/lib/arc_journal.py" \
                    task-event "$TASK_FILE" "$OLD_STATUS" "$NEW_STATUS" 2>&1); then
                echo "WARN: arc journal event not written (status change unaffected): $(printf '%s' "$_aj_err" | tail -1)" >&2
            # === Arc owner wake (T-5252, T-5224 IW-3/IW-4) ===
            # Only after the event was written. Arcs whose owner role is not on:
            # nothing. Bounded by timeout, never blocks: at most one stderr line.
            elif [ -f "$FRAMEWORK_ROOT/lib/arc_wake.py" ]; then
                _aw_err=$(PROJECT_ROOT="$PROJECT_ROOT" timeout 150 python3 "$FRAMEWORK_ROOT/lib/arc_wake.py" \
                    task-event "$TASK_FILE" "$OLD_STATUS" "$NEW_STATUS" 2>&1 >/dev/null) || true
                if [ -n "$_aw_err" ]; then
                    echo "WARN: $(printf '%s' "$_aw_err" | tail -1) (status change unaffected)" >&2
                fi
            fi
        fi

        # === GitHub issue lifecycle stages (T-4341, T-4039 stages 6-7) ===
        # started-work → in-progress; work-completed (partial-complete too) → fixed-on-bleeding-edge.
        # Never blocks or fails the transition: lib/issues.py records failures and exits 0.
        if [ "${FW_ISSUES_LIFECYCLE:-1}" != "0" ] && [ -f "$FRAMEWORK_ROOT/lib/issues.py" ] \
            && grep -q "^github_issue:" "$TASK_FILE" 2>/dev/null; then
            case "$NEW_STATUS" in
                started-work) _lc_event=started ;;
                work-completed) _lc_event=closed ;;
                *) _lc_event="" ;;
            esac
            if [ -n "$_lc_event" ]; then
                PROJECT_ROOT="$PROJECT_ROOT" timeout 90 python3 "$FRAMEWORK_ROOT/lib/issues.py" \
                    lifecycle "$TASK_ID" --event "$_lc_event" || true
            fi
        fi

        # === Invariant: started-work → horizon: now (T-1068) ===
        # Starting work means it's active NOW. Auto-promote horizon.
        if [ "$NEW_STATUS" = "started-work" ] && [ -z "$NEW_HORIZON" ]; then
            _current_horizon=$({ grep "^horizon:" "$TASK_FILE" 2>/dev/null || true; } | head -1 | sed 's/horizon:[[:space:]]*//' || true)
            if [ -n "$_current_horizon" ] && [ "$_current_horizon" != "now" ]; then
                _sed_i "s/^horizon:.*/horizon: now/" "$TASK_FILE"
                echo -e "${CYAN}Horizon: $_current_horizon → now (auto-sync: started-work implies now)${NC}"
                CHANGES+=("horizon: $_current_horizon → now (auto-sync)")
            fi
        fi
    fi
fi

# Update owner
if [ -n "$NEW_OWNER" ]; then
    # T-2924: validate against the enum, as --type and --horizon already do below
    # (lines ~1718/~1744). `owner` was the one sibling of the three that did not.
    # T-2674 closed the CREATE side (create-task.sh:203) and left this one open,
    # so `fw task update T-XXX --owner anything` wrote the string verbatim while
    # Watchtower's dropdowns whitelist the enum. Measured cost of the gap: 10 task
    # files outside the enum (6 `claude`, 4 empty). Raised by 832 on the DM rail,
    # whose BPMN compiler is about to emit `owner` values into task files.
    if ! is_valid_owner "$NEW_OWNER"; then
        error "Invalid owner '$NEW_OWNER'"
        die "Valid owners: $VALID_OWNERS (enum source: status-transitions.yaml)"
    fi
    OLD_OWNER=$({ grep "^owner:" "$TASK_FILE" 2>/dev/null || true; } | head -1 | sed 's/owner:[[:space:]]*//')
    # T-198/R-033: Owner protection — owner: human is sticky.
    # T-4969 (operator 2026-11-01, after external review docs/reports/T-4969-ownership-ruleset-review.md):
    # the operator hands a task over through ONE gate with three doors. Every door is a CLAIM the
    # same OS user could also make (an agent can write the record, unset CLAUDECODE or drive a pty);
    # the gate stops accidents and unsophisticated attempts, and the log says how each claim was made.
    #   --from-watchtower   Watchtower's ownership field: a record Watchtower wrote for this task and
    #                       owner, < 120 s old, not a symlink; claimed atomically (rename) and consumed.
    #   --i-am-human        the operator's CLI; with CLAUDECODE=1 also an interactive (tty) confirmation.
    #   --skip-human-ownership  the old bypass, kept, logged the same way.
    # The hand-over is refused if its log line cannot be written (code review, T-4969).
    if [ "$OLD_OWNER" = "human" ] && [ "$NEW_OWNER" != "human" ]; then
        if ! [[ "$TASK_ID" =~ ^T-[0-9]+$ ]]; then
            echo -e "${RED}ERROR: owner hand-over needs a plain task id (T-NNNN), got '$TASK_ID' (T-4969)${NC}" >&2
            exit 1
        fi
        _ho_via=""
        _ho_dir="$PROJECT_ROOT/.context/working/owner-handover"
        if [ "$FROM_WATCHTOWER" = true ]; then
            if T4969_DIR="$_ho_dir" T4969_TASK="$TASK_ID" T4969_OWNER="$NEW_OWNER" python3 -c '
import json, math, os, sys, time
d, task = os.environ["T4969_DIR"], os.environ["T4969_TASK"]
rec = os.path.join(d, task + ".json")
if os.path.islink(rec) or not os.path.isfile(rec):
    sys.exit(1)
claimed = rec + ".claimed.%d" % os.getpid()
try:
    os.rename(rec, claimed)            # atomic: a concurrent consumer cannot also pass
except OSError:
    sys.exit(1)
try:
    if os.path.islink(claimed):
        sys.exit(1)
    with open(claimed, encoding="utf-8") as fh:
        r = json.load(fh)
    ts = float(r.get("ts")) if isinstance(r, dict) else float("nan")
    ok = (isinstance(r, dict) and r.get("task") == task and r.get("owner") == os.environ["T4969_OWNER"]
          and r.get("by") == "watchtower" and math.isfinite(ts) and 0 <= time.time() - ts <= 120)
except (OSError, ValueError, TypeError):
    ok = False
finally:
    try:
        os.unlink(claimed)
    except OSError:
        pass
sys.exit(0 if ok else 1)' 2>/dev/null; then
                _ho_via="watchtower (record present, claimed)"
            else
                echo -e "${RED}ERROR: --from-watchtower without a matching Watchtower record for $TASK_ID → $NEW_OWNER (R-033, T-4969)${NC}" >&2
                echo "  Hand the task over in Watchtower's ownership field, or as the operator on the CLI with --i-am-human." >&2
                exit 1
            fi
        elif [ "$I_AM_HUMAN" = true ]; then
            if [ "${CLAUDECODE:-}" = "1" ]; then
                _ho_confirm=""
                if [ -t 0 ]; then
                    read -r -p "Hand $TASK_ID to '$NEW_OWNER'? Type the task id to confirm: " _ho_confirm
                fi
                if [ "$_ho_confirm" != "$TASK_ID" ]; then
                    echo -e "${RED}ERROR: owner hand-over from an agent environment needs an interactive confirmation (R-033, T-4969)${NC}" >&2
                    echo "  The operator hands it over in Watchtower's ownership field, or runs this in their own terminal." >&2
                    exit 1
                fi
                _ho_via="operator CLI (--i-am-human, tty confirmation in an agent environment, claimed)"
            else
                _ho_via="operator CLI (--i-am-human, claimed)"
            fi
        elif [ "$SKIP_HUMAN_OWNERSHIP" = true ]; then
            echo -e "${YELLOW}WARNING: Overriding human ownership (--skip-human-ownership bypass)${NC}"
            log_gate_bypass "--skip-human-ownership" "owner_change"
            _ho_via="--skip-human-ownership (bypass, claimed)"
        else
            echo -e "${RED}ERROR: Cannot change owner from 'human' — human ownership is protected (R-033)${NC}" >&2
            echo "Only the operator can hand over a human-owned task:" >&2
            echo "  - in Watchtower: the task's Ownership field" >&2
            echo "  - on the CLI, in the operator's own terminal: $(_emit_user_command "task update $TASK_ID --owner $NEW_OWNER --i-am-human")" >&2
            exit 1
        fi
        if ! T4969_TASK="$TASK_ID" T4969_TO="$NEW_OWNER" T4969_VIA="$_ho_via" T4969_AGENT="${CLAUDECODE:-}" \
             T4969_LOG="$PROJECT_ROOT/.context/working/owner-handover.jsonl" python3 -c '
import json, os, time
os.makedirs(os.path.dirname(os.environ["T4969_LOG"]), exist_ok=True)
with open(os.environ["T4969_LOG"], "a", encoding="utf-8") as fh:
    fh.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                         "task": os.environ["T4969_TASK"], "from": "human", "to": os.environ["T4969_TO"],
                         "via": os.environ["T4969_VIA"], "agent_env": os.environ["T4969_AGENT"] == "1"}) + "\n")'; then
            echo -e "${RED}ERROR: the hand-over could not be logged (.context/working/owner-handover.jsonl); owner unchanged (T-4969)${NC}" >&2
            exit 1
        fi
        echo "Hand-over: $_ho_via (logged in .context/working/owner-handover.jsonl)"
    fi
    _sed_i "s/^owner:.*/owner: $NEW_OWNER/" "$TASK_FILE"
    echo "Owner:   $OLD_OWNER → $NEW_OWNER"
    CHANGES+=("owner: $OLD_OWNER → $NEW_OWNER")
fi

# Update workflow type
if [ -n "$NEW_TYPE" ]; then
    if ! is_valid_type "$NEW_TYPE"; then
        echo -e "${RED}ERROR: Invalid workflow type '$NEW_TYPE'${NC}" >&2
        echo "Valid types: $VALID_TYPES" >&2
        exit 1
    fi
    OLD_TYPE=$({ grep "^workflow_type:" "$TASK_FILE" 2>/dev/null || true; } | head -1 | sed 's/workflow_type:[[:space:]]*//')
    _sed_i "s/^workflow_type:.*/workflow_type: $NEW_TYPE/" "$TASK_FILE"
    echo "Type:    ${OLD_TYPE:-unset} → $NEW_TYPE"
    CHANGES+=("workflow_type: ${OLD_TYPE:-unset} → $NEW_TYPE")
    # T-3948: a task converted to an inception gets the T-2188 schema fields, or the
    # inception schema gate refuses every later edit to it.
    if [ "$NEW_TYPE" = "inception" ]; then
        python3 "$FRAMEWORK_ROOT/lib/inception_schema_backfill.py" "$TASK_FILE" >/dev/null 2>&1 || \
            echo -e "${YELLOW}WARNING: could not add target_blast_radius/voi_score — add them by hand${NC}" >&2
    fi
fi

# Update horizon
if [ -n "$NEW_HORIZON" ]; then
    # T-2160 (arc-009 horizon-axis-hardening, Slice 1): explicit guard against
    # --horizon past. 'past' is a derived render-time value (computed from file
    # location in .tasks/completed/) per T-2159 Q1=(b). It has no write-path:
    # storing past in YAML would let task be horizon: past + status: started-work
    # — the exact coherence failure §ACD warns about (status and horizon
    # contradict each other on "is work done"). Storage enum stays now/next/later.
    if [ "$NEW_HORIZON" = "past" ]; then
        echo -e "${RED}ERROR: '--horizon past' rejected — past is a derived render-time value, not settable${NC}" >&2
        echo "  Past is computed from file location: .tasks/completed/ → renders as past." >&2
        echo "  Storage enum is now/next/later. To mark a task done: --status work-completed" >&2
        echo "  (Per T-2159 inception Q1=(b); arc-009 horizon-axis-hardening.)" >&2
        exit 1
    fi
    if ! is_valid_horizon "$NEW_HORIZON"; then
        echo -e "${RED}ERROR: Invalid horizon '$NEW_HORIZON'${NC}" >&2
        echo "Valid horizons: $VALID_HORIZONS" >&2
        exit 1
    fi
    OLD_HORIZON=$({ grep "^horizon:" "$TASK_FILE" 2>/dev/null || true; } | head -1 | sed 's/horizon:[[:space:]]*//' || true)
    if [ -n "$OLD_HORIZON" ]; then
        _sed_i "s/^horizon:.*/horizon: $NEW_HORIZON/" "$TASK_FILE"
    else
        # Add horizon field after status line (for tasks created before this field existed)
        _sed_i "/^status:.*/a\\
horizon: $NEW_HORIZON" "$TASK_FILE"
    fi
    echo "Horizon: ${OLD_HORIZON:-unset} → $NEW_HORIZON"
    CHANGES+=("horizon: ${OLD_HORIZON:-unset} → $NEW_HORIZON")

    # === Invariant: horizon next/later + started-work → captured (T-1068) ===
    # Shelving a task means you stopped working on it. Auto-demote status.
    #
    # T-1589 exception: if shipping evidence is present (all Agent ACs checked
    # AND a `## Recommendation` block exists), the task is past started-work —
    # it's awaiting human review, not shelved. Demoting to captured masks
    # shipped work from the review queue (origin: T-1064/1065/1066 + T-334/
    # T-464/T-544/T-967 — 7 tasks invisibly stuck in captured during one sweep).
    if [ "$NEW_HORIZON" != "now" ] && [ -z "$NEW_STATUS" ]; then
        _current_status=$({ grep "^status:" "$TASK_FILE" 2>/dev/null || true; } | head -1 | sed 's/status:[[:space:]]*//' || true)
        if [ "$_current_status" = "started-work" ]; then
            # grep -c prints count even when 0 (just with non-zero exit). The
            # `|| echo 0` fallback caused a "0\n0" value when no matches existed,
            # breaking the equality check. Use a single command, ignore exit.
            _has_rec=$(grep -c "^\*\*Recommendation:\*\*" "$TASK_FILE" 2>/dev/null) || _has_rec=0
            _agent_unchecked=$(awk '/^### Agent/,/^### Human|^## /' "$TASK_FILE" 2>/dev/null | grep -c '^- \[ \]') || _agent_unchecked=0
            # T-1865: a DEFER Recommendation is NOT shipping evidence — it's an
            # explicit "park this" verdict. Demoting started-work → captured
            # is the right behaviour. Only GO/NO-GO Recommendations indicate
            # awaiting-review state that the T-1589 exception protects.
            _rec_is_defer=$(grep -c "^\*\*Recommendation:\*\*.*DEFER" "$TASK_FILE" 2>/dev/null) || _rec_is_defer=0
            if [ "$_has_rec" -ge 1 ] && [ "$_agent_unchecked" = "0" ] && [ "$_rec_is_defer" -eq 0 ]; then
                echo -e "${CYAN}Status:  preserved at started-work (T-1589: shipping evidence — Recommendation + all Agent ACs checked)${NC}"
                CHANGES+=("status: preserved at started-work (T-1589 shipping evidence)")
            else
                _sed_i "s/^status:.*/status: captured/" "$TASK_FILE"
                echo -e "${CYAN}Status:  started-work → captured (auto-sync: horizon $NEW_HORIZON implies not active)${NC}"
                CHANGES+=("status: started-work → captured (auto-sync)")
            fi
        fi
    fi
fi

# Update tags (replace or add)
if [ -n "$NEW_TAGS" ] || [ -n "$ADD_TAGS" ]; then
    if grep -q "^tags:" "$TASK_FILE"; then
        if [ -n "$NEW_TAGS" ]; then
            # Replace all tags
            IFS=',' read -ra tag_items <<< "$NEW_TAGS"
            tag_yaml="["
            first=true
            for t in "${tag_items[@]}"; do
                t=$(echo "$t" | xargs)
                [ -z "$t" ] && continue
                if [ "$first" = true ]; then tag_yaml="${tag_yaml}${t}"; first=false
                else tag_yaml="${tag_yaml}, ${t}"; fi
            done
            tag_yaml="${tag_yaml}]"
            _sed_i "s/^tags:.*/tags: $tag_yaml/" "$TASK_FILE"
            echo "Tags:    → $tag_yaml"
            CHANGES+=("tags: → $tag_yaml")
        elif [ -n "$ADD_TAGS" ]; then
            # Add to existing tags via python (safer YAML manipulation)
            python3 -c "
import re, sys
tag_input = sys.argv[1]
new_tags = [t.strip() for t in tag_input.split(',') if t.strip()]
with open(sys.argv[2]) as f:
    content = f.read()
m = re.search(r'^tags:\s*\[([^\]]*)\]', content, re.MULTILINE)
if m:
    existing = [t.strip() for t in m.group(1).split(',') if t.strip()]
    combined = list(dict.fromkeys(existing + new_tags))
    new_line = 'tags: [' + ', '.join(combined) + ']'
    content = content[:m.start()] + new_line + content[m.end():]
else:
    # No tags line — add after owner
    content = re.sub(r'^(owner:.*)', r'\1\ntags: [' + ', '.join(new_tags) + ']', content, count=1, flags=re.MULTILINE)
with open(sys.argv[2], 'w') as f:
    f.write(content)
" "$ADD_TAGS" "$TASK_FILE"
            echo "Tags:    +$ADD_TAGS"
            CHANGES+=("tags: +$ADD_TAGS")
        fi
    else
        # No tags field exists — add it
        IFS=',' read -ra tag_items <<< "${NEW_TAGS:-$ADD_TAGS}"
        tag_yaml="["
        first=true
        for t in "${tag_items[@]}"; do
            t=$(echo "$t" | xargs)
            [ -z "$t" ] && continue
            if [ "$first" = true ]; then tag_yaml="${tag_yaml}${t}"; first=false
            else tag_yaml="${tag_yaml}, ${t}"; fi
        done
        tag_yaml="${tag_yaml}]"
        _sed_i "/^owner:.*/a\\
tags: $tag_yaml" "$TASK_FILE"
        echo "Tags:    $tag_yaml (added)"
        CHANGES+=("tags: $tag_yaml (added)")
    fi
fi

# T-5391: tags changed — a task now tagged outside-contributor links the PR
# workflow map (idempotent; untagged tasks are not touched).
if [ -n "$NEW_TAGS" ] || [ -n "$ADD_TAGS" ]; then
    source "$FRAMEWORK_ROOT/lib/workflow-map-link.sh"
    fw_link_workflow_map "$TASK_FILE"
fi

# T-5889: set, replace or remove write_set: (lib/write_set.py, the same setter create uses).
if [ -n "$WRITE_SET_OP" ]; then
    _ws_args=("$WRITE_SET_OP" "$TASK_FILE")
    [ "$WRITE_SET_OP" = clear ] || _ws_args+=("$WRITE_SET")
    if ! _ws_out=$(python3 "$FRAMEWORK_ROOT/lib/write_set.py" "${_ws_args[@]}"); then
        echo -e "${RED}ERROR: write_set of $TASK_ID not changed (T-5889, see above).${NC}" >&2
        exit 1
    fi
    if [ -n "$_ws_out" ]; then
        echo "Writes:  $_ws_out"
        CHANGES+=("$_ws_out")
    else
        echo "Writes:  write_set already as requested, no change"
    fi
fi

# Update last_update timestamp
_sed_i "s/^last_update:.*/last_update: $TIMESTAMP/" "$TASK_FILE"

# Append update entry
# T-4812: the entry goes at the END OF ## Updates, not at end of file. The close
# writes '## Reviewer Verdict' after ## Updates, so an EOF append left the last
# Updates entry outside the section and the T-4285 closed-record gate refused its
# own documented append route. No ## Updates section → EOF append, as before.
if [ ${#CHANGES[@]} -gt 0 ]; then
    {
        echo ""
        echo "### $TIMESTAMP — status-update [task-update-agent]"
        for change in "${CHANGES[@]}"; do
            echo "- **Change:** $change"
        done
        if [ -n "$REASON" ]; then
            echo "- **Reason:** $REASON"
        fi
    } | python3 "$FRAMEWORK_ROOT/lib/task_updates.py" append "$TASK_FILE"
fi

# === BVP Estimator Trigger (T-1922) ===
# On transition to started-work ("ready"), run the BVP estimator. Failures are
# silent — the output is advisory; a missing proposed score blocks nothing.
#
# T-4534: FOREGROUND, and AFTER this invocation's last write to the task file.
# The estimator does a whole-file read-modify-write; backgrounded before the
# status sed it read `status: captured` and its later os.replace reverted the
# started-work write, so `fw inception decide` on a captured inception left the
# task at captured and the closing update refused captured → work-completed.
# Here it runs under our keylock with no concurrent writer in this process.
if [ "$NEW_STATUS" = "started-work" ] && [ "$OLD_STATUS" != "$NEW_STATUS" ] && [ -n "$TASK_ID" ]; then
    # T-3051: -f + bash, not -x — git tracks this estimator as 100644.
    if [ -f "$FRAMEWORK_ROOT/agents/termlink/bvp-estimator/bvp-estimator.sh" ]; then
        _t4534_timeout=""
        command -v timeout >/dev/null 2>&1 && _t4534_timeout="timeout 60"
        PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
            $_t4534_timeout bash "$FRAMEWORK_ROOT/agents/termlink/bvp-estimator/bvp-estimator.sh" \
            one "$TASK_ID" >/dev/null 2>&1 || true
    fi
    # T-5555: BVP telemetry `start` row — rank and score at this moment, after the
    # estimate above. Read-only over the ranking; never blocks the transition
    # (the recorder exits 0 and reports a miss on stderr).
    if [ -f "$FRAMEWORK_ROOT/lib/bvp_telemetry.py" ]; then
        _t5555_timeout=""
        command -v timeout >/dev/null 2>&1 && _t5555_timeout="timeout 60"
        PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
            $_t5555_timeout python3 "$FRAMEWORK_ROOT/lib/bvp_telemetry.py" start "$TASK_ID" >/dev/null || true
    fi
fi

# === AUTO-TRIGGERS ===

# Trigger 1: issues/blocked → healing diagnosis
if [ -n "$NEW_STATUS" ] && [ "$OLD_STATUS" != "$NEW_STATUS" ]; then
    if [ "$NEW_STATUS" = "issues" ] || [ "$NEW_STATUS" = "blocked" ]; then
        echo ""
        echo -e "${YELLOW}=== Auto-trigger: Healing Diagnosis ===${NC}"

        HEALING_AGENT="$FRAMEWORK_ROOT/agents/healing/healing.sh"
        if [ -x "$HEALING_AGENT" ]; then
            PROJECT_ROOT="$PROJECT_ROOT" "$HEALING_AGENT" diagnose "$TASK_ID" || true
        else
            echo -e "${YELLOW}Healing agent not found at $HEALING_AGENT${NC}"
            echo "Run manually: $(_emit_user_command "healing diagnose $TASK_ID")"
        fi
    fi
fi

# Trigger 2: work-completed → finalize
if [ -n "$NEW_STATUS" ] && [ "$NEW_STATUS" = "work-completed" ] && [ "$OLD_STATUS" != "work-completed" ]; then
    # Set date_finished
    _sed_i "s/^date_finished:.*/date_finished: $TIMESTAMP/" "$TASK_FILE"
    echo ""
    echo -e "${GREEN}date_finished set to $TIMESTAMP${NC}"

    # Move to completed/ (or partial-complete: stay in active/)
    if [ "${PARTIAL_COMPLETE:-false}" = true ]; then
        # T-193: Agent done but human ACs pending — stay in active/
        _sed_i "s/^owner:.*/owner: human/" "$TASK_FILE"
        HUMAN_AC_UNCHECKED_REMAINING=$((HUMAN_AC_TOTAL - HUMAN_AC_CHECKED))
        echo -e "${YELLOW}Partial-complete: $HUMAN_AC_UNCHECKED_REMAINING human AC(s) pending verification${NC}"
        echo -e "${YELLOW}Task stays in active/ — owner set to human${NC}"
        echo "Human review required — see Watchtower link below."

        # T-3212 (arc-012 IW-5): a human gate STOPS the continuous run — it does
        # not park this task and take the next one. Silent no-op when the loop is
        # disarmed, which is every ordinary session.
        if [ -f "$FRAMEWORK_ROOT/lib/continuous-mode.sh" ]; then
            # shellcheck source=/dev/null
            . "$FRAMEWORK_ROOT/lib/continuous-mode.sh"
            fw_continuous_note_human_gate "$TASK_ID" "human-ac" "$PROJECT_ROOT" || true
        fi

        # T-634: Auto-emit review (URL + QR + artifacts) on partial-complete
        if [ -f "$FRAMEWORK_ROOT/lib/review.sh" ]; then
            source "$FRAMEWORK_ROOT/lib/review.sh"
            emit_review "$TASK_ID" "$TASK_FILE"
        fi

        # T-709: Push notification — human review needed
        # T-2438: carry the class-correct Watchtower deep-link so the push is
        # one-tap-to-the-review-page. fw_task_review_url is in scope via review.sh
        # (sourced above), which sources watchtower.sh. Empty when Watchtower is
        # down → fw_notify falls back to a link-less body (prior behaviour).
        if [ -f "$FRAMEWORK_ROOT/lib/notify.sh" ]; then
            source "$FRAMEWORK_ROOT/lib/notify.sh"
            _review_url=$(fw_task_review_url "$TASK_ID" "$TASK_FILE" 2>/dev/null || true)
            fw_notify "Review Needed: $TASK_ID" "$TASK_NAME" "manual" "framework" "$_review_url"
        fi

        # T-325: Check human AC quality — warn if Steps blocks are missing
        HUMAN_AC_SECTION=$(sed -n '/^### Human/,/^## \|^### [^H]/p' "$TASK_FILE" 2>/dev/null | head -n -1)
        HUMAN_AC_COUNT=$(echo "$HUMAN_AC_SECTION" | grep -cE '^\s*-\s*\[[ x]\]' || true)
        HUMAN_AC_WITH_STEPS=$(echo "$HUMAN_AC_SECTION" | grep -cE '^\s+\*\*Steps:\*\*' || true)
        if [ "$HUMAN_AC_COUNT" -gt 0 ] && [ "$HUMAN_AC_WITH_STEPS" -lt "$HUMAN_AC_COUNT" ]; then
            MISSING=$((HUMAN_AC_COUNT - HUMAN_AC_WITH_STEPS))
            echo ""
            echo -e "${YELLOW}Human AC quality: $MISSING of $HUMAN_AC_COUNT criteria lack Steps/Expected blocks.${NC}"
            echo -e "${YELLOW}  Tip: Add Steps: with numbered instructions so the reviewer can act immediately.${NC}"
            echo -e "${YELLOW}  See CLAUDE.md 'Human AC Format Requirements' for the required format.${NC}"
        fi
    else
        DEST="$TASKS_DIR/completed/$(basename "$TASK_FILE")"
        if [ "$(dirname "$TASK_FILE")" != "$TASKS_DIR/completed" ]; then
            # T-1523: git mv when tracked so both rename sides stage atomically
            _t1863_orig="$TASK_FILE"
            _t4094_note_move_source "$TASK_FILE"
            if _t4777_own_repo && git -C "$PROJECT_ROOT" ls-files --error-unmatch "$TASK_FILE" >/dev/null 2>&1; then
                git -C "$PROJECT_ROOT" mv "$TASK_FILE" "$DEST" 2>/dev/null \
                    || mv "$TASK_FILE" "$DEST"
            else
                mv "$TASK_FILE" "$DEST"
            fi
            TASK_FILE="$DEST"
            # T-3744: null the horizon at the move (see the sibling site above).
            _sed_i "s/^horizon:.*/horizon: null/" "$TASK_FILE"
            # T-2864: reconcile the index (see the sibling call site above).
            _t2864_reconcile_index "$_t1863_orig" "$DEST"
            # T-1863: post-move orphan check — same rationale as the T-193
            # re-run path above. Refuse rather than land in G-052 silently.
            if [ -e "$_t1863_orig" ] && [ "$_t1863_orig" != "$DEST" ]; then
                echo -e "${RED}ERROR: post-move orphan detected (T-1863)${NC}" >&2
                echo "  Source still exists: $_t1863_orig" >&2
                echo "  Destination:         $DEST" >&2
                echo "  Both versions would create a G-052 duplicate-task-ID violation." >&2
                echo "  Fix: git rm '$_t1863_orig' (the destination is canonical)" >&2
                exit 1
            fi
            echo -e "${GREEN}Moved to completed/${NC}"
            # T-4094: next-step hint is printed by the staging postcondition at the end.
            # T-2345: clean orphan review marker — marker exists to unblock
            # fw inception decide (T-973), moot once task is in completed/.
            # Idempotent; sibling cleanup at lib/inception.sh:731.
            rm -f "$PROJECT_ROOT/.context/working/.reviewed-$TASK_ID" 2>/dev/null || true
        fi

        # T-3235: the horizon null-ing that used to live here is now a
        # post-condition at the end of this script (search: ARCHIVED-HORIZON
        # INVARIANT). It was moved, not deleted. T-2163 introduced it and
        # T-2300 widened it once after eight CTL-030 instances — but widening
        # a site can never reach a branch whose entry condition is that site's
        # exact complement, which is why the partial-complete recheck branch
        # archived files with the horizon untouched for as long as it existed.

        # T-709: Push notification — task completed
        # T-2300: lifted out of move-conditional so re-close fires once too.
        # Outer trigger gate `[ "$OLD_STATUS" != "work-completed" ]` (line ~1709)
        # already prevents double-notify on genuine re-closes.
        if [ -f "$FRAMEWORK_ROOT/lib/notify.sh" ]; then
            source "$FRAMEWORK_ROOT/lib/notify.sh"
            fw_notify "Task Complete: $TASK_ID" "$TASK_NAME" "manual" "framework"
        fi
    fi

    # === Clear focus if this was the focused task (T-354) ===
    # Only for full completion (not partial-complete — human still needs focus)
    if [ "${PARTIAL_COMPLETE:-false}" = false ]; then
        # T-3432: resolve through the SAME helper the gate reads (fw_focus_file,
        # lib/paths.sh, T-3038) instead of hard-coding the shared focus.yaml.
        # Under FW_SESSION_SCOPED_FOCUS=1 the reader
        # (agents/context/check-active-task.sh) looks at focus.<key>.yaml, so a
        # close that nulled focus.yaml left the scoped file still naming the
        # just-completed task: every subsequent Bash/Write was refused
        # ("work-completed") and T-2054's null-focus commit allowance never
        # fired, because the focus the gate saw was not null. The worker could
        # not commit its own close. L-399 producer/consumer parity: one
        # resolver, both sides. fw_focus_file honours CONTEXT_DIR itself, and
        # returns the shared path verbatim when scoped mode is off, so the
        # default (interactive) behaviour is unchanged.
        FOCUS_FILE="$(fw_focus_file "$PROJECT_ROOT")"
        if [ -f "$FOCUS_FILE" ]; then
            FOCUSED_TASK=$(grep "^current_task:" "$FOCUS_FILE" | sed 's/current_task:[[:space:]]*//')
            if [ "$FOCUSED_TASK" = "$TASK_ID" ]; then
                _sed_i "s/^current_task:.*/current_task: null/" "$FOCUS_FILE"
                echo -e "${YELLOW}Focus cleared (task completed). Set new focus: $(_fw_cmd) work-on T-XXX${NC}"
            fi
        fi
    fi

    # === Onboarding completion check (T-535) ===
    # If the completed task was tagged onboarding, check if all onboarding tasks are done.
    # If so, write the marker file so the PreToolUse gate fast-paths.
    if head -20 "$TASK_FILE" | grep -q '^tags:.*onboarding' 2>/dev/null; then
        ONBOARDING_MARKER="$PROJECT_ROOT/.context/working/.onboarding-complete"
        if [ ! -f "$ONBOARDING_MARKER" ]; then
            all_done=true
            for otf in "$TASKS_DIR/active"/T-*.md; do
                [ -f "$otf" ] || continue
                if head -20 "$otf" | grep -q '^tags:.*onboarding' 2>/dev/null; then
                    otf_status=$({ grep "^status:" "$otf" 2>/dev/null || true; } | head -1 | sed 's/status:[[:space:]]*//')
                    if [ "$otf_status" != "work-completed" ]; then
                        all_done=false
                        break
                    fi
                fi
            done
            if [ "$all_done" = true ]; then
                mkdir -p "$(dirname "$ONBOARDING_MARKER")"
                echo "completed: $(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$ONBOARDING_MARKER"
                echo -e "${GREEN}All onboarding tasks complete! Onboarding gate disabled.${NC}"
            fi
        fi
    fi

    # === Auto-populate components field (T-224) ===
    # Resolve git diff paths to component IDs via .fabric/components/*.yaml location field
    FABRIC_DIR="$PROJECT_ROOT/.fabric/components"
    if [ -d "$FABRIC_DIR" ]; then
        # Build location→id lookup from component cards
        # Build location→id lookup (temp file, POSIX-safe — no declare -A)
        LOC_TO_ID_FILE=$(mktemp)
        for card in "$FABRIC_DIR"/*.yaml; do
            [ -f "$card" ] || continue
            c_loc=$(grep "^location:" "$card" 2>/dev/null | sed 's/^location:[[:space:]]*//' | head -1)
            c_id=$(grep "^id:" "$card" 2>/dev/null | sed 's/^id:[[:space:]]*//' | head -1)
            if [ -n "$c_loc" ] && [ -n "$c_id" ]; then
                echo "${c_loc}=${c_id}" >> "$LOC_TO_ID_FILE"
            fi
        done

        # Get all files changed in commits that BELONG to this task (T-3189): the
        # subject opens with its id. A commit that only cites it ("Ref: T-XXX",
        # "unblocks T-XXX") is another task's work — and `--grep="$TASK_ID"` also
        # let T-318 collect T-3186's commits. lib/task_commits.py is the one
        # definition, shared with the render gate and the review-rung count.
        RESOLVED_COMPONENTS=""
        # T-5892: NUL-ended paths, so no file name reads as two. When git cannot say, the
        # field is left as it is and `components_unknown:` beside it says that it was not
        # resolved, and why; a later close that can say removes the mark. The review-strength
        # check reads the components from git itself and refuses there.
        ALL_PATHS_FILE=$(mktemp)
        COMPONENTS_UNKNOWN=""
        if ! python3 "$FRAMEWORK_ROOT/lib/task_commits.py" files "$TASK_ID" -z --root "$PROJECT_ROOT" > "$ALL_PATHS_FILE"; then
            echo -e "${YELLOW}WARNING: git could not say which files $TASK_ID changed; components: left unchanged and marked components_unknown.${NC}" >&2
            COMPONENTS_UNKNOWN="git could not say which files this task changed (close of $(date -u +%Y-%m-%dT%H:%M:%SZ))"
        else
            while IFS= read -r -d '' path; do
                # Skip metadata paths
                case "$path" in
                    .context/*|.tasks/*|.fabric/*|docs/*) continue ;;
                esac
                # T-1374 (G-054 root cause): `|| true` keeps a failed lookup from killing the
                # script via set -e before the Episodic Generation block runs.
                comp_id=$(FW_LOC="$path=" awk 'index($0, ENVIRON["FW_LOC"]) == 1 && !hit { print substr($0, length(ENVIRON["FW_LOC"]) + 1); hit = 1 }' "$LOC_TO_ID_FILE" 2>/dev/null || true)
                if [ -n "$comp_id" ]; then
                    RESOLVED_COMPONENTS="${RESOLVED_COMPONENTS:+$RESOLVED_COMPONENTS, }${comp_id}"
                fi
            done < "$ALL_PATHS_FILE"
        fi
        rm -f "$ALL_PATHS_FILE"
        if [ -n "$COMPONENTS_UNKNOWN" ] || grep -q '^components_unknown:' "$TASK_FILE"; then
            python3 - "$COMPONENTS_UNKNOWN" "$TASK_FILE" <<'PYMARK'
import json, re, sys
why, path = sys.argv[1:]
with open(path) as f:
    head, sep, body = f.read().partition("\n---\n")
head = re.sub(r"\ncomponents_unknown:[^\n]*", "", head)
if why:
    head += "\ncomponents_unknown: " + json.dumps(why)
with open(path, "w") as f:
    f.write(head + sep + body)
PYMARK
        fi

        # Update components field if we found any
        # T-1469: python multi-line replace — sed-based replace left orphan
        # `  - item` continuation lines from block-style components, producing
        # invalid YAML (caused Watchtower scanner crash, T-1468 cleanup).
        if [ -n "$RESOLVED_COMPONENTS" ]; then
            python3 -c "
import re, sys
resolved = sys.argv[1]
path = sys.argv[2]
with open(path) as f:
    content = f.read()
# Match 'components:' line plus any continuation lines that follow.
# Two continuation shapes (T-2067, T-1469):
#   - block-style: '  - item'  (lines starting whitespace + '-')
#   - flow-style:  '  item]'    (indented continuation of a wrapped flow list)
# A continuation is any indented line that isn't itself a YAML key (no
# '<word>:' at start). Stops at the next YAML key or blank line. Without
# the flow-style branch, a pre-existing wrapped list left an orphan
# closing-bracket continuation that produced invalid YAML — Watchtower
# /review/T-XXX rendered the not-found page because parse_frontmatter failed.
# 4 corpus victims repaired in 1e0c98b4 (T-2018, T-2059, T-2060, T-2061).
# NOTE (T-2068): never embed the double-quote character (ASCII 0x22) in
# this comment block. The surrounding python3 -c uses that character as
# its bash string delimiter; an inline occurrence here prematurely
# terminates the bash string at runtime and shifts argv positions.
# Use single quotes or rephrase. bash -n does NOT catch this (syntax is
# valid at parse time, only breaks at expansion).
pattern = re.compile(
    r'^components:[^\n]*\n'              # the components: line
    r'(?:[ \t]+(?!\w+:)[^\n]*\n)*',       # indented continuation lines (not starting a new key)
    re.MULTILINE,
)
new_block = 'components: [' + resolved + ']\n'
if pattern.search(content):
    content = pattern.sub(new_block, content, count=1)
else:
    # No components line — add after tags
    content = re.sub(r'^(tags:[^\n]*\n)', r'\1' + new_block, content, count=1, flags=re.MULTILINE)
with open(path, 'w') as f:
    f.write(content)
" "$RESOLVED_COMPONENTS" "$TASK_FILE"
            COMP_COUNT=$(echo "$RESOLVED_COMPONENTS" | tr ',' '\n' | wc -l)
            echo -e "${GREEN}Components: $COMP_COUNT resolved from git history${NC}"
        fi
        rm -f "$LOC_TO_ID_FILE"
    fi

    # === Auto-capture decisions from task file (T-236) ===
    # Extract decisions from ## Decisions section and record to context fabric
    CONTEXT_AGENT="$FRAMEWORK_ROOT/agents/context/context.sh"
    if [ -x "$CONTEXT_AGENT" ] && [ -f "$TASK_FILE" ]; then
        # Extract "Chose:" lines from Decisions section as decision summaries
        IN_DECISIONS=false
        DECISION_COUNT=0
        while IFS= read -r line; do
            if echo "$line" | grep -q '^## Decisions'; then
                IN_DECISIONS=true
                continue
            fi
            if echo "$line" | grep -q '^## ' && [ "$IN_DECISIONS" = true ]; then
                break
            fi
            if [ "$IN_DECISIONS" = true ]; then
                # Match "**Chose:**" or "**Decision**:" patterns
                DECISION_TEXT=""
                # shellcheck disable=SC2001 # complex regex — can't use ${//}
                if echo "$line" | grep -qE '\*\*Chose:\*\*'; then
                    DECISION_TEXT=$(echo "$line" | sed 's/.*\*\*Chose:\*\*[[:space:]]*//')
                elif echo "$line" | grep -qE '\*\*Decision\*\*:'; then
                    DECISION_TEXT=$(echo "$line" | sed 's/.*\*\*Decision\*\*:[[:space:]]*//')
                fi
                # Filter out template placeholders
                case "$DECISION_TEXT" in
                    *"[what was decided]"*|*"[topic]"*|*"[rationale]"*|*"TODO"*) DECISION_TEXT="" ;;
                esac
                if [ -n "$DECISION_TEXT" ] && [ ${#DECISION_TEXT} -gt 5 ]; then
                    if PROJECT_ROOT="$PROJECT_ROOT" "$CONTEXT_AGENT" add-decision "$DECISION_TEXT" --task "$TASK_ID" --rationale "Auto-captured from task file on completion" 2>/dev/null; then
                        DECISION_COUNT=$((DECISION_COUNT + 1))
                    fi
                fi
            fi
        done < "$TASK_FILE"
        if [ "$DECISION_COUNT" -gt 0 ]; then
            echo -e "${GREEN}Auto-captured $DECISION_COUNT decision(s) from task file${NC}"
        fi
    fi

    # Generate episodic summary — but NOT for partial-complete tasks (T-1160/T-1103)
    # Partial-complete means human ACs are unchecked; the task stays in active/.
    # Generating episodic now creates premature memory of unfinalized work.
    # The human-finalization path (line ~388) handles episodic generation on final completion.
    if [ "${PARTIAL_COMPLETE:-false}" = false ]; then
        echo ""
        echo -e "${YELLOW}=== Auto-trigger: Episodic Generation ===${NC}"

        CONTEXT_AGENT="$FRAMEWORK_ROOT/agents/context/context.sh"
        if [ -x "$CONTEXT_AGENT" ]; then
            # T-1371 (G-054): Capture stdout/stderr/exit-code to diagnose silent failures.
            # Log every invocation (not only on failure) so the forensic context (PROJECT_ROOT,
            # CONTEXT_DIR, env) is captured when the next silent failure occurs.
            #
            # T-1860: per-task log file + append. Previous single rolling log was
            # truncated on every invocation — the moment a silent failure occurred,
            # the failing run's context was already overwritten by the next task's
            # successful run. Per-task files isolate forensics; append preserves
            # re-run history within a task. Discovered when T-1859 backfilled
            # T-1829/T-1830/T-1831 episodics and the diagnostic log was unrecoverable.
            EPISODIC_LOG="$CONTEXT_DIR/working/episodic-gen/$TASK_ID.log"
            mkdir -p "$(dirname "$EPISODIC_LOG")" 2>/dev/null || true
            {
                echo "=== episodic-gen invocation: $(date -u +%Y-%m-%dT%H:%M:%SZ) ==="
                echo "task_id: $TASK_ID"
                echo "FRAMEWORK_ROOT: $FRAMEWORK_ROOT"
                echo "PROJECT_ROOT: $PROJECT_ROOT"
                echo "CONTEXT_DIR: $CONTEXT_DIR"
                echo "CONTEXT_AGENT: $CONTEXT_AGENT"
                echo "cwd: $(pwd)"
                echo "--- context.sh output ---"
            } >> "$EPISODIC_LOG" 2>&1
            set +e
            PROJECT_ROOT="$PROJECT_ROOT" "$CONTEXT_AGENT" generate-episodic "$TASK_ID" >> "$EPISODIC_LOG" 2>&1
            EPISODIC_EXIT=$?
            set -e
            echo "--- exit code: $EPISODIC_EXIT ---" >> "$EPISODIC_LOG"
            cat "$EPISODIC_LOG"
            # Verify episodic was created (T-1169: silent failure detection)
            EPISODIC_FILE="$CONTEXT_DIR/episodic/$TASK_ID.yaml"
            if [ ! -f "$EPISODIC_FILE" ]; then
                echo -e "  ${YELLOW}WARNING: Episodic not created for $TASK_ID — generation may have failed silently${NC}" >&2
                echo -e "  Log: $EPISODIC_LOG (exit=$EPISODIC_EXIT)" >&2
                echo -e "  Run manually: $(_emit_user_command "context generate-episodic $TASK_ID")" >&2
            fi
        else
            echo -e "${YELLOW}Context agent not found${NC}"
            echo "Run manually: $(_emit_user_command "context generate-episodic $TASK_ID")"
        fi
    fi

    # T-1697/T-1698: outcome back-prop into dispatch-outcomes.jsonl (best-effort).
    # T-1697 added this hook to the partial-complete re-run branch only (line ~605);
    # fresh first-time completions go through this Trigger 2 path and need the same
    # hook here. Both branches must stay in sync. Failure of the hook never blocks
    # task completion (decoupled by design). T-1698 RCA captures the duplicate-branch
    # design and the verification gap that allowed T-1697 to ship half-wired.
    if [ "${PARTIAL_COMPLETE:-false}" = false ]; then
        FW_BIN="$FRAMEWORK_ROOT/bin/fw"
        if [ -x "$FW_BIN" ] && [ -f "$PROJECT_ROOT/.context/dispatches.jsonl" ]; then
            PROJECT_ROOT="$PROJECT_ROOT" "$FW_BIN" outcome backprop "$TASK_ID" --skip-verification >/dev/null 2>&1 || true
        fi
        # T-5555: BVP telemetry `close` row (branch 2 of 2). Never blocks.
        if [ -f "$FRAMEWORK_ROOT/lib/bvp_telemetry.py" ]; then
            PROJECT_ROOT="$PROJECT_ROOT" FRAMEWORK_ROOT="$FRAMEWORK_ROOT" \
                python3 "$FRAMEWORK_ROOT/lib/bvp_telemetry.py" close "$TASK_ID" >/dev/null || true
        fi

        # T-3169 (arc-012 S3): advance the TASK-keyed continuous-run counter.
        # Branch 2 of 2 — the sibling call is on the partial-complete re-run path
        # above. The counter is idempotent per task id, so a task that reaches
        # completion through both branches is still counted once.
        if [ -f "$FRAMEWORK_ROOT/lib/continuous-mode.sh" ]; then
            # shellcheck source=/dev/null
            . "$FRAMEWORK_ROOT/lib/continuous-mode.sh"
            fw_continuous_note_task_completed "$TASK_ID" "$PROJECT_ROOT" || true
        fi
    fi

    # === Learning capture check for bugfix tasks (T-692, G-016, T-1192) ===
    # 0% of bugfix tasks captured learnings (G-016 threshold: 35%).
    # Enhanced prompt: pre-filled command, guidance questions, visual box.
    TASK_NAME_RAW=$({ grep "^name:" "$TASK_FILE" 2>/dev/null || true; } | head -1 | sed 's/^name:[[:space:]]*"*//;s/"*$//')
    TASK_TYPE_RAW=$({ grep "^workflow_type:" "$TASK_FILE" 2>/dev/null || true; } | head -1 | sed 's/^workflow_type:[[:space:]]*//')
    _is_bugfix=false
    # Detect by name pattern (fix/bugfix/hotfix anywhere, or "RCA" or "G-0" gap reference)
    if echo "$TASK_NAME_RAW" | grep -qiE '\bfix\b|\bbugfix\b|\bhotfix\b|\bRCA\b|\bG-[0-9]'; then
        _is_bugfix=true
    fi
    # Detect by commit messages referencing "fix" in recent commits for this task
    if [ "$_is_bugfix" = false ] && [ "$TASK_TYPE_RAW" = "build" ] || [ "$TASK_TYPE_RAW" = "refactor" ]; then
        if git log --oneline -10 2>/dev/null | grep -qi "$TASK_ID.*fix\|fix.*$TASK_ID"; then
            _is_bugfix=true
        fi
    fi
    if [ "$_is_bugfix" = true ]; then
        LEARNINGS_FILE="$CONTEXT_DIR/project/learnings.yaml"
        HAS_LEARNING=false
        if [ -f "$LEARNINGS_FILE" ] && grep -q "$TASK_ID" "$LEARNINGS_FILE" 2>/dev/null; then
            HAS_LEARNING=true
        fi
        if [ "$HAS_LEARNING" = false ]; then
            echo ""
            echo -e "${YELLOW}────────────────────────────────────────────${NC}"
            echo -e "${YELLOW}  LEARNING PROMPT — This looks like a bugfix task${NC}"
            echo -e "${YELLOW}  No learning entry references $TASK_ID.${NC}"
            echo -e "${YELLOW}  Consider: $(_emit_user_command "fix-learned $TASK_ID \"what was learned\"")${NC}"
            echo -e "${YELLOW}  Ask: Would a future agent benefit from knowing about this fix?${NC}"
            echo -e "${YELLOW}────────────────────────────────────────────${NC}"
        fi
    fi
fi

# === ARCHIVED-HORIZON INVARIANT (T-3235, peer 832 T-654 BUG 1) ===
#
# A task file that lives in .tasks/completed/ carries `horizon: null`. Asserted
# here, once, on where TASK_FILE actually ENDED UP — not at the sites that move
# it. Two branches archive a task, and their entry conditions are exact
# complements (`OLD_STATUS != work-completed` for an ordinary completion vs
# `OLD_STATUS == NEW_STATUS == work-completed` for the partial-complete
# recheck), so no widening of one could ever reach the other. T-2163 wrote the
# rule at the first site and T-2300 widened it there after eight CTL-030
# instances; the second site was still archiving with the horizon untouched.
#
# The sharp end was `fw task archive-eligible`, which re-invokes
# `--status work-completed` on tasks already at work-completed in active/ and
# therefore drives EXCLUSIVELY through the unfixed branch — the sweep `fw audit`
# recommends for stuck partial-completes would manufacture the CTL-030 failures
# the same audit then reports.
#
# Keyed on LOCATION, never on status: a partial-complete that stays in active/
# must KEEP its stored horizon (it still renders from it while the human owns
# it), and that is the case a status-keyed check would break. Reported upstream
# by peer 832-Workflow-designer (their T-654); confirmed in-tree against this
# script before anything was changed. Zero instances here at the time of the
# fix — a latent fault with no evidence yet, which is the cheapest moment.
if [ -n "${TASK_FILE:-}" ] && [ -f "$TASK_FILE" ] \
   && [ "$(dirname "$TASK_FILE")" = "$TASKS_DIR/completed" ]; then
    _sed_i "s/^horizon:.*/horizon: null/" "$TASK_FILE"
fi

# === CLOSE-STAGING POSTCONDITION (T-4094, peer dimitri-mint-dev G-012) ===
#
# A task this run moved into completed/ leaves the run STAGED: the completed
# file and its episodic are in the index, whatever their state before. Every
# earlier close guard (T-1523 git mv, T-2864 reconcile, T-1863 orphan check)
# starts from "is the source tracked?", so a task created and closed between
# two commits — plain `mv`, nothing staged — fell through all of them and its
# files stayed untracked for weeks: invisible to dup-task-scan (reads the
# index) and to the handover commit (pathspec-scoped, T-3090).
#
# Staged, not committed: this script runs inside Watchtower's decide window
# and beside other workers sharing one index. The hint names the exact
# pathspec, so `git commit -- <paths>` takes these files and nothing else.
if [ -n "${_T4094_SRC:-}" ] && [ -n "${TASK_FILE:-}" ] && [ -f "$TASK_FILE" ] \
   && [ "$(dirname "$TASK_FILE")" = "$TASKS_DIR/completed" ] \
   && _t4777_own_repo; then
    _t4094_paths=()
    for _t4094_p in "$TASK_FILE" "$CONTEXT_DIR/episodic/$TASK_ID.yaml"; do
        [ -f "$_t4094_p" ] || continue
        _t4094_rel="${_t4094_p#"$PROJECT_ROOT"/}"
        git -C "$PROJECT_ROOT" add -- "$_t4094_rel" >/dev/null 2>&1 || true
        if git -C "$PROJECT_ROOT" ls-files --error-unmatch -- "$_t4094_rel" >/dev/null 2>&1; then
            _t4094_paths+=("$_t4094_rel")
        else
            echo -e "${YELLOW}WARNING: could not stage $_t4094_rel (ignored or index locked) — commit it by hand (T-4094)${NC}" >&2
        fi
    done
    if [ "${_T4094_SRC_AT_HEAD:-0}" = 1 ]; then
        _t4094_paths+=("${_T4094_SRC#"$PROJECT_ROOT"/}")
    fi
    [ "${#_t4094_paths[@]}" -gt 0 ] && _print_move_next_hint "$TASK_ID" "${_t4094_paths[@]}"
fi

echo ""
echo -e "${GREEN}=== Update Complete ===${NC}"
