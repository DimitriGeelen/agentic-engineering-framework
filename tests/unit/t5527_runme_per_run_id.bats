#!/usr/bin/env bats
# T-5527: the operator ran one runme twice (~10 s apart). Both runs, and both sidecar
# notices, carried the same id: the id was fixed when `fw runme new` wrote the script,
# so nothing told run 1 (rc=0) from run 2 (rc=2), and the watch named only run.log.
# Each execution now gets its own id, <build-id>.<exec-id>; the watch names it and
# points at run.log.1 when an earlier run of the same build exists.

setup() {
    LIB="$BATS_TEST_DIRNAME/../../lib/runme.sh"
    TMPP="$(mktemp -d)"
    FW="$BATS_TEST_TMPDIR/fw-runme"
    printf '#!/bin/bash\nexport PROJECT_ROOT=%q\n[ "$1" = runme ] && shift\nsource %q\nrunme_main "$@"\n' "$TMPP" "$LIB" > "$FW"
    chmod +x "$FW"
    D="$TMPP/.context/runme"
}

teardown() { rm -rf "$TMPP"; }

_start_id() { sed -n 's/.*RUNME START .* id=\([^ ]*\)$/\1/p' "$1" | head -1; }
_exit_id()  { sed -n 's/.*RUNME EXIT [0-9]* id=\([^ ]*\)$/\1/p' "$1" | tail -1; }

@test "two executions of one build carry different ids, both under the build id" {
    "$FW" runme new twice -- 'echo body' >/dev/null
    BUILD=$(cat "$D/twice/run.id")
    bash "$D/twice/runme.sh" >/dev/null 2>&1; sleep 0.4
    bash "$D/twice/runme.sh" >/dev/null 2>&1; sleep 0.4
    id1=$(_start_id "$D/twice/run.log.1"); id2=$(_start_id "$D/twice/run.log")
    [ -n "$id1" ] && [ -n "$id2" ]
    [ "$id1" != "$id2" ]
    [[ "$id1" == "$BUILD".* ]]
    [[ "$id2" == "$BUILD".* ]]
    # START and EXIT of one run carry the same id
    [ "$(_exit_id "$D/twice/run.log.1")" = "$id1" ]
    [ "$(_exit_id "$D/twice/run.log")" = "$id2" ]
}

@test "watch names the run it reports and points at the previous run's log" {
    "$FW" runme new named -- 'echo body' >/dev/null
    bash "$D/named/runme.sh" >/dev/null 2>&1; sleep 0.4
    bash "$D/named/runme.sh" >/dev/null 2>&1; sleep 0.4
    id2=$(_start_id "$D/named/run.log")
    run "$FW" runme watch named --timeout 10
    [ "$status" -eq 0 ]
    [[ "$output" == *"named finished (exit 0) run=$id2"* ]]
    [[ "$output" == *"$D/named/run.log.1"* ]]
}

@test "watch of a single run mentions no previous run" {
    "$FW" runme new once -- 'echo body' >/dev/null
    bash "$D/once/runme.sh" >/dev/null 2>&1; sleep 0.4
    run "$FW" runme watch once --timeout 10
    [ "$status" -eq 0 ]
    [[ "$output" == *"once finished (exit 0) run="* ]]
    [[ "$output" != *"run.log.1"* ]]
}

@test "notices carry the per-execution id" {
    REC="$BATS_TEST_TMPDIR/sent"
    printf '#!/bin/bash\nprintf "%%s\\n" "$*" >> %q\n' "$REC" > "$BATS_TEST_TMPDIR/fakefw"
    chmod +x "$BATS_TEST_TMPDIR/fakefw"
    "$FW" runme new note -- 'echo body' >/dev/null
    BUILD=$(cat "$D/note/run.id")
    FW_AGENT_NOTICES=1 FW_RUNME_NOTIFY_FW="$BATS_TEST_TMPDIR/fakefw" FW_RUNME_NOTIFY_TO=peer \
        bash "$D/note/runme.sh" >/dev/null 2>&1
    FW_AGENT_NOTICES=1 FW_RUNME_NOTIFY_FW="$BATS_TEST_TMPDIR/fakefw" FW_RUNME_NOTIFY_TO=peer \
        bash "$D/note/runme.sh" >/dev/null 2>&1
    i=0; until [ "$(grep -c . "$REC" 2>/dev/null || echo 0)" -ge 4 ]; do i=$((i+1)); [ $i -lt 100 ] || break; sleep 0.1; done
    [ "$(grep -c . "$REC")" -eq 4 ]
    ids=$(sed -n 's/.* id=\([^ ]*\) rc=.*/\1/p' "$REC" | sort -u)
    [ "$(printf '%s\n' "$ids" | grep -c .)" -eq 2 ]
    ! printf '%s\n' "$ids" | grep -qx "$BUILD" || false
    printf '%s\n' "$ids" | while read -r x; do [[ "$x" == "$BUILD".* ]]; done
}
