# T-5911: designer re-pin 0.55.0 -> 0.56.0-be.2

**Status:** 0.56.0-be.2 is pinned, installed and served, and 832's refusal mapping is adopted. No map has a new error;
six new warnings on three maps are listed below. Not pushed; task not closed.

## Hashes verified (pull-at-tag, `designer-v0.56.0-be.2`, 832 commit `7c8d683f3`)

| Item | sha256 | Result |
|---|---|---|
| Artifact, 1566277 B | `905da71d0c7d63d3e0c7c9f6eb53dfc7d43311967523bd129a34d074a67c8e5e` | equals announce, MANIFEST at the tag, and pin |
| Kit SHA256SUMS | `b009006e5e28ab357d9c94fc481766eac5221d7c551f10511aa6f23090d0b18a` | equals announce, MANIFEST and pin |
| Validator, 156315 B | `c6258e1fb7ef2da9f1a7d9d5ee3f252b05ae3b37e3f6be6f54fd1402a9457eea` | equals the kit's own line and pin |
| 832's refusal mapping at the tag | `1a74e147a488aac64a7eb77665da128ac5b87265694f5c325982019c16f5e249` | equals the task's value |
| Our refusal mapping | `2fdbb59e9c730dd9b489fcefbe1b8a7c3df869ada9697000e7397b0ae8a39fb2` | 832's file except three header lines |

**Our mapping file does not itself hash to `1a74e147`.** 832's header names validator 0.54.0 (path, version, sha256);
`test_t5189` requires the header to name the validator we vendor. The T-5828 re-pin handled this the same way. Putting
832's three lines back gives exactly `1a74e147…`; a verification command checks that.

The build Watchtower serves at `/designer/app` hashes to `905da71d…`. The MANIFEST says channel `be`, kit not calibrated.

## Files changed

- `policy/designer-pin.yaml`, `policy/designer-published-shas.tsv` (two rows)
- `vendor/designer/aef-workflow-designer-0.56.0-be.2.html`, `vendor/designer/validate-workflow-0.56.0-be.2.py`
- `docs/research/executable-workflow/contracts/v2/validator-refusal-mapping.{yaml,md}`
- `.agentic-framework/`: the same pin, shas, build and validator; the 0.55.0 pair is removed there. The root
  `vendor/designer/` keeps 0.55.0, as T-5898 kept be.4.

No other live reference named the 0.55.0 files. The remaining mentions are history, version-order fixtures, or comments.

## Map validation

Latest version of all 18 stored maps, 0.55.0 validator against 0.56.0-be.2, both with
`--field-catalog policy/aef-field-catalog.json`. No map was edited.

**New findings: 6, all `W-XML-IO-TYPE-UNKNOWN` (warning).** Neither new error code fires on any map. These three maps had no
findings before, so their exit code goes from 0 to 1:

| Map | Step | Output | typeRef not in the catalog |
|---|---|---|---|
| aef-inception-flow v4 | `agt_2_create` | research-report | `ResearchReport` |
| aef-inception-flow v4 | `agt_3_archive` | work-history | `Episodic` |
| aef-inception-lifecycle v4 | `agt_1_explore` | research-report | `ResearchReport` |
| aef-inception-lifecycle v4 | `agt_5_closed` | work-history | `Episodic` |
| aef-task-lifecycle v7 | `agt_5_healing` | pattern | `Pattern` |
| aef-task-lifecycle v7 | `agt_7_archive` | work-history | `Episodic` |

The names look intended, not mistyped: the catalog has no rows for `ResearchReport`, `Episodic` or `Pattern`. Adding those three
objects to the catalog would clear all six. That is separate work.

The other 15 maps give the same findings as before: 2 clean, 12 with warnings only, 1 with an error that was already there
(draft-inception-readiness v2, `E-INCEPTION-NOT-SOVEREIGN`).

## Coverage, aef-task-lifecycle v7

```
COVERAGE
  io        not measurable (no step in a system's lane (authority="authority"))
  branches  8/8 decision branches with a condition or as the default
  state     not measurable (the field catalog marks no field keyRole "state")
```

`state` stays unmeasurable on every map until our catalog marks a field `keyRole: "state"`.

## Checks

- pytest, 33 designer/corpus/catalog/mapping files (`test_t5189` included): 571 passed.
- bats, 27 designer/corpus files: 213 ok, no failures, one of them skipped: the T-2985 audit-on-the-real-store
  test in `audit_corpus_lint_findings.bats`. A cron audit held the repo lock on every retry. The two checks behind it, run
  directly on the real store, exit 0: `tools/corpus_lint.py` (10 maps, clean) and `lib/workflow_map_check.py` (18 maps; it
  lists the six new warnings, so the audit will too).
- `bin/fw test invariants`, `lib/designer_store.py check`, `tools/field_catalog.py check`,
  `tools/designer-published-shas.sh --check`, `bin/fw vendor self --check`, `bin/fw watchtower current`: exit 0.

## Not done

- The T-5865 exemplar item in the task title (no flow drawn through a name or id) was not re-checked: it needs a browser
  look, and is not in the acceptance criteria.
- AUTHORING section 2 now says which ids a save keeps: a node id in the designer's own pattern keeps its slug but not its
  number, any other node id is renamed, flow ids are renumbered, and `aef:uid` is never rewritten. This is read from the
  guide, not tested.
