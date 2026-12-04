#!/usr/bin/env bats
# T-5531 — the T-3077 A1 guard must not blame the gates suite for Tier 0
# artefacts the LIVE harness hook writes, and must still catch the suite's own.
#
# Origin: 2026-12-04, A1 red with .tier0-approval.lock and .tier0-approval.pending
# in the live .context/working. strace showed the suite opened nothing there; the
# files were the live session's own (its check-tier0 hook leaves the flock file
# forever after the first block, and files a pending hash + card on every block).
#
# Runs the guard's helpers against a fixture root, never the live surface.

T3077="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)/tests/governance/test_t3077_approvals_surface_isolation.bats"

setup() {
    eval "$(sed -n '/^_surface_manifest()/,/^}/p; /^_live_surface_paths()/,/^}/p; /^_capture_new_surface()/,/^}/p; /^_unattributed_sightings()/,/^}/p' "$T3077")"
    declare -F _capture_new_surface >/dev/null
    declare -F _unattributed_sightings >/dev/null
    FRAMEWORK_ROOT="$BATS_TEST_TMPDIR/root"
    W="$FRAMEWORK_ROOT/.context/working"
    A="$FRAMEWORK_ROOT/.context/approvals"
    mkdir -p "$W" "$A"
    BASE="$BATS_TEST_TMPDIR/base"
    CAP="$BATS_TEST_TMPDIR/cap"
    mkdir -p "$CAP"
}

_baseline() { _surface_manifest > "$BASE"; }
_judge()    { _capture_new_surface "$BASE" "$CAP"; _unattributed_sightings "$CAP"; }

# $1 hash, $2 origin kind
_card() {
    printf 'command_hash: %s\ncommand_preview: x\nstatus: pending\norigin:\n  kind: %s\n' \
        "$1" "$2" > "$A/pending-${1:0:12}.yaml"
}

@test "T-5531: a lock that existed before the run is not a sighting (the original red)" {
    : > "$W/.tier0-approval.lock"
    _baseline
    run _judge
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

@test "T-5531: a lock created during the run is not a sighting either" {
    _baseline
    : > "$W/.tier0-approval.lock"
    run _judge
    [ -z "$output" ]
}

@test "T-5531: an unchanged pending hash from before the run is not a sighting" {
    echo "aaaa 1 PENDING" > "$W/.tier0-approval.pending"
    _card aaaaaaaaaaaaaaaa test
    _baseline
    run _judge
    [ -z "$output" ]
}

@test "T-5531: a live agent session's block during the run is attributed to it" {
    _baseline
    echo "bbbbbbbbbbbbbbbb 1 PENDING" > "$W/.tier0-approval.pending"
    _card bbbbbbbbbbbbbbbb agent
    run _judge
    [ -z "$output" ]
}

@test "T-5531: a card filed under bats (kind=test) is the suite's and is reported" {
    _baseline
    echo "cccccccccccccccc 1 PENDING" > "$W/.tier0-approval.pending"
    _card cccccccccccccccc test
    run _judge
    [[ "$output" == *"pending-cccccccccccc.yaml"* ]]
    [[ "$output" == *".tier0-approval.pending"* ]]
}

@test "T-5531: a pending hash with no card at all is reported (unknown provenance fails)" {
    _baseline
    echo "dddddddddddddddd 1 PENDING" > "$W/.tier0-approval.pending"
    run _judge
    [[ "$output" == *".tier0-approval.pending"* ]]
}

@test "T-5531: a suite card is reported even when a live card shares its hash" {
    _baseline
    _card eeeeeeeeeeeeeeee agent
    _capture_new_surface "$BASE" "$CAP"
    _card eeeeeeeeeeeeeeee test
    run _judge
    [[ "$output" == *"pending-eeeeeeeeeeee.yaml"* ]]
}

@test "T-5531: a pre-run pending overwritten with a suite hash is reported" {
    echo "ffff 1 PENDING" > "$W/.tier0-approval.pending"
    _baseline
    echo "1111111111111111 2 PENDING" > "$W/.tier0-approval.pending"
    run _judge
    [[ "$output" == *".tier0-approval.pending"* ]]
}

@test "T-5531: the GRANTED file is still part of the surface" {
    _baseline
    echo "9999 1" > "$W/.tier0-approval"
    run _judge
    [[ "$output" == *"/.tier0-approval"* ]]
}
