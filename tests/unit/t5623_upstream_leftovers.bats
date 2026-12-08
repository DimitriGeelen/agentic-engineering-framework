#!/usr/bin/env bats
# T-5623 (150-skills-manager, be.105, msg 83a5d42b): fw upgrade writes
# <file>.upstream beside a consumer-customised template. The T-4814 summary named
# only the ones THIS run wrote, so the ones from be.94 and be.97 were never shown
# again and were later committed by accident.
#
# Surfaces under test:
#   lib/upstream_leftovers.py           scan / summary / doctor
#   _t5623_emit_upstream_count          (lib/upgrade.sh) one summary line
#   doctor_upstream_leftovers           (lib/doctor-upstream-leftovers.sh) WARN/INFO/none
#   UPSTREAM_LEFTOVER_WARN_DAYS         (lib/config.sh) registered, wired into fw doctor
#   do_upgrade end to end               the count line appears after a real upgrade

load ../test_helper

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    export NO_COLOR=1
    H="$FRAMEWORK_ROOT/lib/upstream_leftovers.py"
    P="$TEST_TEMP_DIR/proj"
    mkdir -p "$P/.claude/commands" "$P/.git/x" "$P/.agentic-framework/sub" "$P/node_modules/m" "$P/scripts"
}

teardown() {
    [ -d "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
}

_seed() {
    : > "$P/.claude/commands/resume.md.upstream"
    : > "$P/scripts/tl.sh.upstream"
    : > "$P/.git/x/HEAD.upstream"                  # never ours
    : > "$P/.agentic-framework/.upstream"          # vendored sentinel (T-2232)
    : > "$P/.agentic-framework/sub/a.md.upstream"  # inside the vendored copy
    : > "$P/node_modules/m/b.upstream"
    : > "$P/scripts/.upstream"                     # no stem: not a template copy
}

@test "scan lists *.upstream in the project and skips .git, .agentic-framework, node_modules" {
    _seed
    run python3 "$H" list "$P"
    [ "$status" -eq 0 ]
    [ "${#lines[@]}" -eq 2 ]
    [[ "$output" == *".claude/commands/resume.md.upstream"* ]]
    [[ "$output" == *"scripts/tl.sh.upstream"* ]]
}

@test "summary splits new from this run and left from earlier runs, with a list command" {
    _seed
    run python3 "$H" summary "$P" --new .claude/commands/resume.md.upstream
    [ "$status" -eq 0 ]
    [[ "$output" == *"2 .upstream file(s) in this project: 1 new from this run, 1 left from earlier runs"* ]]
    [[ "$output" == *"find . -name '*.upstream'"* ]]
}

@test "summary is silent when the project has none" {
    run python3 "$H" summary "$P"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
}

@test "doctor verdict: WARN when one is older than the threshold, INFO when all are newer, nothing when none" {
    run python3 "$H" doctor "$P" --days 14
    [ "$status" -eq 0 ]
    [ -z "$output" ]

    _seed
    run python3 "$H" doctor "$P" --days 14
    [ "$status" -eq 0 ]
    [[ "$output" == INFO* ]]
    [[ "$output" == *"2 .upstream file(s)"* ]]

    touch -d '20 days ago' "$P/scripts/tl.sh.upstream"
    run python3 "$H" doctor "$P" --days 14
    [ "$status" -eq 1 ]
    [[ "$output" == WARN* ]]
    [[ "$output" == *"1 older than 14 day(s)"* ]]
}

@test "_t5623_emit_upstream_count prints the line through the helper; silent when none" {
    run bash -c "source '$FRAMEWORK_ROOT/lib/upgrade.sh' >/dev/null 2>&1; _t5623_emit_upstream_count '$P'"
    [ "$status" -eq 0 ]
    [ -z "$output" ]
    _seed
    run bash -c "source '$FRAMEWORK_ROOT/lib/upgrade.sh' >/dev/null 2>&1; _t5623_emit_upstream_count '$P' .claude/commands/resume.md"
    [ "$status" -eq 0 ]
    [[ "$output" == *"2 .upstream file(s) in this project: 1 new from this run, 1 left from earlier runs"* ]]
}

@test "doctor_upstream_leftovers: WARN counts a warning, INFO does not, none prints nothing" {
    run bash -c "warnings=0; source '$FRAMEWORK_ROOT/lib/doctor-upstream-leftovers.sh'; doctor_upstream_leftovers '$P' 14; echo \"w=\$warnings\""
    [ "$status" -eq 0 ]
    [ "$output" = "w=0" ]

    _seed
    run bash -c "warnings=0; source '$FRAMEWORK_ROOT/lib/doctor-upstream-leftovers.sh'; doctor_upstream_leftovers '$P' 14; echo \"w=\$warnings\""
    [[ "$output" == *"INFO"*".upstream"* ]]
    [[ "$output" == *"w=0"* ]]

    touch -d '20 days ago' "$P/scripts/tl.sh.upstream"
    run bash -c "warnings=0; source '$FRAMEWORK_ROOT/lib/doctor-upstream-leftovers.sh'; doctor_upstream_leftovers '$P' 14; echo \"w=\$warnings\""
    [[ "$output" == *"WARN"*"older than 14 day(s)"* ]]
    [[ "$output" == *"w=1"* ]]
}

@test "UPSTREAM_LEFTOVER_WARN_DAYS is registered with default 14 and wired into fw doctor" {
    run bash -c "source '$FRAMEWORK_ROOT/lib/config.sh'; fw_config UPSTREAM_LEFTOVER_WARN_DAYS; FW_UPSTREAM_LEFTOVER_WARN_DAYS=3 fw_config UPSTREAM_LEFTOVER_WARN_DAYS"
    [ "$status" -eq 0 ]
    [ "${lines[0]}" = "14" ]
    [ "${lines[1]}" = "3" ]
    grep -q 'doctor_upstream_leftovers "$PROJECT_ROOT"' "$FRAMEWORK_ROOT/bin/fw"
}

@test "fw upgrade prints the count line, splitting this run's copy from an earlier leftover" {
    C="$TEST_TEMP_DIR/consumer"
    mkdir -p "$C" && cd "$C" && git init -q && git config user.email t@t && git config user.name t
    "$FRAMEWORK_ROOT/bin/fw" init . >/dev/null 2>&1 || true
    [ -f "$C/.claude/commands/resume.md" ] || { echo "fw init created no resume.md"; false; }
    printf '\n<!-- our own resume notes -->\n' >> "$C/.claude/commands/resume.md"
    : > "$C/old-template.sh.upstream"     # left over from an earlier upgrade
    git add -A >/dev/null 2>&1 && git commit -qm base >/dev/null 2>&1 || true

    run env PROJECT_ROOT="$C" timeout 600 "$FRAMEWORK_ROOT/bin/fw" upgrade "$C"
    [ -f "$C/.claude/commands/resume.md.upstream" ]
    [[ "$output" == *"2 .upstream file(s) in this project: 1 new from this run, 1 left from earlier runs"* ]]
}
