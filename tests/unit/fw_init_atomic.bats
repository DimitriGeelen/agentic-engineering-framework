#!/usr/bin/env bats
# T-2801 — fw init must leave either nothing or a working project.
#
# do_vendor's include list copies `bin` FIRST, and .framework.yaml is not written
# until ~120 lines after the vendor call. So from roughly one second into an init
# until it finishes, the target directory holds an executable
# .agentic-framework/bin/fw belonging to a framework that is not all there yet.
#
# T-2805 update: FRAMEWORK.md used to be copied eighth of twelve, inside that
# window. It is now written LAST, after every other vendor write, and the router
# tests for it — so the window is closed by an observed signal as well as by the
# declared marker this file was written for. See tests/unit/fw_vendor_completeness.bats.
#
# bin/fw-router routed on `[ -x <dir>/.agentic-framework/bin/fw ]` alone, so it
# exec'd that partial CLI, which failed "Cannot find framework installation" —
# for every verb, INCLUDING fw init. The tool could not repair the directory it
# had just created; only `rm -rf` did. Hit live 2026-08-04 in
# /opt/2345-test-install via the T-2798 --help auto-init bug (OBS-157).
#
# The fix is a marker at the project root, written before the first mutation and
# removed after the last. Tests 2 and 5 are the non-vacuity pair: without them,
# a router that refuses everything and an init that writes no marker would both
# look green.

bats_require_minimum_version 1.5.0

ROUTER() { echo "$BATS_TEST_DIRNAME/../../bin/fw-router"; }
FW()     { echo "$BATS_TEST_DIRNAME/../../bin/fw"; }
FWROOT() { (cd "$BATS_TEST_DIRNAME/../.." && pwd); }

setup() {
    TEST_TEMP_DIR="$(mktemp -d)"
    # A fake vendored consumer: executable bin/fw, nothing else. This is what a
    # partial vendor looks like to the router.
    mkdir -p "$TEST_TEMP_DIR/proj/.agentic-framework/bin"
    cat > "$TEST_TEMP_DIR/proj/.agentic-framework/bin/fw" <<'STUB'
#!/bin/bash
echo "ROUTED-TO-VENDOR"
STUB
    chmod +x "$TEST_TEMP_DIR/proj/.agentic-framework/bin/fw"

    # A stub global install. T-2854 removed the global-install fallback entirely
    # (D-377), so nothing should ever route here — which is exactly why the stub
    # stays. Tests 1 and 2 assert its ABSENCE from the output; a present,
    # executable stub is what makes those negatives non-vacuous. Delete it and
    # both assertions pass for free.
    mkdir -p "$TEST_TEMP_DIR/global/bin"
    cat > "$TEST_TEMP_DIR/global/bin/fw" <<'STUB'
#!/bin/bash
echo "ROUTED-TO-GLOBAL"
STUB
    chmod +x "$TEST_TEMP_DIR/global/bin/fw"
}

teardown() {
    [ -n "${TEST_TEMP_DIR:-}" ] && rm -rf "$TEST_TEMP_DIR"
    return 0
}

# T-2858: this test used to assert `grep -q 'ROUTED-TO-GLOBAL'` and exit 0 — it
# observed "the marker stopped the vendor from capturing the router" THROUGH the
# global-install fallback. T-2854 (cc5c829c1) removed that fallback to complete
# D-377, so the mechanism the assertion watched through no longer exists and the
# test went red on that commit.
#
# The property is unchanged and still worth asserting: a vendor carrying
# .fw-init-incomplete must not be routed into, and the refusal must name the
# state. What changed is that the refusal is now the terminal outcome (127)
# rather than a step on the way to somewhere else, so the test observes it
# directly. Attribution: green against the pre-cc5c829c1 router, red against the
# current one.
#
# Same defect class as the six tests T-2856 repaired in fw_router.bats and
# fw_vendor_completeness.bats. This was the seventh; it survived because T-2856
# searched the suites it already had open rather than the runner.
@test "router refuses to route into a vendor marked incomplete" {
    touch "$TEST_TEMP_DIR/proj/.fw-init-incomplete"
    cd "$TEST_TEMP_DIR/proj"
    # 127 is the router's "no usable framework" code. `run -127` asserts it and
    # keeps bats from reading it as a missing-binary accident (BW01).
    run -127 env FW_GLOBAL_ROOT="$TEST_TEMP_DIR/global" "$(ROUTER)"
    # The partial CLI must NOT have run.
    [[ "$output" != *"ROUTED-TO-VENDOR"* ]]
    # …and nothing may reach a global either. The stub in setup() is present and
    # executable, so this fires if a fallback is ever reintroduced.
    [[ "$output" != *"ROUTED-TO-GLOBAL"* ]]
    # The state must be named, not silently worked around. (T-2805 reworded this
    # from "unfinished init" — the same state arises from debris with no init
    # behind it at all, which the old phrasing misdescribed.)
    echo "$output" | grep -q 'is incomplete'
    # And the stated CAUSE must be the marker, not a missing FRAMEWORK.md — the
    # false-cause defect T-2856 fixed in bin/fw-router.
    echo "$output" | grep -q '.fw-init-incomplete marker is present'
}

@test "without the marker the router still routes into the vendor" {
    # Non-vacuity for the test above: proves the refusal is caused by the marker
    # and not by the stub being unroutable for some unrelated reason.
    #
    # T-2805 made that caveat load-bearing. The router now ALSO refuses a vendor
    # with no FRAMEWORK.md, so without the touch below this test would pass for
    # the wrong reason — the stub really would be unroutable for an unrelated
    # reason, which is precisely what it exists to rule out. Adding the sentinel
    # isolates the marker as the single variable again.
    touch "$TEST_TEMP_DIR/proj/.agentic-framework/FRAMEWORK.md"
    cd "$TEST_TEMP_DIR/proj"
    run env FW_GLOBAL_ROOT="$TEST_TEMP_DIR/global" "$(ROUTER)"
    [ "$status" -eq 0 ]
    echo "$output" | grep -q 'ROUTED-TO-VENDOR'
    ! echo "$output" | grep -q 'ROUTED-TO-GLOBAL'
}

@test "incomplete vendor with no global refuses with a recovery path, not 'no framework found'" {
    touch "$TEST_TEMP_DIR/proj/.fw-init-incomplete"
    cd "$TEST_TEMP_DIR/proj"
    # 127 is the router's "no framework found" code; `run -127` asserts it and
    # keeps bats from reading it as a missing-binary accident (BW01).
    run -127 env FW_GLOBAL_ROOT="$TEST_TEMP_DIR/does-not-exist" "$(ROUTER)"
    echo "$output" | grep -q 'is incomplete'
    # The generic message would send the user off to install something they
    # already have, hiding that the fix is to finish an init that started.
    [[ "$output" != *"no framework found"* ]]
    # A runnable way out, both directions.
    echo "$output" | grep -q 'install.sh'
    echo "$output" | grep -q 'rm -rf'
}

@test "an interrupted init is recoverable by re-running fw init" {
    # The end-to-end claim. Kill a real init mid-vendor, then let a second run
    # finish the job — the sequence that was impossible before this task.
    #
    # T-5467: the kill used to be `timeout -s KILL 1.2`, which assumed bin/fw was
    # vendored by 1.2 s. On a loaded host (node1, 2026-12-01/02) it was not, and
    # the test failed on the debris assertion below. The kill is now tied to a
    # point in init's own sequence instead of to the clock: an `rsync` on PATH
    # passes the first copy (bin/, first in do_vendor's include list) through to
    # the real tool, then SIGKILLs init when it is asked to copy the second item.
    # That leaves exactly what a mid-vendor kill leaves — marker written, bin/fw
    # executable, the rest of the vendor and FRAMEWORK.md absent — on any host.
    local proj="$TEST_TEMP_DIR/live"
    local stub="$TEST_TEMP_DIR/stub-bin"
    mkdir -p "$proj" "$stub"

    # Resolve the real rsync before the stub shadows it. A host without rsync
    # still works: do_vendor takes its rsync branch because the stub answers to
    # `command -v rsync`, and the stub copies bin/ with cp instead.
    local real_rsync
    real_rsync=$(command -v rsync || true)
    cat > "$stub/rsync" <<STUB
#!/bin/bash
# Last two args are SRC/ DEST/ (do_vendor's rsync call).
dest="\${@: -1}"
src="\${@: -2:1}"
case "\$dest" in
    */.agentic-framework/bin/)
        if [ -n "$real_rsync" ]; then exec "$real_rsync" "\$@"; fi
        mkdir -p "\$dest" && cp -a "\$src." "\$dest"; exit \$? ;;
    */.agentic-framework/*)
        touch "$TEST_TEMP_DIR/interrupted"
        kill -KILL "\$PPID"; exit 137 ;;
esac
exec "$real_rsync" "\$@"
STUB
    chmod +x "$stub/rsync"

    cd "$proj"
    PATH="$stub:$PATH" "$(FW)" init "$proj" --provider claude --no-first-run >/dev/null 2>&1 || true

    # The interruption must have come from the stub, at the point it guards —
    # not from some unrelated failure that happens to leave a marker.
    [ -f "$TEST_TEMP_DIR/interrupted" ]
    [ -f "$proj/.fw-init-incomplete" ]
    [ ! -f "$proj/.framework.yaml" ]

    # This is the debris shape: routable-looking vendor, no project config, and
    # no completeness sentinel.
    [ -x "$proj/.agentic-framework/bin/fw" ]
    [ ! -f "$proj/.agentic-framework/FRAMEWORK.md" ]

    run "$(FW)" init "$proj" --provider claude --no-first-run
    [ "$status" -eq 0 ]
    echo "$output" | grep -q 'RECOVER'

    # Recovered, not merely un-marked.
    [ ! -f "$proj/.fw-init-incomplete" ]
    [ -f "$proj/.framework.yaml" ]
    [ -f "$proj/.agentic-framework/FRAMEWORK.md" ]
}

@test "a clean init leaves no marker behind" {
    # Non-vacuity for the marker: if init never removed it, every project would
    # permanently be refused by the router, and test 1 would pass for the wrong
    # reason. (T-2858: this used to say "route to the global install" — that
    # fallback was removed by T-2854; the consequence is now a refusal, not a
    # redirect.)
    local proj="$TEST_TEMP_DIR/clean"
    mkdir -p "$proj"
    cd "$proj"
    run "$(FW)" init "$proj" --provider claude --no-first-run
    [ "$status" -eq 0 ]
    [ ! -f "$proj/.fw-init-incomplete" ]
    [ -f "$proj/.framework.yaml" ]
}

@test "the marker outlives the bootstrap commit and is never in its tree" {
    # Review panel 2026-12-11: the marker was cleared BEFORE the bootstrap commit,
    # so a kill during git add/commit left no marker and an unborn HEAD. A git
    # wrapper records whether the marker exists at the moment `git commit` runs;
    # on the old order it did not, so this test fails there.
    local proj="$TEST_TEMP_DIR/order"
    local stub="$TEST_TEMP_DIR/gitstub"
    local seen="$TEST_TEMP_DIR/marker-at-commit"
    local real_git
    real_git="$(command -v git)"
    mkdir -p "$proj" "$stub"
    cat > "$stub/git" <<EOF
#!/bin/bash
for a in "\$@"; do
    if [ "\$a" = "commit" ] && [ -f "$proj/.fw-init-incomplete" ]; then
        : > "$seen"
    fi
done
exec "$real_git" "\$@"
EOF
    chmod +x "$stub/git"
    cd "$proj"
    PATH="$stub:$PATH" run "$(FW)" init "$proj" --provider claude --no-first-run
    [ "$status" -eq 0 ]
    [ -f "$seen" ]                                   # marker present while committing
    [ ! -f "$proj/.fw-init-incomplete" ]             # cleared after
    run git -C "$proj" rev-parse -q --verify HEAD
    [ "$status" -eq 0 ]
    run git -C "$proj" ls-tree -r --name-only HEAD
    [ "$status" -eq 0 ]
    [[ "$output" != *".fw-init-incomplete"* ]]       # never committed
}

@test "an init killed at the bootstrap commit is completed by a plain re-run (T-5721)" {
    # .framework.yaml is written long before the marker is cleared, so a kill at
    # `git commit` leaves both. The already-initialized check refused that state
    # (rc 1, marker left); it must now read the marker and finish the init.
    local proj="$TEST_TEMP_DIR/killed-at-commit"
    local stub="$TEST_TEMP_DIR/gitkill"
    local real_git
    real_git="$(command -v git)"
    mkdir -p "$proj" "$stub"
    cat > "$stub/git" <<EOF
#!/bin/bash
for a in "\$@"; do
    if [ "\$a" = "commit" ]; then
        touch "$TEST_TEMP_DIR/interrupted"
        # \$PPID can be a subshell around the commit; killing only that lets init
        # carry on. Kill the fw init process itself, as a real interruption would.
        pkill -KILL -f "init $proj --provider"; exit 137
    fi
done
exec "$real_git" "\$@"
EOF
    chmod +x "$stub/git"
    cd "$proj"
    PATH="$stub:$PATH" "$(FW)" init "$proj" --provider claude --no-first-run >/dev/null 2>&1 || true

    # Interrupted by the stub, in the window this task is about.
    [ -f "$TEST_TEMP_DIR/interrupted" ]
    [ -f "$proj/.framework.yaml" ]
    [ -f "$proj/.fw-init-incomplete" ]

    run "$(FW)" init "$proj" --provider claude --no-first-run
    [ "$status" -eq 0 ]
    [ ! -f "$proj/.fw-init-incomplete" ]
    run git -C "$proj" rev-parse -q --verify HEAD
    [ "$status" -eq 0 ]
}

@test "CONTROL: re-running fw init on a finished project (no marker) is still refused (T-5721)" {
    local proj="$TEST_TEMP_DIR/finished"
    mkdir -p "$proj"
    cd "$proj"
    run "$(FW)" init "$proj" --provider claude --no-first-run
    [ "$status" -eq 0 ]
    [ -f "$proj/.framework.yaml" ]
    [ ! -f "$proj/.fw-init-incomplete" ]

    run "$(FW)" init "$proj" --provider claude --no-first-run
    [ "$status" -eq 1 ]
    [[ "$output" == *"already initialized"* ]]
}
