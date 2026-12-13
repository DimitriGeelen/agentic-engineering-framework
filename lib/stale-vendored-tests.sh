#!/usr/bin/env bash
# T-5775: the ONE decision for "this consumer carries a stale .agentic-framework/tests/".
#
# tests/ is not in fw vendor's include list, so a consumer's .agentic-framework/tests/ is a
# leftover of an earlier install or clone that fw upgrade never refreshes. Graded against the
# current framework code it fails (150-skills-manager, be.119: a 2026-03 tree failed 1/76 unit
# and 4/113 integration tests, and the unit red blocked every push). fw doctor and fw upgrade
# both call this, so they cannot disagree. Removing the tree is the operator's call.
#
# Usage: fw_stale_vendored_tests <project_root>
#   prints one line naming the leftover and exits 0 when the project has one;
#   prints nothing and exits 1 otherwise (the framework repo itself never has one).

fw_stale_vendored_tests() {
    local root="${1:-}"
    [ -n "$root" ] || return 1
    [ -f "$root/.framework.yaml" ] || return 1
    [ -f "$root/FRAMEWORK.md" ] && return 1          # the framework repo, not a consumer
    [ -d "$root/.agentic-framework/tests" ] || return 1
    local age
    age="$(git -C "$root" log -1 --format=%cs -- .agentic-framework/tests 2>/dev/null)"
    echo ".agentic-framework/tests/ is a stale leftover${age:+ (last changed $age)}: tests/ is not vendored and fw upgrade never refreshes it, so it is safe to remove (operator's call); run your own tests with FW_UNIT_SUITE_DIR (T-5775)"
    return 0
}
