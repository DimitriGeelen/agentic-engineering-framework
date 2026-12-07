# pr-checks

> pr-checks.sh BASE-REF — the R-12 pull-request checks, one script for both places (R-14, T-5009).

**Type:** script | **Subsystem:** framework-core | **Location:** `agents/testhost/pr-checks.sh`

## What It Does

pr-checks.sh BASE-REF — the R-12 pull-request checks, one script for both places (R-14, T-5009).
Called by the `pr-checks` job of .github/workflows/test.yml and by the isolated test host's
guest (agents/testhost/guest-run.sh). Run from the root of the checkout under test.
phase lint:    bats tests/lint/ (structural invariants)
phase changed: the bats/pytest test files added or changed between BASE-REF...HEAD
T-5582 (SI-2): before anything from the tree runs, the base revision's lib/pr_grader.py replaces
every grader path (this script, tests/lint/, tools/, tests/*.bash, the checker the lints call,
test configuration, web/requirements.txt) with the base revision's version and removes grader
files the change added. The change is only the subject under test. If that cannot be done safely
the check refuses with exit 2 ("cannot grade") and says why.

---
*Auto-generated from Component Fabric. Card: `agents-testhost-pr-checks.yaml`*
*Last verified: 2026-11-03*
