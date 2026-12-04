#!/usr/bin/env bats
# T-5511: a fabric card's file NAME is the path of the script it describes
# (scripts/check-apt-signing-keys.sh -> scripts-check-apt-signing-keys.yaml).
# The name axis classified that basename ANNOUNCED (signing + key) and ring20 had
# to allowlist two cards. The card announces a script, not a secret.
#
# Every silence test here is paired with a firing control in the same shape, so
# "does not fire" cannot pass because the scanner fires on nothing.
# No fixture holds a real secret.

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export PROJECT_ROOT="$TEST_TEMP_DIR"
    cd "$TEST_TEMP_DIR"
    git init -q .
    git config user.email t@t; git config user.name t
    printf 'aws-akia\tAKIA[0-9A-Z]{16}\n' > .secret-scan-patterns
    source "$FRAMEWORK_ROOT/agents/git/lib/secret-scan.sh"
}

teardown() {
    cd /
    rm -rf "$TEST_TEMP_DIR"
    unset PROJECT_ROOT
}

track() {
    mkdir -p "$(dirname "$1")"
    printf '%s\n' "${2:-x}" > "$1"
    git add -f "$1"
}

CARD_BODY='id: scripts-check-apt-signing-keys
name: check-apt-signing-keys.sh
type: script
location: scripts/check-apt-signing-keys.sh
purpose: verify apt repository signing keys are present'

@test "T-5511: the basename alone still classifies ANNOUNCED (the leg is not vacuous)" {
    run _secret_name_classify "scripts-check-apt-signing-keys.yaml"
    [ "$output" = "ANNOUNCED" ]
}

@test "T-5511: scan_names is silent on the ring20 fabric card" {
    track .fabric/components/scripts-check-apt-signing-keys.yaml "$CARD_BODY"
    track .fabric/components/lib-auth-token-refresh.yaml "$CARD_BODY"
    run scan_names
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

@test "T-5511: scan_names is silent on a card under a vendored copy" {
    track .agentic-framework/.fabric/components/scripts-check-apt-signing-keys.yaml "$CARD_BODY"
    run scan_names
    [ "$status" -eq 0 ]
}

@test "T-5511: scan_staged allows adding the ring20 fabric card" {
    track .fabric/components/scripts-check-apt-signing-keys.yaml "$CARD_BODY"
    run scan_staged
    [ "$status" -eq 0 ]
    [[ "$output" != *"name:"* ]]
}

@test "T-5511: the same name OUTSIDE components/ still fires ANNOUNCED" {
    track config/scripts-check-apt-signing-keys.yaml "x"
    track deploy/signing-key.yaml "x"
    track config/auth-token.json "x"
    run scan_names
    [ "$status" -eq 1 ]
    [[ "$output" == *"name:ANNOUNCED] config/scripts-check-apt-signing-keys.yaml"* ]]
    [[ "$output" == *"deploy/signing-key.yaml"* ]]
    [[ "$output" == *"config/auth-token.json"* ]]
}

@test "T-5511: a nested dir under components/ is not a card and still fires" {
    track .fabric/components/stash/signing-key.yaml "x"
    run scan_names
    [ "$status" -eq 1 ]
    [[ "$output" == *"name:ANNOUNCED"* ]]
}

@test "T-5511: DEFINITIVE names under .fabric/components/ still fire" {
    track .fabric/components/deploy.pem "x"
    track .fabric/components/.fw-secret-key "x"
    run scan_names
    [ "$status" -eq 1 ]
    [[ "$output" == *"name:DEFINITIVE] .fabric/components/deploy.pem"* ]]
    [[ "$output" == *".fabric/components/.fw-secret-key"* ]]
}

@test "T-5511: scan_staged still refuses an announced name outside the fabric" {
    track deploy/signing-key.yaml "x"
    run scan_staged
    [ "$status" -eq 1 ]
    [[ "$output" == *"name:ANNOUNCED"* ]]
}

@test "T-5511: the content axis still reads a card's body" {
    # Fake, pattern-shaped value built at run time; not a real credential.
    local fake="AKIA$(printf 'Z%.0s' {1..16})"
    track .fabric/components/scripts-check-apt-signing-keys.yaml "secret: $fake"
    run scan_staged
    [ "$status" -eq 1 ]
}
