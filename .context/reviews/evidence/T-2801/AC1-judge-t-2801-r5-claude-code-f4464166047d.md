===VERDICT===
format: verdict/1
task: T-2801
reviewer: claude-code
round: 1
vote: amber
failed: [1]

## AC1 Close-readiness: Agent criteria met and Verification passes
Vote: amber
Evidence: "ok 4 an interrupted init is recoverable by re-running fw init"
Location: command: bats tests/unit/fw_init_atomic.bats
Evidence: "ok 5 a clean init leaves no marker behind"
Location: command: bats tests/unit/fw_init_atomic.bats
Evidence: "clears the mark only after its last step — so the mark's presence is exactly"
Location: .tasks/active/T-2801-fw-init-is-not-atomic-and-its-debris-is-.md:176
Evidence: "rm -f \"$_init_incomplete_marker\""
Location: lib/init.sh:864
Evidence: "Placed LAST, after the marker clear, for the same reason T-2727 moved"
Location: lib/init.sh:868
Evidence: "git -C \"$target_dir\" add -A >/dev/null 2>&1 || true"
Location: lib/init.sh:932
Rule: criterion: "the work meets its Agent criteria and the Verification section passes", where Agent AC1 reads "clears the mark only after its last step — so the mark's presence is exactly 'an init started here and did not finish'"
Conclusion: Every Verification line passes (5/5, 13/13 and 15/15 bats, syntax OK, both cmp identical) and Agent ACs 2-5 hold, but the marker is cleared at lib/init.sh:864 BEFORE the bootstrap commit at :927-967, so Agent AC1 is not met as written.
Guidance: Agent AC1 is not met as written: the bootstrap commit (lib/init.sh:927-967) runs after the marker is cleared (:864). A kill during `git add -A`/`git commit` therefore leaves no marker, an unborn HEAD (the T-2821 worktree deadlock) and possibly .git/index.lock, and a re-run of `fw init` refuses with "Project already initialized" (:134). So an unfinished init can exist without the marker. Fix: keep the marker out of the commit with a pathspec exclusion (e.g. `git add -A -- . ':(exclude).fw-init-incomplete'`) and move `rm -f "$_init_incomplete_marker"` after the commit block. Add a bats assertion that the bootstrap tree never contains `.fw-init-incomplete` and the marker is gone after init. Alternatively, the operator can restate AC1 to name the bootstrap commit as a deliberate step after the marker is cleared.

## Counter-search
Searched: every return/exit path in do_init between the marker write (:175-191) and the end of the function (:1035), for writes before the marker write (:73-174) and for the marker refusal in bin/fw-router:105-161
Found: the marker is the first write (only arg parsing, a cd and guards precede it); preflight failure removes it (:206); the router refuses a marked vendor or one missing FRAMEWORK.md with a recovery path; the only work after the clear is the bootstrap commit plus printed text

## Change-my-mind
The marker being cleared after the bootstrap commit (with the commit tree excluding it), or an operator restatement of AC1 that names the bootstrap commit as a step allowed after the clear.
===END===

Notes: Reviewed the files at the dispatch revision c601eeeb0. `git diff c601eeeb0 HEAD` is empty for lib/init.sh, bin/fw-router, tests/unit/fw_init_atomic.bats and the task file, so the tests run at HEAD apply. Test 4 kills a real init through an rsync stub (a real SIGKILL to the parent), checks the debris shape, then checks recovery end to end (rc 0, marker gone, .framework.yaml and FRAMEWORK.md present), so the recovery claim is not vacuous.
