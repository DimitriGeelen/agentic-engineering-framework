# commit_records

> lib/commit_records.py — commits read from git so that no content can change the framing (T-5892).

**Type:** script | **Subsystem:** framework-core | **Location:** `lib/commit_records.py`

## What It Does

## Used By (5)

| Component | Relationship | Description |
|-----------|--------------|-------------|
| [access_grants](/docs/generated/lib-access_grants) | called_by | access_grants — operator-owned, per-directory access outside the project (T-4965, T-4988). |
| [human_ac_ticks](/docs/generated/lib-human_ac_ticks) | called_by | human_ac_ticks — provenance ledger + post-hoc detector for `### Human` ticks (T-3695). |
| [outside_commits](/docs/generated/lib-outside_commits) | called_by | Outside-commit alarm (T-5049, requirement R-58). |
| [task_commits](/docs/generated/lib-task_commits) | called_by | lib/task_commits.py — which commits BELONG to a task (T-3189). |
| [verdict_ledger](/docs/generated/lib-verdict_ledger) | called_by | verdict_ledger.py — an independent reviewer's recorded verdict closes a criterion (T-3579). |

---
*Auto-generated from Component Fabric. Card: `lib-commit_records.yaml`*
*Last verified: 2026-12-24*
