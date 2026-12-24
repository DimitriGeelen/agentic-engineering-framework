#!/usr/bin/env bats
# T-5788 (010-termlink 8e88398f, 150-skills-manager 2a9eae96): three structure checks
# scan framework-owned source at the project root. A consumer keeps that source in
# .agentic-framework/, so each warned NOT EVALUATED there on every audit. They now
# print one INFO in a consumer and grade nothing; in the framework repo (FRAMEWORK.md
# + bin/fw at the root) they run as before, empty-set WARN included.
#
# The shipped blocks and helpers are cut out of audit.sh, not copied; an extraction
# that loses a block fails loudly.

setup() {
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    AUDIT="$REPO_ROOT/agents/audit/audit.sh"
    PROJ="$BATS_TEST_TMPDIR/proj"
    mkdir -p "$PROJ/.context/designer/projects/aef-real" "$PROJ/.tasks/active" "$PROJ/.tasks/completed"
    : > "$PROJ/.tasks/completed/T-9001-shipped.md"
    BLOCKS="$BATS_TEST_TMPDIR/blocks.sh"
    {
        sed -n '/^pass_over() {/,/^}/p;/^warn_unenumerable() {/,/^}/p;/^_audit_framework_source_only() {/,/^}/p' "$AUDIT"
        awk '/^seed_ref_missing=0$/{f=1} /^# T-2985 \(arc-014/{f=0} f' "$AUDIT"
        awk '/^splitroot_violations=0$/{f=1} /^# T-1975 \(L-417 prevention\)/{f=0} f' "$AUDIT"
        awk '/^stale_slice_count=0$/{f=1} /^# T-2096 \(OBS-036, sibling to L-417/{f=0} f' "$AUDIT"
    } > "$BLOCKS"
    local anchor
    for anchor in 'seed_ref_missing=0' 'splitroot_violations=0' 'stale_slice_count=0' '_audit_framework_source_only() {'; do
        grep -qxF "$anchor" "$BLOCKS" || { echo "extraction lost: $anchor" >&2; return 1; }
    done
}

_consumer() {
    mkdir -p "$PROJ/.agentic-framework/bin" "$PROJ/.agentic-framework/lib/seeds/tasks" "$PROJ/.agentic-framework/web"
    : > "$PROJ/.agentic-framework/FRAMEWORK.md"
    : > "$PROJ/.agentic-framework/bin/fw"
}

_framework() {
    mkdir -p "$PROJ/bin" "$PROJ/lib/seeds/tasks" "$PROJ/web/templates" "$PROJ/web/blueprints"
    : > "$PROJ/FRAMEWORK.md"
    : > "$PROJ/bin/fw"
}

_run() {
    run env PROJECT_ROOT="$PROJ" bash -c '
        pass() { echo "PASS|$1"; }
        info() { echo "INFO|$1"; }
        warn() { echo "WARN|$1"; }
        fail() { echo "FAIL|$1"; }
        source "$1/lib/fw-command.sh"
        source "$2"
    ' _ "$REPO_ROOT" "$BLOCKS"
    [ "$status" -eq 0 ]
}

SUFFIX='framework-repo only — the source it scans lives in .agentic-framework/ here (T-5788)'

_three_infos_only() {
    [ "$(printf '%s\n' "$output" | wc -l)" -eq 3 ]
    [ "${lines[0]}" = "INFO|Onboarding-seed corpus references: $SUFFIX" ]
    [ "${lines[1]}" = "INFO|No PROJECT_ROOT resolution of framework-owned assets: $SUFFIX" ]
    [ "${lines[2]}" = "INFO|No stale-slice-references: $SUFFIX" ]
}

@test "consumer: exactly three INFO lines, nothing graded" {
    _consumer
    _run
    _three_infos_only
}

@test "consumer with its own lib/ and web/: its files are not graded either" {
    _consumer
    mkdir -p "$PROJ/lib" "$PROJ/web/templates"
    echo 'X = PROJECT_ROOT / "lib"' > "$PROJ/lib/own.py"
    echo '<p>ships in T-9001</p>' > "$PROJ/web/templates/own.html"
    _run
    _three_infos_only
}

@test "framework repo: clean source passes with the examined counts" {
    _framework
    echo 'run fw corpus explain aef-real' > "$PROJ/lib/seeds/tasks/T-001-x.md"
    echo 'x = 1' > "$PROJ/lib/ok.py"
    _run
    [[ "$output" == *"PASS|All onboarding-seed corpus references resolve to existing maps — examined 1 "* ]]
    [[ "$output" == *"PASS|No PROJECT_ROOT resolution of framework-owned assets (T-2648, OBS-097) — examined 1 "* ]]
    [[ "$output" == *"PASS|No stale-slice-references (L-417) — examined 1 "* ]]
    [ "$(grep -c '^INFO|' <<<"$output")" -eq 0 ]
}

@test "framework repo: violations are still found" {
    _framework
    echo 'run fw corpus explain aef-ghost' > "$PROJ/lib/seeds/tasks/T-001-x.md"
    echo 'X = PROJECT_ROOT / "lib"  # ships in T-9001' > "$PROJ/lib/bad.py"
    _run
    [[ "$output" == *"FAIL|Seed 'lib/seeds/tasks/T-001-x.md' routes to corpus map 'aef-ghost'"* ]]
    [[ "$output" == *"FAIL|Found 1 PROJECT_ROOT resolution(s)"* ]]
    [[ "$output" == *"WARN|Found 1 stale-slice-reference(s)"* ]]
}

@test "framework repo: an empty candidate set still WARNs NOT EVALUATED, three times" {
    _framework
    _run
    [ "$(grep -c '^WARN|.*NOT EVALUATED: candidate set empty' <<<"$output")" -eq 3 ]
    [ "$(grep -c '^INFO|' <<<"$output")" -eq 0 ]
}

@test "framework repo with a vendored self-copy is still the framework repo" {
    _framework
    _consumer
    _run
    [ "$(grep -c '^INFO|' <<<"$output")" -eq 0 ]
    [ "$(grep -c '^WARN|.*NOT EVALUATED' <<<"$output")" -eq 3 ]
}

@test "real audit, structure section, on a consumer: three INFO lines, no verdict from these checks" {
    _consumer
    mkdir -p "$PROJ/.context/working" "$PROJ/.context/locks" "$PROJ/.tasks/templates"
    cp "$REPO_ROOT/.tasks/templates/default.md" "$PROJ/.tasks/templates/default.md"
    # The exit code is the whole section's (other checks warn on a bare fixture);
    # the end marker is what proves the section ran.
    run env PROJECT_ROOT="$PROJ" CONTEXT_DIR="$PROJ/.context" TASKS_DIR="$PROJ/.tasks" \
        timeout 300 "$AUDIT" --section structure
    [[ "$output" == *"=== END AUDIT ==="* ]]
    [ "$(grep -F "$SUFFIX" <<<"$output" | grep -c '\[INFO\]')" -eq 3 ]
    [ "$(grep -E '\[(WARN|FAIL|PASS)\]' <<<"$output" | grep -cE 'onboarding-seed corpus|framework-owned assets|stale-slice-reference')" -eq 0 ]
}
