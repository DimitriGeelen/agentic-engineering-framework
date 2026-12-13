#!/usr/bin/env bats
# T-4897: the unit-suite grader's re-run hint is this project's own scheduled command
# (cron registry <kind>-nightly), so a consumer's FW_UNIT_SUITE_DIR is included. The bare
# default made 055 run an empty corpus (T-4896). Harness: the check is EXTRACTED from the
# shipped agents/audit/audit.sh, as in t3794/t3621.

setup() {
    REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    WORK="$BATS_TEST_TMPDIR/t4897"
    mkdir -p "$WORK/ctx"
}

_run_check() {   # <context_dir>
    run env FW_UNIT_SUITE_REPORT="$WORK/missing-LATEST.yaml" SECTIONS="structure" \
        CTX="$1" REPO_ROOT="$REPO_ROOT" bash -c '
        pass() { echo "PASS|$1"; }
        info() { echo "INFO|$1"; }
        warn() { echo "WARN|$1"; echo "MITIGATION|$3"; }
        fail() { echo "FAIL|$1"; echo "MITIGATION|$3"; }
        eval "$(sed -n "/^pass_over() {/,/^}/p" "$REPO_ROOT/agents/audit/audit.sh")"
        eval "$(sed -n "/^warn_unenumerable() {/,/^}/p" "$REPO_ROOT/agents/audit/audit.sh")"
        eval "$(sed -n "/^_audit_is_prepush_scope() {/,/^}/p" "$REPO_ROOT/agents/audit/audit.sh")"
        eval "$(sed -n "/^check_unit_suite_report() {/,/^}/p" "$REPO_ROOT/agents/audit/audit.sh")"
        CONTEXT_DIR="$CTX"
        check_unit_suite_report
    '
}

@test "consumer registry: the hint is the project's own unit-suite-nightly command" {
    cat > "$WORK/ctx/cron-registry.yaml" <<'EOF'
jobs:
- id: unit-suite-nightly
  schedule: 30 2 * * *
  command: FW_UNIT_SUITE_DIR=/srv/proj/tests PROJECT_ROOT=/srv/proj /srv/proj/.agentic-framework/agents/audit/unit-suite.sh
  status: active
EOF
    _run_check "$WORK/ctx"
    [[ "$output" == *"MITIGATION|Run once by hand: FW_UNIT_SUITE_DIR=/srv/proj/tests PROJECT_ROOT=/srv/proj /srv/proj/.agentic-framework/agents/audit/unit-suite.sh"* ]]
}

# T-5781: with no <kind>-nightly entry there is no job to wait for, and the by-hand
# default exits 3 on a consumer (T-5775): the remedy names the job to register.
@test "no registry entry: the warning says no job is registered and names the entry to add" {
    printf 'jobs:\n- id: something-else\n  command: true\n' > "$WORK/ctx/cron-registry.yaml"
    _run_check "$WORK/ctx"
    [[ "$output" == *"WARN|Unit suite NOT CHECKED — no unit-suite-nightly job registered"* ]]
    [[ "$output" == *"MITIGATION|Register it: add a job with id: unit-suite-nightly"*"FW_UNIT_SUITE_DIR=<your tests dir>"*"bin/fw cron generate"*"bin/fw cron install"* ]]
    [[ "$output" != *"Run once by hand"* ]]
}

@test "no registry file at all: same register remedy" {
    _run_check "$WORK/nonexistent"
    [[ "$output" == *"MITIGATION|Register it: add a job with id: unit-suite-nightly"* ]]
}

@test "consumer layout: the remedy uses the vendored framework path" {
    run env FRAMEWORK_ROOT=/srv/proj/.agentic-framework PROJECT_ROOT=/srv/proj \
        FW_UNIT_SUITE_REPORT="$WORK/missing-LATEST.yaml" SECTIONS="structure" \
        CTX="$WORK/nonexistent" REPO_ROOT="$REPO_ROOT" bash -c '
        warn() { echo "WARN|$1"; echo "MITIGATION|$3"; }
        eval "$(sed -n "/^_audit_is_prepush_scope() {/,/^}/p" "$REPO_ROOT/agents/audit/audit.sh")"
        eval "$(sed -n "/^check_unit_suite_report() {/,/^}/p" "$REPO_ROOT/agents/audit/audit.sh")"
        CONTEXT_DIR="$CTX"; check_unit_suite_report'
    [[ "$output" == *"<project root>/.agentic-framework/agents/audit/unit-suite.sh"* ]]
    [[ "$output" == *".agentic-framework/bin/fw cron install"* ]]
}

@test "integration kind: register remedy with its own names" {
    run env FW_UNIT_SUITE_KIND=integration FW_UNIT_SUITE_REPORT="$WORK/missing-LATEST.yaml" \
        SECTIONS="structure" CTX="$WORK/nonexistent" REPO_ROOT="$REPO_ROOT" bash -c '
        warn() { echo "WARN|$1"; echo "MITIGATION|$3"; }
        eval "$(sed -n "/^_audit_is_prepush_scope() {/,/^}/p" "$REPO_ROOT/agents/audit/audit.sh")"
        eval "$(sed -n "/^check_unit_suite_report() {/,/^}/p" "$REPO_ROOT/agents/audit/audit.sh")"
        CONTEXT_DIR="$CTX"; check_unit_suite_report'
    [[ "$output" == *"WARN|Integration suite NOT CHECKED — no integration-suite-nightly job registered"* ]]
    [[ "$output" == *"agents/audit/integration-suite.sh"* ]]
}
