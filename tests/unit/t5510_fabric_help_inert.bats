#!/usr/bin/env bats
# T-5510: `fw fabric <verb> --help` / `-h` must print usage, exit 0 and write nothing.
#
# Origin: ring20 (2026-12-04, their T-2931) ran `fw fabric scan --help`; it ran the
# scan and created 354 cards. Every shell verb also ran `mkdir -p .fabric/components`
# before reading its arguments. The fixture below is populated so that a verb that
# DID run would write (scan creates cards for lib/a.sh and lib/b.sh, enrich rewrites
# cards); the tree is fingerprinted before and after each call.

FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
FABRIC_SH="$FRAMEWORK_ROOT/agents/fabric/fabric.sh"

VERBS="register scan search get deps impact blast-radius ui drift validate lint overview subsystem stats enrich"

setup() {
    FIX="$BATS_TEST_TMPDIR/proj"
    mkdir -p "$FIX/lib" "$FIX/.fabric/components"
    echo 'source lib/b.sh' > "$FIX/lib/a.sh"
    echo 'echo b' > "$FIX/lib/b.sh"
    printf 'patterns:\n  - glob: "lib/*.sh"\n' > "$FIX/.fabric/watch-patterns.yaml"
    printf 'id: x\nname: x\nlocation: lib/zz.sh\npurpose: TODO\n' > "$FIX/.fabric/components/x.yaml"
    (cd "$FIX" && git init -q && git -c user.email=t@t -c user.name=t add -A \
        && git -c user.email=t@t -c user.name=t commit -qm init)
}

fingerprint() {
    (cd "$FIX" && find . -path ./.git -prune -o -print0 | sort -z \
        | xargs -0 stat -c '%n %s %Y' 2>/dev/null; \
     find . -path ./.git -prune -o -type f -print0 | sort -z | xargs -0 md5sum)
}

run_help() {
    local verb="$1" flag="$2" before after
    before=$(fingerprint)
    run env PROJECT_ROOT="$FIX" bash -c 'cd "$1" && timeout 60 "$2" "$3" "$4"' _ \
        "$FIX" "$FABRIC_SH" "$verb" "$flag"
    after=$(fingerprint)
    [ "$status" -eq 0 ] || { echo "$verb $flag exit=$status: $output"; return 1; }
    grep -qi "usage" <<<"$output" || { echo "$verb $flag: no usage text: $output"; return 1; }
    [ "$before" = "$after" ] || { echo "$verb $flag mutated the fixture"; diff <(echo "$before") <(echo "$after"); return 1; }
}

@test "control: scan without --help DOES write cards in this fixture" {
    run env PROJECT_ROOT="$FIX" bash -c 'cd "$1" && timeout 120 "$2" scan' _ "$FIX" "$FABRIC_SH"
    [ -f "$FIX/.fabric/components/lib-a.yaml" ]
}

@test "scan --help prints usage, exits 0, writes nothing" {
    run_help scan --help
    grep -q "fw fabric scan" <<<"$output"
}

@test "scan -h prints usage, exits 0, writes nothing" {
    run_help scan -h
}

@test "every fabric verb: --help is inert" {
    local v
    for v in $VERBS; do run_help "$v" --help; done
}

@test "every fabric verb: -h is inert" {
    local v
    for v in $VERBS; do
        # enrich is argparse: -h is its native help flag too.
        run_help "$v" -h
    done
}

@test "help flag after a positional argument is still inert (register lib/a.sh --help)" {
    local before after
    before=$(fingerprint)
    run env PROJECT_ROOT="$FIX" bash -c 'cd "$1" && "$2" register lib/a.sh --help' _ "$FIX" "$FABRIC_SH"
    after=$(fingerprint)
    [ "$status" -eq 0 ]
    [ "$before" = "$after" ]
}

@test "plain fw fabric --help still prints the full usage" {
    run env PROJECT_ROOT="$FIX" "$FABRIC_SH" --help
    [ "$status" -eq 0 ]
    grep -q "Registration:" <<<"$output"
}
