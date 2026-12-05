#!/usr/bin/env bats
# T-5560 — `fw git commit` must read every message spelling git accepts.
#
# The defect: agents/git/lib/commit.sh handled `-m` with `message="$2"`, so a
# second `-m` overwrote the first (the task reference in the subject was lost
# and the gate refused "No task reference found"), and `--message=X`,
# `--message X` and `-mX` were not parsed at all — they fell through to git, so
# the task-reference check never saw them.
#
# Isolation: every test commits in a throwaway repo under $BATS_TEST_TMPDIR.

FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
GIT_AGENT="$FRAMEWORK_ROOT/agents/git/git.sh"

setup() {
    REPO="$BATS_TEST_TMPDIR/repo"
    mkdir -p "$REPO/.tasks/active" "$REPO/.context"
    git -C "$REPO" init -q .
    git -C "$REPO" config user.email "test@example.invalid"
    git -C "$REPO" config user.name "T-5560 fixture"
    git -C "$REPO" config core.hooksPath /dev/null
    printf -- '---\nid: T-5560\nstatus: started-work\n---\n# T-5560\n' \
        > "$REPO/.tasks/active/T-5560-fixture.md"
    echo base > "$REPO/base.txt"
    git -C "$REPO" add base.txt
    git -C "$REPO" commit -qm "T-0000: base"
    echo change > "$REPO/work.txt"
    git -C "$REPO" add work.txt
    BASE_SHA=$(git -C "$REPO" rev-parse HEAD)
    export REPO BASE_SHA
}

_commit() {
    run env PROJECT_ROOT="$REPO" TASKS_DIR="$REPO/.tasks" \
        bash "$GIT_AGENT" commit "$@"
}

_head_msg() { git -C "$REPO" log -1 --format=%B; }

_assert_committed() {
    [ "$status" -eq 0 ] || { echo "status=$status output=$output" >&2; return 1; }
    [ "$(git -C "$REPO" rev-parse HEAD)" != "$BASE_SHA" ] || { echo "no new commit" >&2; return 1; }
}

_assert_refused() {
    [ "$status" -ne 0 ] || { echo "expected refusal, got: $output" >&2; return 1; }
    [ "$(git -C "$REPO" rev-parse HEAD)" = "$BASE_SHA" ] || { echo "a commit was created" >&2; return 1; }
}

@test "two -m: task ref only in the first is found, both paragraphs kept" {
    _commit -m "T-5560: subject" -m "Co-Authored-By: Someone <x@example.invalid>" -- work.txt
    _assert_committed
    expected=$'T-5560: subject\n\nCo-Authored-By: Someone <x@example.invalid>'
    [ "$(_head_msg)" = "$expected" ] || { echo "got: $(_head_msg)" >&2; false; }
}

@test "three -m are joined as paragraphs in order" {
    _commit -m "T-5560: a" -m "b" -m "c"
    _assert_committed
    [ "$(_head_msg)" = $'T-5560: a\n\nb\n\nc' ]
}

@test "--message=X is parsed as the message" {
    _commit --message="T-5560: equals form"
    _assert_committed
    [ "$(_head_msg)" = "T-5560: equals form" ]
}

@test "--message X is parsed as the message" {
    _commit --message "T-5560: separate form"
    _assert_committed
    [ "$(_head_msg)" = "T-5560: separate form" ]
}

@test "-mX is parsed as the message" {
    _commit "-mT-5560: attached form"
    _assert_committed
    [ "$(_head_msg)" = "T-5560: attached form" ]
}

@test "mixed spellings join in order" {
    _commit -m "T-5560: one" --message="two" "-mthree" --message "four"
    _assert_committed
    [ "$(_head_msg)" = $'T-5560: one\n\ntwo\n\nthree\n\nfour' ]
}

@test "refused without a task ref: -m (two of them)" {
    _commit -m "subject" -m "body"
    _assert_refused
    [[ "$output" == *"No task reference found"* ]]
}

@test "refused without a task ref: --message=X" {
    _commit --message="no reference here"
    _assert_refused
    [[ "$output" == *"No task reference found"* ]]
}

@test "refused without a task ref: --message X" {
    _commit --message "no reference here"
    _assert_refused
    [[ "$output" == *"No task reference found"* ]]
}

@test "refused without a task ref: -mX" {
    _commit "-mno reference here"
    _assert_refused
    [[ "$output" == *"No task reference found"* ]]
}

@test "task ref in a later -m paragraph still counts (whole message is checked)" {
    _commit -m "subject line" -m "Refs T-5560"
    _assert_committed
    [ "$(_head_msg)" = $'subject line\n\nRefs T-5560' ]
}
