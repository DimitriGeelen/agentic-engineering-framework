#!/usr/bin/env bats
# T-5884 — `fw git commit` stages the task file itself, so a commit looks complete
# while the task's own report or declared files stay behind. It now names them,
# without staging anything and without blocking.
#
# Every test commits in a throwaway repo under $BATS_TEST_TMPDIR. Silence checks
# also assert that the commit landed, so a run that did nothing cannot pass them.

FRAMEWORK_ROOT="$(cd "$(dirname "$BATS_TEST_FILENAME")/../.." && pwd)"
GIT_AGENT="$FRAMEWORK_ROOT/agents/git/git.sh"

setup() {
    REPO="$BATS_TEST_TMPDIR/repo"
    git init -q "$REPO"
    git -C "$REPO" config user.email "test@example.invalid"
    git -C "$REPO" config user.name "T-5884 fixture"
    git -C "$REPO" config core.hooksPath /dev/null
    _make_project
}

# Fill $REPO (a repository, or a directory inside one) and commit the base state.
_make_project() {
    mkdir -p "$REPO/.tasks/active" "$REPO/.context" "$REPO/docs/reports" "$REPO/lib"
    echo old > "$REPO/docs/reports/T-12-report.md"
    echo old > "$REPO/lib/tool_a.py"
    echo old > "$REPO/other.txt"
    _task ""
    git -C "$REPO" add -A .
    git -C "$REPO" commit -qm "T-0000: base"
}

# _task EXTRA_FRONTMATTER
_task() {
    printf -- '---\nid: T-12\nname: "fixture"\nstatus: started-work\n%s\nlast_update: 2026-01-01T00:00:00Z\n---\n# T-12\n' \
        "$1" > "$REPO/.tasks/active/T-12-fixture.md"
}

_commit() {
    run env PROJECT_ROOT="$REPO" TASKS_DIR="$REPO/.tasks" bash "$GIT_AGENT" commit "$@"
}

_subject() { git -C "$REPO" log -1 --format=%s; }

_landed_silently() {
    [ "$status" -eq 0 ] || { echo "$output"; return 1; }
    [ "$(_subject)" = "$1" ] || { echo "commit did not land: $output"; return 1; }
    if [[ "$output" == *"not staged"* ]]; then echo "unexpected WARN: $output"; return 1; fi
}

@test "an unstaged report is named, not staged, and the commit succeeds" {
    echo new > "$REPO/docs/reports/T-12-report.md"
    _commit -m "T-12: work"
    [ "$status" -eq 0 ]
    [ "$(_subject)" = "T-12: work" ]
    [[ "$output" == *"WARN: files of T-12 are not staged"* ]]
    [[ "$output" == *"git -C $REPO add -- docs/reports/T-12-report.md"* ]]
    [ "$(git -C "$REPO" status --porcelain)" = " M docs/reports/T-12-report.md" ]
}

@test "an untracked report is named, in both the -name and .ext forms" {
    echo new > "$REPO/docs/reports/T-12-second report.md"
    echo new > "$REPO/docs/reports/T-12.md"
    _commit -m "T-12: work"
    [ "$status" -eq 0 ]
    [[ "$output" == *'docs/reports/T-12-second\ report.md'* ]]
    [[ "$output" == *"docs/reports/T-12.md"* ]]
}

@test "a report deleted but not staged is named" {
    rm "$REPO/docs/reports/T-12-report.md"
    _commit -m "T-12: work"
    [ "$status" -eq 0 ]
    [[ "$output" == *"add -- docs/reports/T-12-report.md"* ]]
}

@test "a staged report is not named" {
    echo new > "$REPO/docs/reports/T-12-report.md"
    git -C "$REPO" add docs/reports/T-12-report.md
    _commit -m "T-12: work"
    _landed_silently "T-12: work"
}

@test "a report edited again after staging is named" {
    echo new > "$REPO/docs/reports/T-12-report.md"
    git -C "$REPO" add docs/reports/T-12-report.md
    echo newer > "$REPO/docs/reports/T-12-report.md"
    _commit -m "T-12: work"
    [ "$status" -eq 0 ]
    [[ "$output" == *"add -- docs/reports/T-12-report.md"* ]]
}

@test "a staged rename is not misread as an unstaged file" {
    git -C "$REPO" mv docs/reports/T-12-report.md docs/reports/T-12-renamed.md
    _commit -m "T-12: work"
    _landed_silently "T-12: work"
}

@test "T-12 does not name T-123's report or an unrelated file" {
    echo new > "$REPO/docs/reports/T-123-x.md"
    echo new > "$REPO/other.txt"
    _commit -m "T-12: work"
    _landed_silently "T-12: work"
}

@test "write_set: a flow list wrapped over lines is matched" {
    _task 'write_set: ["docs/none.md",
  "lib/tool_[ab]*"]  # note'
    echo new > "$REPO/lib/tool_a.py"
    echo new > "$REPO/lib/other.py"
    _commit -m "T-12: work"
    [ "$status" -eq 0 ]
    [[ "$output" == *"add -- lib/tool_a.py"* ]]
    [[ "$output" != *"lib/other.py"* ]] || false
}

@test "write_set: a block list is matched and ends at the next key" {
    _task $'write_set:\n  # a note\n  - "lib/tool_a.py"  # why\n  - lib/new_*\ntags:\n  - other.txt'
    echo new > "$REPO/lib/tool_a.py"
    echo new > "$REPO/lib/new_b.py"
    echo new > "$REPO/other.txt"
    _commit -m "T-12: work"
    [ "$status" -eq 0 ]
    [[ "$output" == *"lib/tool_a.py"* ]]
    [[ "$output" == *"lib/new_b.py"* ]]
    [[ "$output" != *"other.txt"* ]] || false
}

@test "write_set: a malformed or out-of-project field does not hide the report" {
    local ws
    for ws in 'write_set: ["lib/tool_*' 'write_set: {a: b}' 'write_set: ["../x", "/etc/*", ""]' 'write_set:'; do
        _task "$ws"
        echo "$ws" > "$REPO/docs/reports/T-12-report.md"
        _commit -m "T-12: work"
        [ "$status" -eq 0 ]
        [[ "$output" == *"add -- docs/reports/T-12-report.md"* ]] || { echo "$ws: $output"; return 1; }
    done
}

@test "commit -a: tracked changes are committed, so only untracked files are named" {
    echo new > "$REPO/docs/reports/T-12-report.md"
    _commit -a -m "T-12: tracked"
    _landed_silently "T-12: tracked"
    echo new > "$REPO/docs/reports/T-12-new.md"
    echo new > "$REPO/other.txt"
    _commit -a -m "T-12: untracked"
    [ "$status" -eq 0 ]
    [[ "$output" == *"add -- docs/reports/T-12-new.md"* ]]
}

@test "a pathspec-scoped commit prints nothing" {
    echo new > "$REPO/docs/reports/T-12-report.md"
    echo new > "$REPO/other.txt"
    _commit -m "T-12: scoped" -- other.txt
    _landed_silently "T-12: scoped"
}

@test "a bypass commit prints nothing" {
    echo new > "$REPO/docs/reports/T-12-report.md"
    echo new > "$REPO/other.txt"
    git -C "$REPO" add other.txt
    _commit --bypass --reason "fixture" -m "T-12: bypassed"
    _landed_silently "T-12: bypassed"
}

@test "no task file: prints nothing" {
    echo new > "$REPO/docs/reports/T-99-report.md"
    echo new > "$REPO/other.txt"
    git -C "$REPO" add other.txt
    _commit -m "T-99: unknown"
    _landed_silently "T-99: unknown"
}

@test "a failing git status prints nothing and the commit still lands" {
    echo new > "$REPO/docs/reports/T-12-report.md"
    mkdir "$BATS_TEST_TMPDIR/bin"
    # Emits a plausible partial answer, then fails.
    cat > "$BATS_TEST_TMPDIR/bin/git" <<SH
#!/bin/bash
for a in "\$@"; do
    if [ "\$a" = --porcelain=v1 ]; then
        printf ' M docs/reports/T-12-report.md\\0'; touch "$BATS_TEST_TMPDIR/hit"; exit 128
    fi
done
exec "$(command -v git)" "\$@"
SH
    chmod +x "$BATS_TEST_TMPDIR/bin/git"
    PATH="$BATS_TEST_TMPDIR/bin:$PATH" _commit -m "T-12: work"
    [ -e "$BATS_TEST_TMPDIR/hit" ]
    _landed_silently "T-12: work"
}

@test "a project in a subdirectory of its repository gets project-relative paths" {
    mkdir "$REPO/sub"
    REPO="$REPO/sub"
    _make_project
    echo new > "$REPO/docs/reports/T-12-report.md"
    _commit -m "T-12: work"
    [ "$status" -eq 0 ]
    [[ "$output" == *"git -C $REPO add -- docs/reports/T-12-report.md"* ]]
}
