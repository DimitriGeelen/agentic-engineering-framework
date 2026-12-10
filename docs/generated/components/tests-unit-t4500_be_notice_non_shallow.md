# t4500_be_notice_non_shallow

> T-4500: pre-release notices say "upgrade from a NON-SHALLOW clone". A shallow clone of a -be tag cannot see the consumer's recorded version_sha, so fw upgrade refuses it as foreign-source (lib/version-relation.sh, T-3714).

**Type:** script | **Subsystem:** tests | **Location:** `tests/unit/t4500_be_notice_non_shallow.bats`

## What It Does

T-4500: pre-release notices tell field projects how to clone a -be tag.
T-5656 (T-5648 F3): the be-tag notice now prints the partial + sparse recipe and
says --depth is not needed (fw upgrade unshallows itself), so its old
"NON-SHALLOW / foreign-source / fetch --unshallow" wording is gone; the full
recipe is pinned in t5656_be_notice_sparse_recipe.bats. The issue comment
(lib/issues.py) still carries the non-shallow wording and is pinned below.
Temp repos only — nothing here tags or pushes the framework repo.

---
*Auto-generated from Component Fabric. Card: `tests-unit-t4500_be_notice_non_shallow.yaml`*
*Last verified: 2026-10-20*
