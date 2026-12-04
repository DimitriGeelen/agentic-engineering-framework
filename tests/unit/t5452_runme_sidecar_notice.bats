#!/usr/bin/env bats
# T-5452 (010-termlink msgs 92b3f0a4, 3a9922ed): the runme watch was the only trigger and it
# dies with the session. The generated runme.sh now posts one sidecar notice to the project
# main session on start, exit and stopped; the watch-fire text names the next step.
# Same driver pattern as t3741_runme_events.bats (lib/runme.sh on a temp project). The real
# sender is never called: FW_RUNME_NOTIFY_FW points at a stub that records its argv.

setup() {
    LIB="$BATS_TEST_DIRNAME/../../lib/runme.sh"
    TMPP="$(mktemp -d)"
    FW="$BATS_TEST_TMPDIR/fw-runme"
    printf '#!/bin/bash\nset -euo pipefail\nexport PROJECT_ROOT=%q\n[ "$1" = runme ] && shift\nsource %q\nrunme_main "$@"\n' "$TMPP" "$LIB" > "$FW"
    chmod +x "$FW"
    STUB="$BATS_TEST_TMPDIR/stubfw"
    REC="$BATS_TEST_TMPDIR/sent.txt"
    printf '#!/bin/bash\nprintf "%%s\\n" "$*" >> %q\n' "$REC" > "$STUB"
    chmod +x "$STUB"
    export FW_AGENT_NOTICES=1 FW_RUNME_NOTIFY_FW="$STUB" FW_RUNME_NOTIFY_TO=main-peer
}

# T-5477: each notice is posted by a detached sender that appends its outcome to
# <run dir>/notices.log inside $TMPP when the send ends. Deleting $TMPP under a sender that
# is still going raced its append (rm -rf: Directory not empty). runme.sh records
# "<event> pid=N sending" before the run moves on and "... pid=N" on the outcome line, so
# teardown waits until no recorded sender is pending (no outcome yet, and still alive).
# $1, optional: a pkill -f pattern for a stub that would otherwise hang (test 6).
_pending_senders() {
    local f pid
    for f in "$TMPP"/.context/runme/*/notices.log; do
        [ -f "$f" ] || continue
        for pid in $(sed -n 's/.* pid=\([0-9][0-9]*\) sending$/\1/p' "$f"); do
            grep -q " rc=[^ ]* pid=$pid\$" "$f" && continue
            kill -0 "$pid" 2>/dev/null && echo "$pid"
        done
    done
    return 0
}
_wait_senders() {
    local i=0
    while [ -n "$(_pending_senders)" ]; do
        [ -z "${1:-}" ] || pkill -f -- "$1" 2>/dev/null || true
        [ "$i" -lt 250 ] || { echo "notice senders still pending: $(_pending_senders)" >&2; return 1; }
        sleep 0.1; i=$((i + 1))
    done
}

teardown() {
    local rc=0
    _wait_senders "${HANG:-}" || rc=1
    rm -rf "$TMPP"
    return "$rc"
}

_wait_for() {   # file pattern count
    local i=0
    while [ "$i" -lt 50 ]; do
        [ "$(grep -c -- "$2" "$1" 2>/dev/null || true)" -ge "${3:-1}" ] && return 0
        sleep 0.1; i=$((i + 1))
    done
    return 1
}

@test "T-5452: the generated script carries the notice calls on start, exit and stopped" {
    "$FW" runme new gen -- 'echo hi' >/dev/null
    S="$TMPP/.context/runme/gen/runme.sh"
    grep -q '^_notify() {' "$S"
    grep -q '_ev start; _notify start' "$S"
    grep -q '_notify exit "$rc"' "$S"
    [ "$(grep -c '_notify stopped' "$S")" -eq 3 ]
    grep -q -- '--notice --body' "$S"
}

@test "T-5452: a run posts start and exit notices with name, id, rc and log" {
    "$FW" runme new ok -- 'echo one' >/dev/null
    D="$TMPP/.context/runme/ok"; RID=$(cat "$D/run.id")
    run bash "$D/runme.sh"
    [ "$status" -eq 0 ]
    _wait_for "$REC" "runme exit"
    grep -q "^sidecar send --to main-peer --notice --body runme start name=ok id=$RID\.[0-9TZ-]* rc=- log=$D/run.log next: read the log; arm the FINISH watch (.*runme watch ok)" "$REC"
    grep -q "^sidecar send --to main-peer --notice --body runme exit name=ok id=$RID\.[0-9TZ-]* rc=0 log=$D/run.log next: read the log and report the result to the operator" "$REC"
    [ "$(wc -l < "$REC")" -eq 2 ]
    _wait_for "$D/notices.log" "exit to=main-peer rc=0"
}

@test "T-5452: a failing step's rc reaches the exit notice" {
    "$FW" runme new bad -- 'exit 3' >/dev/null
    run bash "$TMPP/.context/runme/bad/runme.sh"
    [ "$status" -eq 3 ]
    _wait_for "$REC" "runme exit name=bad .* rc=3 "
}

@test "T-5452: a failing sender changes neither rc nor output, and the event is still recorded" {
    printf '#!/bin/bash\necho SENDER-NOISE; echo SENDER-ERR >&2; exit 9\n' > "$STUB"
    "$FW" runme new f -- 'echo payload' >/dev/null
    D="$TMPP/.context/runme/f"
    run bash "$D/runme.sh"
    [ "$status" -eq 0 ]
    [[ "$output" != *SENDER* ]]
    [[ "$output" == *payload* ]]
    ! grep -q SENDER "$D/run.log" || false
    _wait_for "$D/notices.log" "exit to=main-peer rc=9"
    grep -q '"name":"f","event":"exit".*"rc":"0"' "$TMPP/.context/runme/events.jsonl"
}

@test "T-5452: a missing sender is skipped, rc unchanged" {
    export FW_RUNME_NOTIFY_FW="$BATS_TEST_TMPDIR/nope"
    "$FW" runme new m -- 'exit 4' >/dev/null
    D="$TMPP/.context/runme/m"
    run bash "$D/runme.sh"
    [ "$status" -eq 4 ]
    _wait_for "$D/notices.log" "exit to=main-peer rc=skip:no-sender"
}

@test "T-5452: a hanging sender does not slow the run" {
    HANG="t5477-hang-$BATS_TEST_TMPDIR"      # unique argv, so teardown kills only ours
    printf '#!/bin/bash\nexec -a %q sleep 30\n' "$HANG" > "$STUB"
    "$FW" runme new slow -- 'echo x' >/dev/null
    s=$(date +%s)
    run bash "$TMPP/.context/runme/slow/runme.sh"
    [ "$status" -eq 0 ]
    [ $(( $(date +%s) - s )) -lt 5 ]
    [ "$(grep -c ' pid=[0-9]* sending$' "$TMPP/.context/runme/slow/notices.log")" -eq 2 ]
    _wait_senders "$HANG"                   # both senders end once their stub is killed
    [ -z "$(_pending_senders)" ]
}

@test "T-5452: SIGTERM posts a stopped notice with signal, and no exit notice" {
    "$FW" runme new st -- 'sleep 20' >/dev/null
    D="$TMPP/.context/runme/st"
    bash "$D/runme.sh" >/dev/null 2>&1 &
    pid=$!
    _wait_for "$REC" "runme start name=st"
    sleep 0.3
    kill -TERM "$pid"; wait "$pid" || true
    pkill -f "sleep 20" 2>/dev/null || true
    _wait_for "$REC" "runme stopped name=st .* rc=143 .*signal=TERM"
    sleep 0.5
    ! grep -q "runme exit name=st" "$REC" || false
}

@test "T-5452: under bats with FW_AGENT_NOTICES unset no notice is sent; =0 is off" {
    unset FW_AGENT_NOTICES
    "$FW" runme new q -- 'echo q' >/dev/null
    bash "$TMPP/.context/runme/q/runme.sh" >/dev/null 2>&1
    FW_AGENT_NOTICES=0 bash "$TMPP/.context/runme/q/runme.sh" >/dev/null 2>&1
    sleep 1
    [ ! -s "$REC" ]
}

@test "T-5452: the watch names the next step at START and at EXIT" {
    "$FW" runme new w -- 'echo w' >/dev/null
    bash "$TMPP/.context/runme/w/runme.sh" >/dev/null 2>&1
    run "$FW" runme watch w --until start --timeout 10
    [ "$status" -eq 0 ]
    [[ "$output" == *"next: read "*"run.log, tell the operator it began, then arm the FINISH watch: "*"runme watch w"* ]]
    run "$FW" runme watch w --timeout 10
    [ "$status" -eq 0 ]
    [[ "$output" == *"this watch keeps watching for EXIT"* ]]
    [[ "$output" == *"next: read the result above"*"report it to the operator"* ]]
}
