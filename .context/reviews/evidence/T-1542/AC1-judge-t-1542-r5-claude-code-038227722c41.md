===VERDICT===
format: verdict/1
task: T-1542
reviewer: claude-code
round: 1
vote: green
failed: []

## AC1 Close-readiness: Agent criteria met and Verification passes
Vote: green
Evidence: "ok 4 upgrade: normal invocation (framework repo → external consumer) still works"
Location: command: bats tests/unit/test_upgrade_self_target_guard.bats
Evidence: "ok 3 upgrade: bare-from-consumer guard fires BEFORE any mutation (no self-vendor)"
Location: command: bats tests/unit/test_upgrade_self_target_guard.bats
Evidence: "fw upgrade - Sync framework improvements to consumer project"
Location: command: bin/fw upgrade --help
Evidence: "# T-1542: Detect bare-from-consumer invocation (FRAMEWORK_ROOT is the"
Location: lib/upgrade.sh:1815
Evidence: "echo \"  Source and target collapse — would self-copy and corrupt state.\" >&2"
Location: lib/upgrade.sh:1867
Evidence: "echo -e \"${YELLOW}[1/10] CLAUDE.md governance sections${NC}\""
Location: lib/upgrade.sh:2254
Evidence: "# T-680: Detect self-referencing — source and target are the same directory"
Location: bin/fw:891
Rule: criterion: "the work meets its Agent criteria and the Verification section passes"
Conclusion: All four Verification lines pass when re-run at fe1bdce92 (test file exists, bats 4/4 with no "not ok", help text matches, guard grep counts 6), and the code shows the guard at lib/upgrade.sh:1815 running before step 1 at :2254, naming FRAMEWORK_ROOT, target_dir and the vendored copy, and giving a copy-pasteable command, with do_vendor's own T-680 guard covering the same-class sweep, so the criterion is met.

## Counter-search
Searched: the rest of do_upgrade for any write before the guard; the guard's later evolution (T-1634 auto-clone, T-2232 sentinel); the do_vendor guard the sweep cites; every Verification line re-run at HEAD fe1bdce92
Found: nothing is written before the guard (only arg parsing and the fs-root/.framework.yaml/self-target checks). T-1634 later added an auto-clone path when an upstream URL is known; the fail-fast path from T-1542 still applies when none is known, and bats tests 1-3 assert it. The sweep cites do_vendor at bin/fw:223, but the T-680 guard is now at bin/fw:891 (moved, still present). The step labels now read [1/10] instead of 1/9. Neither stale reference changes whether the criterion is met.

## Change-my-mind
A "not ok" line from bats tests/unit/test_upgrade_self_target_guard.bats, or a write to the consumer tree in do_upgrade before lib/upgrade.sh:1815.
===END===

Notes: the Agent AC annotations hold two stale references, both cosmetic: "bin/fw:223" should now read bin/fw:891, and the "1/9" step numbering is now 1/10. Also, after T-1634, the bare-from-consumer branch re-execs against a cloned upstream when an upstream URL is known (option a), and fails fast otherwise (option b). Both branches satisfy the Agent criteria.
