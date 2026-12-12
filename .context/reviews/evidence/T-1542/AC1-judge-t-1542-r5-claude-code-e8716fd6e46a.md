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
Evidence: "ok 5 upgrade: remediation lines quote a consumer path with a space (T-5720)"
Location: command: bats tests/unit/test_upgrade_self_target_guard.bats
Evidence: "fw upgrade - Sync framework improvements to consumer project"
Location: command: bin/fw upgrade --help
Evidence: "# T-1542: Detect bare-from-consumer invocation (FRAMEWORK_ROOT is the"
Location: lib/upgrade.sh:1815
Evidence: "  No changes made."
Location: lib/upgrade.sh:1868
Evidence: "cd /path/to/agentic-engineering-framework && bin/fw upgrade $(_fw_quote_word \"$target_dir\")"
Location: lib/upgrade.sh:1880
Evidence: "echo -e \"${YELLOW}[1/10] CLAUDE.md governance sections${NC}\""
Location: lib/upgrade.sh:2254
Rule: criterion: "the work meets its Agent criteria and the Verification section passes"
Conclusion: All four Verification lines pass when re-run at 019d6becf (bats 5/5 ok with no "not ok", --help text present, guard text present), and the guard at lib/upgrade.sh:1815 runs before step 1 (line 2254), prints both paths and a quoted, copy-pasteable command, and returns without changes, so the Agent criteria hold.

## Counter-search
Searched: the bats output for "not ok"; where the guard sits relative to the first mutating step; whether T-1634's auto-clone path breaks the fail-fast criterion; the T-5720 quoting at lines 1873 and 1880
Found: no "not ok"; the guard (1815) comes before step [1/10] (2254) and step [4b/9] (2821); auto-clone is option (a) of Agent AC1 and uses an explicit three-leg upstream chain (flag, .framework.yaml upstream_repo, .upstream sentinel), and it still fails fast when no upstream is known; both remediation lines use _fw_quote_word

## Change-my-mind
A re-run of tests/unit/test_upgrade_self_target_guard.bats at 019d6becf that prints a "not ok" line, or a mutating step placed before the guard at lib/upgrade.sh:1815.
===END===

Notes:
- I re-ran all of the Verification myself at HEAD 019d6becf. The producer's recorded output matches what I got.
- Minor drift inside the Agent criteria, not the criterion judged here: Agent AC1 says "BEFORE step 1/9", but step 1 is now labelled [1/10] (lib/upgrade.sh:2254). The guard still runs before it. The note "chose (b)" is also out of date: T-1634 later added auto-clone, which is option (a), when an upstream URL is known, and kept the fail-fast for when none is known. Both are allowed by AC1/AC2.
