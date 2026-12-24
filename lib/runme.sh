#!/bin/bash
# lib/runme.sh — operator command handoff as ONE line (T-3675, operator ruling 2026-10-01).
#
# When the operator has to run something, the agent does not paste a multi-line block.
# It writes .context/runme/<name>/runme.sh, prints `bash /abs/path/runme.sh`, and then
# watches .context/runme/<name>/run.log. The script tees every line, timestamped, to
# that log and brackets it with START / EXIT <code> markers, so the agent can read
# exactly what happened without the operator copying output back.
#
#   fw runme new <name> [--desc "..."] -- <command> [<command> ...]
#       each <command> is one shell line; a single '-' reads lines from stdin
#   fw runme watch <name> [--timeout SECS] [--until start|exit]   (default 86400 / FW_RUNME_WATCH_TIMEOUT;
#       waits for START, then EXIT or STOPPED; --until start returns 0 at START so you can say "it began", then re-arm for exit)
#   fw runme path <name>
#   run id (T-5276): `new` writes <name>/run.id and the script ends its START, EXIT and STOPPED
#       lines with ` id=<run id>`; watch and pending accept only lines carrying that id, so a
#       previous run's log or an inner runme's EXIT cannot stand in for this run.
#       T-5527: each EXECUTION extends it to <run id>.<exec id>, so two runs of one build
#       are told apart in run.log / run.log.1 and in their notices; watch names the run.
#   fw runme pending   (session start: WATCH LOST / RUN IN FLIGHT / RUN ENDED WITHOUT RECORD, T-3878)
#   fw runme job new|dry-run|list|retire ...   the job queue (T-4491): jobs are job.json data, never sourced
#   fw runme queue     the operator's ONE fixed command: menu of pending jobs, plan shown, y/N, run
#
# Exit codes: new 0 / 2 usage; watch = the script's exit code, 124 on timeout.

# T-5323: the printed-command builder (T-5304). bin/fw has it loaded already, but the
# session-start hook sources this file alone in a fresh `bash -c`, where an absent
# builder printed "re-arm:" with no command after it.
declare -F _emit_user_command >/dev/null 2>&1 || source "$(dirname "${BASH_SOURCE[0]}")/fw-command.sh"

_runme_root() { echo "${PROJECT_ROOT:-$(pwd)}/.context/runme"; }

# T-3767: a leading '-' is never a name — `fw runme watch --help` used to wait
# 30 min for a runme called "--help".
_runme_valid_name() { [[ "$1" =~ ^[A-Za-z0-9._][A-Za-z0-9._-]*$ ]]; }

_runme_usage() { sed -n '2,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

# T-5452 (010-termlink msgs 92b3f0a4, 3a9922ed): an agent-held watch was the only trigger,
# and it dies with the session. The script itself now posts ONE plain sidecar notice to this
# project's own main session (lib/sidecar/circuit.project_id(), the address peers use) on
# start, exit and stopped:
#     runme <event> name=<name> id=<run id> rc=<code|-> log=<abs log> [signal=<SIG>] next: ...
# It must never break or slow the operator's run: detached, signals ignored, bounded by
# timeout -k, every error swallowed, nothing on the run's output, rc untouched. The outcome
# (rc of the send only, never its output) goes to <dir>/notices.log. T-5477: before the run
# moves on, the script appends "<event> pid=<sender pid> sending" there, and the outcome line
# carries the same pid=, so a caller (a test teardown) can wait until no sender is pending
# instead of deleting the directory under one. Same switches as
# lib/agent_notice.py: FW_AGENT_NOTICES=0 off; under bats/pytest off unless =1.
# Overrides for tests: FW_RUNME_NOTIFY_FW (the sender), FW_RUNME_NOTIFY_TO (the address).
_runme_notify_block() {
    local name="$1" rid="$2" dir="$3"
    local fwroot; fwroot="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
    local proj="${PROJECT_ROOT:-$(pwd)}"
    local watch_cmd; watch_cmd="$(_emit_user_command "runme watch $name" 2>/dev/null || echo "fw runme watch $name")"
    printf '_N_NAME=%q\n_N_ID=%q\n_N_PROJ=%q\n_N_FWROOT=%q\n_N_LOG=%q\n_N_WATCH=%q\n' \
        "$name" "$rid" "$proj" "$fwroot" "$dir/notices.log" "$watch_cmd"
    cat <<'EOF'
_notify() {   # event rc [signal] — T-5452: one sidecar notice, never affects the run
    case "${FW_AGENT_NOTICES:-}" in
        0) return 0 ;;
        1) ;;
        *) [ -z "${BATS_RUN_TMPDIR:-}${PYTEST_CURRENT_TEST:-}" ] || return 0 ;;
    esac
    local b="runme $1 name=$_N_NAME id=$_N_ID rc=${2:--} log=$LOG"
    [ -z "${3:-}" ] || b="$b signal=$3"
    case "$1" in
        start) b="$b next: read the log; arm the FINISH watch ($_N_WATCH)" ;;
        *) b="$b next: read the log and report the result to the operator" ;;
    esac
    (
        trap '' HUP INT TERM PIPE
        _fw="${FW_RUNME_NOTIFY_FW:-$_N_FWROOT/bin/fw}"
        _to="${FW_RUNME_NOTIFY_TO:-$(cd "$_N_PROJ" 2>/dev/null && PROJECT_ROOT="$_N_PROJ" python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); from lib.sidecar import circuit; print(circuit.project_id())' "$_N_FWROOT" 2>/dev/null)}"
        if [ -z "$_to" ]; then _r="skip:no-address"
        elif [ ! -x "$_fw" ]; then _r="skip:no-sender"
        else
            if command -v timeout >/dev/null 2>&1; then
                (cd "$_N_PROJ" 2>/dev/null; PROJECT_ROOT="$_N_PROJ" timeout -k 2 15 "$_fw" sidecar send --to "$_to" --notice --body "$b")
            else
                (cd "$_N_PROJ" 2>/dev/null; PROJECT_ROOT="$_N_PROJ" "$_fw" sidecar send --to "$_to" --notice --body "$b")
            fi </dev/null >/dev/null 2>&1
            _r=$?
        fi
        printf '%s %s to=%s rc=%s pid=%s\n' "$(date -u +%FT%TZ)" "$1" "${_to:--}" "$_r" "$BASHPID" >> "$_N_LOG" 2>/dev/null
    ) </dev/null >/dev/null 2>&1 &
    printf '%s %s pid=%s sending\n' "$(date -u +%FT%TZ)" "$1" "$!" >> "$_N_LOG" 2>/dev/null || true
    return 0
}
EOF
}

runme_new() {
    local name="${1:-}"; shift || true
    local desc=""
    while [ $# -gt 0 ]; do
        case "$1" in
            --desc) desc="$2"; shift 2 ;;
            --) shift; break ;;
            *) echo "runme new: unexpected '$1' (commands go after --)" >&2; return 2 ;;
        esac
    done
    if [ -z "$name" ] || ! _runme_valid_name "$name"; then
        echo "runme new: need a name matching [A-Za-z0-9._-]+" >&2; return 2
    fi
    local -a cmds=()
    if [ "$#" -eq 1 ] && [ "$1" = "-" ]; then
        while IFS= read -r line; do cmds+=("$line"); done
    else
        cmds=("$@")
    fi
    [ "${#cmds[@]}" -gt 0 ] || { echo "runme new: no commands given" >&2; return 2; }

    local dir; dir="$(_runme_root)/$name"
    mkdir -p "$dir"
    local script="$dir/runme.sh" log="$dir/run.log" events
    events="$(_runme_root)/events.jsonl"
    # T-5276: a rebuild is a new run. The log of the previous build moves aside (same
    # run.log.1..3 generations as T-4914) so nobody reads its EXIT as this run's, and the
    # new build gets its own run id, which the script prints and the watch insists on.
    if [ -s "$log" ]; then
        local g
        for g in 2 1; do if [ -f "$log.$g" ]; then mv -f "$log.$g" "$log.$((g + 1))"; fi; done
        mv -f "$log" "$log.1"
    fi
    rm -f "$log"
    local rid; rid="$(date -u +%Y%m%dT%H%M%SZ)-$$-$RANDOM"
    printf '%s\n' "$rid" > "$dir/run.id"
    local n="${#cmds[@]}"
    {
        echo '#!/bin/bash'
        echo "# runme: $name — generated $(date -u +%FT%TZ) by fw runme (T-3675, events T-3741)"
        [ -n "$desc" ] && echo "# $desc"
        echo "LOG='$log'"
        echo "EVENTS='$events'"
        # T-4871: one run at a time. A second start used to empty the running run's log
        # and append to it in parallel (ring20-dashboard, twice). The lock is taken before
        # the log is touched; mkdir + pid file, not flock, so macOS needs nothing extra.
        echo "LOCKD='$dir/.running'"
        echo 'if ! mkdir "$LOCKD" 2>/dev/null; then'
        echo '    _lpid=$(cat "$LOCKD/pid" 2>/dev/null || true)'
        echo '    if [ -n "$_lpid" ] && kill -0 "$_lpid" 2>/dev/null; then'
        echo '        echo "runme '"$name"': already running (pid $_lpid) — not started again; see $LOG" >&2; exit 75'
        echo '    fi'
        echo '    echo "runme '"$name"': taking over a stale lock (pid ${_lpid:-unknown} is gone)" >&2'
        echo '    rm -rf "$LOCKD"; mkdir "$LOCKD" 2>/dev/null || { echo "runme '"$name"': lost the race for $LOCKD; see $LOG" >&2; exit 75; }'
        echo 'fi'
        echo 'echo $$ > "$LOCKD/pid"'
        # T-5527: the build id alone was shared by every execution of this script (the
        # operator's two runs of mention-marks-1204 carried one id). Each run extends it.
        echo "RID='$rid'.\"\$(date -u +%Y%m%dT%H%M%SZ)-\$\$\""
        # T-4914: a re-run after a finished run used to empty the log of the run that did
        # the work (ring20-dashboard T-2585). Keep the last three runs; run.log stays one
        # run, so watch and pending read it as before.
        echo 'if [ -s "$LOG" ]; then'
        echo '    for _g in 2 1; do [ -f "$LOG.$_g" ] && mv -f "$LOG.$_g" "$LOG.$((_g + 1))"; done'
        echo '    mv -f "$LOG" "$LOG.1"'
        echo 'fi'
        echo ': > "$LOG"'
        # T-3741: the script announces itself — every event goes to run.log AND, as one JSON
        # line, to the project's events.jsonl, so a watcher wakes on the event, not on a guess.
        echo '_ev() { printf '"'"'{"name":"%s","event":"%s","step":"%s","rc":"%s","signal":"%s","ts":"%s"}\n'"'"' \'
        echo '        "'"$name"'" "$1" "${2:-}" "${3:-}" "${4:-}" "$(date -u +%FT%TZ)" >> "$EVENTS" 2>/dev/null || true; }'
        _runme_notify_block "$name" "$rid" "$dir"
        echo '_N_ID="$RID"'
        echo 'exec > >(while IFS= read -r l; do printf "%s %s\n" "$(date +%T)" "$l"; done | tee -a "$LOG") 2>&1'
        echo 'echo "RUNME START '"$name"' $(date -u +%FT%TZ) user=$(id -un) host=$(hostname) id=$RID"; _ev start; _notify start'
        echo '_stopped=""'
        echo 'trap '"'"'rc=$?; [ -n "$_stopped" ] || { echo "RUNME EXIT $rc id=$RID"; _ev exit "" "$rc"; _notify exit "$rc"; }; rm -rf "$LOCKD"; sleep 0.3'"'"' EXIT'
        # T-3741: a Ctrl-C, kill or closed terminal is STOPPED, not "ended without record".
        # The signal reaches the whole foreground group, so the tee that writes run.log is
        # already dead: echoing into it raises SIGPIPE and the script would die unrecorded.
        # So: ignore PIPE, record the event first, append the markers to run.log directly.
        local sig code
        for sig in INT:130 TERM:143 HUP:129; do
            code="${sig#*:}"; sig="${sig%%:*}"
            echo "trap '_stopped=1; trap \"\" PIPE; _ev stopped \"\" $code $sig; _notify stopped $code $sig; printf \"%s RUNME STOPPED $sig id=\$RID\\n%s RUNME EXIT $code id=\$RID\\n\" \"\$(date +%T)\" \"\$(date +%T)\" >> \"\$LOG\" 2>/dev/null; exit $code' $sig"
        done
        # T-4905: all steps run in ONE subshell. A step that sets its own EXIT trap (the
        # mount/umount cleanup idiom) used to replace the EXIT trap above, so the run
        # ended with no RUNME EXIT, no exit event and no tee flush (dimitri-mint-dev
        # P-025). Inside the subshell the step's traps stay local and still fire when the
        # steps end; cd/export still carry from step to step; the subshell's status is
        # the script's status, which the EXIT trap above records.
        echo '('
        echo 'set -euo pipefail'
        local c i=0
        for c in "${cmds[@]}"; do
            i=$((i + 1))
            printf 'echo "RUNME STEP %s/%s"; _ev step %s/%s\n' "$i" "$n" "$i" "$n"
            printf 'echo "+ %s"\n' "$(printf '%s' "$c" | sed 's/[\\"$`]/\\&/g')"
            printf '%s\n' "$c"
        done
        echo ')'
    } > "$script"
    chmod 755 "$script"
    echo "Run this (one line, copy-paste):"
    echo
    echo "  bash $script"
    echo
    echo "Log: $log"
}

# T-3878: the nearest ancestor of PID whose command line is claude (the session
# that armed a watch), or nothing.
_runme_claude_ancestor() {
    local p="${1:-$$}" i=0
    while [ -n "$p" ] && [ "$p" -gt 1 ] 2>/dev/null && [ "$i" -lt 30 ]; do
        if tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null | grep -qE '(^|/)claude( |$)'; then
            echo "$p"; return 0
        fi
        p=$(awk '{print $4}' "/proc/$p/stat" 2>/dev/null); i=$((i + 1))
    done
    return 0
}

# T-5276: the lines of ONE run. With a run id (run.id beside the script) only marker
# lines ending in ` id=<that id>` count: a previous build's log and the markers an inner
# runme relays into this log carry another id or none. Without run.id (a runme generated
# before T-5276) every marker counts, as before.
#   _runme_marks <dir> START|EXIT|STOPPED   prints the matching lines; status 1 when none
# T-5844: which run is last in the log: its START `id=`, else a hash of its START line (a
# pre-T-5527 log has no id, and a re-run under the same name must still read as new);
# "-" when the log has no START at all.
_runme_last_run_id() {
    local line id
    line=$(_runme_marks "$1" START 2>/dev/null | tail -1 || true)
    [ -n "$line" ] || { printf '%s\n' "-"; return 0; }
    id=$(printf '%s\n' "$line" | sed -n 's/.* id=\([A-Za-z0-9._-]*\)$/\1/p')
    [ -n "$id" ] || id="line-$(printf '%s' "$line" | cksum | cut -d' ' -f1)"
    printf '%s\n' "$id"
}

_runme_marks() {
    local log="$1/run.log" rid=""
    [ -f "$log" ] || return 1
    if [ -s "$1/run.id" ]; then rid=$(head -n 1 "$1/run.id" | tr -cd 'A-Za-z0-9._-'); fi
    if [ -n "$rid" ]; then
        # T-5527: a run's id is <build id>.<exec id>; a pre-T-5527 script wrote the bare build id
        grep -E "RUNME $2 .*id=$rid(\.[A-Za-z0-9_-]+)?\$" "$log" 2>/dev/null
    else
        grep "RUNME $2" "$log" 2>/dev/null
    fi
}

_runme_alive() { [ -n "${1:-}" ] && [ "$1" != null ] && kill -0 "$1" 2>/dev/null; }

runme_watch() {
    local name="${1:-}"; shift || true
    # T-3741: 1800 s lost two watches on 2026-10-06 — the operator ran the line later than
    # that, and the run then reached nobody. A watch now outlives a normal working day.
    local timeout="${FW_RUNME_WATCH_TIMEOUT:-86400}"
    # T-4464: --until start returns at the START marker, so an agent can report "it began"
    # without the operator saying so, then arm a second watch for exit.
    local stop_at=exit
    while [ $# -gt 0 ]; do
        case "$1" in
            --timeout) timeout="$2"; shift 2 ;;
            --until) stop_at="${2:-}"; shift 2 || shift ;;
            *) echo "runme watch: unexpected '$1'" >&2; return 2 ;;
        esac
    done
    case "$stop_at" in start|exit) ;; *) echo "runme watch: --until takes start or exit" >&2; return 2 ;; esac
    _runme_valid_name "$name" || { echo "runme watch: bad name" >&2; return 2; }
    local dir; dir="$(_runme_root)/$name"
    local log="$dir/run.log"
    # T-3878: record WHO armed this watch. A watch dies with the session that
    # armed it; at the next session start `fw runme pending` reads this record
    # and says WATCH LOST instead of leaving the operator's run unobserved.
    local rec; rec="$(_runme_root)/$name/watch.json"
    mkdir -p "$(dirname "$rec")"
    printf '{"watch_pid": %s, "arming_claude_pid": %s, "armed_at": "%s"}\n' \
        "$$" "$(_runme_claude_ancestor "$$" | grep . || echo null)" "$(date -u +%FT%TZ)" > "$rec"
    local waited=0
    until _runme_marks "$dir" START >/dev/null; do
        [ "$waited" -ge "$timeout" ] && { echo "runme watch: not started within ${timeout}s"; return 124; }
        sleep 2; waited=$((waited + 2))
    done
    echo "runme watch: $name started"
    if [ "$stop_at" = start ]; then
        # watch.json stays: the run is not reported yet, and the exit watch re-arms it.
        _runme_marks "$dir" START | tail -1
        # T-5452: a fire that names no next step was not acted on (010-termlink).
        echo "next: read $log, tell the operator it began, then arm the FINISH watch: $(_emit_user_command "runme watch $name")"
        return 0
    fi
    echo "next: read $log; this watch keeps watching for EXIT"
    until _runme_marks "$dir" EXIT >/dev/null; do
        [ "$waited" -ge "$timeout" ] && { echo "runme watch: still running after ${timeout}s"; tail -n 20 "$log"; return 124; }
        sleep 2; waited=$((waited + 2))
    done
    cat "$log"
    # T-5844: a positive record that THIS run's outcome was reported, so `fw runme pending`
    # can tell "reported" from "finished while nobody watched" (both leave no watch.json).
    _runme_last_run_id "$dir" > "$dir/reported" 2>/dev/null || true
    rm -f "$rec"   # T-3878: reported — nothing left to re-arm
    # T-3978: `|| true` is load-bearing. bin/fw runs under `set -euo pipefail`, and on a
    # normal run there is no STOPPED line, so grep exits 1, the pipeline fails and set -e
    # killed the watcher with 1 before it reported a clean run's exit 0.
    local rc sig; rc=$(_runme_marks "$dir" EXIT | grep -o "RUNME EXIT [0-9]*" | tail -1 | awk '{print $3}' || true)
    sig=$(_runme_marks "$dir" STOPPED | grep -o "RUNME STOPPED [A-Z]*" | tail -1 | awk '{print $3}' || true)
    # T-5527: name the run reported, and the previous run's log when there is one
    local runid; runid=$(_runme_marks "$dir" START | tail -1 | sed -n 's/.* id=\([A-Za-z0-9._-]*\)$/\1/p' || true)
    local which="${runid:+ run=$runid}"
    if [ -n "$sig" ]; then
        echo "runme watch: $name was STOPPED by SIG$sig before it finished (exit ${rc:-?})$which"
    else
        echo "runme watch: $name finished (exit ${rc:-?})$which"
    fi
    if [ -s "$log.1" ]; then
        echo "runme watch: an earlier run of $name is kept in $log.1 (older: $log.2, $log.3)"
    fi
    echo "next: read the result above (log: $log) and report it to the operator"
    return "${rc:-1}"
}

# T-3878: handed-over runmes that need attention at session start.
#   WATCH LOST              a watch was armed, the run has no EXIT, and the
#                           arming claude or the watcher is gone
#   RUN IN FLIGHT           START without EXIT and runme.sh is still running
#   RUN ENDED WITHOUT RECORD  START without EXIT and nothing runs it (killed,
#                           reboot: the EXIT trap never fired)
# Only runmes touched in the last 7 days. Exit 0 always.
runme_pending() {
    local root; root="$(_runme_root)"
    local found=0 d name log rec wpid cpid running
    [ -d "$root" ] || { echo "runme: nothing pending"; return 0; }
    while IFS= read -r d; do
        name=$(basename "$d"); log="$d/run.log"; rec="$d/watch.json"
        [ -f "$d/runme.sh" ] || continue
        if _runme_marks "$d" EXIT >/dev/null; then
            # T-3741: an interrupted run nobody saw (its watch never reported) is news.
            if _runme_marks "$d" STOPPED >/dev/null && [ -f "$rec" ]; then
                echo "RUN STOPPED  $name — the operator's run was interrupted ($(_runme_marks "$d" STOPPED | grep -o 'RUNME STOPPED [A-Z]*' | tail -1 | awk '{print "SIG"$3}')); read $log"
                found=1
            fi
            # T-5844: a finished run whose outcome no watch reported. A live watch will still
            # report it, so it is left alone; otherwise say it once, then record that it was
            # said (pending's own output is the report), keyed by the run so a re-run counts.
            local _rid _live=""
            if [ -f "$rec" ]; then
                wpid=$(sed -n 's/.*"watch_pid": *\([0-9]*\).*/\1/p' "$rec")
                _runme_alive "$wpid" && _live=1
            fi
            if [ -z "$_live" ]; then
                _rid=$(_runme_last_run_id "$d")
                if [ "$(head -n 1 "$d/reported" 2>/dev/null)" != "$_rid" ]; then
                    echo "FINISHED UNSEEN  $name — exit $(_runme_marks "$d" EXIT | grep -o 'RUNME EXIT [0-9]*' | tail -1 | awk '{print $3}'), and no watch reported it; read $log and tell the operator"
                    printf '%s\n' "$_rid" > "$d/reported" 2>/dev/null || true
                    found=1
                fi
            fi
            rm -f "$rec"; continue
        fi
        running=""
        pgrep -f "$d/runme.sh" >/dev/null 2>&1 && running=1
        if _runme_marks "$d" START >/dev/null; then
            if [ -n "$running" ]; then
                echo "RUN IN FLIGHT  $name — started, no EXIT yet; watch it: $(_emit_user_command "runme watch $name")"
            else
                echo "RUN ENDED WITHOUT RECORD  $name — started, no EXIT, nothing runs it (killed or rebooted?); read $log and ask the operator"
            fi
            found=1
        elif [ ! -f "$rec" ]; then
            # T-5844: handed over (runme.sh exists), not run yet, and no watch armed: when the
            # operator runs it, nothing will see the result. Arm a watch now.
            echo "HANDED OVER, NEVER WATCHED  $name — not run yet and nobody watches it; arm: $(_emit_user_command "runme watch $name")"
            found=1
        fi
        if [ -f "$rec" ]; then
            wpid=$(sed -n 's/.*"watch_pid": *\([0-9]*\).*/\1/p' "$rec")
            cpid=$(sed -n 's/.*"arming_claude_pid": *\([0-9]*\).*/\1/p' "$rec")
            if ! _runme_alive "$wpid" || { [ -n "$cpid" ] && ! _runme_alive "$cpid"; }; then
                echo "WATCH LOST  $name — the session that armed it is gone; re-arm: $(_emit_user_command "runme watch $name")"
                found=1
            fi
        fi
    done < <(find "$root" -mindepth 1 -maxdepth 1 -type d -mtime -7 2>/dev/null | sort)
    [ "$found" = 1 ] || echo "runme: nothing pending"
    return 0
}

runme_main() {
    local sub="${1:-}"; shift || true
    case "${1:-}" in -h|--help) _runme_usage; return 0 ;; esac
    case "$sub" in
        new) runme_new "$@" ;;
        watch) runme_watch "$@" ;;
        pending) runme_pending ;;
        # T-4491: the queue lives in python so a job is parsed as data and each step runs in a
        # child process; nothing a job says can reach the code that asks the operator.
        job|queue) PROJECT_ROOT="${PROJECT_ROOT:-$(pwd)}" python3 "$(dirname "${BASH_SOURCE[0]}")/runme_queue.py" "$sub" "$@" ;;
        path) _runme_valid_name "${1:-}" && echo "$(_runme_root)/$1/runme.sh" ;;
        ""|-h|--help|help) _runme_usage ;;
        *) echo "fw runme: unknown subcommand '$sub' (new|watch|pending|path|job|queue)" >&2; return 2 ;;
    esac
}
