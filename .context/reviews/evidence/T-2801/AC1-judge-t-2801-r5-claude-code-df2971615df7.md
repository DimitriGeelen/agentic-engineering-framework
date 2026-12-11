===VERDICT===
format: verdict/1
task: T-2801
reviewer: claude-code (rung-5-panel)
round: 2
vote: amber
failed: [1]

## AC1 Close-readiness: Agent criteria met and Verification passes
Vote: amber
Evidence: "if [ -f "$target_dir/.framework.yaml" ] && [ "${force:-false}" != true ]; then"
Location: lib/init.sh:133
Evidence: "cat > "$target_dir/.framework.yaml" << FYAML"
Location: lib/init.sh:502
Evidence: "rm -f "$_init_incomplete_marker""
Location: lib/init.sh:942
Evidence: "Project already initialized at /tmp/rv2801.d5ou"
Location: command: fw init on a completed project with .fw-init-incomplete restored (state of a kill between lib/init.sh:502 and :942); exit 1
Evidence: "ok 6 the marker outlives the bootstrap commit and is never in its tree"
Location: command: bats tests/unit/fw_init_atomic.bats
Rule: Agent AC2: "Re-running `fw init` on interrupted debris **recovers** it (re-vendors and completes) instead of `SKIP`"
Conclusion: Verification passes (6/6 bats, syntax, cmp parity) and the mid-vendor kill recovers, but an init interrupted after .framework.yaml is written (line 502) and before the marker clear (line 942), which now includes the whole bootstrap commit, is refused by the already-initialized check at line 133, so re-running fw init does not recover that debris and the router plus marker text send the user to a command that refuses.
Guidance: In lib/init.sh:133 let the already-initialized refusal pass when .fw-init-incomplete is present (treat the marker as authorising a resume, as the vendor step already does), and add a bats case that kills init after .framework.yaml is written (e.g. a git stub killing at `commit`) and asserts a plain re-run exits 0, clears the marker and leaves a resolvable HEAD.

## Counter-search
Searched: lib/init.sh lines 130-200 and the whole do_init for any check that lets the marker bypass the .framework.yaml refusal; tests/unit/fw_init_atomic.bats for a re-run after a late kill; bin/fw-router:131-161 for a recovery path that works in that state
Found: no bypass exists (only --force); test 4 kills only mid-vendor before .framework.yaml exists; test 6 checks ordering but never re-runs; the router refuses and offers the installer or rm -rf, and the marker's own text says "Recover: fw init <dir>", which refuses

## Change-my-mind
A plain `fw init <dir>` on a directory holding both .framework.yaml and .fw-init-incomplete exits 0 and clears the marker.
===END===

Reproduction (2026-12-11, HEAD 228bc7f33): clean `bin/fw init` in a temp dir (rc 0), then
`echo "started_at: x" > .fw-init-incomplete` to model a kill after line 502, then
`bin/fw init <dir> --provider claude --no-first-run` → "Project already initialized ... Use --force to reinitialize", rc 1, marker remains.
The router in that dir then refuses (marker outranks FRAMEWORK.md). The window 502→942 covers hook install, seeding,
validation and the ~4.7K-object bootstrap commit with secret scan — the attempt-1 fix enlarged it by design.
Other Agent ACs (1, 3, 4, 5) verified as met by reading lib/init.sh:165-205, :928-942, bin/fw-router:105-161 and the 6/6 bats run.
