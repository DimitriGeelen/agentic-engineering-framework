# Reviewer evidence — T-1542 AC#1

- dispatch: `judge-t-1542-r5-opencode-c154395080c8`
- worker kind: `opencode` (vendor `zai`, model `zai-coding-plan/glm-5.4`)
- seat: `opencode`
- reviewed revision: `749576343f9129ca788f8a1cf9523c2fb198efaa`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `fedf44f5ea375fdfc11546f6a1bc3771aa3148c5a66c7525012e161d51d2d330`
- result.md sha256: `7585ca5b0a191bff9fcb1cf3214a7f404df5f5f80899b6f60a803737f8adc2c4`

## The worker's verdict block

```
## AC1 Close-readiness: the work meets its Agent criteria and the Verification section passes
Vote: not-evaluated
Evidence: "test-f-exit=0"
Location: command: test -f tests/unit/test_upgrade_self_target_guard.bats; echo test-f-exit=$?
Evidence: "# T-1542: Detect bare-from-consumer invocation (FRAMEWORK_ROOT is the"
Location: lib/upgrade.sh:1815
Evidence: "ERROR: fw upgrade invoked from inside the consumer's vendored framework, and no upstream URL is known"
Location: lib/upgrade.sh:1861
Evidence: "Vendored copy:  $_consumer_vendor_canon"
Location: lib/upgrade.sh:1865
Evidence: "cd /path/to/agentic-engineering-framework && bin/fw upgrade $target_dir"
Location: lib/upgrade.sh:1880
Evidence: "bare-from-consumer guard fires BEFORE any mutation (no self-vendor)"
Location: tests/unit/test_upgrade_self_target_guard.bats:71
Evidence: "4"
Location: command: grep -c '@test' tests/unit/test_upgrade_self_target_guard.bats
Evidence: "bats tests/unit/test_upgrade_self_target_guard.bats 2>&1"
Location: .tasks/active/T-1542-fw-upgrade-run-from-inside-a-consumer-pr.md:231
Evidence: "bin/fw upgrade --help 2>&1"
Location: .tasks/active/T-1542-fw-upgrade-run-from-inside-a-consumer-pr.md:233
Evidence: "# removed that call (it wrote into the upgrade SOURCE); the flag stays"
Location: lib/upgrade.sh:1674
Evidence: "# T-680: Detect self-referencing — source and target are the same directory"
Location: bin/fw:891
Rule: criterion: "the work meets its Agent criteria and the Verification section passes"
Conclusion: Static reading finds the guard before any write in do_upgrade, its path-naming fail-fast message, the 4-test bats file and both read-only Verification lines in order, but the criterion also needs the bats run to print ok 4 with no not ok and bin/fw upgrade --help to be executed, and this session's plan mode (read/inspect commands only) did not let me copy the export or run either, so I could not evaluate it.
Guidance: Not evaluated, because of plan mode: this session permits read/inspect commands only, so the export could not be copied to $TMPDIR and bats tests/unit/test_upgrade_self_target_guard.bats and bin/fw upgrade --help could not be run. Needed: a seat with execute permission (plan mode off), or the operator, runs those two Verification lines on a copy of revision 7495763 and records the output. Static reading found nothing against the Agent criteria (guard at lib/upgrade.sh:1815-1883 precedes every write in do_upgrade). Flag for the operator, not the basis of this vote: three Agent AC annotations are stale. AC3's ~/.local/bin/fw hint is no longer probed by the guard (lib/upgrade.sh:1815-1883; the path appears only at 2889 and 2914). AC4's line 195 self-vendor no longer exists (inline self-vendor removed by T-4688 at lib/upgrade.sh:1673-1675; the guard is at 1815). AC6's do_vendor guard is at bin/fw:891, not bin/fw:223.
```

## The worker's full output (result.md)

```
```
===VERDICT===
format: verdict/1
task: T-1542
reviewer: opencode
round: 1
vote: not-evaluated
failed: [1]

## AC1 Close-readiness: the work meets its Agent criteria and the Verification section passes
Vote: not-evaluated
Evidence: "test-f-exit=0"
Location: command: test -f tests/unit/test_upgrade_self_target_guard.bats; echo test-f-exit=$?
Evidence: "# T-1542: Detect bare-from-consumer invocation (FRAMEWORK_ROOT is the"
Location: lib/upgrade.sh:1815
Evidence: "ERROR: fw upgrade invoked from inside the consumer's vendored framework, and no upstream URL is known"
Location: lib/upgrade.sh:1861
Evidence: "Vendored copy:  $_consumer_vendor_canon"
Location: lib/upgrade.sh:1865
Evidence: "cd /path/to/agentic-engineering-framework && bin/fw upgrade $target_dir"
Location: lib/upgrade.sh:1880
Evidence: "bare-from-consumer guard fires BEFORE any mutation (no self-vendor)"
Location: tests/unit/test_upgrade_self_target_guard.bats:71
Evidence: "4"
Location: command: grep -c '@test' tests/unit/test_upgrade_self_target_guard.bats
Evidence: "bats tests/unit/test_upgrade_self_target_guard.bats 2>&1"
Location: .tasks/active/T-1542-fw-upgrade-run-from-inside-a-consumer-pr.md:231
Evidence: "bin/fw upgrade --help 2>&1"
Location: .tasks/active/T-1542-fw-upgrade-run-from-inside-a-consumer-pr.md:233
Evidence: "# removed that call (it wrote into the upgrade SOURCE); the flag stays"
Location: lib/upgrade.sh:1674
Evidence: "# T-680: Detect self-referencing — source and target are the same directory"
Location: bin/fw:891
Rule: criterion: "the work meets its Agent criteria and the Verification section passes"
Conclusion: Static reading finds the guard before any write in do_upgrade, its path-naming fail-fast message, the 4-test bats file and both read-only Verification lines in order, but the criterion also needs the bats run to print ok 4 with no not ok and bin/fw upgrade --help to be executed, and this session's plan mode (read/inspect commands only) did not let me copy the export or run either, so I could not evaluate it.
Guidance: Not evaluated, because of plan mode: this session permits read/inspect commands only, so the export could not be copied to $TMPDIR and bats tests/unit/test_upgrade_self_target_guard.bats and bin/fw upgrade --help could not be run. Needed: a seat with execute permission (plan mode off), or the operator, runs those two Verification lines on a copy of revision 7495763 and records the output. Static reading found nothing against the Agent criteria (guard at lib/upgrade.sh:1815-1883 precedes every write in do_upgrade). Flag for the operator, not the basis of this vote: three Agent AC annotations are stale. AC3's ~/.local/bin/fw hint is no longer probed by the guard (lib/upgrade.sh:1815-1883; the path appears only at 2889 and 2914). AC4's line 195 self-vendor no longer exists (inline self-vendor removed by T-4688 at lib/upgrade.sh:1673-1675; the guard is at 1815). AC6's do_vendor guard is at bin/fw:891, not bin/fw:223.

## Counter-search
Searched: for anything readable without executing that would settle the Verification run either way: whether the helper behind load ../test_helper exists (find for test_helper*; how tests/unit/*.bats load it), a line-by-line trace of the first three bats cases against do_upgrade at lib/upgrade.sh:1652-1883, and any write in do_upgrade before the guard (lib/upgrade.sh:1652-1815)
Found: ./tests/test_helper.bash exists and 651 unit tests use the same load, so no static load failure. With no upstream_repo and no .upstream sentinel the three guard cases reach the fail-fast block at lib/upgrade.sh:1860-1882, which prints every asserted string and returns 1. No write found before line 1815. The fourth case (dry-run of the full flow, bats:96-106) depends on roughly 2500 later lines and could not be traced by hand.

## Change-my-mind
The printed output of bats tests/unit/test_upgrade_self_target_guard.bats run on a copy of revision 7495763 showing ok 4 and no not ok, together with bin/fw upgrade --help printing Sync framework improvements to consumer project, changes the vote to green; any not ok line changes it to red.
===END===
```

Summary: 0 green, 0 amber, 0 red, 0 escalate, 1 not-evaluated
```
