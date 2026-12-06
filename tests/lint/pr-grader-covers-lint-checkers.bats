#!/usr/bin/env bats
# T-5582 (SI-2): the required pull-request check runs the base revision's graders
# (lib/pr_grader.py overlays them before anything from the change runs). Every Python checker
# a lint test runs must therefore be a grader path; otherwise a new lint would quietly call a
# checker the overlay leaves under the change's control.

setup() {
    ROOT="$(cd "$BATS_TEST_DIRNAME/../.." && pwd)"
}

@test "every Python checker a lint test runs is a grader path" {
    run python3 -I "$ROOT/lib/pr_grader.py" lint-coverage --root "$ROOT"
    [ "$status" -eq 0 ] || { echo "$output"; return 1; }
}
