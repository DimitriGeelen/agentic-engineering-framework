#!/usr/bin/env bats
# T-5844: `fw runme pending` was silent about a handed-over run nobody watched. A watch removed
# watch.json once it reported EXIT, so a finished run that was never watched looked exactly like
# one that was (AEF-ontology-agent PL-009: a be.120 run finished unseen on 13 Dec). The watch now
# writes `reported` (the run's id); pending names FINISHED UNSEEN once per run, and HANDED OVER,
# NEVER WATCHED for a runme nobody has run or watched.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export TEST_TEMP_DIR
    export PROJECT_ROOT="$TEST_TEMP_DIR/proj"
    R="$PROJECT_ROOT/.context/runme"
    mkdir -p "$R"
    source "${BATS_TEST_DIRNAME}/../../lib/runme.sh"
    BG=""
}

teardown() {
    [ -n "$BG" ] && kill $BG 2>/dev/null || true
    rm -rf "$TEST_TEMP_DIR"
}

_runme() {   # _runme <name> <log-content>
    mkdir -p "$R/$1"; printf '#!/bin/bash\ntrue\n' > "$R/$1/runme.sh"
    printf '%b' "$2" > "$R/$1/run.log"
}

@test "T-5844: a finished, never-watched run is FINISHED UNSEEN once, then silent" {
    _runme up "10:00:00 RUNME START up 2026-12-13T10:00:00Z id=r1\n10:00:05 RUNME EXIT 3\n"
    run runme_pending
    [[ "$output" == *"FINISHED UNSEEN  up — exit 3"* ]]
    run runme_pending
    [ "$output" = "runme: nothing pending" ]
}

@test "T-5844: a finished run a watch reported (marker matches) is silent" {
    _runme up "10:00:00 RUNME START up 2026-12-13T10:00:00Z id=r1\n10:00:05 RUNME EXIT 0\n"
    echo r1 > "$R/up/reported"
    run runme_pending
    [ "$output" = "runme: nothing pending" ]
}

@test "T-5844: a re-run under the same name after a reported run is FINISHED UNSEEN again" {
    _runme up "10:00:00 RUNME START up x id=r1\n10:00:05 RUNME EXIT 0\n10:10:00 RUNME START up y id=r2\n10:10:05 RUNME EXIT 1\n"
    echo r1 > "$R/up/reported"
    run runme_pending
    [[ "$output" == *"FINISHED UNSEEN  up — exit 1"* ]]
}

@test "T-5844: a log with no run id still tells two runs apart" {
    _runme old "10:00:00 RUNME START old 2026-10-20T10:00:00Z user=op host=h\n10:00:01 RUNME EXIT 0\n"
    run runme_pending
    [[ "$output" == *"FINISHED UNSEEN  old"* ]]
    printf '11:00:00 RUNME START old 2026-10-20T11:00:00Z user=op host=h\n11:00:01 RUNME EXIT 2\n' >> "$R/old/run.log"
    run runme_pending
    [[ "$output" == *"FINISHED UNSEEN  old — exit 2"* ]]
}

@test "T-5844: a finished run with a LIVE watch is left to that watch" {
    _runme up "10:00:00 RUNME START up x id=r1\n10:00:05 RUNME EXIT 0\n"
    sleep 60 & BG=$!
    printf '{"watch_pid": %s, "arming_claude_pid": %s, "armed_at": "x"}\n' "$BG" "$BG" > "$R/up/watch.json"
    run runme_pending
    [[ "$output" != *"FINISHED UNSEEN"* ]]
}

@test "T-5844: never run and never watched is HANDED OVER, NEVER WATCHED, with the arm command" {
    _runme fresh ""
    run runme_pending
    [[ "$output" == *"HANDED OVER, NEVER WATCHED  fresh"*"runme watch fresh"* ]]
}

@test "T-5844: never run but watched is not HANDED OVER, NEVER WATCHED" {
    _runme fresh ""
    sleep 60 & BG=$!
    printf '{"watch_pid": %s, "arming_claude_pid": %s, "armed_at": "x"}\n' "$BG" "$BG" > "$R/fresh/watch.json"
    run runme_pending
    [[ "$output" != *"HANDED OVER, NEVER WATCHED"* ]]
}

@test "T-5844: the watch writes the reported marker when it reports EXIT" {
    _runme w "10:00:00 RUNME START w x id=r9\n10:00:01 RUNME EXIT 0\n"
    run runme_watch w --timeout 4
    [ "$(head -n 1 "$R/w/reported")" = "r9" ]
    run runme_pending
    [ "$output" = "runme: nothing pending" ]
}
