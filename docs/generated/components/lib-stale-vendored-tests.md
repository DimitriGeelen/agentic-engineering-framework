# stale-vendored-tests

> T-5775: the ONE decision for "this consumer carries a stale .agentic-framework/tests/".

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/stale-vendored-tests.sh`

## What It Does

T-5775: the ONE decision for "this consumer carries a stale .agentic-framework/tests/".
tests/ is not in fw vendor's include list, so a consumer's .agentic-framework/tests/ is a
leftover of an earlier install or clone that fw upgrade never refreshes. Graded against the
current framework code it fails (150-skills-manager, be.119: a 2026-03 tree failed 1/76 unit
and 4/113 integration tests, and the unit red blocked every push). fw doctor and fw upgrade
both call this, so they cannot disagree. Removing the tree is the operator's call.
Usage: fw_stale_vendored_tests <project_root>
prints one line naming the leftover and exits 0 when the project has one;
prints nothing and exits 1 otherwise (the framework repo itself never has one).

---
*Auto-generated from Component Fabric. Card: `lib-stale-vendored-tests.yaml`*
*Last verified: 2026-12-13*
