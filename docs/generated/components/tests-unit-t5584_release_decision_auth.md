# t5584_release_decision_auth

> T-5584: an unattended `fw release` counts only a release decision that `fw release decide` wrote with this host's git-ignored key, bound to the commit the release starts from.

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t5584_release_decision_auth.bats`

## What It Does

T-5584: an unattended `fw release` counts only a release decision that `fw release decide`
wrote with this host's git-ignored key, bound to the commit the release starts from.
Repository content alone (a row added to the tracked decisions file) must not authorise it.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t5584_release_decision_auth.yaml`*
*Last verified: 2026-12-07*
