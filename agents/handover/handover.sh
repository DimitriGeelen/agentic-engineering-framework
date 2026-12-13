#!/bin/bash
# Handover Agent - Mechanical Operations
# Creates handover documents for session continuity

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
FRAMEWORK_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
source "$FRAMEWORK_ROOT/lib/paths.sh"
# HANDOVER_DIR is overridable via env for hermetic testing (T-2366); in
# production it is unset, so the default below is used unchanged.
HANDOVER_DIR="${HANDOVER_DIR:-$CONTEXT_DIR/handovers}"

# ─── T-3028 (T-3025 GO, option 3): state-dump digest ───
#
# Three sections — Observation Inbox, Work in Progress, Awaiting Your Action —
# are 97.3% of a handover's bytes and are byte-identical between consecutive
# sessions. That is what makes .context/handovers 68% of the semantic corpus and
# 79% of its growth. Digested, each becomes: its own total, the command that
# regenerates it in full, and the top N entries.
#
# What is NOT touched: the 14 narrative sections. The cold-reader probe (T-3025
# IW-2) showed narrative is the payload — "what must you not do", "name a decision
# and its reasoning" were answered correctly from the digest alone. What it loses
# is a queue snapshot that is stale the moment it is written and that every
# consumer re-derives anyway.
#
# HANDOVER_DIGEST=0 restores the full dumps. Subtraction before construction, and
# reversible by construction, is why this candidate was ordered ahead of the
# 10x binary-quantization build.
source "$FRAMEWORK_ROOT/lib/config.sh" 2>/dev/null || true
if declare -f fw_config >/dev/null 2>&1; then
    HANDOVER_DIGEST=$(fw_config HANDOVER_DIGEST 2>/dev/null || echo 1)
    DIGEST_TOP_N=$(fw_config HANDOVER_DIGEST_TOP_N 2>/dev/null || echo 5)
else
    HANDOVER_DIGEST="${FW_HANDOVER_DIGEST:-1}"
    DIGEST_TOP_N="${FW_HANDOVER_DIGEST_TOP_N:-5}"
fi
case "$DIGEST_TOP_N" in ''|*[!0-9]*) DIGEST_TOP_N=5 ;; esac

# T-1461: Resolve Watchtower URL once for inline link rendering.
# Falls back to the literal port file or 3000 if `fw watchtower url` fails — the
# handover should never crash if Watchtower isn't running. Renders as plain text
# (just the task ID) when WT_URL is empty.
WT_URL=$("$FRAMEWORK_ROOT/bin/fw" watchtower url 2>/dev/null | head -1 || true)
if [ -z "$WT_URL" ]; then
    WT_URL=""  # explicit empty → renderer skips link wrapping
fi

# Colors provided by lib/colors.sh (via paths.sh chain)

_resolve_commit_task() {
    # If task already set by --task flag, keep it
    if [ -n "$COMMIT_TASK" ]; then return; fi
    # T-1477: Check T-012 in active/ ONLY. The original code matched completed/
    # too, so every handover commit carried "T-012" even after that task was
    # closed long ago — producing a recurring "Task T-012 is closed" warning
    # from pre-commit. The auto-create branch below handles "no active handover
    # task" correctly.
    if [ -n "$(ls "$TASKS_DIR/active/T-012-"*.md 2>/dev/null)" ]; then
        COMMIT_TASK="T-012"
        return
    fi
    # Reuse the dedicated handover task: the exact slug the auto-create below
    # produces, in active/ only (T-1477). T-4230: the old '*handover*' glob over
    # active+completed matched any task whose title mentions handover (bug
    # reports about it), so commits were labelled with an unrelated task.
    local handover_task
    handover_task=$(find "$TASKS_DIR/active" -maxdepth 1 -name 'T-*-session-handover-maintenance.md' -type f 2>/dev/null | sort | head -1)
    if [ -n "$handover_task" ]; then
        COMMIT_TASK=$(basename "$handover_task" | grep -oE "T-[0-9]+" | head -1)
        if [ -n "$COMMIT_TASK" ]; then return; fi
    fi
    # Auto-create a handover maintenance task for this project
    if [ -x "$FRAMEWORK_ROOT/agents/task-create/create-task.sh" ]; then
        local create_output
        create_output=$(PROJECT_ROOT="$PROJECT_ROOT" "$FRAMEWORK_ROOT/agents/task-create/create-task.sh" \
            --name "Session handover maintenance" --type build --owner agent \
            --description "Ongoing task for session handover commits" 2>&1)
        COMMIT_TASK=$(echo "$create_output" | grep "^ID:" | awk '{print $2}')
        if [ -n "$COMMIT_TASK" ]; then
            echo -e "${CYAN}Auto-created handover task: $COMMIT_TASK${NC}"
            return
        fi
    fi
    # Absolute fallback — use T-000 placeholder (will pass hook regex)
    # Note: focused task fallback was removed (T-556) — handover commits
    # are session-level and must never borrow a work task's ID.
    COMMIT_TASK="T-000"
}

# T-4196 (832 OBS-413): what a push is about to do, computed once so the
# announcement, the --no-push notice and the push loop agree. Sets
# _ps_branch, _ps_targets (space-separated, same origin-only rule as the loop
# below: T-1255/T-1474) and _ps_count (commits on HEAD the first target's
# tracking ref does not have; local view, no fetch).
_push_summary() {
    _ps_branch=$(git -C "$PROJECT_ROOT" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "?")
    local _n _origin=false
    _n=$(git -C "$PROJECT_ROOT" remote 2>/dev/null | wc -l)
    git -C "$PROJECT_ROOT" remote 2>/dev/null | grep -qx 'origin' && _origin=true
    if [ "$_origin" = true ] && [ "$_n" -gt 1 ]; then
        _ps_targets="origin"
    else
        _ps_targets=$(git -C "$PROJECT_ROOT" remote 2>/dev/null | tr '\n' ' ')
        _ps_targets="${_ps_targets% }"
    fi
    local _first="${_ps_targets%% *}"
    if [ -n "$_first" ] && git -C "$PROJECT_ROOT" rev-parse -q --verify "refs/remotes/$_first/$_ps_branch" >/dev/null 2>&1; then
        _ps_count=$(git -C "$PROJECT_ROOT" rev-list --count "refs/remotes/$_first/$_ps_branch..HEAD" 2>/dev/null || echo "?")
        _ps_where="not yet on $_first"
    else
        _ps_count=$(git -C "$PROJECT_ROOT" rev-list --count HEAD 2>/dev/null || echo "?")
        _ps_where="branch not yet on ${_first:-any remote}"
    fi
}

# T-3798: commit and push only when the handover lands inside PROJECT_ROOT.
# HANDOVER_DIR is env-overridable for hermetic tests (T-2366); a test that set
# it to a fixture but left PROJECT_ROOT on the real repo made the commit fail
# (pathspec outside the repo) while _push_to_remotes still pushed the real
# repo's HEAD to origin — twice, from inside the unit suite (T-3747 round 3).
_handover_dir_in_project() {
    local _hd _pr
    _hd=$(cd "$HANDOVER_DIR" 2>/dev/null && pwd -P) || return 1
    _pr=$(git -C "$PROJECT_ROOT" rev-parse --show-toplevel 2>/dev/null) || return 1
    _pr=$(cd "$_pr" 2>/dev/null && pwd -P) || return 1
    case "$_hd/" in
        "$_pr"/*) return 0 ;;
    esac
    return 1
}

_refuse_out_of_project_commit() {
    echo ""
    echo -e "${YELLOW}Skipping auto-commit and push (T-3798):${NC} HANDOVER_DIR=$HANDOVER_DIR is not inside the git repo at PROJECT_ROOT=$PROJECT_ROOT."
    echo "  The handover was written; nothing was committed or pushed. Set PROJECT_ROOT to the repo that holds HANDOVER_DIR, or pass --no-commit."
}

# T-5052: stage and commit the handover file(s), and record what happened in
# HANDOVER_COMMIT_STATUS (ok|failed) so no later line claims a commit that did
# not happen. A project that ignores .context/ but already tracks handovers
# (force-added by hand, as 050 did) gets its new handover force-added too; a
# project that tracks none is left alone and told why nothing was committed.
# $1: commit message; $2..: files. Needs GIT_AGENT.
_commit_handover_files() {
    local _msg="$1"; shift
    local _add=(add)
    if [ -n "$(git -C "$PROJECT_ROOT" ls-files -- "$HANDOVER_DIR" 2>/dev/null | head -1)" ]; then
        _add=(add -f)
    fi
    local _err
    if ! _err=$(git -C "$PROJECT_ROOT" "${_add[@]}" -- "$@" 2>&1); then
        HANDOVER_COMMIT_STATUS=failed
        echo -e "${RED}COMMIT FAILED (T-5052): the handover could not be staged — nothing was committed.${NC}"
        echo "  git: $(printf '%s\n' "$_err" | grep -v '^hint:' | head -2 | tr '\n' ' ')"
        echo "  The handovers directory is gitignored and holds no tracked handover. To track handovers, force-add one once: git add -f $HANDOVER_DIR/LATEST.md"
        return 1
    fi
    # T-5340: skip the post-commit last_update bump so the handover task file
    # is not left modified by the handover's own commit.
    if PROJECT_ROOT="$PROJECT_ROOT" FW_COMMIT_SKIP_TASK_BUMP=1 "$GIT_AGENT" commit -m "$_msg" -- "$@"; then
        HANDOVER_COMMIT_STATUS=ok
    else
        HANDOVER_COMMIT_STATUS=failed
        echo -e "${RED}COMMIT FAILED (T-5052): the handover commit did not go through (see the git output above) — nothing was committed.${NC}"
        return 1
    fi
}

# T-2588: Shared push leg for both normal handovers and --checkpoint commits.
# Checkpoint commits previously accumulated locally with no push — exactly the
# state a checkpoint exists to protect gets stranded if the session dies or
# the budget gate blocks a later push (T-2587). Push failures are warnings,
# never a silent skip: the caller sees explicit WARNING lines either way.
_push_to_remotes() {
    _push_summary
    echo ""
    # T-5051: project-level opt-out. On some consumers a push deploys, so the
    # push is the operator's decision. Every --commit path (pre-compact hook,
    # checkpoint auto-handover, fw handover --commit) reaches the push only
    # through this function, so this one check covers them all. Standing
    # config, not a bypass, so it is not written to the bypass log.
    local _hp
    if declare -f fw_config >/dev/null 2>&1; then
        _hp=$(fw_config HANDOVER_PUSH 1 2>/dev/null || echo 1)
    else
        _hp="${FW_HANDOVER_PUSH:-1}"
    fi
    case "$_hp" in
        0|false|False|FALSE|no|off)
            if [ "${HANDOVER_COMMIT_STATUS:-}" = failed ]; then
                echo "  Push skipped: HANDOVER_PUSH=0 for this project — and the handover was NOT committed (COMMIT FAILED above, T-5052)"
            else
                echo "  Push skipped: HANDOVER_PUSH=0 for this project — committed locally only (T-5051)"
            fi
            return 0
            ;;
    esac
    # T-4196: --no-push is an explicit, logged opt-out. Push stays the default
    # (CLAUDE.md §Session End, T-1144) — operator ruling 2026-10-13 on 832 OBS-413.
    if [ "$NO_PUSH" = true ]; then
        echo -e "${YELLOW}Not pushing (--no-push): branch $_ps_branch has $_ps_count commit(s) $_ps_where (remotes: ${_ps_targets:-none}). Push before ending the session: git push${NC}"
        local _np_log="$PROJECT_ROOT/.context/working/.gate-bypass-log.yaml"
        mkdir -p "$(dirname "$_np_log")"
        {
            echo "- timestamp: '$(date -u +"%Y-%m-%dT%H:%M:%SZ")'"
            echo "  task: '${COMMIT_TASK:-}'"
            echo "  flag: '--no-push'"
            echo "  caller: 'handover.sh'"
            echo "  reason: 'handover push opt-out, branch $_ps_branch, $_ps_count unpushed (T-4196)'"
        } >> "$_np_log"
        return 0
    fi
    echo -e "${CYAN}Pushing to remotes...${NC}"
    echo -e "${CYAN}Pushing branch $_ps_branch: $_ps_count commit(s) $_ps_where -> remotes: ${_ps_targets:-none}${NC}"
    _push_failed=false
    # T-1277 set 60s to bound an UNREACHABLE remote. But the wall-clock this
    # timeout actually has to cover is network + the pre-push hook, and the hook
    # runs an audit: measured 347s before T-3062 split the whole-tree scanners
    # out, ~59s after. At 60s the push was killed mid-gate every time — which is
    # indistinguishable from a clean exit here, because a killed push and a
    # blocked push both land in the same warning branch below. Seven commits sat
    # unpushed across four sessions on exactly that.
    #
    # So the number is not a network budget, it is `gate cost + network`, and it
    # needs real headroom above the gate or this returns the moment some check
    # grows. tests/unit/handover_push_timeout.bats pins the relationship; it is
    # the assertion, this comment is only the reason.
    #
    # T-3450: the static 300 above was itself an instance of exactly this
    # failure — 300 had ~241s of headroom over the gate at T-3062 (~59s) and
    # 32s of headroom by 2026-09-22 (gate grown to 268s), and three handovers
    # on 2026-09-24 were killed at exit 124 as a result. The default is now
    # derived per push from the measured gate cost (lib/prepush-lock-wait.sh,
    # fw_handover_push_timeout_default) instead of asserted once and left to
    # rot; an explicit FW_HANDOVER_PUSH_TIMEOUT still wins outright.
    _push_timeout_source="explicit FW_HANDOVER_PUSH_TIMEOUT"
    if [ -n "${FW_HANDOVER_PUSH_TIMEOUT:-}" ]; then
        _push_timeout="$FW_HANDOVER_PUSH_TIMEOUT"
    elif [ -f "$FRAMEWORK_ROOT/lib/prepush-lock-wait.sh" ]; then
        . "$FRAMEWORK_ROOT/lib/prepush-lock-wait.sh"
        _push_timeout=$(fw_handover_push_timeout_default "$PROJECT_ROOT")
        _push_timeout_source="derived from $PROJECT_ROOT/.context/audits/full-audit-timing.yaml"
    else
        _push_timeout=300
        _push_timeout_source="hardcoded fallback (lib/prepush-lock-wait.sh not found)"
    fi
    echo -e "  ${CYAN}Push timeout: ${_push_timeout}s (${_push_timeout_source})${NC}"
    # T-1255 (G-007): When >1 remote is configured AND `origin` is one of them,
    # push ONLY to origin; the other remotes are mirrors that `fw mirror sync`
    # fast-forwards from origin. Pushing directly to mirror remotes caused
    # mirror-ahead-of-origin divergence whenever origin briefly 502'd at handover
    # time (T-1253 inception, PL-036). T-5044: origin is GitHub since 2026-11-03;
    # OneDev (remote `onedev`) is the mirror.
    # T-1474: Guard against the no-origin case. If no remote is named `origin`,
    # there is no canonical source for OneDev to mirror from, so the assumption
    # that other remotes are "mirrors" is invalid — push to all of them.
    _remote_count=$(git -C "$PROJECT_ROOT" remote 2>/dev/null | wc -l)
    if git -C "$PROJECT_ROOT" remote 2>/dev/null | grep -qx 'origin'; then
        _has_origin=true
    else
        _has_origin=false
    fi
    while IFS= read -r remote_name; do
        [ -z "$remote_name" ] && continue
        if [ "$_has_origin" = true ] && [ "$_remote_count" -gt 1 ] && [ "$remote_name" != "origin" ]; then
            echo -e "  ${CYAN}Skipping $remote_name (mirror: fw mirror sync fast-forwards it from origin)${NC}"
            continue
        fi
        if timeout "$_push_timeout" git -C "$PROJECT_ROOT" push --follow-tags "$remote_name" HEAD 2>&1; then
            echo -e "  ${GREEN}Pushed to $remote_name ✓${NC}"
            _push_kind="success"
        else
            _exit=$?
            # T-3063: exit 124 is `timeout` killing the push, which means the
            # pre-push gate never reached a verdict. That is categorically not
            # the same event as a gate running to completion and refusing —
            # one is the absence of an answer, the other is an answer. They
            # shared this branch until now, which is why four sessions of
            # killed pushes read exactly like four sessions of refused ones.
            # Same distinction T-2930/OBS-221 drew for audit exit 75, applied
            # at the caller that does the bounding.
            if [ "$_exit" -eq 124 ]; then
                # T-3550: the kill bounded OUR PROCESS, not the remote's
                # transaction — the remote may already have accepted the ref.
                # Exit 124 is therefore indeterminate, not failed, and the one
                # predicate that resolves it is `ls-remote`. Do NOT substitute
                # `rev-list origin/<b>..HEAD`: the kill is exactly what stops
                # the tracking ref advancing, so that check agrees with the
                # wrong answer. See lib/push-resolve.sh.
                _resolution="indeterminate:not-checked"
                if [ -f "$FRAMEWORK_ROOT/lib/push-resolve.sh" ]; then
                    . "$FRAMEWORK_ROOT/lib/push-resolve.sh"
                    _resolution=$(fw_push_resolve_killed "$PROJECT_ROOT" "$remote_name" 60)
                fi
                case "$_resolution" in
                    landed)
                        # Not a failure. Saying otherwise sends the operator to
                        # redo finished work, which is how a real warning gets
                        # trained into noise.
                        _push_kind="success"
                        echo -e "  ${GREEN}Pushed to $remote_name ✓ (local git was killed at ${_push_timeout}s, but the remote had already accepted the ref — resolved via ls-remote, tracking ref repaired)${NC}"
                        echo -e "  ${YELLOW}NOTE: the push timeout is too tight for this repo — the work landed, but nothing else about this run was verified. Measure it: cd $(_fw_quote_word "$PROJECT_ROOT") && time $(_fw_cmd) audit --section structure${NC}" >&2
                        ;;
                    not-landed)
                        _push_kind="killed"
                        _push_failed=true
                        echo -e "  ${YELLOW}WARNING: Push to $remote_name was KILLED at ${_push_timeout}s (${_push_timeout_source}) — the pre-push gate did not finish, so NO verdict was produced (T-3063). The remote confirms it does NOT carry HEAD, so nothing landed.${NC}" >&2
                        echo -e "  ${YELLOW}         This is not 'the gate refused you'. Measure it: cd $(_fw_quote_word "$PROJECT_ROOT") && time $(_fw_cmd) audit --section structure${NC}" >&2
                        ;;
                    *)
                        # We could not ask. That is a third state and it gets
                        # its own words — reporting it as failed would be a
                        # guess wearing a verdict's clothes.
                        _push_kind="killed"
                        _push_failed=true
                        echo -e "  ${YELLOW}WARNING: Push to $remote_name was KILLED at ${_push_timeout}s (${_push_timeout_source}), and the remote could not be reached to find out whether it landed (${_resolution}).${NC}" >&2
                        echo -e "  ${YELLOW}         The outcome is UNKNOWN, not failed. Resolve it against the remote, NOT against the local tracking ref:${NC}" >&2
                        echo -e "  ${YELLOW}           git ls-remote $remote_name refs/heads/\$(git rev-parse --abbrev-ref HEAD)   # compare to: git rev-parse HEAD${NC}" >&2
                        ;;
                esac
            else
                _push_kind="refused"
                _push_failed=true
                echo -e "  ${YELLOW}WARNING: Push to $remote_name was REFUSED (exit ${_exit}) — a gate or the remote said no; its message is above.${NC}" >&2
            fi
            # T-3550: each branch above now owns this flag. It used to be set
            # unconditionally here, which is what made exit 124 a failure by
            # construction — there was no reachable path on which a killed push
            # could turn out to have worked, so the question was never asked.
        fi
    done < <(git -C "$PROJECT_ROOT" remote 2>/dev/null)

    # T-3063: remember the outcome. A success clears the streak; a failure
    # extends it. Only the origin push is worth recording — mirrors are skipped
    # above, so _push_kind reflects origin whenever origin was attempted.
    if [ -f "$FRAMEWORK_ROOT/lib/push-state.sh" ]; then
        . "$FRAMEWORK_ROOT/lib/push-state.sh"
        if [ "$_push_failed" = true ]; then
            fw_push_state_record "$PROJECT_ROOT" failure "${_push_kind:-unknown}" "${SESSION_ID:-}"
        else
            fw_push_state_record "$PROJECT_ROOT" success
        fi
    fi

    if [ "$_push_failed" = true ]; then
        echo -e "${YELLOW}Some pushes failed. Run 'git push' manually after resolving.${NC}"
    fi
}

# Parse arguments
SESSION_ID=""
AUTO_COMMIT=true
COMMIT_TASK=""
CHECKPOINT_MODE=false
NO_PUSH=false
while [[ $# -gt 0 ]]; do
    case $1 in
        --session) SESSION_ID="$2"; shift 2 ;;
        --commit) AUTO_COMMIT=true; shift ;;
        --no-commit) AUTO_COMMIT=false; shift ;;
        --no-push) NO_PUSH=true; shift ;;
        --task|-t) COMMIT_TASK="$2"; shift 2 ;;
        --owner) AGENT_OWNER="$2"; shift 2 ;;
        --emergency) AUTO_COMMIT=true; shift ;;  # Deprecated (D-028): treated as normal handover
        --checkpoint) CHECKPOINT_MODE=true; AUTO_COMMIT=true; shift ;;
        -h|--help)
            echo "Usage: handover.sh [options]"
            echo ""
            echo "Options:"
            echo "  --session ID   Use specific session ID (default: auto-generated)"
            echo "  --commit       Auto-commit handover via git agent (default)"
            echo "  --no-commit    Skip auto-commit"
            echo "  --no-push      Commit but do not push (logged Tier-2; push is the default, T-4196)"
            echo "  --task, -t ID  Task ID for commit (default: T-012)"
            echo "  --owner NAME   Agent/provider name (default: \$AGENT_OWNER or claude-code)"
            echo "  --checkpoint   Mid-session checkpoint (does not replace LATEST.md)"
            echo "  -h, --help     Show this help"
            exit 0
            ;;
        *) echo "Unknown option: $1"; exit 1 ;;
    esac
done

# Generate session ID if not provided
if [ -z "$SESSION_ID" ]; then
    SESSION_ID="S-$(date +%Y-%m%d-%H%M)"
fi

TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

# Ensure directories exist
mkdir -p "$HANDOVER_DIR"

# ─── T-3027 (OBS-276): classify .tasks/active/ by status, not by directory ───
#
# `tasks_active:` used to be every file in .tasks/active/ with its `id:` read and
# its `status:` ignored. But .tasks/active/ is a directory, not a state: it holds
# captured (parked), started-work, issues, and partial-complete (work-completed,
# awaiting a human) side by side. The field therefore asserted ~119 tasks were
# active when ~37 were in flight.
#
# That was survivable while the Work in Progress dump appeared a few hundred lines
# below and carried per-task Status — a reader hitting the contradiction believed
# the dump. T-3025's GO elides that dump, which promotes this frontmatter to the
# only carrier of task state. The IW-2 probe measured the consequence directly:
# given the digest alone, the reader read 82 parked tasks as live work and named
# one as in-progress, with high confidence.
#
# Filtering alone would be lossy — a parked or awaiting-review task is still worth
# surfacing — so the states the old field absorbed get their own fields. Union of
# the four equals the directory listing; nothing is dropped.
#
#
# T-4169: `captured` is split on horizon. Parked means horizon next/later only; a
# captured task with horizon now (or none — `now` is the default) is ready work
# and goes to READY_TASKS. Mapping it to parked hid ring20's bug T-2215 for 9 days.
#
# Sets: ACTIVE_TASKS, READY_TASKS, PARKED_TASKS, AWAITING_REVIEW_TASKS,
# UNKNOWN_STATUS_TASKS.
classify_active_tasks() {
    ACTIVE_TASKS=""; READY_TASKS=""; PARKED_TASKS=""; AWAITING_REVIEW_TASKS=""; UNKNOWN_STATUS_TASKS=""
    local f task_id task_status task_horizon
    shopt -s nullglob
    for f in "$TASKS_DIR/active"/*.md; do
        [ -f "$f" ] || continue
        task_id=$({ grep "^id:" "$f" 2>/dev/null || true; } | head -1 | cut -d: -f2 | tr -d ' ')
        [ -n "$task_id" ] || continue
        task_status=$({ grep "^status:" "$f" 2>/dev/null || true; } | head -1 | cut -d: -f2 | tr -d ' ')
        task_horizon=$({ grep "^horizon:" "$f" 2>/dev/null || true; } | head -1 | cut -d: -f2 | tr -d " \"'")
        case "$task_status" in
            started-work|issues) ACTIVE_TASKS="$ACTIVE_TASKS$task_id, " ;;
            captured)
                case "$task_horizon" in
                    next|later) PARKED_TASKS="$PARKED_TASKS$task_id, " ;;
                    *)          READY_TASKS="$READY_TASKS$task_id, " ;;
                esac ;;
            work-completed)      AWAITING_REVIEW_TASKS="$AWAITING_REVIEW_TASKS$task_id, " ;;
            # An unreadable or absent status is its own answer. Defaulting it into
            # `active` would turn a parse failure into a live-work assertion — the
            # exact class of silent wrongness this task exists to remove.
            *)                   UNKNOWN_STATUS_TASKS="$UNKNOWN_STATUS_TASKS$task_id, " ;;
        esac
    done
    shopt -u nullglob
    ACTIVE_TASKS="${ACTIVE_TASKS%, }"
    READY_TASKS="${READY_TASKS%, }"
    PARKED_TASKS="${PARKED_TASKS%, }"
    AWAITING_REVIEW_TASKS="${AWAITING_REVIEW_TASKS%, }"
    UNKNOWN_STATUS_TASKS="${UNKNOWN_STATUS_TASKS%, }"
}

# ─── Checkpoint Mode: lightweight mid-session snapshot ───
if [ "$CHECKPOINT_MODE" = true ]; then
    HANDOVER_FILE="$HANDOVER_DIR/CHECKPOINT-$SESSION_ID.md"
    echo -e "${CYAN}=== Checkpoint Handover ===${NC}"
    echo "Session: $SESSION_ID"

    classify_active_tasks   # T-3027: sets ACTIVE_TASKS + the three sibling lists
    ACTIVE_DETAILS=""
    shopt -s nullglob
    for f in "$TASKS_DIR/active"/*.md; do
        [ -f "$f" ] || continue
        task_id=$({ grep "^id:" "$f" 2>/dev/null || true; } | head -1 | cut -d: -f2 | tr -d ' ')
        task_name=$({ grep "^name:" "$f" 2>/dev/null || true; } | head -1 | cut -d: -f2- | sed 's/^ *//')
        task_status=$({ grep "^status:" "$f" 2>/dev/null || true; } | head -1 | cut -d: -f2 | tr -d ' ')
        task_wftype=$({ grep "^workflow_type:" "$f" 2>/dev/null || true; } | head -1 | cut -d: -f2 | tr -d ' ')
        # T-1461: render task as a Watchtower link when WT_URL is available.
        # Inception → /inception/T-XXX, otherwise → /review/T-XXX. Plain bold ID when WT_URL empty.
        if [ -n "$WT_URL" ]; then
            if [ "$task_wftype" = "inception" ]; then
                _link="[$task_id]($WT_URL/inception/$task_id)"
            else
                _link="[$task_id]($WT_URL/review/$task_id)"
            fi
        else
            _link="**$task_id**"
        fi
        ACTIVE_DETAILS="$ACTIVE_DETAILS- $_link: $task_name ($task_status)\n"
    done
    shopt -u nullglob

    UNCOMMITTED=$(git -C "$PROJECT_ROOT" status --porcelain 2>/dev/null | wc -l | tr -d ' ')
    RECENT_COMMITS=$(git -C "$PROJECT_ROOT" log -5 --pretty=format:"- %h %s" 2>/dev/null)

    cat > "$HANDOVER_FILE" << CHECKPOINT_EOF
---
session_id: $SESSION_ID
timestamp: $TIMESTAMP
enrichment_status: pending
type: checkpoint
tasks_active: [$ACTIVE_TASKS]
tasks_ready: [$READY_TASKS]
tasks_parked: [$PARKED_TASKS]
tasks_awaiting_review: [$AWAITING_REVIEW_TASKS]
tasks_unknown_status: [$UNKNOWN_STATUS_TASKS]
uncommitted_changes: $UNCOMMITTED
owner: ${AGENT_OWNER:-claude-code}
---

# Checkpoint: $SESSION_ID

## Active Tasks

$(echo -e "$ACTIVE_DETAILS")

## Recent Commits

$RECENT_COMMITS
CHECKPOINT_EOF

    echo -e "${GREEN}Checkpoint created: $HANDOVER_FILE${NC}"
    # Note: checkpoints do NOT replace LATEST.md

    # Reset tool counter
    if [ -f "$FRAMEWORK_ROOT/agents/context/checkpoint.sh" ]; then
        "$FRAMEWORK_ROOT/agents/context/checkpoint.sh" reset 2>/dev/null || true
    fi

    # Auto-commit
    if [ "$AUTO_COMMIT" = true ] && ! _handover_dir_in_project; then
        _refuse_out_of_project_commit
    elif [ "$AUTO_COMMIT" = true ]; then
        _resolve_commit_task
        GIT_AGENT=""
        if [ -f "$FRAMEWORK_ROOT/agents/git/git.sh" ]; then
            GIT_AGENT="$FRAMEWORK_ROOT/agents/git/git.sh"
        fi
        if [ -n "$GIT_AGENT" ]; then
            # T-3090: scope the commit by pathspec, not by the add. The add
            # bounds the index; without `--` the commit takes the WHOLE index,
            # including a concurrent session's staged-but-uncommitted work.
            # T-5052: the helper stages (force when handovers are tracked) and
            # records the outcome; a failure is printed, never hidden.
            _commit_handover_files "$COMMIT_TASK: Checkpoint handover $SESSION_ID" "$HANDOVER_FILE" || true
            # T-2588: push immediately — checkpoints exist to survive session
            # death, so a checkpoint commit stranded locally defeats the point.
            _push_to_remotes
        fi
    fi
    exit 0
fi

# ─── Normal Mode ───
HANDOVER_FILE="$HANDOVER_DIR/$SESSION_ID.md"

# T-1522: Self-lock against concurrent normal-mode invocations. SESSION_ID is
# minute-precision so two callers in the same minute write to the same file;
# the cat > ... cat >> ... interleave produces duplicate sections (T-1520).
# Upstream pre-compact.sh now dedups, but checkpoint.sh and audit.sh have no
# shared dedup with pre-compact, so they could still race.
HANDOVER_LOCK="$HANDOVER_DIR/.handover.lock"
mkdir -p "$HANDOVER_DIR" 2>/dev/null
if command -v flock >/dev/null 2>&1; then
    exec 202>"$HANDOVER_LOCK"
    if ! flock -n 202; then
        echo -e "${YELLOW}Another handover is running — skipping this invocation${NC}" >&2
        exit 0
    fi
fi

echo -e "${CYAN}=== Handover Agent ===${NC}"
echo "Session: $SESSION_ID"
echo "Timestamp: $TIMESTAMP"
echo ""

# Step 1: Gather automatic data
echo -e "${YELLOW}Gathering state...${NC}"

# Get predecessor (previous handover)
PREDECESSOR=""
if [ -f "$HANDOVER_DIR/LATEST.md" ]; then
    PREDECESSOR=$(grep "^session_id:" "$HANDOVER_DIR/LATEST.md" 2>/dev/null | cut -d: -f2 | tr -d ' ')
fi

# Get active tasks — T-3027: classified by status, not by directory membership.
classify_active_tasks

# Get git info
UNCOMMITTED=$(git -C "$PROJECT_ROOT" status --porcelain 2>/dev/null | wc -l | tr -d ' ')
RECENT_COMMITS=$(git -C "$PROJECT_ROOT" log -5 --pretty=format:"- %h %s" 2>/dev/null)

# T-100144 (C3 of T-100139): branch divergence vs origin/master. Strand
# divergence is invisible at session boundaries (live strands were 215-248
# commits behind master before the inception measured them) — surface it in
# every handover, and nudge toward `fw integrate run` when merge-back is
# overdue (behind > FW_BRANCH_BEHIND_WARN, default 50, shared with the
# T-100143 doctor scan). Silent on master / detached / no origin/master.
# T-3783: semantic recall health — one line in the handover when red (index
# missing/stale/lagging, unimportable, canary miss, reindex job not seeded).
# Empty when green, so a healthy project's handover is unchanged.
VECIDX_LINE=""
if [ -f "$FRAMEWORK_ROOT/lib/vector-index-health.sh" ] && [ "${FW_HANDOVER_NO_INDEX_HEALTH:-0}" != "1" ]; then
    . "$FRAMEWORK_ROOT/lib/vector-index-health.sh"
    VECIDX_LINE=$(vector_index_health_summary 2>/dev/null || true)
fi

BRANCH_DIVERGENCE=""
MERGEBACK_NUDGE=""
if [ -f "$FRAMEWORK_ROOT/lib/branch-hygiene.sh" ]; then
    . "$FRAMEWORK_ROOT/lib/branch-hygiene.sh"
    _bd_out=$(fw_branch_divergence "$PROJECT_ROOT" 2>/dev/null || true)
    _bd_line=$(printf '%s\n' "$_bd_out" | grep '^divergence ' || true)
    if [ -n "$_bd_line" ]; then
        _bd_branch=$(echo "$_bd_line" | awk '{print $2}')
        _bd_ahead=$(echo "$_bd_line" | awk '{print $3}' | cut -d= -f2)
        _bd_behind=$(echo "$_bd_line" | awk '{print $4}' | cut -d= -f2)
        BRANCH_DIVERGENCE="**Branch:** \`$_bd_branch\` +${_bd_ahead} / −${_bd_behind} vs origin/master"

        # T-3026 (OBS-275): ahead-of-master is NOT push state, and the rule this
        # handover exists to serve is "do not end a session with unpushed commits".
        # A fully-pushed branch can be +131 vs master (unlanded by decision); a
        # fully-merged one can still hold unpushed commits. Reporting only the
        # vs-master delta answers a different question from the one that matters,
        # and reads as though it answered both. Surfaced unprompted by BOTH arms of
        # the T-3025 IW-2 probe, in a session that had just lost hours to exactly
        # this blind spot. Read from the local remote-tracking ref — no fetch, so
        # handover generation stays offline and cannot hang on an unreachable
        # remote; that ref is updated by our own pushes, which is precisely what
        # "did I push?" asks.
        _ps_ref="refs/remotes/origin/${_bd_branch}"
        if ! git -C "$PROJECT_ROOT" rev-parse --verify --quiet "$_ps_ref" >/dev/null 2>&1; then
            BRANCH_DIVERGENCE="$BRANCH_DIVERGENCE — **⚠ never pushed:** no \`origin/${_bd_branch}\` exists"
        else
            _ps_unpushed=$(git -C "$PROJECT_ROOT" rev-list --count \
                "origin/${_bd_branch}..HEAD" 2>/dev/null || true)
            case "$_ps_unpushed" in
                ""|*[!0-9]*)
                    BRANCH_DIVERGENCE="$BRANCH_DIVERGENCE — push state unknown" ;;
                0)
                    BRANCH_DIVERGENCE="$BRANCH_DIVERGENCE — in sync with \`origin/${_bd_branch}\`" ;;
                *)
                    BRANCH_DIVERGENCE="$BRANCH_DIVERGENCE — **⚠ ${_ps_unpushed} commit(s) NOT pushed** to \`origin/${_bd_branch}\`"
                    # T-3063: the count above is a snapshot and reads the same
                    # at "not yet" as at "stuck for four sessions". Only the
                    # streak can tell those apart, so when there is one, say
                    # so here — this line is what SessionStart injects, and it
                    # is the only place the next session is guaranteed to look.
                    if [ -f "$FRAMEWORK_ROOT/lib/push-state.sh" ]; then
                        . "$FRAMEWORK_ROOT/lib/push-state.sh"
                        _ps_stuck=$(fw_push_state_read "$PROJECT_ROOT" 2>/dev/null || true)
                        if [ -n "$_ps_stuck" ]; then
                            _ps_n=$(printf '%s\n' "$_ps_stuck" | grep -o 'failures=[0-9]*' | cut -d= -f2)
                            _ps_since=$(printf '%s\n' "$_ps_stuck" | grep -o 'since=[^ ]*' | cut -d= -f2)
                            _ps_kind=$(printf '%s\n' "$_ps_stuck" | grep -o 'kind=[^ ]*' | cut -d= -f2)
                            BRANCH_DIVERGENCE="$BRANCH_DIVERGENCE

**🛑 THE PUSH IS STUCK, not merely pending.** It has failed **${_ps_n} sessions in a row**, since \`${_ps_since}\`. Those ${_ps_unpushed} commit(s) exist in exactly one place — this working copy. $(fw_push_state_advice "$_ps_kind")"
                        fi
                    fi
                    ;;
            esac
        fi
        # T-3194: the nudge is the single most-read line in a handover — it is
        # what SessionStart injects into the next session. Naming a literal
        # `master` there hands the next agent an instruction that merges the
        # older tree into the newer one, with the framework's own authority
        # behind it. It has to name the branch the divergence was measured from.
        _bd_devname=$(_fw_bh_dev_name "$PROJECT_ROOT")
        if printf '%s\n' "$_bd_out" | grep -q '^fork '; then
            # T-100195: bidirectional fork — a bare `git merge origin/<target>`
            # conflicts (T-100194 origin: 100+ conflicts). Reconcile while small,
            # do NOT recommend a one-way `fw integrate` (it cannot absorb the
            # ${_bd_behind} commits the target has that this branch lacks).
            MERGEBACK_NUDGE="**⚠ Branch has FORKED from origin/${_bd_devname}:** \`$_bd_branch\` is +${_bd_ahead} ahead AND −${_bd_behind} behind (threshold ${FW_BRANCH_BEHIND_WARN:-50}). This is a bidirectional fork, not a lag — a go-live \`git merge origin/${_bd_devname}\` will conflict. Reconcile now while the fork is small: merge origin/${_bd_devname} INTO this branch and resolve, or reset to origin/${_bd_devname} if the unique commits are already landed. (RCA T-100194; safe go-live path: T-100195 Leg 2.)"
        elif printf '%s\n' "$_bd_out" | grep -q '^nudge '; then
            MERGEBACK_NUDGE="**Merge-back overdue:** \`$_bd_branch\` is ${_bd_behind} commits behind origin/${_bd_devname} (threshold ${FW_BRANCH_BEHIND_WARN:-50}) — land the strand with \`fw integrate run ${_bd_devname} --push\` before starting new work."
        fi
    fi
fi

# Get tasks touched recently (modified in last day)
TASKS_TOUCHED=""
while IFS= read -r f; do
    task_id=$({ grep "^id:" "$f" 2>/dev/null || true; } | head -1 | cut -d: -f2 | tr -d ' ')
    if [ -n "$task_id" ]; then
        TASKS_TOUCHED="$TASKS_TOUCHED$task_id, "
    fi
done < <(find "$TASKS_DIR" -name "*.md" -mmin -1440 -type f 2>/dev/null)
TASKS_TOUCHED="${TASKS_TOUCHED%, }"

# Step 1.5: EPISODIC COMPLETENESS GATE
# Check that recently completed tasks have enriched episodic summaries
echo ""
echo -e "${YELLOW}Checking episodic completeness...${NC}"

EPISODIC_DIR="$CONTEXT_DIR/episodic"
EPISODIC_WARNINGS=()

# Find completed tasks modified in last 24 hours (likely completed this session)
shopt -s nullglob
for f in "$TASKS_DIR/completed"/*.md; do
    # Only check files modified in last day
    if [ -z "$(find "$f" -mmin -1440 2>/dev/null)" ]; then
        continue
    fi

    task_id=$({ grep "^id:" "$f" 2>/dev/null || true; } | head -1 | cut -d: -f2 | tr -d ' ')
    [ -z "$task_id" ] && continue

    episodic_file="$EPISODIC_DIR/${task_id}.yaml"

    # Check 1: Does episodic file exist?
    if [ ! -f "$episodic_file" ]; then
        EPISODIC_WARNINGS+=("$task_id: Missing episodic summary")
        continue
    fi

    # Check 2: Is it enriched (not pending)?
    enrichment_status=$(grep "^enrichment_status:" "$episodic_file" 2>/dev/null | cut -d: -f2 | tr -d ' ')

    if [ "$enrichment_status" = "pending" ]; then
        EPISODIC_WARNINGS+=("$task_id: Episodic not enriched (status: pending)")
    elif [ -z "$enrichment_status" ]; then
        # Old format without enrichment_status - check if summary is empty
        summary_line=$(grep -A 1 "^summary:" "$episodic_file" | tail -1)
        if echo "$summary_line" | grep -qE '^\s*>\s*$|\[TODO'; then
            EPISODIC_WARNINGS+=("$task_id: Episodic has empty/TODO summary")
        fi
    fi
done
shopt -u nullglob

# Report episodic warnings
if [ ${#EPISODIC_WARNINGS[@]} -gt 0 ]; then
    echo -e "${YELLOW}⚠ EPISODIC CONTEXT GAPS DETECTED${NC}"
    echo ""
    for warning in "${EPISODIC_WARNINGS[@]}"; do
        echo "  - $warning"
    done
    echo ""
    echo "These gaps will cause context loss. Consider:"
    echo "  - Run: ./agents/context/context.sh generate-episodic T-XXX"
    echo "  - Then enrich the [TODO] sections before this handover"
    echo ""
else
    echo -e "${GREEN}✓ All recent completed tasks have enriched episodics${NC}"
fi

# Step 1.6: Observation inbox status
INBOX_FILE="$CONTEXT_DIR/inbox.yaml"
PENDING_OBS=0
URGENT_OBS=0
if [ -f "$INBOX_FILE" ]; then
    # T-2932: parse, do not grep. `grep -c 'status: pending'` counts the string
    # ANYWHERE in the file, including inside an observation's own text. That was
    # correct for as long as no observation quoted it — and it stopped being
    # correct the same hour it was written down: OBS-233, filed to record the
    # risk, quotes the string and pushed the count from 118 to 119. The latent
    # case went live on the act of describing it.
    PENDING_OBS=$(VALIDATE_FILE="$INBOX_FILE" python3 -c "
import os, sys
try:
    import yaml
    with open(os.environ['VALIDATE_FILE']) as f:
        d = yaml.safe_load(f) or {}
    print(sum(1 for o in (d.get('observations') or [])
              if isinstance(o, dict) and o.get('status') == 'pending'))
except Exception as e:
    print('handover: could not read the observation inbox (%s)' % e.__class__.__name__, file=sys.stderr)
    print(0)
" 2>/dev/null) || PENDING_OBS=0
    # T-2927: parse the YAML, do not guess its indentation. The previous form
    # split on `\n  - ` — the 2-space list indent used by patterns.yaml, NOT the
    # column-0 form inbox.yaml actually uses. T-2514 named that exact mismatch
    # and fixed it in audit.sh; this site and the listing block below were never
    # swept (L-533: a sibling sweep with no enumerating guard cannot tell
    # "converted the ones we found" from "converted all of them").
    #
    # Measured before repair: this returned 1 urgent against a true count of 3.
    # Reported by 832 as latent in their tree, where it always returned 0 —
    # actively miscounting in ours, which is worse: 0 reads as "none", 1 reads
    # as a working counter.
    URGENT_OBS=$(VALIDATE_FILE="$INBOX_FILE" python3 -c "
import os, sys
try:
    import yaml
    with open(os.environ['VALIDATE_FILE']) as f:
        d = yaml.safe_load(f) or {}
    obs = d.get('observations') or []
    print(sum(1 for o in obs
              if isinstance(o, dict)
              and o.get('status') == 'pending'
              and o.get('urgent') is True))
except Exception as e:
    # Loud, not silent: a swallowed parse error here prints 0 and reads as
    # 'no urgent observations', which is the failure this task exists to fix.
    print('WARN: could not parse %s for urgent count: %s' % (os.environ['VALIDATE_FILE'], e), file=sys.stderr)
    print(0)
" || echo 0)
fi

if [ "$PENDING_OBS" -gt 0 ]; then
    if [ "$URGENT_OBS" -gt 0 ]; then
        echo -e "${YELLOW}⚠ Observation inbox: $PENDING_OBS pending ($URGENT_OBS urgent)${NC}"
    else
        echo -e "${CYAN}Observation inbox: $PENDING_OBS pending${NC}"
    fi
    echo "  Run: $(_emit_user_command "note triage")"
else
    echo -e "${GREEN}✓ Observation inbox clean${NC}"
fi

# Step 1.7: Gaps register status
# T-397: Unified concerns register (was gaps.yaml)
GAPS_FILE="$CONTEXT_DIR/project/concerns.yaml"
# Fallback to gaps.yaml for backward compat
[ -f "$GAPS_FILE" ] || GAPS_FILE="$CONTEXT_DIR/project/gaps.yaml"
WATCHING_GAPS=0
if [ -f "$GAPS_FILE" ]; then
    # T-5783: an unreadable register is said, not read as zero watching
    WATCHING_GAPS=$(grep -c 'status: watching' "$GAPS_FILE" 2>/dev/null); _t5783_rc=$?
    if [ "$_t5783_rc" -gt 1 ]; then
        echo -e "${YELLOW}Concerns register unreadable: $GAPS_FILE${NC}" >&2
        WATCHING_GAPS=0
    fi
    if [ "$WATCHING_GAPS" -gt 0 ]; then
        echo -e "${CYAN}Concerns register: $WATCHING_GAPS watching${NC}"
    fi
fi

# Step 1.8: Token usage (T-805, T-829)
TOKEN_USAGE=""
TOKEN_TOTAL=""
TOKEN_TURNS=""
TOKEN_CACHE_HIT=""
TOKEN_INPUT=""
TOKEN_CACHE_READ=""
TOKEN_CACHE_CREATE=""
TOKEN_OUTPUT=""
if [ -f "$FRAMEWORK_ROOT/lib/costs.sh" ]; then
    TOKEN_DATA=$(FRAMEWORK_ROOT="$FRAMEWORK_ROOT" PROJECT_ROOT="$PROJECT_ROOT" \
        bash -c 'source "$FRAMEWORK_ROOT/lib/colors.sh" 2>/dev/null; source "$FRAMEWORK_ROOT/lib/costs.sh"; costs_main current 2>/dev/null' || true)
    if [ -n "$TOKEN_DATA" ]; then
        TOKEN_TOTAL=$(echo "$TOKEN_DATA" | grep "^Total:" | awk '{print $2}')
        TOKEN_TURNS=$(echo "$TOKEN_DATA" | grep "^Turns:" | awk '{print $2}' | tr -d ',')
        TOKEN_CACHE_HIT=$(echo "$TOKEN_DATA" | grep "^  Cache Rd:" | awk '{print $3}')
        TOKEN_INPUT=$(echo "$TOKEN_DATA" | grep "^  Input:" | awk '{print $2}')
        TOKEN_CACHE_READ=$(echo "$TOKEN_DATA" | grep "^  Cache Rd:" | awk '{print $3}')
        TOKEN_CACHE_CREATE=$(echo "$TOKEN_DATA" | grep "^  Cache Cr:" | awk '{print $3}')
        TOKEN_OUTPUT=$(echo "$TOKEN_DATA" | grep "^  Output:" | awk '{print $2}')
        TOKEN_USAGE="${TOKEN_TOTAL:-0} tokens, ${TOKEN_TURNS:-0} turns"
    fi
fi

# Step 1.9: Session quality metrics (T-831)
METRICS_CPT=""
METRICS_FCT=""
METRICS_FTC=""
METRICS_FTC_RATE=""
METRICS_EDIT_BURSTS=""
METRICS_PTR=""
# Per-session deltas (T-850)
S_METRICS_CPT=""
S_METRICS_TURNS=""
S_METRICS_COMMITS=""
S_METRICS_FTC=""
S_METRICS_FTC_RATE=""
S_METRICS_EDIT_BURSTS=""
S_METRICS_PTR=""
if [ -f "$FRAMEWORK_ROOT/agents/context/session-metrics.sh" ]; then
    bash "$FRAMEWORK_ROOT/agents/context/session-metrics.sh" 2>/dev/null || true
    METRICS_FILE="$CONTEXT_DIR/working/.session-metrics.yaml"
    if [ -f "$METRICS_FILE" ]; then
        METRICS_CPT=$(grep '^commits_per_turn:' "$METRICS_FILE" | awk '{print $2}')
        METRICS_FCT=$(grep '^first_commit_turn:' "$METRICS_FILE" | awk '{print $2}')
        METRICS_FTC=$(grep '^failed_tool_calls:' "$METRICS_FILE" | awk '{print $2}')
        METRICS_FTC_RATE=$(grep '^failed_tool_call_rate:' "$METRICS_FILE" | awk '{print $2}')
        METRICS_EDIT_BURSTS=$(grep '^edit_bursts:' "$METRICS_FILE" | awk '{print $2}')
        METRICS_PTR=$(grep '^productive_turns_ratio:' "$METRICS_FILE" | awk '{print $2}')
        # Per-session deltas (T-850)
        S_METRICS_TURNS=$(grep '^session_turns:' "$METRICS_FILE" | awk '{print $2}')
        S_METRICS_COMMITS=$(grep '^session_commits:' "$METRICS_FILE" | awk '{print $2}')
        S_METRICS_CPT=$(grep '^session_commits_per_turn:' "$METRICS_FILE" | awk '{print $2}')
        S_METRICS_FTC=$(grep '^session_failed_tool_calls:' "$METRICS_FILE" | awk '{print $2}')
        S_METRICS_FTC_RATE=$(grep '^session_failed_tool_call_rate:' "$METRICS_FILE" | awk '{print $2}')
        S_METRICS_EDIT_BURSTS=$(grep '^session_edit_bursts:' "$METRICS_FILE" | awk '{print $2}')
        S_METRICS_PTR=$(grep '^session_productive_turns_ratio:' "$METRICS_FILE" | awk '{print $2}')
    fi
fi

# Step 1.10: Discard manifest (T-2366, arc-012 S4)
# Write a category-level record of what compaction sheds (tool-results, model
# turns, working-set files) alongside the handover, so the operator can review
# post-hoc what the self-compacting model discarded. The continuous-run loop
# (pre-compact.sh / checkpoint.sh → handover.sh, unified under D-028) and the
# deprecated `--emergency` alias both route through this normal path. Best-effort:
# the helper never fails the handover (graceful degradation to a placeholder).
DISCARD_MANIFEST_LINE=""
# T-3051: -f + bash, not -x. This one was already dark on the origin host —
# discard-manifest.sh sat at 664 in the worktree, so the handover silently
# stopped emitting the manifest line and nothing reported it.
if [ -f "$FRAMEWORK_ROOT/agents/handover/discard-manifest.sh" ]; then
    if SESSION_ID="$SESSION_ID" HANDOVER_DIR="$HANDOVER_DIR" PROJECT_ROOT="$PROJECT_ROOT" \
        CONTEXT_DIR="$CONTEXT_DIR" bash "$FRAMEWORK_ROOT/agents/handover/discard-manifest.sh" \
        "$SESSION_ID" >/dev/null 2>&1; then
        DISCARD_MANIFEST_LINE="**Discard Manifest:** \`$SESSION_ID.discard-manifest.yaml\` (category-level compaction discards — T-2366)

"
    fi
fi

# Step 2: Create handover template
echo -e "${YELLOW}Creating handover document...${NC}"

# T-1216 / T-1212 follow-up: detect silent-session recovery invocations
# from session-silent-scanner.sh and prepend a banner so the next agent
# immediately knows this handover lacks live agent context.
if [ "${RECOVERED:-0}" = "1" ]; then
    RECOVERED_BANNER="> **[recovered, no agent context]** — this handover was auto-generated
> by the silent-session scanner, not by the originating agent. The original
> Claude Code session skipped SessionEnd (bug #17885 /exit, #20197 API 500,
> SIGKILL, or laptop sleep). Treat below as last-observed state only.
>
> - Recovered session ID: \`${RECOVERED_SESSION_ID:-unknown}\`
> - Idle age at recovery: \`${RECOVERED_AGE_MIN:-unknown} min\`
> - Transcript: \`${RECOVERED_TRANSCRIPT:-unknown}\`

"
else
    RECOVERED_BANNER=""
fi

# T-5666 (T-5016 slice 2): the operator-owned focus anchor leads the handover, and
# when it has goals the Suggested First Action is derived from them (first active
# task serving goal 1, then 2, 3; or it says none does). Rendered now, never stored
# counts. An empty anchor adds one line and leaves the mechanical fallback as it was.
ANCHOR_BRIEF=$(PROJECT_ROOT="$PROJECT_ROOT" PYTHONPATH="$FRAMEWORK_ROOT" \
    timeout 30 python3 "$FRAMEWORK_ROOT/lib/run_module.py" lib.anchor brief 2>/dev/null || true)
[ -n "$ANCHOR_BRIEF" ] && ANCHOR_BRIEF="${ANCHOR_BRIEF}

"
ANCHOR_FIRST_RC=0
ANCHOR_FIRST=$(PROJECT_ROOT="$PROJECT_ROOT" PYTHONPATH="$FRAMEWORK_ROOT" \
    timeout 30 python3 "$FRAMEWORK_ROOT/lib/run_module.py" lib.anchor first-action 2>/dev/null) \
    || ANCHOR_FIRST_RC=$?
# 0 = a task serves a goal, 1 = none serves (say so); anything else = use the fallback
if [ "$ANCHOR_FIRST_RC" -gt 1 ] || [ -z "$ANCHOR_FIRST" ]; then
    ANCHOR_FIRST=""
fi

cat > "$HANDOVER_FILE" << EOF
---
session_id: $SESSION_ID
timestamp: $TIMESTAMP
enrichment_status: pending
predecessor: $PREDECESSOR
tasks_active: [$ACTIVE_TASKS]
tasks_ready: [$READY_TASKS]
tasks_parked: [$PARKED_TASKS]
tasks_awaiting_review: [$AWAITING_REVIEW_TASKS]
tasks_unknown_status: [$UNKNOWN_STATUS_TASKS]
tasks_touched: [$TASKS_TOUCHED]
tasks_completed: []
uncommitted_changes: $UNCOMMITTED
token_usage: "${TOKEN_USAGE}"
token_input: "${TOKEN_INPUT}"
token_cache_read: "${TOKEN_CACHE_READ}"
token_cache_create: "${TOKEN_CACHE_CREATE}"
token_output: "${TOKEN_OUTPUT}"
commits_per_turn: "${METRICS_CPT}"
first_commit_turn: "${METRICS_FCT}"
failed_tool_calls: "${METRICS_FTC}"
failed_tool_call_rate: "${METRICS_FTC_RATE}"
edit_bursts: "${METRICS_EDIT_BURSTS}"
productive_turns_ratio: "${METRICS_PTR}"
session_turns: "${S_METRICS_TURNS}"
session_commits: "${S_METRICS_COMMITS}"
session_commits_per_turn: "${S_METRICS_CPT}"
session_failed_tool_calls: "${S_METRICS_FTC}"
session_failed_tool_call_rate: "${S_METRICS_FTC_RATE}"
session_edit_bursts: "${S_METRICS_EDIT_BURSTS}"
session_productive_turns_ratio: "${S_METRICS_PTR}"
owner: ${AGENT_OWNER:-claude-code}
session_narrative: ""
---

# Session Handover: $SESSION_ID

${ANCHOR_BRIEF}${DISCARD_MANIFEST_LINE}${RECOVERED_BANNER}## Where We Are

${BRANCH_DIVERGENCE}

$(python3 -c "
import subprocess, re, collections
# Build 'Where We Are' from recent commits
out = subprocess.check_output(
    ['git', '-C', '$PROJECT_ROOT', 'log', '--oneline', '-20', '--format=%s'],
    text=True, stderr=subprocess.DEVNULL).strip().splitlines()
# Extract unique task references and their descriptions
tasks_seen = collections.OrderedDict()
for line in out:
    m = re.match(r'(T-\d+):?\s*(.*)', line)
    if m and m.group(1) != 'T-012':
        tid = m.group(1)
        if tid not in tasks_seen:
            desc = m.group(2).strip().rstrip('.')
            if desc:
                tasks_seen[tid] = desc
items = list(tasks_seen.items())[:5]
if items:
    parts = [f'{t} ({d})' for t, d in items]
    count = len(items)
    more = len(tasks_seen) - count
    # T-4191 (832 OBS-452): this is mined from commit subjects, not authored —
    # say so, so a reader does not take it for the session's own account.
    summary = 'AUTO-MINED from commit subjects — VERIFY: Session worked on: ' + '; '.join(parts)
    if more > 0:
        summary += f'. Plus {more} more commit(s).'
    else:
        summary += '.'
    print(summary)
else:
    print('Session started. See Recent Commits below for activity.')
" 2>/dev/null || echo "See Recent Commits below for session activity.")

$(
# T-1661: Inject ## Current Arc section if arc-focus.yaml has a current_arc value.
# Empty / missing focus file → section omitted entirely (no empty header).
ARC_FOCUS_FILE="$PROJECT_ROOT/.context/working/arc-focus.yaml"
if [ -f "$ARC_FOCUS_FILE" ]; then
    cur_arc=$(grep -E '^current_arc:' "$ARC_FOCUS_FILE" 2>/dev/null | head -1 | awk -F': ' '{print $2}' | tr -d ' "')
    if [ -n "$cur_arc" ] && [ "$cur_arc" != "null" ]; then
        arc_yaml="$PROJECT_ROOT/.context/arcs/${cur_arc}.yaml"
        if [ -f "$arc_yaml" ]; then
            arc_name=$(awk -F': ' '/^name:/ {sub(/^name: /,""); print; exit}' "$arc_yaml")
            arc_status=$(awk -F': ' '/^status:/ {print $2; exit}' "$arc_yaml")
            # T-1880 (T-NEW-15): delegated to shared helper. Counts tasks via
            # union of `arc_id:` frontmatter + legacy `arc:<slug>` tag, using
            # the same library that backs /arcs, /tasks?arc, and audit's
            # stale-arc check. Replaces the tempfile workaround (L-396).
            # shellcheck disable=SC1091
            . "$FRAMEWORK_ROOT/lib/arc_membership.sh"
            task_count=$(PROJECT_ROOT="$PROJECT_ROOT" arc_tasks_for "$cur_arc" | grep -c . 2>/dev/null)
            [ -z "$task_count" ] && task_count=0
            echo "## Current Arc"
            echo ""
            echo "**${cur_arc}** — ${arc_name} (${arc_status}, ${task_count} task(s))"
            # T-4774: one WARNING line when the focus is old (AGE) or recent work
            # is not in it (DRIFT). Same predicate as fw doctor.
            _afh_days=$(fw_config ARC_FOCUS_STALE_DAYS 14 2>/dev/null || echo 14)
            _afh_out=$(python3 "$FRAMEWORK_ROOT/lib/arc_focus_health.py" --project-root "$PROJECT_ROOT" --days "$_afh_days" 2>/dev/null | grep -E '^(AGE|DRIFT)\|' || true)
            if [ -n "$_afh_out" ]; then
                _afh_msgs=$(printf '%s\n' "$_afh_out" | cut -d'|' -f2 | paste -sd ';' - | sed 's/;/; /g')
                echo ""
                echo "**WARNING:** arc focus may be stale — ${_afh_msgs}. Re-confirm with \`fw arc focus ${cur_arc}\` (refreshes focused_at) or clear it with \`fw arc focus --clear\`."
            fi
            echo ""
            echo "Run \`fw arc show ${cur_arc}\` for detail; \`fw arc focus --clear\` to drop focus."
            echo ""
        fi
    fi
fi

# T-1452 / G-053: surface ripe revisit_at deferrals (populated by daily
# revisit-due-scan.sh cron). Silent when the file is absent or empty.
REVISITS_FILE="$PROJECT_ROOT/.context/working/.revisits-due.txt"
if [ -s "$REVISITS_FILE" ]; then
    echo "## Revisits Ripe Today"
    echo ""
    while IFS= read -r line; do
        [ -z "$line" ] && continue
        echo "- $line"
    done < "$REVISITS_FILE"
    echo ""
fi

# T-2865: surface DEFER decisions carrying no revisit date. Its own heading, not
# extra lines above — "Ripe Today" asserts a date has arrived, and these have no
# date at all. Same absent-or-empty silence contract.
UNDATED_FILE="$PROJECT_ROOT/.context/working/.revisits-undated.txt"
if [ -s "$UNDATED_FILE" ]; then
    # T-5783: the file is non-empty (checked above), so count its lines directly
    _undated_n=$(wc -l < "$UNDATED_FILE" | tr -d '[:space:]')
    echo "## Deferred With No Revisit Date"
    echo ""
    echo "$_undated_n task(s) recorded a DEFER decision but carry no \`revisit_at\`, so"
    echo "nothing will ever surface them as ripe."
    echo ""
    echo "There is **no CLI verb** that sets this field — verified, not assumed"
    echo "(T-2865). To schedule a revisit, add \`revisit_at: YYYY-MM-DD\` to the task's"
    echo "frontmatter by hand; the template carries it commented out. Or close the"
    echo "task if the deferral is permanent."
    echo ""
    while IFS= read -r line; do
        [ -z "$line" ] && continue
        echo "- $line"
    done < "$UNDATED_FILE"
    echo ""
fi

# T-5227: the daily inception routing — overdue inceptions whose next step is the
# agent's (next actions) or a peer's (the agent sends the reminder; no cron does).
# Operator-owned ones go to fw operator pending and the approvals page instead.
_il_out=$(PROJECT_ROOT="$PROJECT_ROOT" python3 "$FRAMEWORK_ROOT/lib/inception_lifecycle.py" \
    --handover 2>/dev/null || true)
if [ -n "$_il_out" ]; then
    echo "$_il_out"
    echo ""
fi
)
## Work in Progress

EOF

# Add active tasks sorted by horizon (now > next > later)
TASKS_DIR_PY="$TASKS_DIR" WT_URL_PY="$WT_URL" PROJECT_ROOT_PY="$PROJECT_ROOT" \
FRAMEWORK_ROOT_PY="$FRAMEWORK_ROOT" \
FW_REGEN_CMD="$(_emit_user_command "task list --status started-work")" \
HANDOVER_DIGEST="$HANDOVER_DIGEST" DIGEST_TOP_N="$DIGEST_TOP_N" python3 << 'PYEOF' >> "$HANDOVER_FILE"
# T-1825: heredoc delimiter quoted ('PYEOF') so shellcheck doesn't lint Python
# `==` as bash (SC2284 false-positive). Shell vars now come in via env; no \$
# escapes needed inside the body.
import os, re, glob
import yaml

tasks_dir = os.environ["TASKS_DIR_PY"] + "/active"
WT_URL = os.environ.get("WT_URL_PY", "")  # T-1461: empty → plain task ID, no link


def extract_frontmatter_name(content):
    """T-3211: parse the YAML frontmatter for `name:` rather than a
    first-physical-line regex, which truncated folded/quoted multi-line
    name: values mid-sentence with an unclosed quote. Falls back to joining
    indented continuation lines when the frontmatter doesn't parse as YAML."""
    fm = re.search(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
    if fm:
        try:
            data = yaml.safe_load(fm.group(1))
            if isinstance(data, dict) and data.get('name'):
                return str(data['name']).strip()
        except Exception:
            pass
    lines = content.split('\n')
    for i, line in enumerate(lines):
        m = re.match(r'^name:\s*(.*)', line)
        if not m:
            continue
        parts = [m.group(1)]
        for cont in lines[i + 1:]:
            if cont[:1] in (' ', '\t') and cont.strip():
                parts.append(cont.strip())
            else:
                break
        joined = ' '.join(p.strip() for p in parts).strip()
        return joined.strip('"\'')
    return ''


def review_link(tid, name):
    """Render a [T-XXX](URL) link to /review/T-XXX, or plain bold ID if no WT_URL."""
    if WT_URL:
        return f'[{tid}]({WT_URL}/review/{tid}): {name}'
    return f'**{tid}**: {name}'

def inception_link(tid, name):
    if WT_URL:
        return f'[{tid}]({WT_URL}/inception/{tid}): {name}'
    return f'**{tid}**: {name}'

def extract_verdict(content):
    """T-1530: Extract GO/DEFER/NO-GO from ## Recommendation. H2+ terminator (L-293).
    T-1576: emit NO-REC when section is missing/empty (agent owes a recommendation)."""
    m = re.search(r'^## Recommendation\s*$(.*?)(?=^#{2,} |\Z)',
                  content, re.MULTILINE | re.DOTALL)
    if not m:
        return 'NO-REC'
    body = re.sub(r'<!--.*?-->', '', m.group(1), flags=re.DOTALL).strip()
    if not body:
        return 'NO-REC'
    v = re.search(r'\*\*Recommendation:\*\*\s*(NO-GO|GO|DEFER)\b',
                  body, re.IGNORECASE)
    return v.group(1).upper() if v else '?'

def is_bug_class(name, wf, tags):
    """T-4169: same rule as the RCA gate (update-task.sh check_rca_section):
    bug/bugfix/hotfix/rca/incident tag, or a defect word in the title that is
    not part of a hyphenated compound. Non-bug workflow types never qualify.
    T-5649: the exempt list matches check_rca_for_bugfix's (T-5634); pinned by
    tests/unit/t5634_rca_exempt_types.bats."""
    if wf in ('inception', 'specification', 'design', 'decommission'):
        return False
    if re.search(r'\b(feature|request|enhancement)\b', tags, re.I):
        return False
    if re.search(r'\b(bug|bugfix|hotfix|rca|incident)\b', tags, re.I):
        return True
    title = re.sub(r'\b(upstream )?(fix request|request to fix|ask to fix|fix proposal|'
                   r'proposal to fix|feature request|enhancement request|feature[^.]*fix)\b',
                   '', name, flags=re.I)
    return bool(re.search(r'(^|[^\w-])(fix|bug|rca|broken|crash|error|regression|fail|hotfix)'
                          r'([^\w-]|$)', title, re.I))


horizon_order = {'now': 0, 'next': 1, 'later': 2}
tasks = []

for f in sorted(glob.glob(os.path.join(tasks_dir, '*.md'))):
    with open(f) as fh:
        content = fh.read()
    tid = re.search(r'^id:\s*(.+)', content, re.M)
    tname = extract_frontmatter_name(content)
    tstatus = re.search(r'^status:\s*(.+)', content, re.M)
    thoriz = re.search(r'^horizon:\s*(.+)', content, re.M)
    twf = re.search(r'^workflow_type:\s*(.+)', content, re.M)
    if not tid:
        continue
    h = thoriz.group(1).strip() if thoriz else 'now'
    # T-1530: capture verdict while content is still loaded
    verdict = extract_verdict(content)
    # T-1619: capture workflow_type + Decision to filter DEFER'd inceptions from WIP.
    # Decision (recorded by fw inception decide) is the source of truth, not
    # Recommendation. T-1517's Deferred-Inceptions section uses the same regex.
    wf = twf.group(1).strip() if twf else ''
    dec_m = re.search(r'^\*\*Decision\*\*:\s*(GO|NO-GO|DEFER)\b', content, re.M)
    dec = dec_m.group(1) if dec_m else ''
    # T-3028: last_update drives "most recently touched" ordering in digest mode.
    # Ordering by task ID would surface whatever was filed most recently, which is
    # not the same as what was worked on most recently — and the latter is what a
    # reader resuming a session needs.
    tlu = re.search(r'^last_update:\s*[\'"]?([^\'"\s]+)', content, re.M)
    lu = tlu.group(1) if tlu else ''
    ttags = re.search(r'^tags:\s*(.*)', content, re.M)
    bug = is_bug_class(tname, wf, ttags.group(1) if ttags else '')
    tasks.append((horizon_order.get(h, 0), tid.group(1).strip(),
                  tname,
                  tstatus.group(1).strip() if tstatus else '',
                  h, verdict, wf, dec, lu, bug))

tasks.sort(key=lambda t: (t[0], t[1]))
current_horizon = None
# T-2160 (arc-009 horizon-axis-hardening, Slice 1, Q4 explicit-filter):
# Collect ALL work-completed tasks into a single bottom footer rather than
# flushing per-horizon. Previously each horizon group had its own
# "Awaiting Human Review" sub-section, interleaving 135+ partial-complete
# tasks with active WIP. Single bottom footer = primary signal first.
pending_completed = []

# T-3028: digest mode retains the N most recently touched, and refers the reader
# to the command that regenerates the rest. Identity for every in-flight task is
# already in frontmatter `tasks_active:` — and, since T-3027, it is finally true
# there, which is the precondition that makes eliding this dump safe rather than
# merely smaller. Two of the four rendered fields were constant across all 119
# entries anyway ("Next step: See task file", "Blockers: None" — 119/119; §11b).
digest = os.environ.get('HANDOVER_DIGEST', '1') != '0'
top_n = int(os.environ.get('DIGEST_TOP_N') or 5)

wip = []
for _, tid, tname, tstatus, h, verdict, wf, dec, lu, bug in tasks:
    # T-1619: DEFER'd inceptions are parked (decision is final, not WIP).
    # Skip from WIP — they are surfaced in the "Deferred Inceptions"
    # section below (T-1517) which already covers visibility.
    if wf == 'inception' and dec == 'DEFER':
        continue
    # T-2160: work-completed in active/ = partial-complete (Human ACs pending).
    # Collect into the single bottom footer; do NOT contribute to horizon buckets.
    if tstatus == 'work-completed':
        pending_completed.append((tid, tname, verdict, h))
        continue
    wip.append((tid, tname, tstatus, h, lu, bug))


def wip_rank(t):
    """T-4169: in-flight, then captured+now (ready), then everything else."""
    if t[2] in ('started-work', 'issues'):
        return 0
    if t[2] == 'captured' and t[3] == 'now':
        return 1
    return 2


total_wip = len(wip)
if digest and wip:
    # In-flight outranks ready (captured+now) outranks parked; within each, most
    # recently touched first. Two stable passes rather than one composite key:
    # last_update is a string, so it sorts descending by reverse= and cannot be
    # negated inside a tuple.
    wip.sort(key=lambda t: (t[4] or ''), reverse=True)
    wip.sort(key=wip_rank)
    # T-4169: a ready bug is never elided by the top-N cut — an untouched
    # captured+now bug otherwise loses to anything touched more recently and
    # never surfaces (ring20 T-2215, 9 days).
    kept = wip[:top_n]
    kept += [t for t in wip[top_n:] if t[5] and wip_rank(t) == 1]
    wip = kept
    print(f'Showing {len(wip)} of {total_wip} — in-flight first, then ready '
          f'(captured, horizon now; ready bugs always shown), then most recently '
          f'touched. Every in-flight task ID is in frontmatter `tasks_active:`, '
          f'every ready one in `tasks_ready:`.')
    print(f'Regenerate in full: `{os.environ.get("FW_REGEN_CMD") or "bin/fw task list --status started-work"}`')  # T-5304 builder
    print()

current_horizon = None
for tid, tname, tstatus, h, lu, bug in wip:
    if h != current_horizon:
        current_horizon = h
        print(f'<!-- horizon: {h} -->')
        print()
    # Auto-fill from git log for this task
    import subprocess
    last_action = 'See git log'
    try:
        gl = subprocess.check_output(
            ['git', '-C', os.environ["PROJECT_ROOT_PY"], 'log', '--oneline', '-1',
             '--grep=' + tid, '--format=%s'],
            text=True, stderr=subprocess.DEVNULL).strip()
        if gl:
            last_action = gl
    except Exception:
        pass
    print(f'### {tid}: {tname}')
    print(f'- **Status:** {tstatus} (horizon: {h})')
    print(f'- **Last action:** {last_action}')
    if not digest:
        # Constant across 119/119 entries when measured (§11b). Kept in full mode
        # so `HANDOVER_DIGEST=0` still carries the fields, but as [TODO] rather
        # than a filler that reads as answered (T-4191, 832 OBS-452).
        print(f'- **Next step:** [TODO] see task file')
        print(f'- **Blockers:** [TODO]')
    print()
    print()

# T-2160: single bottom footer (replaces per-horizon flush above).
# All work-completed tasks in active/ are partial-complete = Agent done,
# Human ACs pending. Surfaced explicitly per Q4 (not silent filter).
if pending_completed:
    print('<!-- partial-complete-footer -->')
    print(f'### Partial-Complete — awaiting human ({len(pending_completed)} tasks)')
    print()
    print('Agent ACs done. Human ACs pending — see "Awaiting Your Action" below.')
    print()
    # Group by horizon so the human can see which were most-recently active.
    by_h = {'now': [], 'next': [], 'later': []}
    for pc_tid, pc_name, pc_verdict, pc_h in pending_completed:
        by_h.setdefault(pc_h, []).append((pc_tid, pc_name, pc_verdict))
    for hk in ('now', 'next', 'later'):
        if not by_h.get(hk):
            continue
        print(f'**horizon: {hk}** ({len(by_h[hk])})')
        print()
        # T-3028: this footer re-lists the same set as "Awaiting Your Action"
        # below — the duplication is ~40% of what the two sections cost together.
        rows = by_h[hk]
        shown = rows[:top_n] if digest else rows
        for pc_tid, pc_name, pc_verdict in shown:
            print(f'- [{pc_verdict}] {review_link(pc_tid, pc_name)}')
        if digest and len(rows) > len(shown):
            print(f'- _…and {len(rows) - len(shown)} more at horizon {hk}. '
                  f'Full queue: `bin/fw review-queue`._')
        print()

# T-1461: render inception tasks awaiting decision with /inception/T-XXX links
# T-1517: split into "Awaiting Decision" (no recorded Decision) and "Deferred"
#         (Decision == DEFER) — DEFER'd inceptions are parked, not pending,
#         so labelling them as "Awaiting Decision" mismatches /approvals which
#         correctly filters by `decision == 'pending'`.
inception_pending = []
inception_deferred = []
# T-1619: tuple grew to 8 elements (verdict, wf, dec). Reuse the captured
# values; no need to re-read each task file.
for _, tid, tname, tstatus, h, _verdict, wf, dec, _lu, _bug in tasks:
    if tstatus == 'work-completed':
        continue
    if wf != 'inception':
        continue
    if dec == '':
        inception_pending.append((tid, tname))
    elif dec == 'DEFER':
        inception_deferred.append((tid, tname))
    # GO/NO-GO: in-flight close — sweep handles the move; skip both lists.

# T-5226: a pending inception whose Recommendation is EXPLORING is not awaiting
# a decision. Ask the shared predicate (lib/inception-readiness.sh
# inception_handoff_blockers) which of the two EXPLORING states it is in.
def _exploring_state(tid):
    import subprocess
    paths = glob.glob(os.path.join(tasks_dir, f'{tid}-*.md'))
    if not paths:
        return ''
    try:
        with open(paths[0]) as fh:
            if not re.search(r'\*\*Recommendation:\*\*\s*\**EXPLORING', fh.read()):
                return ''
        r = subprocess.run(
            ['bash', '-c', '. "$1/lib/inception-readiness.sh" && inception_handoff_blockers "$2"',
             '_', os.environ.get('FRAMEWORK_ROOT_PY', '.'), paths[0]],
            capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return ''
    for line in r.stdout.splitlines():
        kind = line.split('\t', 1)[0]
        if kind in ('exploring', 'ready-for-recommendation'):
            return kind
    return ''

inception_ready_for_rec = []
inception_exploring = []
_still_pending = []
for ip_tid, ip_name in inception_pending:
    _st = _exploring_state(ip_tid)
    if _st == 'ready-for-recommendation':
        inception_ready_for_rec.append((ip_tid, ip_name))
    elif _st == 'exploring':
        inception_exploring.append((ip_tid, ip_name))
    else:
        _still_pending.append((ip_tid, ip_name))
inception_pending = _still_pending

if inception_ready_for_rec:
    print('### Inceptions Ready for a Recommendation')
    print()
    print('Every IW question is disposed but the Recommendation still reads EXPLORING.')
    print('The agent writes GO, NO-GO or DEFER before the operator sees these (T-5226).')
    print()
    for ip_tid, ip_name in inception_ready_for_rec:
        print(f'- {ip_tid}: {ip_name} — ready for a recommendation')
    print()

if inception_exploring:
    print('### Inceptions Exploring — Not Ready for Decision')
    print()
    for ip_tid, ip_name in inception_exploring:
        print(f'- {ip_tid}: {ip_name}')
    print()

if inception_pending:
    print('### Inception Phases — Awaiting Decision')
    print()
    for ip_tid, ip_name in inception_pending:
        print(f'- {inception_link(ip_tid, ip_name)}')
    print()

if inception_deferred:
    print('### Deferred Inceptions — Watching for Recurrence')
    print()
    print('These inceptions reached a DEFER decision and are parked. They are')
    print('NOT awaiting a first decision. They re-surface for promotion if the')
    print('promotion criteria in their Recommendation block are met.')
    print()
    for ip_tid, ip_name in inception_deferred:
        print(f'- {inception_link(ip_tid, ip_name)}')
    print()
PYEOF

# Add inception section if any inception tasks exist
inception_count=0
shopt -s nullglob
for f in "$TASKS_DIR/active"/*.md; do
    [ -f "$f" ] || continue
    if grep -q "workflow_type: inception" "$f" 2>/dev/null; then
        inception_count=$((inception_count + 1))
    fi
done
shopt -u nullglob
if [ "$inception_count" -gt 0 ]; then
    {
        echo "## Inception Phases"
        echo ""
        echo "**$inception_count inception task(s) pending decision** — run \`fw inception status\` for details."
        echo ""
    } >> "$HANDOVER_FILE"
fi

# Step 2.1: Surface partial-complete tasks (T-372 — blind completion anti-pattern)
# Tasks that are work-completed but have unchecked Human ACs
PARTIAL_COMPLETE_SECTION=$(WT_URL_FOR_PYTHON="$WT_URL" \
    HANDOVER_DIGEST="$HANDOVER_DIGEST" DIGEST_TOP_N="$DIGEST_TOP_N" python3 << 'PCEOF'
import glob, re, os
import yaml

tasks_dir = os.environ.get("TASKS_DIR", ".tasks")
WT_URL = os.environ.get("WT_URL_FOR_PYTHON", "")


def extract_frontmatter_name(content):
    """T-3211: parse the YAML frontmatter for `name:` rather than a
    first-physical-line regex, which truncated folded/quoted multi-line
    name: values mid-sentence with an unclosed quote. Falls back to joining
    indented continuation lines when the frontmatter doesn't parse as YAML."""
    fm = re.search(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
    if fm:
        try:
            data = yaml.safe_load(fm.group(1))
            if isinstance(data, dict) and data.get('name'):
                return str(data['name']).strip()
        except Exception:
            pass
    lines = content.split('\n')
    for i, line in enumerate(lines):
        m = re.match(r'^name:\s*(.*)', line)
        if not m:
            continue
        parts = [m.group(1)]
        for cont in lines[i + 1:]:
            if cont[:1] in (' ', '\t') and cont.strip():
                parts.append(cont.strip())
            else:
                break
        joined = ' '.join(p.strip() for p in parts).strip()
        return joined.strip('"\'')
    return ''


def extract_verdict(content):
    """T-1530: Extract GO/DEFER/NO-GO from ## Recommendation. H2+ terminator (L-293).
    T-1576: emit NO-REC when section is missing/empty so the human knows the
    agent owes a recommendation (rather than seeing a bare '?' that conflates
    'no section' with 'verdict unparseable').
    """
    m = re.search(r'^## Recommendation\s*$(.*?)(?=^#{2,} |\Z)',
                  content, re.MULTILINE | re.DOTALL)
    if not m:
        return 'NO-REC'
    body = re.sub(r'<!--.*?-->', '', m.group(1), flags=re.DOTALL).strip()
    if not body:
        return 'NO-REC'
    v = re.search(r'\*\*Recommendation:\*\*\s*(NO-GO|GO|DEFER)\b',
                  body, re.IGNORECASE)
    return v.group(1).upper() if v else '?'

partial = []
for f in sorted(glob.glob(os.path.join(tasks_dir, "active", "*.md"))):
    with open(f) as fh:
        content = fh.read()
    if "status: work-completed" not in content:
        continue
    # Find ### Human section
    human_match = re.search(r'### Human\n(.*?)(?=\n### |\n## |\Z)', content, re.DOTALL)
    if not human_match:
        continue
    human_section = human_match.group(1)
    # T-1618: strip <!-- ... --> blocks before counting. The default task template
    # includes an Example AC inside a comment ("- [ ] [REVIEW] Dashboard renders
    # correctly") that must not register as a real unchecked AC. Mirrors the same
    # fix in bin/fw verify-acs (G-047).
    human_section = re.sub(r'<!--.*?-->', '', human_section, flags=re.DOTALL)
    unchecked = len(re.findall(r'^\s*-\s*\[ \]', human_section, re.M))
    if unchecked == 0:
        continue
    tid = re.search(r'^id:\s*(\S+)', content, re.M)
    tname = extract_frontmatter_name(content)
    if tid:
        # Extract first unchecked AC text (truncated)
        first_ac = re.search(r'^\s*-\s*\[ \]\s*(.+)', human_section, re.M)
        ac_preview = first_ac.group(1)[:60] if first_ac else "?"
        verdict = extract_verdict(content)
        partial.append((tid.group(1), tname if tname else "?", unchecked, ac_preview, verdict))

if partial:
    print("## Awaiting Your Action (Human)")
    print()
    print(f"**{len(partial)} task(s) with unchecked Human ACs.** These are waiting for you — not for agent cleanup.")
    # T-1540 iter3: clarify the [?] doc-promise. Partial-complete state requires a
    # Recommendation block (T-1529 structural gate), so [?] is rare and not expected
    # in this queue. The [?] is defensive only.
    print("Review each when ready. No urgency implied. Prefix is the agent's recommendation: `[GO]` confirm, `[DEFER]`/`[NO-GO]` decide. `[NO-REC]` means the agent never wrote a Recommendation block — task isn't ready for review yet (T-1576). (`[?]` would mean a partial-complete task slipped past the T-1529 recommendation gate — should not occur in normal flow.)")
    print()
    # T-3028: 48,355 B of a 265,888 B handover, and a snapshot of a queue that is
    # stale the moment it is written. GO-first matches `fw review-queue`'s own
    # ordering, so the retained head is the head of the queue the reader will open.
    _digest = os.environ.get('HANDOVER_DIGEST', '1') != '0'
    _top_n = int(os.environ.get('DIGEST_TOP_N') or 5)
    _rows = partial
    if _digest:
        _rows = sorted(partial, key=lambda r: (r[4] != 'GO', r[0]))[:_top_n]
        print(f"Showing {len(_rows)} of {len(partial)} (GO first). "
              f"Full queue, same order: `bin/fw review-queue`.")
        print()
    for tid, tname, count, preview, verdict in _rows:
        # T-1461: render review URL inline if Watchtower is reachable
        # T-1530: prefix with agent recommendation verdict
        if WT_URL:
            print(f"- [{verdict}] [{tid}]({WT_URL}/review/{tid}): {tname} ({count} unchecked)")
        else:
            print(f"- [{verdict}] **{tid}**: {tname} ({count} unchecked)")
        print(f"  - e.g.: {preview}")
    print()
PCEOF
)

if [ -n "$PARTIAL_COMPLETE_SECTION" ]; then
    echo "$PARTIAL_COMPLETE_SECTION" >> "$HANDOVER_FILE"
fi

# Add observation inbox status if any pending
if [ "$PENDING_OBS" -gt 0 ]; then
    {
        echo "## Observation Inbox"
        echo ""
        if [ "$URGENT_OBS" -gt 0 ]; then
            echo "**$PENDING_OBS pending observations ($URGENT_OBS urgent)** — run \`fw note triage\` before starting new work."
        else
            echo "**$PENDING_OBS pending observations** — review with \`fw note list\` or \`fw note triage\`."
        fi
        echo ""
        # List pending observation summaries.
        #
        # T-2927: parses the YAML rather than splitting on a guessed indent.
        # The previous form split on `\n  - ` and listed 1 of 112 pending
        # observations. One listed is worse than none: a zero could read as
        # "nothing to show", whereas a single well-formed entry under a
        # "112 pending" heading reads as a working section.
        #
        # The regex was only half of it. The other half — 832's, and the half
        # that keeps this class visible if the parse ever breaks again — is the
        # mismatch line below: a listing that emits fewer rows than the count it
        # just printed must SAY so. Without it, the section is well-formed and
        # complete-looking with its payload absent, and nothing anywhere reports
        # "listed 1 of 112".
        INBOX_FILE="$INBOX_FILE" PENDING_OBS="$PENDING_OBS" \
        HANDOVER_DIGEST="$HANDOVER_DIGEST" DIGEST_TOP_N="$DIGEST_TOP_N" python3 << 'PYEOF'
import os, sys

path = os.environ['INBOX_FILE']
claimed = int(os.environ.get('PENDING_OBS') or 0)
# T-3028: this section alone was 137,505 B of a 265,888 B handover.
digest = os.environ.get('HANDOVER_DIGEST', '1') != '0'
top_n = int(os.environ.get('DIGEST_TOP_N') or 5)

rows = []
err = None
try:
    import yaml
    with open(path) as f:
        d = yaml.safe_load(f) or {}
    for o in (d.get('observations') or []):
        if not isinstance(o, dict) or o.get('status') != 'pending':
            continue
        obs_id = o.get('id')
        text = o.get('text')
        if not obs_id or not text:
            continue
        rows.append((o.get('urgent') is True, obs_id, str(text).strip()))
except Exception as e:
    err = e

listed = len(rows)

if digest and rows:
    # Urgent first, then most recently captured — file order is capture order.
    shown = sorted(range(len(rows)), key=lambda i: (not rows[i][0], -i))[:top_n]
    shown = [rows[i] for i in shown]
    print(f"Showing {len(shown)} of {listed} (urgent first, then newest). "
          f"Full list: `bin/fw note triage`.")
    print("")
    for urgent, obs_id, text in shown:
        prefix = "[URGENT] " if urgent else ""
        # Digest the entry too — observation bodies run 400-1200 chars and the
        # first sentence is the finding; the rest is evidence the reader can go
        # get. Truncation is marked, never silent.
        body = text if len(text) <= 240 else text[:240].rstrip() + "…"
        print(f"- {prefix}{obs_id}: {body}")
else:
    for urgent, obs_id, text in rows:
        prefix = "[URGENT] " if urgent else ""
        print(f"- {prefix}{obs_id}: {text}")

if err is not None:
    print(f"- _Could not read the observation inbox ({err.__class__.__name__}). "
          f"{claimed} pending — run `fw note list`._")
elif listed < claimed:
    # Never silent. The count and the list disagreeing is itself the finding.
    # T-3028 note: this is about a PARSE shortfall, not the digest's deliberate
    # top-N. The digest announces its own truncation on the line above; this line
    # still means "entries we could not summarise at all", and must keep saying so.
    print("")
    print(f"_Listed {listed} of {claimed} pending — {claimed - listed} could not be "
          f"summarised (missing `id` or `text`). Run `fw note list` for the full set._")
PYEOF
        echo ""
    } >> "$HANDOVER_FILE"
fi

# Add gaps register summary if any watching
if [ "$WATCHING_GAPS" -gt 0 ]; then
    {
        echo "## Gaps Register"
        echo ""
        echo "**$WATCHING_GAPS concern(s) being watched** — see \`.context/project/concerns.yaml\`"
        echo ""
        python3 << PYEOF
import yaml
with open("$GAPS_FILE") as f:
    data = yaml.safe_load(f)
# T-397: concerns.yaml uses 'concerns' key, fallback to 'gaps'
items = data.get('concerns', data.get('gaps', []))
skipped = 0
for item in items:
    if not isinstance(item, dict) or item.get('status') != 'watching':
        continue
    # T-5053: many concerns carry name/summary rather than title; a missing
    # key used to raise KeyError and cut this section short with no message.
    cid = item.get('id')
    if not cid:
        skipped += 1
        continue
    label = item.get('title') or item.get('name') or item.get('summary') or '(untitled)'
    label = ' '.join(str(label).split())
    if len(label) > 160:
        label = label[:160].rstrip() + '…'
    sev = item.get('severity', 'unknown')
    print(f"- **{cid}** [{sev}]: {label}")
if skipped:
    print(f"- _{skipped} watching concern(s) have no \`id\` and are not listed — check concerns.yaml._")
PYEOF
        echo ""
        echo "Run \`fw audit\` to check if any trigger conditions are met."
        echo ""
    } >> "$HANDOVER_FILE"
fi

# T-3782: peer messages waiting for a recipient (no live agent here, or ours
# not handed over by the peer) — listed in every handover until handled
# (HANDED_OVER / REPLIED) or dropped by the operator. Silent when none.
if [ -f "$FRAMEWORK_ROOT/lib/sidecar/waiting.py" ] && [ "${FW_HANDOVER_NO_SIDECAR_WAITING:-0}" != "1" ]; then
    _sw_out=$(PROJECT_ROOT="$PROJECT_ROOT" timeout 30 python3 "$FRAMEWORK_ROOT/lib/sidecar_cli.py" waiting 2>&1)
    _sw_rc=$?
    if [ "$_sw_rc" -ne 0 ]; then
        {
            echo "## Messages Waiting for a Recipient"
            echo ""
            echo "**Could not be listed** (exit $_sw_rc) — run \`fw sidecar waiting\`:"
            echo ""
            echo '```'
            printf '%s\n' "$_sw_out" | tail -5
            echo '```'
            echo ""
        } >> "$HANDOVER_FILE"
    elif ! printf '%s\n' "$_sw_out" | grep -q '^No messages waiting'; then
        {
            echo "## Messages Waiting for a Recipient"
            echo ""
            echo "A peer message nobody has taken stays here until it is handed over, answered,"
            echo "or dropped by the operator. Watchtower: /approvals#section-waiting."
            echo ""
            echo '```'
            printf '%s\n' "$_sw_out"
            echo '```'
            echo ""
        } >> "$HANDOVER_FILE"
    fi
fi

# T-5517 (G-141): close-ready arcs with no close recommendation are the agent's work,
# not the operator's — they are kept off /approvals and `fw operator pending`, so they
# must be listed here. Same predicate as /approvals (lib/arc_close_recommendation.py).
if [ -f "$FRAMEWORK_ROOT/lib/arc_close_recommendation.py" ] && [ "${FW_HANDOVER_NO_ARC_CLOSE_OWED:-0}" != "1" ]; then
    _aco_out=$(PROJECT_ROOT="$PROJECT_ROOT" timeout 120 python3 "$FRAMEWORK_ROOT/lib/arc_close_recommendation.py" owed 2>&1)
    _aco_rc=$?
    if [ "$_aco_rc" -ne 0 ] || [ -n "$_aco_out" ]; then
        {
            echo "## Arcs Owing a Close Recommendation (agent work)"
            echo ""
            if [ "$_aco_rc" -ne 0 ]; then
                echo "**Could not be listed** (exit $_aco_rc) — run \`python3 lib/arc_close_recommendation.py owed\`:"
                echo ""
                echo '```'
                printf '%s\n' "$_aco_out" | tail -5
                echo '```'
            else
                echo "These arcs are close-ready but the operator is not shown them until the agent"
                echo "writes **Recommendation:** CLOSE or KEEP-OPEN (with Rationale and Evidence) on the task named."
                echo ""
                printf '%s\n' "$_aco_out" | sed 's/^/- /'
            fi
            echo ""
        } >> "$HANDOVER_FILE"
    fi
fi

cat >> "$HANDOVER_FILE" << EOF
## Decisions Made This Session

[TODO] — record decisions, or write "None" if there were none

## Things Tried That Failed

[TODO] — record failed approaches, or write "None"

## Open Questions / Blockers

[TODO] — record open questions and blockers, or write "None"

## Token Usage

$(if [ -n "$TOKEN_TOTAL" ]; then
    echo "- **Total:** $TOKEN_TOTAL tokens"
    echo "- **Turns:** ${TOKEN_TURNS:-?}"
    [ -n "$TOKEN_CACHE_HIT" ] && echo "- **Cache read:** $TOKEN_CACHE_HIT"
    echo ""
    echo "Run \`fw costs current\` for detailed breakdown."
else
    echo "No token data available (requires JSONL transcript)."
fi)

## Gotchas / Warnings for Next Session

Not recorded — the gaps register above is a starting point, not an answer.

## Suggested First Action

${VECIDX_LINE}

${MERGEBACK_NUDGE}

$(if [ -n "$ANCHOR_FIRST" ]; then printf '%s\n' "$ANCHOR_FIRST"; else python3 -c "
import glob, re, os
import yaml
tasks_dir = '$TASKS_DIR/active'


def extract_frontmatter_name(content):
    # T-3211: parse the YAML frontmatter for name: rather than a
    # first-physical-line regex, which truncated folded/quoted multi-line
    # name: values mid-sentence with an unclosed quote. Falls back to
    # joining indented continuation lines when frontmatter does not parse.
    fm = re.search(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
    if fm:
        try:
            data = yaml.safe_load(fm.group(1))
            if isinstance(data, dict) and data.get('name'):
                return str(data['name']).strip()
        except Exception:
            pass
    lines = content.split('\n')
    for i, line in enumerate(lines):
        m = re.match(r'^name:\s*(.*)', line)
        if not m:
            continue
        parts = [m.group(1)]
        for cont in lines[i + 1:]:
            if cont[:1] in (' ', '\t') and cont.strip():
                parts.append(cont.strip())
            else:
                break
        joined = ' '.join(p.strip() for p in parts).strip()
        return joined.strip(chr(39) + chr(34))
    return ''
# Find first started-work task in horizon:now/next, prefer agent-owned.
# T-1724: skip inception tasks with a recorded DEFER decision — those are
# parked under 'Watching for Recurrence', not actionable. Without this
# guard, the same DEFERed inception (e.g. T-1611) gets recommended every
# session even though it explicitly chose to wait.
candidates = []
for f in sorted(glob.glob(os.path.join(tasks_dir, '*.md'))):
    with open(f) as fh:
        content = fh.read()
    if 'status: started-work' not in content:
        continue
    h = re.search(r'^horizon:\s*(.+)', content, re.M)
    if not h or h.group(1).strip() not in ('now', 'next'):
        continue
    # T-1724: an inception with a recorded DEFER is parked, not active work.
    # Look for a literal '**Decision**: DEFER' line (the inception-decide
    # canonical marker).
    if re.search(r'^\*\*Decision\*\*:\s*DEFER', content, re.M):
        continue
    tid = re.search(r'^id:\s*(.+)', content, re.M)
    tname = extract_frontmatter_name(content)
    owner = re.search(r'^owner:\s*(.+)', content, re.M)
    is_human = owner and owner.group(1).strip() == 'human'
    hval = 0 if h.group(1).strip() == 'now' else 1
    lu = re.search(r'^last_update:\s*(.+)', content, re.M)
    lu = lu.group(1).strip() if lu else ''
    candidates.append((is_human, hval, lu, tid.group(1).strip() if tid else '', tname))
# T-3210: the session's OWN focus outranks every heuristic below. The handover
# already prints '## Current Focus:' a few sections up; a suggestion that names a
# different task contradicts it in the same document, and the reader has no way to
# tell which one is authoritative. Measured: focus said T-3181, this line said
# T-1719 — a task in no other section except a bare id in tasks_active.
focus_id = ''
try:
    # T-4476: never read '/working/focus.yaml' when CONTEXT_DIR is empty.
    with open(os.path.join('${CONTEXT_DIR:-$PROJECT_ROOT/.context}', 'working', 'focus.yaml')) as fh:
        m = re.search(r'^current_task:\s*(\S+)', fh.read(), re.M)
        if m:
            focus_id = m.group(1).strip().strip(chr(39) + chr(34))
except OSError:
    focus_id = ''
# T-3210: recency, not string order. The old key was the task id AS A STRING, so a
# 296-candidate pool resolved on lexicographic accident ('T-1062' < 'T-1719' <
# 'T-332') and reliably surfaced the oldest-numbered started-work task rather than
# anything this session touched. ISO-8601 sorts chronologically as text, and
# Python's sort is stable, so the two passes below compose: recency first, then the
# owner/horizon primary keys survive it.
candidates.sort(key=lambda c: c[2], reverse=True)
candidates.sort(key=lambda c: (c[0], c[1]))
focused = [c for c in candidates if c[3] == focus_id] if focus_id else []
_why = ''
if focused:
    _, _, _, tid, tname = focused[0]
    _why = 'current focus'
elif candidates:
    _, _, _, tid, tname = candidates[0]
    _why = 'owner, horizon and last update'
if _why:
    print(f'Continue {tid}: {tname}')
    print()
    # T-4476 (termlink T-2882): a constant presented as advice reads as a
    # recommendation; say what it is.
    print(f'_Mechanical fallback, ranked by {_why} — not a reasoned recommendation.'
          ' This handover is enrichment_status: pending until the sections above are'
          ' filled. Confirm against the task before acting on it._')
else:
    print('See active tasks')
" 2>/dev/null || echo "See active tasks"; fi)

## Files Changed This Session

$(git -C "$PROJECT_ROOT" diff --stat HEAD~5 HEAD 2>/dev/null | tail -5 || echo "See Recent Commits")

## Recent Commits

$RECENT_COMMITS

---

## Handover Quality Feedback (for next session to complete)

- Did this handover help? [ ]
- What was missing?
- What was unnecessary?
EOF

# Step 2b: Check for orphaned TermLink worker outputs (T-818/T-820)
ORPHAN_COUNT=$(find /tmp -maxdepth 1 -name "fw-agent-*.md" -newer "$HANDOVER_DIR/LATEST.md" 2>/dev/null | wc -l)
ORPHAN_COUNT=$(echo "$ORPHAN_COUNT" | tr -d '[:space:]')
if [ "${ORPHAN_COUNT:-0}" -gt 0 ]; then
    echo "" >> "$HANDOVER_FILE"
    echo "## Orphaned Worker Outputs" >> "$HANDOVER_FILE"
    echo "" >> "$HANDOVER_FILE"
    echo "**$ORPHAN_COUNT file(s) in /tmp/fw-agent-\*.md** newer than last handover." >> "$HANDOVER_FILE"
    echo "These may be TermLink worker results that weren't integrated." >> "$HANDOVER_FILE"
    echo "" >> "$HANDOVER_FILE"
    find /tmp -maxdepth 1 -name "fw-agent-*.md" -newer "$HANDOVER_DIR/LATEST.md" 2>/dev/null | while read -r f; do
        echo "- \`$(basename "$f")\` ($(wc -l < "$f") lines)" >> "$HANDOVER_FILE"
    done
    echo "" >> "$HANDOVER_FILE"
    echo -e "${YELLOW}WARNING: $ORPHAN_COUNT orphaned worker output(s) in /tmp${NC}"
fi

# Step 3: Update LATEST.md (symlink so edits to session file auto-reflect)
# T-2374: only repoint LATEST after confirming the body file was actually written
# and is non-empty. Updating the symlink unconditionally (the old behavior) left
# LATEST dangling whenever generation failed/partial — a silent break that
# degrades /resume and SessionStart:compact reinjection (Directive-2). On failure,
# leave the previous (valid) LATEST untouched and exit non-zero so callers (e.g.
# pre-compact.sh) can detect it.
if [ ! -s "$HANDOVER_FILE" ]; then
    echo -e "${RED:-}ERROR: handover body not written or empty: $HANDOVER_FILE${NC:-}" >&2
    echo "  LATEST.md left untouched (still points to the last valid handover)." >&2
    exit 1
fi
ln -sf "$(basename "$HANDOVER_FILE")" "$HANDOVER_DIR/LATEST.md"

echo ""
echo -e "${GREEN}=== Handover Created ===${NC}"
echo "File: $HANDOVER_FILE"
echo "Latest: $HANDOVER_DIR/LATEST.md"

# T-709: Push notification — session ended
if [ -f "$FRAMEWORK_ROOT/lib/notify.sh" ]; then
    source "$FRAMEWORK_ROOT/lib/notify.sh"
    ACTIVE_COUNT=$(find "$PROJECT_ROOT/.tasks/active" -maxdepth 1 -name 'T-*.md' -type f 2>/dev/null | wc -l)
    fw_notify "Session Ended: $SESSION_ID" "Handover created. Active tasks: $ACTIVE_COUNT" "manual" "framework"
fi

# Handle auto-commit
if [ "$AUTO_COMMIT" = true ] && ! _handover_dir_in_project; then
    _refuse_out_of_project_commit
elif [ "$AUTO_COMMIT" = true ]; then
    _resolve_commit_task

    echo ""
    echo -e "${YELLOW}Auto-committing handover...${NC}"

    # Resolve git agent: FRAMEWORK_ROOT (set by this script), then PROJECT_ROOT fallback
    GIT_AGENT=""
    if [ -n "${FRAMEWORK_ROOT:-}" ] && [ -f "$FRAMEWORK_ROOT/agents/git/git.sh" ]; then
        GIT_AGENT="$FRAMEWORK_ROOT/agents/git/git.sh"
    elif [ -f "$PROJECT_ROOT/agents/git/git.sh" ]; then
        GIT_AGENT="$PROJECT_ROOT/agents/git/git.sh"
    fi

    if [ -n "$GIT_AGENT" ]; then
        # Stage and commit via git agent — pathspec-scoped (T-3090), staged
        # and checked by _commit_handover_files (T-5052).
        #
        # The `git add` above bounds STAGING only. Before T-3090 this commit had
        # no pathspec, so it took the whole index: on 2026-08-19 it swept two
        # files belonging to a concurrent session's T-3089 into d3d3e49db and
        # emptied that session's index mid-compose. The `--` below is what makes
        # the narrow add above actually mean what it looks like it means.
        _commit_handover_files "$COMMIT_TASK: Session handover $SESSION_ID" "$HANDOVER_FILE" "$HANDOVER_DIR/LATEST.md" || true

        # Push to all remotes (T-1144: prevent unpushed commit accumulation)
        # T-1277: bound the push so an unreachable remote (e.g. onedev behind a
        # down VPN) cannot stall the auto-handover hook for hours.
        # T-1341 (L-019): default raised 15s → 60s because pre-push hook runs
        # fw audit (~10s), leaving too little headroom for the actual push at 15s.
        # Override via FW_HANDOVER_PUSH_TIMEOUT.
        _push_to_remotes
    else
        error "Git agent not found. Manual commit required."
        echo "Run: git commit -m \"$COMMIT_TASK: Session handover $SESSION_ID\""
    fi
else
    echo ""
    echo -e "${YELLOW}Next steps:${NC}"
    echo "1. Review $HANDOVER_FILE (auto-filled from git data)"
    echo "2. Edit if needed — enrich Decisions, Gotchas, Open Questions"
    _resolve_commit_task
    echo "3. Commit with: $(_emit_user_command "git commit -m \"$COMMIT_TASK: Session handover $SESSION_ID\"")"
    echo ""
    echo -e "${CYAN}Key sections to complete:${NC}"
    echo "- Where We Are (summary)"
    echo "- Work in Progress (last action, next step for each task)"
    echo "- Decisions Made (with rationale)"
    echo "- Suggested First Action (most important)"
fi
