# Reviewer evidence — T-2801 AC#1

- dispatch: `judge-t-2801-r5-antigravity-f798716800b3`
- worker kind: `antigravity` (vendor `google`, model `worker default`)
- seat: `antigravity`
- reviewed revision: `dbd611eefcefb1d4dc3c6920b2b2caed6aaeff7f`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `399d2b5e2b71a13bee8e90c4b513fccb78e31ca41edd4a64caff27994f0aa6bb`
- result.md sha256: `8dc9554954b640e412315e67766d5c516f16bf410a50df6719704200c83f2483`

## The worker's verdict block

```
## AC1 Close-readiness: Agent criteria and Verification section
Vote: not-evaluated
Evidence: "# T-5442 (150 T-515): agy 1.5.x headless auto-denies run_command"
Location: lib/reviewer/judge_cli.py:2121
Evidence: "Load an active task file; return frontmatter + body + text or None."
Location: lib/reviewer/judge_cli.py:137
Evidence: "# T-2801: the marker is cleared AFTER the bootstrap commit below, as the last"
Location: lib/init.sh:863
Evidence: "# A plain re-run then completes that init instead of refusing it (T-5721)."
Location: lib/init.sh:135
Rule: criterion: "[REVIEW] Close-readiness: the work meets its Agent criteria and the Verification section passes (T-2801, reviewer-judged, T-4156)" and operator ruling T-3986 ("Never vote on what you did not see")
Conclusion: Although lib/init.sh, bin/fw-router and tests/unit/fw_init_atomic.bats implement the marker-after-commit ordering and T-5721 re-run handling, this read-only seat has only exact-path read_file (no list_dir, find_by_name, grep_search or shell execution), so it could neither locate and read .tasks/active/T-2801-*.md to verify T-2801's actual Agent criteria and Verification list nor execute the Verification commands.
Guidance: Reassign to a reviewer seat with directory listing and shell execution to read .tasks/active/T-2801-*.md and run every command in its Verification section (including: ls .tasks/active/T-2801-*.md; bats tests/unit/fw_init_atomic.bats; bats tests/unit/upgrade_fresh_machine_simulation.bats; bats tests/unit/fw_router.bats; bats tests/unit/lib_init.bats tests/unit/init_validation_ordering.bats; bash -n lib/init.sh && bash -n bin/fw-router; cmp -s lib/init.sh .agentic-framework/lib/init.sh; cmp -s bin/fw-router .agentic-framework/bin/fw-router), or include the exact path and verbatim Agent criteria and Verification section of T-2801 in read-only briefs.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-2801
reviewer: antigravity
round: 1
vote: not-evaluated
failed: [1]

## AC1 Close-readiness: Agent criteria and Verification section
Vote: not-evaluated
Evidence: "# T-5442 (150 T-515): agy 1.5.x headless auto-denies run_command"
Location: lib/reviewer/judge_cli.py:2121
Evidence: "Load an active task file; return frontmatter + body + text or None."
Location: lib/reviewer/judge_cli.py:137
Evidence: "# T-2801: the marker is cleared AFTER the bootstrap commit below, as the last"
Location: lib/init.sh:863
Evidence: "# A plain re-run then completes that init instead of refusing it (T-5721)."
Location: lib/init.sh:135
Rule: criterion: "[REVIEW] Close-readiness: the work meets its Agent criteria and the Verification section passes (T-2801, reviewer-judged, T-4156)" and operator ruling T-3986 ("Never vote on what you did not see")
Conclusion: Although lib/init.sh, bin/fw-router and tests/unit/fw_init_atomic.bats implement the marker-after-commit ordering and T-5721 re-run handling, this read-only seat has only exact-path read_file (no list_dir, find_by_name, grep_search or shell execution), so it could neither locate and read .tasks/active/T-2801-*.md to verify T-2801's actual Agent criteria and Verification list nor execute the Verification commands.
Guidance: Reassign to a reviewer seat with directory listing and shell execution to read .tasks/active/T-2801-*.md and run every command in its Verification section (including: ls .tasks/active/T-2801-*.md; bats tests/unit/fw_init_atomic.bats; bats tests/unit/upgrade_fresh_machine_simulation.bats; bats tests/unit/fw_router.bats; bats tests/unit/lib_init.bats tests/unit/init_validation_ordering.bats; bash -n lib/init.sh && bash -n bin/fw-router; cmp -s lib/init.sh .agentic-framework/lib/init.sh; cmp -s bin/fw-router .agentic-framework/bin/fw-router), or include the exact path and verbatim Agent criteria and Verification section of T-2801 in read-only briefs.

## Counter-search
Searched: lib/init.sh, .agentic-framework/lib/init.sh, bin/fw-router, .agentic-framework/bin/fw-router, install.sh, tests/unit/fw_init_atomic.bats, tests/unit/fw_vendor_completeness.bats, tests/unit/fw_router.bats, tests/unit/lib_init.bats, tests/unit/init_validation_ordering.bats, tests/unit/upgrade_fresh_machine_simulation.bats, .fabric/components/lib-init.yaml, .fabric/components/bin-fw-router.yaml, .fabric/components/tests-unit-fw_init_atomic.yaml, CLAUDE.md, FRAMEWORK.md, and candidate paths under .tasks/active/T-2801-*.md for T-2801's exact task filename, Agent criteria, and Verification section
Found: read_file on .tasks/active returned "path is a directory, not a file"; none of the inspected files names the exact slug of .tasks/active/T-2801-*.md; this seat has no list_dir, find_by_name, grep_search, or run_command tool available to discover the file or run bats/bash -n

## Change-my-mind
Access to the verbatim contents of .tasks/active/T-2801-*.md (all Agent criteria and the full Verification section) together with direct command execution (or verified complete recorded output matching every Verification line in that file) confirming each Agent criterion and Verification command passes.
===END===

Summary: 0 green, 0 amber, 0 red, 0 escalate, 1 not-evaluated

### Inspection notes (read-only files examined)

What was verified by direct file reads at revision `dbd611eefcefb1d4dc3c6920b2b2caed6aaeff7f`:
- [lib/init.sh](file:///tmp/tl-dispatch/judge-t-2801-r5-antigravity-f798716800b3/tree/lib/init.sh#L132-L141) and [.agentic-framework/lib/init.sh](file:///tmp/tl-dispatch/judge-t-2801-r5-antigravity-f798716800b3/tree/.agentic-framework/lib/init.sh#L132-L141): identical across all 1,708 lines; the already-initialized guard allows a plain re-run when `.fw-init-incomplete` is present (`[ ! -f "$target_dir/.fw-init-incomplete" ]`).
- [lib/init.sh](file:///tmp/tl-dispatch/judge-t-2801-r5-antigravity-f798716800b3/tree/lib/init.sh#L179-L213) and [lib/init.sh](file:///tmp/tl-dispatch/judge-t-2801-r5-antigravity-f798716800b3/tree/lib/init.sh#L933-L980): writes `.fw-init-incomplete` before mutations, clears it on preflight refusal, excludes it from bootstrap staging (`git -C "$target_dir" add -A -- . ':(exclude).fw-init-incomplete'`), and removes it at line 980 as the last write after the bootstrap commit block.
- [bin/fw-router](file:///tmp/tl-dispatch/judge-t-2801-r5-antigravity-f798716800b3/tree/bin/fw-router#L105-L162) and [.agentic-framework/bin/fw-router](file:///tmp/tl-dispatch/judge-t-2801-r5-antigravity-f798716800b3/tree/.agentic-framework/bin/fw-router#L105-L162): identical across all 260 lines; refuses routing into a vendored copy carrying `.fw-init-incomplete` (outranking `FRAMEWORK.md`) with exit 127 and a marker-specific diagnostic.
- [tests/unit/fw_init_atomic.bats](file:///tmp/tl-dispatch/judge-t-2801-r5-antigravity-f798716800b3/tree/tests/unit/fw_init_atomic.bats#L76-L287): contains 8 `@test` cases covering router refusal, recovery after mid-vendor kill, clean init marker removal, marker outliving bootstrap commit without being in its tree, recovery after kill at bootstrap commit (T-5721), and the finished-project refusal control.
- Note for a seat that can read T-2801's Agent criteria: [bin/fw-router](file:///tmp/tl-dispatch/judge-t-2801-r5-antigravity-f798716800b3/tree/bin/fw-router#L158) advises recovering an incomplete project with `curl -fsSL $_FW_INSTALL_URL | bash -s -- $_incomplete_at`, whereas [install.sh](file:///tmp/tl-dispatch/judge-t-2801-r5-antigravity-f798716800b3/tree/install.sh#L502-L505) returns early on `[[ -f "$TARGET_DIR/.framework.yaml" ]]` without checking `.fw-init-incomplete`. Check whether any T-2801 Agent AC covers recovery through `install.sh` vs `fw init`.
```
