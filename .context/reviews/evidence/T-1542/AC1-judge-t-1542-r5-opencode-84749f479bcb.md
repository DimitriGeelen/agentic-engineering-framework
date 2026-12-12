# Reviewer evidence — T-1542 AC#1

- dispatch: `judge-t-1542-r5-opencode-84749f479bcb`
- worker kind: `opencode` (vendor `zai`, model `zai-coding-plan/glm-5.4`)
- seat: `opencode`
- reviewed revision: `011063d405c2de517692491752ebafd8f40bb6db`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `4876916bb0ca66f17483066f8cd705aacf2c46db81f25d1e153812cbb221caa0`
- result.md sha256: `b7f7d680b374e2edb66f36acf42e99de4269478de50379d1f4680491f9b502d3`

## The worker's verdict block

```
## AC1 Close-readiness: the work meets its Agent criteria and the Verification section passes
Vote: green
Evidence: "# T-1542: Detect bare-from-consumer invocation (FRAMEWORK_ROOT is the"
Location: lib/upgrade.sh:1815
Evidence: "FRAMEWORK_ROOT: $_fw_root_canon"
Location: lib/upgrade.sh:1863
Evidence: "echo 'upstream_repo: https://github.com/OWNER/REPO.git' >> $(_fw_quote_word"
Location: lib/upgrade.sh:1873
Evidence: "cd /path/to/agentic-engineering-framework && bin/fw upgrade $(_fw_quote_word"
Location: lib/upgrade.sh:1880
Evidence: "return 1"
Location: lib/upgrade.sh:1882
Evidence: "upgrade: remediation lines quote a consumer path with a space (T-5720)"
Location: tests/unit/test_upgrade_self_target_guard.bats:109
Evidence: "# T-680: Detect self-referencing — source and target are the same directory"
Location: bin/fw:891
Evidence: "Project already initialized at $target_dir"
Location: lib/init.sh:134
Evidence: "ok 5 upgrade: remediation lines quote a consumer path with a space (T-5720)"
Location: command: bats tests/unit/test_upgrade_self_target_guard.bats (run in $TMPDIR/opencode/run copy: 5/5 ok, 0 skipped, 0 not ok)
Evidence: "fw upgrade - Sync framework improvements to consumer project"
Location: command: bin/fw upgrade --help (run in $TMPDIR/opencode/run copy)
Evidence: "6"
Location: command: grep -c 'FRAMEWORK_ROOT.*resolves\|self-target check\|bare-from-consumer' lib/upgrade.sh (run in $TMPDIR/opencode/run copy)
Rule: criterion: "[REVIEW] Close-readiness: the work meets its Agent criteria and the Verification section passes (T-1542, reviewer-judged, T-4156)"
Conclusion: All six Agent criteria hold—including pre-mutation bare-from-consumer detection, both-path reporting, shell-quoted remediation lines (T-5720), 5/5 passing bats regression tests, and the same-class sweep—and all four Verification commands pass under pipefail.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-1542
reviewer: opencode
round: 1
vote: green
failed: []

## AC1 Close-readiness: the work meets its Agent criteria and the Verification section passes
Vote: green
Evidence: "# T-1542: Detect bare-from-consumer invocation (FRAMEWORK_ROOT is the"
Location: lib/upgrade.sh:1815
Evidence: "FRAMEWORK_ROOT: $_fw_root_canon"
Location: lib/upgrade.sh:1863
Evidence: "echo 'upstream_repo: https://github.com/OWNER/REPO.git' >> $(_fw_quote_word"
Location: lib/upgrade.sh:1873
Evidence: "cd /path/to/agentic-engineering-framework && bin/fw upgrade $(_fw_quote_word"
Location: lib/upgrade.sh:1880
Evidence: "return 1"
Location: lib/upgrade.sh:1882
Evidence: "upgrade: remediation lines quote a consumer path with a space (T-5720)"
Location: tests/unit/test_upgrade_self_target_guard.bats:109
Evidence: "# T-680: Detect self-referencing — source and target are the same directory"
Location: bin/fw:891
Evidence: "Project already initialized at $target_dir"
Location: lib/init.sh:134
Evidence: "ok 5 upgrade: remediation lines quote a consumer path with a space (T-5720)"
Location: command: bats tests/unit/test_upgrade_self_target_guard.bats (run in $TMPDIR/opencode/run copy: 5/5 ok, 0 skipped, 0 not ok)
Evidence: "fw upgrade - Sync framework improvements to consumer project"
Location: command: bin/fw upgrade --help (run in $TMPDIR/opencode/run copy)
Evidence: "6"
Location: command: grep -c 'FRAMEWORK_ROOT.*resolves\|self-target check\|bare-from-consumer' lib/upgrade.sh (run in $TMPDIR/opencode/run copy)
Rule: criterion: "[REVIEW] Close-readiness: the work meets its Agent criteria and the Verification section passes (T-1542, reviewer-judged, T-4156)"
Conclusion: All six Agent criteria hold—including pre-mutation bare-from-consumer detection, both-path reporting, shell-quoted remediation lines (T-5720), 5/5 passing bats regression tests, and the same-class sweep—and all four Verification commands pass under pipefail.

## Counter-search
Searched: lib/upgrade.sh:1652-2055 for any file write before the bare-from-consumer guard; lib/fw-command.sh:41-61 and live vendored bin/fw upgrade probes in $TMPDIR/opencode/probe with plain paths, spaced and single-quoted paths, symlinks, subdirectories, and cwd inside .agentic-framework; diff of lib/upgrade.sh and lib/fw-command.sh against .agentic-framework/lib/; bin/fw:831-910, lib/init.sh:121-306, and lib/update.sh:127-298 for unguarded same-class cross-tree copies; and 32 related upgrade bats tests (lib_upgrade, upgrade_auto_clone, t2232_durable_in_consumer_upgrade, t4405_upgrade_handoff_forwards_args)
Found: zero writes occur before lib/upgrade.sh:1882 return 1; all five live probes fail fast with rc=1 and every remediation line parses and appends accurately even for a path containing both a space and a single quote; vendored .agentic-framework/lib/{upgrade,fw-command}.sh match source byte-for-byte; do_vendor guards self-copy at bin/fw:891-910, do_init blocks on existing .framework.yaml unless forced (where do_vendor runs under set -e), and do_update always vendors from a fresh tempdir clone; all 32 related bats tests pass with 0 failures

## Change-my-mind
A bare-from-consumer invocation of bin/fw upgrade that mutates any file in the consumer before refusing, fails any of the four Verification commands in .tasks/active/T-1542-fw-upgrade-run-from-inside-a-consumer-pr.md:238-243, or emits a remediation line that splits or targets the wrong path when pasted with spaces or shell metacharacters.
===END===
Summary: 1 green, 0 amber, 0 red, 0 escalate, 0 not-evaluated
```
