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
Evidence: "fw upgrade - Sync framework improvements to consumer project"
Location: command: bin/fw upgrade --help
Evidence: "T-1542: Detect bare-from-consumer invocation (FRAMEWORK_ROOT is the"
Location: lib/upgrade.sh:1815
Evidence: "_consumer_vendor_canon"
Location: lib/upgrade.sh:1825
Evidence: "FRAMEWORK_ROOT: $_fw_root_canon"
Location: lib/upgrade.sh:1863
Evidence: "cd /path/to/agentic-engineering-framework && bin/fw upgrade $target_dir"
Location: lib/upgrade.sh:1880
Evidence: "no_self_vendor"
Location: lib/upgrade.sh:2240
Evidence: "[4b/9] Vendored framework scripts"
Location: lib/upgrade.sh:2821
Evidence: "Source and target resolve to the same directory:"
Location: bin/fw:904
Rule: criterion: "the work meets its Agent criteria and the Verification section passes"
Conclusion: All four Verification commands pass (bats 4/4 with no "not ok", --help text present, guard grep matches) and the code shows the bare-from-consumer guard firing at line 1825, before self-vendor (2240) and step 4b (2821), with an error naming FRAMEWORK_ROOT/target_dir/Vendored copy and a copy-pasteable command, a do_vendor guard as the same-class sibling, so every Agent criterion holds.

## Counter-search
Searched: lib/upgrade.sh lines 1652-1815 for writes (cp/mv/rm/mkdir/redirects) before the guard; git diff 82c4d7435..HEAD for changes to lib/upgrade.sh, the bats file and bin/fw; the later T-1634 auto-clone change inside the guard
Found: no mutation precedes the guard; no drift between the reviewed revision and HEAD for those files; T-1634 changed the guard into auto-clone when an upstream URL is explicitly known (flag, .framework.yaml upstream_repo, .upstream sentinel) and fail-fast otherwise — this still satisfies AC1's "(a) or (b)" and AC2's "explicit, documented mechanism", though the task's annotations "chose (b)" and "bin/fw:223" are stale (the do_vendor guard now sits at bin/fw:895-909)

## Change-my-mind
A run of the bats file showing a "not ok" line, or a file write in do_upgrade that executes before the guard at lib/upgrade.sh:1825 on the bare-from-consumer path.
===END===

Notes: Agent AC annotations in the task body are historical (written 2026-04-28, before T-1634 added the auto-clone leg). They do not change any criterion's literal; only the annotations ("chose (b)", "bin/fw:223") are stale. Not a reason to withhold green on the close-readiness criterion as written.
