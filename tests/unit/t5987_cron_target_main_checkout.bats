#!/usr/bin/env bats
# T-5987: the deployed crontab is named for the MAIN checkout, whichever checkout
# `fw cron install` runs from.
#
# Field report (010-termlink msg 2afe06e9): an install from a linked worktree wrote
# a second /etc/cron.d file named after the worktree. 34 of its 35 lines duplicated
# the project's own file, so production jobs ran twice for 4.5 months. T-4822 had
# made the job LINES name the main checkout, not the FILE NAME.
#
# Temp repos and a temp FW_CRON_INSTALL_DIR only: /etc/cron.d is never touched.

load ../git_fence

setup() {
    FW_SRC="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
    S="$(cd "$(mktemp -d)" && pwd -P)"
    PROJ="$S/My.Proj" WT="$S/wt-feature" CRON="$S/cron.d"
    mkdir -p "$CRON" "$S/home"
    _project "$PROJ"
    _repo "$PROJ"
    git -C "$PROJ" worktree add -q "$WT" -b wt-branch
}

teardown() {
    [ -n "${S:-}" ] && rm -rf "$S"
}

_project() {
    mkdir -p "$1/.context"
    printf 'project_name: t5987\nframework_path: %s\n' "$FW_SRC" > "$1/.framework.yaml"
    cat > "$1/.context/cron-registry.yaml" <<'YAML'
jobs:
  - id: send-report
    name: Send report
    schedule: "0 6 * * *"
    command: scripts/send-report.sh
    status: active
YAML
}

_repo() {
    git -C "$1" init -q
    git -C "$1" config user.email t@t
    git -C "$1" config user.name t
    git -C "$1" add -A
    git -C "$1" commit -qm fixture
}

_fw_in() {
    local root="$1"; shift
    (cd "$root" && env -i PATH="/usr/local/bin:/usr/bin:/bin" HOME="$S/home" \
        PROJECT_ROOT="$root" FW_CRON_INSTALL_DIR="$CRON" "$FW_SRC/bin/fw" "$@")
}

_target() {
    FW_CRON_INSTALL_DIR="$CRON" bash -c 'source "$1/lib/cron-registry.sh" && cron_install_target "$2"' _ "$FW_SRC" "$1"
}

@test "install from the worktree alone writes one file, named for the main checkout" {
    run _fw_in "$WT" cron install
    echo "$output"
    [ "$status" -eq 0 ]
    [ "$(ls "$CRON")" = "agentic-audit-my-proj" ]
    grep -q "^# Project: $PROJ\$" "$CRON/agentic-audit-my-proj"
}

@test "install from the worktree overwrites the main checkout's file, adds no second" {
    run _fw_in "$PROJ" cron install
    [ "$status" -eq 0 ]
    [ "$(ls "$CRON")" = "agentic-audit-my-proj" ]
    sed -i 's/0 6 \* \* \*/30 7 * * */' "$WT/.context/cron-registry.yaml"
    run _fw_in "$WT" cron install
    echo "$output"
    [ "$status" -eq 0 ]
    [ "$(ls "$CRON")" = "agentic-audit-my-proj" ]
    [ "$(grep -c 'send-report.sh' "$CRON/agentic-audit-my-proj")" -eq 1 ]
    grep -q '^30 7 \* \* \* root' "$CRON/agentic-audit-my-proj"
}

@test "cron status in the worktree reads the main checkout's deployed file" {
    _fw_in "$PROJ" cron install
    run _fw_in "$WT" cron status
    echo "$output"
    [[ "$output" == *"Deployed: $CRON/agentic-audit-my-proj"* ]]
    [[ "$output" != *"not installed yet"* ]]
}

@test "the index-health check resolves the same file from the worktree" {
    run env FW_CRON_INSTALL_DIR="$CRON" python3 -c '
import sys; sys.path.insert(0, sys.argv[1] + "/lib")
from vector_index_health import cron_install_target
print(cron_install_target(sys.argv[2]))' "$FW_SRC" "$WT"
    [ "$output" = "$CRON/agentic-audit-my-proj" ]
}

@test "main checkout: name unchanged" {
    [ "$(_target "$PROJ")" = "$CRON/agentic-audit-my-proj" ]
}

@test "non-git project directory keeps its own basename" {
    _project "$S/Plain Dir"
    [ "$(_target "$S/Plain Dir")" = "$CRON/agentic-audit-plain-dir" ]
    run _fw_in "$S/Plain Dir" cron install
    [ "$status" -eq 0 ]
    [ "$(ls "$CRON")" = "agentic-audit-plain-dir" ]
}

@test "project in a subdirectory of the repo: its own name from both checkouts, never the repo root's" {
    _project "$PROJ/sub"
    git -C "$PROJ" add -A
    git -C "$PROJ" commit -qm sub
    git -C "$PROJ" worktree add -q "$S/wt2" -b wt2
    [ "$(_target "$PROJ/sub")" = "$CRON/agentic-audit-sub" ]
    [ "$(_target "$S/wt2/sub")" = "$CRON/agentic-audit-sub" ]
    run _fw_in "$S/wt2/sub" cron install
    echo "$output"
    [ "$status" -eq 0 ]
    [ "$(ls "$CRON")" = "agentic-audit-sub" ]
    grep -q "^# Project: $PROJ/sub\$" "$CRON/agentic-audit-sub"
}

@test "Watchtower pause in a worktree writes the main checkout's file with main-checkout lines" {
    [ "$(id -u)" -eq 0 ] || skip "Watchtower installs the crontab only as root"
    run env FW_CRON_INSTALL_DIR="$CRON" PROJECT_ROOT="$WT" python3 -c '
import sys; sys.path.insert(0, sys.argv[1])
import web.blueprints.cron as c
assert str(c.PROJECT_ROOT) == sys.argv[2], c.PROJECT_ROOT
c._regenerate_cron()' "$FW_SRC" "$WT"
    echo "$output"
    [ "$status" -eq 0 ]
    [ "$(ls "$CRON")" = "agentic-audit-my-proj" ]
    grep -q "cd \"$PROJ\"" "$CRON/agentic-audit-my-proj"
    ! grep -q "$WT" "$CRON/agentic-audit-my-proj" || false
}
