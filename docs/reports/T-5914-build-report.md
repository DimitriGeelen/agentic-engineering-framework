# T-5914 build report: every workflow map is validated and its coverage reported in `fw audit`

Inception: T-5912 (GO 2026-12-25). Slice 2 of 8.

## What it does

`fw audit` has a new section, `workflow-maps`. For the newest version of each map in `.context/designer/projects/` it:

1. runs 832's pinned validator (sha256-checked against `policy/designer-pin.yaml`) with the configured field catalog. Each validator error is a FAIL and each warning a WARN, naming the map, the rule, the element and 832's message;
2. prints one coverage line per map, for example `aef-task-lifecycle@v5: steps with data 0/8, gateways fully conditioned 0/4, steps with a declared state change 0`. Below full coverage is a WARN;
3. closes with one line naming the validator, the field catalog used, and the totals.

Run it alone with `bin/fw audit --section workflow-maps`, or without the audit lock with `bin/fw audit --check workflow-maps`.

| File | Role |
|---|---|
| `lib/workflow_map_check.py` | loads the validator and catalog, counts coverage |
| `agents/audit/audit.sh` | the section, function `check_workflow_maps` |
| `tests/unit/test_t5914_workflow_maps.py` | 18 tests on fixture maps |

## What counts

| Figure | Counted when | Not counted |
|---|---|---|
| Steps with data | the step's `aef:io` holds at least one input or output | an empty `<aef:io/>` |
| Gateways fully conditioned | every branch has a non-empty condition or is the gateway's default | merges (fewer than two branches); parallel gateways |
| State changes | an `aef:expect` on a field named `status` or `state` (by ref or catalog notation) | expectations on other fields |

Steps are the validator's own task types, so subprocesses are not counted. Plain task subtypes are, which is why `aef-github-pr-intake` has 22 steps here and 17 in the inception's table.

A map with no steps, or with no declared state change at all, is never full.

## Result on this repository (2026-12-25)

18 maps: 1 error, 45 warnings, all 18 below full coverage (0 everywhere). Runtime: 0.24 s for the check, 1.1 to 1.4 s for the audit command.

The configured catalog was still `docs/examples/designer-field-catalog-sample.json`. The check also loads T-5913's draft `policy/aef-field-catalog.json`; the one error is the same.

## Needs a decision or follow-up

1. **The section does not run at pre-push.** `draft-inception-readiness` v2 has a real validator error (`E-INCEPTION-NOT-SOVEREIGN` on `agt_3_explore`: an inception step in a lane with `initiative` authority). In the pre-push section (`structure`) that FAIL would refuse every push from this repository. The section runs in the full daily audit and on demand instead. Once that map is corrected, moving it into `structure` costs about 0.3 s.
2. **Nine `aef-*` maps have a stale `latest` in `meta.json`**, one version behind the newest file (for example `aef-task-lifecycle`: latest 4, newest v5). `tools/corpus_lint.py` and the designer API read `latest`, so they use the older version. This section checks the newest file and WARNs with the list. Map files were out of scope, so nothing was changed.
3. **State-change coverage is lenient.** One declared state change is enough, because not every step has one. T-5920's map-to-code check has to say which steps should. State held in other fields is not counted, for example `InceptionDecision.decision` or `Dispatch.outcome` in T-5913's draft.
4. **For the map slices (T-5915 to T-5919):** a prefix used in `typeRef` must be declared in `aef:prefixes` on the process-level `aef:meta`, or the validator reports `E-XML-IO-PREFIX-UNDECLARED`. 832's guide in the T-5912 report does not mention it.

## Questions for 832 (parent to send)

1. Do you plan a coverage figure in the validator itself (steps with io, gateways fully conditioned, steps with a status expectation)? If so, we would use yours and drop our count.
2. Is there, or could there be, a catalog marker for "this attribute holds the object's state"? We recognise it by the names `status` and `state`, which misses fields such as `InceptionDecision.decision`.
3. Should a subprocess step carry `aef:io` itself, or only the steps inside it? We do not count subprocesses today, as your performer table leaves them out.

## Tests

- `test_t5914_workflow_maps.py`: 18 of 18, with and without `PROJECT_ROOT`.
- `bin/fw test invariants`: passes (exit 0).
- `bin/fw vendor self --check`: in sync.
- All 215 test files that name `audit.sh` or the new module, first without `PROJECT_ROOT`, then with it: 210 passed without it, 212 with it.

| Red file | Without | With | Cause |
|---|---|---|---|
| `t3062_prepush_runtime` | red | red | Not this change. The `structure` audit took 401 s and 234 s against a 150 s budget on a loaded host. This morning's full audit, before the change, already recorded 207 s, and the new section is not in `structure`. |
| `test_audit_cron_drift` (test 1) | red | red | Not this change. Its fixture repository has no commit, so the review-evidence check in `structure` FAILs. |
| `t4401_audit_live_repo_lint` | red | red | Two findings at first. The one in this task's test is fixed; `t5102_mail_hub_surfaces.bats:26` remains and predates this task. |
| `fabric_coverage_single_source` (test 11) | red | green | Compares two live counts while other workers add files. Passed when re-run alone. |
| `test_inception_decide_e2e` (one test) | red | green | Intermittent, cause not found. Passed in three re-runs. |

**The fourth Agent criterion is left unticked.** It asks for existing audit tests to be green, and the first three files above are red for reasons outside this task. Each needs its own fix, or a ruling that the criterion means "no new reds".

## Commits

- `a2b781849` section, check module, tests, fabric card
- `651c37bb8` vendored copy synced
- `510c0c2fe` test names its fixture project root the way the live-repo lint reads
- the commit that adds this report and the task file
