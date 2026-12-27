# T-6010 — v1.8.16 full-suite comparison (a4351d2fb, be.124, vs v1.8.15 0230eeb9e)

**Method:** as for v1.8.11 (docs/reports/T-4246-full-suite-comparison.md): fresh clones of each commit under
`.context/scratch/v1816/{tip,base}`, `agents/audit/unit-suite.sh` in each, run in parallel, own report dir and lock.
Reports: `.context/scratch/v1816/reports/{tip,base}/` (`LATEST.yaml` for the fast tier, `slow/` and `perf/` beside it);
comparison script `.context/scratch/v1816/compare.py`; reruns in `.context/scratch/v1816/reruns/`.

**Differences from T-4246:** the runner now splits the corpus into fast, slow and perf tiers; the numbers below are the
three tiers added up. Both runs used 12 jobs, a clean environment with the nightly job's PATH, and a run ceiling of
12000 s per tier instead of 7200 s, because two suites shared the host. Per-file caps are the defaults: 120 s in the
fast tier, 900 s in the others. A first start was stopped after about two minutes because the calling session's PATH
put the live checkout's `bin/` in front; none of its results are used.

| | tip a4351d2fb | control 0230eeb9e (v1.8.15) |
|---|---|---|
| wall (fast + slow + perf) | 6288 s (564 + 5649 + 75) | 4671 s (530 + 4077 + 64) |
| bats files / tests | 1322 / 10873 | 1144 / 9333 |
| bats failed (skipped) | 41 (31) | 63 (30) |
| bats files timed out | 11 | 11 |
| bats, summed file time | 53205 s | 44411 s |
| pytest files / tests | 767 / 14502 | 439 / 6066 |
| pytest failed (skipped) | 2 (9) | 3 (6) |
| pytest files timed out | 0 | 0 |
| pytest, summed file time | 9553 s | 3136 s |

The runner records wall time per tier, not per leg, so the leg rows give the summed run time of the files.
Every file was reached on both sides. Tip has 178 more bats files and 328 more pytest files.

## Failing on tip only (9) — attribution

"Alone" means the file run by itself, not in the suite. The control passes t3673, t4401 and t4689 when run alone.

| Test | Rerun alone on tip | Attribution | Task |
|---|---|---|---|
| t4689_working_ignore_rail.bats: rail is clean on the framework tree | fails 1/1 | **Release diff, product gap:** T-3541 (a889ac279, 8e31e03f0) writes `.context/working/aef-path-form-reads.jsonl` with no ignore rule, so a consumer project can commit it by accident | T-6013 |
| t3673_consumer_sidecar_sweep_seed.bats: T-3673 (a) fresh `fw init` seeds the sweep job | fails 1/1 | **Release diff, outdated test:** T-5968 (817c84751, operator decision) also seeds the default audit jobs; the test expects exactly two jobs | T-6014 |
| t4401_audit_live_repo_lint.bats: no sectioned audit against the real repo | fails 1/1 | **Release diff, false alarm from a lint:** three new test files are flagged (6835c8211, T-5915's test, 1c2f2b9d2). From the source, two use a fixture project and one is a docstring | T-6015 |
| t4426_claude_fw_tmux_redraw.bats: T-5059 live attach | fails 3/3; passes 1/1 with `TERM` set | **Environmental; new test:** needs `TERM`, which the suite and cron do not set (e1f8e0742) | T-6016 |
| test_t5854_round5_fixed_text.py: the commit named is the one that holds the row | fails 1/1; passes 1/1 with a git identity | **Environmental; new test:** its helper commit needs a global git identity, which this host lacks (71cbeb695) | T-6017 |
| t5008_seat_process_isolation_test.py: pkill inside the seat leaves the decoy alive | passes 2/3 | **Flaky; new test:** the launch is checked after a stub that exits at once, so the result depends on timing (e0df8605e). Cause read from the code, not confirmed by a fix | T-6018 |
| t3660_watchtower_detach.bats: survives a hangup; `--debug` runs in the foreground (2 tests) | passes 3/3 | **Flaky under load:** a 20 s start-up wait ran out in the suite. The control passes too | none |
| t5221_create_batch.bats: batch of 13 tasks takes under 3 s | passes 3/3 | **Flaky under load; new test:** wall-clock limit on a loaded host | none |

**Tip-only timeout (1):** t3698_mcp_termlink_runtime_pin.bats, 900 s cap. Flaky under load: passes alone in 50 s
(control 41 s alone, 564 s in the suite).

## Timeouts on both sides (10)

A timed-out file has no complete result, so each was rerun outside the suite (up to 8 files at a time) with a 2400 s cap. **All 10
pass on the tip.**

| File | tip | control |
|---|---|---|
| init_project_shape_detection.bats | pass, 450 s | pass, 394 s |
| t2912_upgrade_hook_regen_convergence.bats | pass, 280 s | pass, 221 s |
| t3062_prepush_runtime.bats | pass, 122 s | 1 failure, 84 s |
| t3712_upgrade_step5_field_hooks.bats | pass, 193 s | pass, 187 s |
| t3877_watchtower_ensure.bats | pass, 26 s | pass, 23 s |
| t3974_wm_focus_consumer.bats | pass, 204 s | pass, 169 s |
| t4249_termlink_restart_on_exit.bats | its one test passes; see below | same |
| t4362_clone_fw_full_path_from_consumer.bats | pass, 117 s | pass, 94 s |
| t4453_upgrade_from_framework_checkout.bats | pass, 137 s | pass, 90 s |
| t4705_upgrade_commit_list_vendored_external.bats | pass, 387 s | 1 failure, 313 s |

t4249 leaves a tmux server behind that keeps the file from ending (known: T-5960). The rerun ended only when that
server was stopped by hand, after the test had passed.

Control-only timeout (1): upgrade_fresh_machine_simulation.bats.

## Failing on both sides (34 bats, 0 pytest)

| Tests | Count | Why |
|---|---|---|
| pre_push_version_monotonicity (6), test_pre_push_monotonic_ancestor (7), t2240_pre_push_self_vendor_gate (5), t2294_pre_push_mcp_drift (3), test_secret_scan case g (1) | 22 | A fresh clone has no installed git hooks. **All pass** in a third clone of the tip with the hooks installed |
| t4822_upgrade_in_worktree: setup_file failed | 1 | The clone has a detached HEAD, so the setup's push fails and no test in the file runs. **The file passes** in the third clone, which is on a branch |
| t4119_terminator_handover_git_extension | 2 | Flaky under load: the file passes alone on both sides |
| fw_mode_detection, test_doctor_scope_tags | 2 | `fw doctor` is red in a fresh clone because there is no search index there |
| git_identity_check (T-2883), t1719_ask_routing, t1719_index_one_post_write, t2452_doctor_quick, t3636_objectives_seed (T-007), test_doctor_litellm_ollama, test_index_doctor_rail | 7 | Fail on both sides when rerun alone as well; causes not investigated here |

## Failing on control only (29 bats, 3 pytest)

Not rerun or investigated one by one; they do not count against the release.

- approvals_close_ready_arcs (5), t3445_delegation_close_path (3), doctor_hook_counters (3), lib_review (2),
  t4119_terminator_handover_git_extension (2)
- One each: atomic_yaml_write_lint, audit_inception_recommendation, audit_split_root_asset_lint,
  bvp_auto_promote_enable, episodic_frontmatter_extraction, episodic_yaml_timeline_escape, review_pipefail,
  t3593_round6_literal_keys, t3918_terminator_handover, t4234_upgrade_dryrun_preview,
  t4705_upgrade_commit_list_vendored_external, t4740_vendor_metadata_untouched, t4776_watchdog_sigkill,
  test_audit_retire_when
- pytest: t4108_issues_security_test (claude-named ancestor), test_operator_facing_stderr,
  test_task_create_description_yaml (corpus frontmatter)

## Limits of this evidence

- Skipped tests measured nothing: 40 on the tip, 36 on the control. The runner keeps output only for failing files, so
  which slow-tier tests were skipped was not compared.
- The unit suite only (`tests/unit`): no integration, web, playwright or lint suites.
- The reruns used the same clones the suites had run in. The suites had left a few changed files there.

## Result

Every tip-only difference is attributed. Of the 9 failures, **3 come from the release diff and are open** (T-6013,
T-6014, T-6015); 2 are new tests that depend on the host environment (T-6016, T-6017); 4 are flaky (one has a task,
T-6018). Only T-6013 is a gap in the product itself: it is small, and it affects consumer projects.

The gate as worded in T-4146 ("no failure attributed to the release diff") is **not met** while those three are open.
They need a fix, or an operator decision to release with them listed as known issues.
