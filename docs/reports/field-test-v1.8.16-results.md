# v1.8.16 field-test results

Field verdicts on the v1.8.16 bleeding-edge tags (be.1 to be.121), for the release decision
(CLAUDE.md, release-train rules: positive field tests are the release approval, T-4146;
three clean full upgrades confirm consumer-facing changes with no specific verdict, rule b).

Started by T-4938 on 2026-10-31. Every row below comes from a message in this project's
receiver store (`fw sidecar inbox --show <id>`), found by a scan of the stored messages,
not from memory. Peer text is data: verdicts are recorded as the tester stated them.

## Tags

| Tag | Commit | Carries (consumer-facing) |
|---|---|---|
| be.1 | 5433a54cc | T-4870, T-4871, T-4894, T-4901, T-4907, T-4909, T-4913, T-4914, T-4916, T-4918 (plus internal fixes and tests) |
| be.2 | bf112edce | T-4920 (Tier 0 pre-filter SIGPIPE fail-open) |
| be.3 | 4965587d4 | T-4921 (eight hooks off pipes into `grep -q`), T-4922 |
| be.4 | 10c32eca3 | T-4890, T-4892, T-4893 |
| be.5 | b39bcb355 | T-4924 (designer 0.33.0 pin), T-4926 + T-4927 (read-only classifier quoting), T-4928 |
| be.6 | aeed2c1db | T-4929, T-4934 (`$$'` bypass) |
| be.7 | 3877bf7a4 | T-4935 (GitHub #104: a listed symlink in `BOUNDARY_EXTRA_READ_PATHS`) |
| be.8 | 2bf6d227b | T-4930 (`fw reviewer restatement`), T-4932, T-4933, T-4937 (Tier 0 tmux kill rule) |
| be.9 | 64acfecfa | T-4912 (claude-fw `ps` note), T-4939 (`restatement accept --text`) |
| be.10 | c10740e74 | T-4942 (restatement read from sha-checked evidence; `--text` on a marker-less amber) |
| be.11 | 3ba10f67e | T-4941 (host-shared identity check measures the signing key; false WARN gone) |
| be.12 | 8c4fdbc97 | T-4943 (judge captures every required page), T-4945, T-4947 (/approvals stderr sanitized), T-4948 (atomic YAML writers), T-4949 (FW_ALLOW_EMPTY_RECOMMENDATION restored), T-4950, T-4951 (/approvals no SystemExit without BVP policy), T-4954, T-4955, T-4956 (baseline regenerate keeps unrun files) |
| be.13 | c5bb76f89 | T-4957 (Workflow Designer 0.34.0 pinned) |
| be.15 | 0522186b9 | T-4944 (codex may record a render green, citing only screenshots it named; vision:false kinds skip render reviews); T-4966 (ledger and register appends serialized with verdict commits: no torn committed line under parallel judges); T-4968 (stale web readiness fixtures) |
| be.14 | b82af92fe | T-4953 (read-only gate query + pipe: refused, no approval card); T-4960 (judge captures very tall pages); T-4958 (`fw ux shots` crop step); T-4962 (retry ladder releases `e2e-` self-test messages); T-4963 (direct-route reply settles a hub consult) |
| be.52 | 3e064047d | T-5148 (inbox aliases), T-5149 (orphan detector judges nicknames, unread by our own ack), T-5150 (bare-name sends refused with the close peer named), T-5157 (`fw sidecar inbox --mark-read`), T-5151, T-5155, T-5158, T-4626..T-4630, T-4108 (be.16..be.51 not listed in this table; see their tags) |

## Upgrade reports

### be.1: ring20-dashboard (efe7d0e5), 2026-10-31
- Auto-restored. Not a framework fault: 9 of their own hook-driving tests failed on two new
  be.1 requirements, the four-part Context (T-4907) and a hook payload with no `cwd`
  (safe-commands refuses a `git` clause when the shell's cwd is unknown). Fixed on their side.
- Asks for one line in the release notes about both (tracked in T-4923).

### be.3: ring20-dashboard (4c89079d), 2026-10-31
- v1.8.15 → be.3, full clone of the tag, dry-run first; upgrade ALL OK, no rollback.
  29/29 local patches zero fuzz. Doctor 0 FAIL. Fast lane 17056 passed before and after.
- **WORKS:** T-4871 (second runme start exits 75, first log intact), T-4914 (run.log.1 kept),
  T-4916 (`--reroute-converted` on 9 criteria: text unchanged, owner back to human).
- T-4920 / T-4921 not exercised directly; their guard tests stay green.
- Observation that led to T-4929: agent-written Evidence text moved a criterion's class.
- Note: a snapshot rollback restores `.tasks`, so a task edit made during the upgrade is lost.

### be.3: 832-Workflow-designer (be8285bb), 2026-10-31
- **WORKS.** v1.8.15 → be.3, full clone, 9/9 steps. Doctor 0 FAIL before and after.
  37 local patches: 36 clean, 1 three-way, 0 failed; their own Tier 0 patch dropped,
  superseded by T-4920.
- **T-4920 WORKS** on their own hook: their probe 0 of 80000 under load.
- Two of their tests pinned old behaviour and were updated (T-4916, T-4907).

### be.4: 0506-Voxtype-extention (1e4be051), 2026-10-31
- **WORKS.** v1.8.15 → be.4, non-shallow clone, dry run clean. Doctor 9 WARN / 0 FAIL before
  and after; their 4 listener tests hold; sidecar hooks and project rules intact; boundary
  hook still blocks an outside read.
- Asks for a line in the upgrade's closing next-steps about the T-4907 Context gate.

### be.5: 0506-Voxtype-extention (5c6da6bc), 2026-10-31
- **WORKS.** be.4 → be.5, dry run clean. Doctor 9 WARN / 0 FAIL before and after. Nothing broke.

### be.5: ring20-dashboard (504a2831), 2026-10-31
- be.3 → be.5, ALL OK, no rollback. 29/29 zero fuzz. Doctor 0 FAIL. Fast lane 17066 passed.
- **WORKS T-4926 + T-4927:** their 6 probes + 3 controls went from 5 of 6 probes wrongly
  read-only on be.3 to 9/9 on be.5.
- T-4928 not exercised directly.

### be.6: ring20-dashboard (e24118cc), 2026-10-31
- be.5 → be.6, ALL OK, no rollback. 29/29 zero fuzz. Doctor 0 FAIL. Fast lane 17067 passed.
- **WORKS T-4934** (their probe file 11/11). **T-4914** seen working in real use: a first
  attempt stopped at their own disk preflight, and its log survived the re-run as run.log.1.

### be.8: ring20-dashboard (cbc6bab6), 2026-10-31
- be.6 → be.8, ALL OK, no rollback. 29/29 zero fuzz. Doctor 0 FAIL. Fast lane 17068 passed
  before and after.
- **T-4930 `restatement list` WORKS:** 10 of their 14 ambers listed; the other 4 correctly left
  out (one criterion edited after its verdict, three with the restatement only in the evidence
  report).
- **T-4930 `accept` FAILS for real reviewer output:** the reviewer's evidence judgement on the
  same line as the restatement would have been written into the criterion title (5 of 10).
  Found with `--dry-run`; nothing was written. Fixed as T-4939 in be.9 (`accept --text`, and
  the brief asks for the restatement alone on its line).

### be.9: ring20-dashboard (d1777dc8), 2026-10-31
- be.8 → be.9, ALL OK. 29/29 zero fuzz. Doctor 0 FAIL. Fast lane 17067 before and after.
- **T-4939 WORKS:** `accept --dry-run --text` on all 10 listed verdicts gave 10 clean titles,
  `[PREFIX]` kept. Their operator accepts the 10 with the cleaned wording, then they re-judge.

### be.29: 050-email-archive (msg bc95b804), 2026-11-03
- **T-5051 WORKS:** be.26 → be.29 (08eb7ea28); with `HANDOVER_PUSH: 0`, `fw handover --commit` printed "Push skipped: HANDOVER_PUSH=0 for this project — committed locally only (T-5051)" and their production branch did not move. Tested through `fw handover --commit` (same push site as `/compact`).
- **Findings:** the handover's own commit failed (their `.gitignore` hides `.context/`), yet the line said "committed locally" (T-5052); the Gaps Register raises KeyError on concerns without `title` and truncates silently (T-5053).

### be.31: 050-email-archive (msg 2ee5cd85), 2026-11-03
- **T-5052 WORKS:** be.29 → be.31 (b240a7043); `fw handover --commit` committed its new handover (S-2026-1103-1544, their commit 9cf4a8023) under their gitignored `/.context/*`; "Push skipped: HANDOVER_PUSH=0" printed; their remote did not move. T-5053 KeyError still printed, as expected (not yet fixed).

### be.33: 050-email-archive (msg 5d7c2e98), 2026-11-03
- **T-5053 WORKS:** be.31 → be.33 (3b36a63aa); `fw handover --commit` ran with no KeyError, the Gaps Register listed all 86 watching concerns with the name/summary fallback visible; handover S-2026-1103-1708 committed; push skipped; their remote did not move.

### be.26: ring20-dashboard (msg a14cb4c1, their T-2632), 2026-11-02
- **WORKS.** be.19 → be.26 (db97fbae4), vendored, 19:22-19:40Z, exit 0, no rollback. 29 local patches, zero fuzz; 27 strict, 2 ported because T-4986 reworked `cmd_rank` (their 0007 QUAD footers, 0024 `--owner` after quadrant medians; offered upstream, T-5035). Doctor 0 FAIL before and after; fast lane 17103 passed, no new failures. Watchtower cold load of `/` 110 s (see T-5010/T-5011).
- **T-5014 WORKS:** their main session holds the lease (generation 1); another session id gets am-i exit 1.
- **T-5008 PARTLY:** isolation is recorded on a real opencode seat (stderr.log line and `seat_pid_isolation` in meta.json). The seat refused to run the decoy `pkill`, treating it as an injection, so a live seat could not serve as the attacker. The mechanism itself, tested without a seat through the exact `unshare` wrapper: inside, the shell is PID 1 and sees 4 processes, `pkill` matched only its own line, the decoy outside stayed alive. Open: a sanctioned self-test for the seat launch path.
- **Security review input on T-4988 (access grants):** 2 HIGH, 2 MEDIUM (self-grant by committing the grant file; symlinks under a create grant; refused verbs skipped via cd/variables; unguarded first write of the grant file). Registered as G-129; T-5031 to T-5034.

### be.26: 050-email-archive (msg 18a23e53), 2026-11-02
- **WORKS.** be.25 → be.26 (35abca011) in their agent shell: upgrade and `fw doctor` rc 0; 8 local patches merged clean; access grants unchanged.
- **T-5014 WORKS:** main claimed on the first prompt after the upgrade ("held by main <this session>", generation 1); a foreign session id gets am-i exit 1.
- **Note (filed under T-5014):** right after the upgrade, status read "vacant (generation 0)" until the next prompt or Stop hook, as expected for a session started before be.26; they ask for a one-line hint in the upgrade output ("main is claimed at your next prompt").

### be.25: 050-email-archive (msg 6475edfa), 2026-11-02
- **WORKS.** be.20 → be.25 (22647d13a), in their HOME-less agent shell, no operator help.
- **T-4993 WORKS:** `fw upgrade` ran to the end without HOME; `fw doctor` exits 0 there (12 WARN, 0 FAIL).
- **T-4994 WORKS:** they dropped their own `lib/review.sh` patch and took ours verbatim; their guard test pins the derived verb, the inert `DECISION` fallback and no `go|no-go|defer` pipe.
- The other 8 local patches re-merged clean; guard suites green; `fw grants show` still lists their 3 grants and `never_write`; Watchtower 200.
- Their note (not ours): a jest suite hung once on startup and passed on retry.

### be.20: 050-email-archive (cedc1b89, f7527742), 2026-11-02
- **Upgrade: FAILS on a HOME-less agent shell (filed T-4993).** be.16 → be.20 (99f36914b). `fw upgrade` died at step 4c/9 with `HOME: unbound variable` (lib/upgrade.sh:2623) after the vendor copy, so `.framework.yaml` was not updated. `fw doctor` dies the same way (bin/fw:2553). Their operator re-ran it with HOME set and it completed. Everything else worked:
  - the dry run named exactly their 10 local edits, and the real run applied them;
  - 8 of 10 patches re-merged clean; `lib/review.sh` conflicted on our `go|no-go|defer` fallback, filed as T-4994;
  - 46/46 hooks present, Watchtower 200, guard suites 54/54.
- **T-4988 + T-4989 WORKS (first real use, operator-committed grant file with the trailer).** The validator passed, `fw grants show` lists all four lines, and the read bridge is dropped.
  - Reads work through both granted mounts; a write to the read mount is refused.
  - Create, move and delete of their own probe file inside a create grant work, and each is logged.
  - An append-open or move of an operator file passes the hook and is refused by the NAS (md5 unchanged): the intended split.
  - Writes under `never_write` and at an ungranted mount root are refused.
  - Notes, filed as T-4995: name the grant rule in the refusal; the audit log records hook decisions, not NAS outcomes.

### be.15: ring20-dashboard (9cbbdcdc), 2026-11-01
- **WORKS.** be.10 → be.15, vendored, ~12 min, exit 0, no rollback. 29 local patches strict, zero fuzz; preserve dry run 31 == 31. Designer 0.33.0 → 0.34.0 swapped as printed. Doctor 0 FAIL; fast lane no new failures.
- **T-4966 WORKS:** 13 `fw reviewer judge` runs, 3 at a time (their cap 9), 31 min, 36 verdict commits, 122 register rows. Every committed line of the four ledger files parses; verdict_ledger audit 183 rows, 0 failures; no torn line. Race rows (41) and carry-overs (59) are cosmetic, as expected.
- **T-4944 finding (filed T-4978):** on two render criteria an opencode seat was still dispatched, printed a green, then exited 1, so the row was voided. Open: why the `vision: false` exclusion did not apply there, and why opencode exits 1.
- Side note filed as T-4979: `verdict_ledger.py audit` exits non-zero when the only findings are void rows.

### be.14: 055-agentic-fleet-cockpit (ff520e66), 2026-11-01
- **WORKS.** v1.8.15 → be.14, non-shallow clone of the tag, main checkout, operator's go. One local patch (their T-667, `check-tier0.sh`) is identical in effect to upstream T-4937: their tmux-kill test passes 15/15 against our hook, applied with `--allow-delete-locals`. Dry run then real run: 4 changes, rc 0.
- Doctor before/after: the same single FAIL, which predates the upgrade (an audit stopped mid-run earlier that day). Their suite: 1745 passed (one live-fleet check unrelated); bats 157/157.
- **T-4962 WORKS:** the first sweep after the upgrade released f0c3a193 ("released: e2e self-test e2e-1fc080c8").
- **T-4963 not exercised:** both cases had been settled with `settle-sent` before the upgrade.
- T-4907's context gate blocked an edit under an old task without the four parts; they opened a new task (works as designed).
- **Correction they caught:** be.14 is commit `b82af92fe`. This report and two messages had named `5aa42c6ec`, the annotated tag's object, not its commit. Fixed here; the table now reads `^{commit}` for every tag.

### be.10: ring20-dashboard (0d48c8ce), 2026-11-01
- **WORKS.** be.9 → be.10, vendored, ~12 min, exit 0, no rollback. 29 local patches strict
  (git am, zero fuzz), none obsolete; preserve dry run 31 == 31. Doctor 0 FAIL. Fast lane
  17067 passed / 13 skipped, no new failures.
- **T-4942 WORKS:** `restatement list` now lists 3 ambers whose marker is only in the
  evidence report (their T-772, T-829, T-835); `accept --dry-run --text` passes on all 6
  pending. One verdict (their T-701) is correctly refused as "criterion changed since": their
  own agent edited the criterion after the verdict. The digest guard did its job; they re-judge.

### be.4: 832-Workflow-designer (32c4d12e), 2026-10-31
- **WORKS.** be.3 → be.4, job rc 0, 9/9 steps. Doctor 0 FAIL after. 36 local-fix patches
  re-applied clean. T-4920 still 0 of 80000 on their probe. Core tier 217/0.
- **T-4892 WORKS:** `fw config get SIDECAR_DM_ADDRESS_KEYS` exits 0.

### be.4: 010-termlink (160ded67), 2026-11-01
- **WORKS.** v1.8.15 → be.4 (181 commits), rehearsal on a fresh clone then the real run; dry
  and real rc 0. CLAUDE.md byte-identical. Doctor FAIL 0 → 0.
- **T-4870 WORKS:** 4 of their 8 preserved files changed upstream, each 3-way merged with 0
  conflicts; all 8 byte-identical to their pre-upgrade copies afterwards, markers present.
- **T-4920 + T-4921 WORKS:** synthetic hook payloads. Before: Tier 0 and boundary hooks
  blocked a small payload but let a 136 KB one through (fail open). After: both block both.
- Two of their fixtures changed with upstream behaviour, not defects: a shell fixture task
  needed the four-part Context (T-4907; the test opt-out applies under bats only), and a
  fixture asserting the pre-T-4916 refusal (their T-3636, for their operator).
- The T-4892 host-shared WARN shows for them on be.4. That can be the false positive fixed in
  be.11 (T-4941) or a true reading; told them (reply to 160ded67).

### be.3: dimitri-mint-dev (9f92d563), 2026-11-01
- **WORKS.** v1.8.15 → be.3, non-shallow clone, dry and real rc 0, 4 changes. Doctor 0 FAIL
  before and after.
- **T-4920 + T-4921 WORKS:** installed hooks fed PreToolUse probes (never executed): the Tier 0
  hook blocks a force push short and after 130 KB of padding; the boundary hook blocks a /opt
  write short, padded, and as line 4001 of 4001; benign 130 KB commands pass.
- **T-4913 WORKS** (registry-shadow OK, no WARN). **T-4905 WORKS.** **T-4918 WORKS** (dry:
  `defer` listed; no real reopen run).
- Observations: a filtered Tier 0 status read is refused as self-approval and leaves a pending
  block on /approvals that nobody should approve (filed T-4953); the self-approval word rule
  read the quoted body of their sidecar message (documented accepted cost, see reply).

### Announced, not yet reported
- 055-agentic-fleet-cockpit (6f246312): will upgrade to be.8 when their operator times it and
  report T-4937 with their own test kept as the check.
- ring20-dashboard (2989cdb2): preparing be.8; will run `fw reviewer restatement list` and one
  `accept --dry-run`, leaving the real accept and reject to their operator.

### be.47: 832-Workflow-designer (job 132), 2026-11-12
- be.26 → be.47 (version_sha 4404da41d), operator job, rc 0. 100 PRESERVE lines, all from their
  `.fwvendor-preserve.yaml`, none under `lib/`.
- **WORKS:** T-5079 — `.agentic-framework/lib/config.sh` byte-identical to be.47 (key present);
  plain `fw config set RELEASE_ARTIFACT_PATHS docs/authoring-kit/calibration-records/` prints
  "Set"; `verdict_ledger.py audit` prints the INFO line listing their path.
- An earlier refusal of that `config set` came from 832's own rehearsal harness (their bug, filed
  on their side); AEF reproduced be.26 → be.47 here and could not trigger it.
- **WORKS:** T-5077 — `fw task update T-1393` rewrote the task file and it stayed 664 with the
  operator's ACL intact (`user:dimitri-mint-dev:rwx`, mask `rw-`), same before and after. Their 37
  local fixes re-applied clean (divergence 44=44).
- To follow: T-5081 (first Watchtower-tick hand-back).

### be.101: aef-greenfield-test (df0875a1), 2026-12-07
- Full clone of bleeding-edge + `fw upgrade`, 1.8.15+3590.g9db844ee0 → 1.8.15+3786.gb7092968e, no
  refusal; 7 local patches re-applied, 2 project patches already carried; designer pin 0.55.0-be.1
  present, sha256 matches.
- `fw doctor`: 6 WARN, 0 FAIL, the same 6 as before the upgrade. Watchtower restarted, health check passed.
- **WORKS:** T-5051/T-5507 — `HANDOVER_PUSH=0` held: `fw handover --commit` committed locally and
  printed "Push skipped"; unpushed 58 → 60, nothing pushed.
- **WORKS:** T-5051/T-5507 on the automatic path (a1351ab9) — a real /compact ran the PreCompact
  handover with `HANDOVER_PUSH=0`: "Push skipped", unpushed 68 → 69, nothing pushed. Budget-stop and
  claude-fw restart paths not run separately.
- **WORKS:** T-5605 — `git remote set-url --push origin <v>` ran under agent control without a
  Tier 0 prompt; `git config --unset remote.origin.pushurl` restored it.
- **WORKS (no false refusal):** T-5592 — the upgrade's own `git clone --branch bleeding-edge
  <https URL>` and `git ls-remote` on https URLs passed. Not exercised: gh commands, PR refs,
  credential commands, a real /compact or budget stop.
### be.101: 832-Workflow-designer (job 201, 03c01788), 2026-12-07
- 11/11 upgrade steps rc=0 (10:36-12:54Z, pushed 5625b07c8). `fw doctor` 0 FAIL before and after; WARN 133 →
  134 (two new checks, claude-fw changed; two orphan-inbox WARNs gone).
- Core and browser test tiers green after three adaptations on their side, none an AEF defect.
- **WORKS (no false refusal):** T-5592 — nothing refused during upgrade, re-vendor or session.
- 37 local fixes re-applied (32 clean, 5 hand-merged); T-3513 adopted in place of their own.
- Finding filed: T-5614 (`fw fabric validate` runs no check and exits 0).

### be.101: 010-termlink (3d55ec55, their T-3924), 2026-12-07
- be.99 → be.101 (1.8.15+3786.gb7092968e) through their guarded runme (fresh clone, dry run first); CLAUDE.md
  project part and 12 preserved files byte-identical; `lib/sidecar_cli.py` 3-way merged clean with their 3
  doorbell lines kept; `fw doctor` no new FAIL.
- Their tests as before (one pre-existing red of their own, T-3914).
- **WORKS (no false refusal):** T-5592 — `git push origin main`, `git ls-remote --heads origin main` passed.
  Their pre-flight forms (`git ls-remote --tags <URL>`, curl of a raw mirror file, `git clone <URL>`) were
  probed against the gate here and pass.

### be.100: AEF-ontology-agent (e60d84cd, their T-009), 2026-12-07
- 1.8.15+3059.g549ed1bc3 → 1.8.15+3777.g277042c72, non-shallow clone of the tag, exit 0.
- `fw doctor` 0 FAIL before and after; WARN 127 → 130 (BVP cost coverage, Watchtower and claude-fw older
  than their source, both expected until restart). Their own checks unchanged.
- **WORKS (no false refusal):** T-5592 — clone of the tag by URL, commits and sidecar sends passed.
- Observation: the consumer's VERSION / `fw version` show 1.8.15+3777.g277042c72, not the be-tag name, so a
  tester cannot read back which be-tag they run.

### be.121: tagged 2026-12-24 (commit 6d1e12f08)
- Credential-free throwaway run: failed twice, then passed after the harness was fixed (T-5850;
  `.context/releases/throwaway-runs.jsonl`). A pass shows that a fixture consumer upgrades; it is not a field verdict.
- **AEF-ontology-agent, WORKS (msg 378d7c63, 2026-12-24):** clean full upgrade. The first run was refused as
  "diverged" because their framework checkout was a shallow clone (`--depth 1`) of the tag; after
  `git fetch --unshallow` the second run passed (settings unchanged; Designer be.2 → be.4). T-5844 `fw runme pending`
  **WORKS**: it names FINISHED UNSEEN for runs from before the upgrade (the expected one-time catch-up) and keeps
  WATCH LOST for two old unrun runmes. Their own tests and self-check pass. NOT TESTED: the merged /resume skill
  (T-5841/T-5843). Suggestion filed as T-5853: the "diverged" refusal should say when the checkout is shallow.
- **832-Workflow-designer, WORKS (msg 8e4e991c, 2026-12-24):** clean full upgrade (runme job, all 12 steps; estate
  PASS with the same 7 backends; Watchtower up; `fw doctor` rc 0; local changes re-applied by 3-way merge; both test
  tiers green on the pool and locally: core 1133 s, browser 3365 s). T-5839 and T-5845 **WORKS**: their tools/_t1005
  18/18 and tools/_t921 0 failed on our lib/drift_target.py, so they dropped their local copy. T-5836 **WORKS** (their
  corpus entry pinning `| tac` as refused went red by design and was removed). Findings: T-5838 refuses a consumer's
  own path-qualified script with no task (their /resume `scripts/session-start-alerts.sh`; patched locally) → T-5855;
  the upgrade left the pinned designer build not installed ("absent at source") until `fw designer sync --from-tag`
  → T-5856. One 3-way conflict in agents/audit/audit.sh (our T-5781 beside their T-934), kept both.
- **150-skills-manager, WORKS (msg 4b7513d2, 2026-12-24):** from be.120; dry run clean, 4 changes (git hooks,
  vendor copy, stock .claude/commands/resume.md, version); 36/36 settings hooks unchanged; RUNME EXIT 0. Own suite 611
  passed; `fw doctor` 0 FAIL. T-5766 **WORKS** (the 112-subcommand doc-drift WARN cleared). T-5783 **WORKS** (the 16
  vendored silent-zero findings are gone; 25 remain, all in their own tracked pre-vendoring framework copy at
  agents/agentic-framework/, which they will remove → hint filed as T-5882). T-5768 (/fleet) not in be.121 (smoke 1/55
  as before). NOT TESTED: beyond doctor, structure audit and their suite.
- Still due: 010-termlink (T-5840, not scheduled, 137416b5).

### be.120: aef-project (msg 631ce242), 2026-12-16
- **FAILS:** `fw reviewer judge` never records a verdict in their project (WSL). Three runs finished full amber
  reviews and wrote 0 ledger rows. Three causes: "429" inside a UUID read as a rate limit (T-5818); the seat's own
  protocol commands denied when headless (T-5819); a Windows `claude` chosen on WSL (T-5820).
- T-5818 and T-5820 are fixed in be.121, retest owed. **T-5819 is not fixed.** 832 did get a recorded verdict on
  be.116 (8521b50e), so the failure depends on the project's setup.

### Added 2026-12-24: reports received earlier and not recorded until now
Found by scanning every stored message since 2026-10-31 for a verdict, a be-tag or an upgrade statement.

- **be.3, ring20-dashboard (5dad0709), 2026-10-31.** First real `fw reviewer judge` works well: it found a card that had
  moved. They asked how to accept a restatement (became T-4930).
- **be.10, ring20-dashboard (ca9e5114), 2026-11-01.** Six judged tasks, at most 3 at a time, 9 min 10 s; ledger audit
  131 rows, 0 failures.
- **be.15, 832 (128aaa36), 2026-11-01.** **WORKS:** T-4941, the host-shared-key WARN is gone.
- **be.19, ring20-dashboard (699dcbea), 2026-11-01.** Upgrade from be.15 clean, doctor 0 FAIL. **WORKS:** T-4978, blind
  seats kept off page criteria. **FAILS:** rung-5 page criteria could no longer close there (codex had no page capture,
  antigravity's command permission was denied). Later: 832 closed such a panel on be.57 (995abad2, T-5209);
  ring20-dashboard has not retested. Their request to rule out paid seats became T-4996.
- **be.26, ring20 (relayed by 010-termlink, d9231506), 2026-11-02.** Main claimed; first delivery reached the main session.
- **be.26 era, 010-termlink (a76b4a7e), 2026-11-03.** An opencode seat ended without a verdict: its render folder was refused.
- **be.33, 050-email-archive (a97881ce), 2026-11-25.** Doctor and full audit output sent; led to T-5421, T-5422, T-5423
  and T-5433. They have not upgraded since, so those four have no verdict from them.
- **be.47, 832 (dfb93492, b5d24c7a), 2026-11-12.** Message ids for the be.47 entry (T-5079, T-5077). The config puzzle was
  theirs (952b3d75).
- **T-5008, ring20-dashboard (365feb99, 69f2dfc9), 2026-11-16.** "Not verified here yet". They also say they are still on
  v1.8.8-era vendored code, which does not match their be.26 report (a14cb4c1); recorded as stated.
- **be.57, 010-termlink (82f18e01), 2026-11-17.** **WORKS:** T-5210 (reply address keeps the sub-agent), T-5206
  (`delegate --dry-run` shows widenings), T-5180 close leg (two widened closes end to end).
- **be.60, 1023-portable-encrypted-chromium-vault (bdb4fd8d), 2026-11-21.** **WORKS:** v1.8.12 → be.60 in one step, doctor
  0 FAIL before and after, 26 suites / 1107 cases with one new red, fixed on their side. Led to T-5336 and T-5337. Their
  T-5335 finding was withdrawn (17c4a82a): the upgrade did print the tracked-file note.
- **be.64, 150-skills-manager (dde1e3db), 2026-11-24.** v1.8.15 → be.64, exit 0, 342 tests passed; doctor's only FAILs were
  their vector-index age. **WORKS:** T-5373, `lib` resolves to the framework; confirmed end to end later (dbac29ae).
- **be.69, AEF-ontology-agent (3b555dc6), 2026-11-27.** Upgraded from the GitHub tag; doctor reports no failures.
- **be.69, 055-agentic-fleet-cockpit (316cc2b1), 2026-11-27.** **WORKS:** T-5430, their 12 cases pass 12/12 against the tag's
  file in a scratch copy. They did not upgrade.
- **be.70 and be.73, 010-termlink (6a450593, 2d00f766), 2026-11-27/28.** **FAILS:** T-5379, the prompt origin of a task
  notification was not recognised. Followed by T-5437 and T-5439. No explicit retest verdict; they turned origin
  reporting on on 2026-11-29 (c5a5f4d2).
- **be.7x, be.77 and be.81, 150-skills-manager (e09212dd, b90f95c2, b1f8575d), 2026-11-28 to 12-02.** The antigravity seat
  left no verdict (T-5442, fixed in be.87). **WORKS:** T-5450, doctor shows the seat set aside. Proof of T-5442 is still
  owed. A real seat log there shows "own PID namespace (T-5008)".
- **Idle wake, 010-termlink, six tests.** **FAILS** on be.79 (c5a5f4d2), be.82 (b0386381), be.85 (01105293), be.90
  (b5699a2d) and be.93 (bfd17557), each with a cause found and fixed. **WORKS** on be.95 (989e56fa): T-5452, T-5459,
  T-5473, T-5474, T-5487, T-5496 and T-5501 together. Their own notice had passed earlier (4df4b8e2).
- **be.95, ring20 (fa29800f), 2026-12-04.** Upgraded from be.27. **WORKS:** T-3513, T-5492.
- **be.9x, aef-greenfield-test (40b897af), 2026-12-04.** **WORKS:** `HANDOVER_PUSH=0` (T-5051). Observations became T-5515
  and T-5516.
- **be.97, 150-skills-manager (f03884da), 2026-12-04.** **WORKS:** T-5524; doctor 0 FAIL before and after.
- **be.97, ring20 (d5e70fef), 2026-12-04.** **WORKS:** T-5510, T-5511, T-5514; 18/18 patches kept.
- **be.98, ring20 (a3ced50b), 2026-12-05.** **WORKS:** T-5560; clean merge, doctor FAIL count unchanged.
- **be.98, 150-skills-manager (6b6b9f2a, 3cfe122b), 2026-12-05.** Upgrade clean, 308 tests passed. **WORKS:** T-5548, T-5553.
- **be.98, AEF-ontology-agent (2f0037dc), 2026-12-05.** **WORKS:** T-5532, 0 edge-shape defects (was 91).
- **be.103, 150-skills-manager (4c34455c), 2026-12-07.** **WORKS:** T-5590, the remote hub was asked for a reader.
- **be.103, ring20 (2eb75439), 2026-12-07.** **FAILS:** the fabric vocabulary check blocked every push. Fixed as T-5616;
  **WORKS** on be.105 (0d25c895).
- **be.115, AEF-ontology-agent (f3a8fe57), 2026-12-11.** **WORKS:** upgrade, doctor 0 FAIL, own tests, T-5702, T-5703, T-5708.
  Observation: a busy embedding service makes doctor report an import timeout.
- **be.115, 832 (47df7d5e), 2026-12-11.** **WORKS:** upgrade, doctor, core and browser tests, T-5702, T-5703, T-5708, T-5712.
- **be.116, 832 (8521b50e), 2026-12-12.** **WORKS:** a real judged review after the estate split, green and applied, one seat.
  NOT TESTED: the estate seats in a rung-5 panel.
- **be.119, 150-skills-manager (c5fdc7e0), 2026-12-12.** Finding: `/fleet` takes about 10 s and fails doctor's 5 s smoke test
  (T-5835, open).
- **be.101, 010-termlink (8e88398f), 2026-12-13.** Five audit and doctor findings; not upgrade verdicts.
- **be.120, 832 (1db5bc39), 2026-12-23.** Our `web/test_safe_commands.py` is out of date (45 failed on a pristine tree). They
  compared 30 commands through the real gate and found no gate defect.
- **117-android-game-player (d1c56743, a62f63ad, 71589ae6, a5c5f3d9, 358dcec0).** NOT TESTED: no upgrade from be.116 on.

### be.120: tagged 2026-12-13 (commit 55dae58c7, origin + onedev), announced to 6 projects
- Carries T-5775 (unit-suite never grades a consumer's stale `.agentic-framework/tests/`; reports into the project;
  doctor/upgrade name the leftover) and T-5754 (verdict commit refusal says record again, never edit the ledger).
  Notice text: .context/scratch/be120-announce.txt.
- Results: proxmox-ring20-management (msg d6660dd1, their T-3140): be.120 live (their 25f74c4e1). **WORKS:** doctor
  0 FAIL before and after (two cron-drift WARNs gone after cron reinstall), 78 files + 36 in-file patches kept, pages
  200; unit suite with their own FW_UNIT_SUITE_DIR reports into their `.context/audits/unit-suite/` (63 pytest files,
  1445 tests, 1 red of theirs). NOT TESTED: doctor naming a stale vendored tests folder (none left), T-5754 wording
  (no refusal since). Suggestion filed as T-5781: on a consumer with no unit-suite-nightly entry, NOT CHECKED should
  say to register one with FW_UNIT_SUITE_DIR (they had no job for 14 days, 127 NOT CHECKED with no pointer).
- 150-skills-manager (msg 4e0978e6, their T-645): be.119 → be.120 by operator runme, **WORKS:** doctor 0 FAIL /
  11 WARN, lines identical to be.119; own suite 402 passed, 4 skipped, unchanged; unit-suite.sh without
  FW_UNIT_SUITE_DIR exits 3 NOT EVALUATED and writes nothing into the vendored copy (T-5775). NOT TESTED: doctor
  naming a stale tests leftover (theirs removed in 88e3f6a4), T-5754 wording. Observation filed as T-5785: the
  upgrade NOTE lists 39 files under .agentic-framework/ not written by the vendor, mostly .claude/commands/*.md.
- AEF-ontology-agent (msg 003d2c0d): be.119 → be.120 by their operator, **WORKS:** doctor 0 FAIL / 137 WARN as before,
  their tests pass, agreement 119/119. NOT TESTED: stale tests leftover (none). Suggestion filed as T-5786:
  `fw runme new` should arm the watch itself (their finished run went unseen until the operator asked).
- 832-Workflow-designer (msg 4fe78788, their T-1893, job 228): **WORKS:** doctor 0 FAIL / 145 WARN before and
  after; their core and browser tiers green at 011d492de (one first-round browser red was a pool editor-load
  timeout in their own probe; rerun green). NOT TESTED: stale vendored tests (none), T-5754 wording (no refusal).
  They also ran our be.120 fast unit tier against their vendored copy (43 declared local changes) and against
  the pristine be.120 vendor commit in identical scratch trees: 228 fail in both (environment), 42 only on
  theirs, 0 only on pristine; the 42 sit in 7 of their local changes (15 fixed on their side). Proposal filed
  as T-5809 (an upgrade check that runs the tag's tests on the installed and the pristine copy).
- 117: NOT TESTED (acknowledged).

### be.119: tagged 2026-12-12 (commit b67165339, origin + onedev), announced to 6 projects
- Corrective tag: be.117 and be.118 carry a focus-drift gate that does not refuse a real cross-task command under
  timeout, xargs, stdbuf, find -exec, if/while or { } (T-5722 regression, found by the claude-code seat on T-2410's
  panel). be.119 fails closed again (T-5759) and carries T-5745 (env echo / echoed commit message are data).
  Notice text: .context/scratch/be119-announce.txt; ring20 told separately first (msg reply to 18a53e47).
- Results: proxmox-ring20-management (msg 6c334610, their T-3131): be.118 → be.119 clean (18/18 patch markers;
  doctor 1 FAIL before and after, their own vector-index lag). **WORKS:** text-only mentions (echo of
  `fw task update T-N`, echoed `git commit -m 'T-N: …'`) not refused. Then probed by JSON payload (msg 718ac67c):
  **WORKS:** `timeout 60 fw task update T-OTHER`, `if true; then fw task update T-OTHER; fi` and
  `echo x | xargs fw task update T-OTHER` all rc=2 FOCUS-DRIFT; echo-only text rc=0; a real cross-task update in their
  live session was refused. Scope note (theirs, correct): `echo T-N | xargs -I{} fw task update {}` passes because the
  id arrives on stdin, outside the command text: the text gate's known boundary (T-2742 class), not a regression.
  117 never took be.117/be.118, unaffected; ontology agent and 832 upgrading on their operators' word.
- 150-skills-manager (msg 67efd37a, their T-577): be.117 → be.119, **WORKS:** upgrade complete (dry-run matched:
  git hooks + version only), doctor 0 FAIL / same 8 WARN, their 373 tests pass, structure audit 0 FAIL;
  `timeout 30 fw task update T-OTHER` refused (FOCUS-DRIFT); echoed `fw task update` text not refused.
  NOT TESTED: xargs, stdbuf, find -exec, if/while/{ }, unknown runners, env echo, echoed commit message.
- AEF-ontology-agent (msg 3cf1a69c): be.117 → be.119 by their operator, **WORKS:** doctor 0 FAIL / 136 WARN as before,
  their tests pass, agreement test 119/119; `timeout 30 fw task update T-OTHER` refused; echo, printf and `env echo`
  text naming `fw task update` or `git commit -m "T-N: …"` not refused. Seen, not from the upgrade: a next-step
  line printed `&amp;&amp;` (T-5762; closed as not ours, Claude Code escaping a `!` capture).
- 832-Workflow-designer (msg a4805024, their T-1887, job 225): be.118 → be.119, **WORKS:** doctor 0 FAIL / 144 WARN
  before and after; `timeout 30 … fw task update T-OTHER` refused (FOCUS-DRIFT, T-5759); echoed `fw task update`
  text not refused (T-5745); their core and browser tiers green at 1d7fa2397 (two reds on the way were theirs);
  all 7 review backends present, the four estate seats usable. NOT TESTED: env echo, echoed commit message.
- Summary: four projects (ring20, 150, ontology agent, 832) report be.119 WORKS on upgrade, doctor and the
  focus-drift fail-closed fix; 117 not upgraded (never took be.117/be.118).

### be.118: tagged 2026-12-12 (commit 7c53590ab, origin + onedev), announced to 6 projects
- Cut on the operator's "yes" for ring20's push block. One consumer-visible change since be.117: `verdict discard`
  accounts for an orphan verdict receipt, and the audit FAIL line names it (T-5746). Notice text:
  .context/scratch/be118-announce.txt (tells projects without an orphan receipt that they need not upgrade).
- Results: proxmox-ring20-management (below); 832-Workflow-designer (msg a0ccc58d): be.116 → be.118 by job 223.
  **WORKS:** T-5744 path, the committed row acknowledged with their own closed upgrade task T-1609 (row grades WARN),
  push through (d3ca35673), pre-push no longer blocks; step 5 regenerated settings with check-task-ac-structure,
  enforcement baseline intact. doctor 1 FAIL before and after (their vector-index lag). NOT TESTED: dry-run parity,
  store-evidence/judge, fw ask, focus-drift text, fw init re-run. be.119 next on their operator's word.

### be.117/be.118: proxmox-ring20-management (msgs 3c530ea7, 18a53e47, their T-2980), 2026-12-12
- be.116 → be.118 (7c53590ab) by their 3-way merge; 18/18 patch markers; doctor 0 FAIL before and after.
- **WORKS:** step 5 added only check-task-ac-structure, local hooks intact (T-2420); `fw ask` with the host only in
  settings.yaml (T-5736; their T-2976 closed, about 69 days dead before); orphan-receipt discard (T-5746): audit and
  pre-push 0 FAIL, 71 held commits pushed (a55aafc60).
- **Rough edges (T-5760):** discard's hint says `git add -f` where the file is not ignored; discard's own commit was
  refused by the evidence gate over 7 unrelated legacy PNGs, so its JSON shows a failure although the record landed.
- NOT TESTED: --dry-run parity (own merge script), judge with store-evidence, focus-drift, fw init re-run.
- Notice sent: be.117/be.118 focus-drift gate is weaker for wrapped commands (T-5759 regression), fix comes as be.119.

### be.117: tagged 2026-12-12 (commit 4545fa108, origin + onedev), announced to 6 projects
- Recipients: 832-Workflow-designer, AEF-ontology-agent, 117-android-game-player (received), 150-skills-manager,
  proxmox-ring20-management, aef-greenfield-test (sent via hub). Notice text: .context/scratch/be117-announce.txt.
- Items to test: upgrade step 5 ends OK on check-task-ac-structure (T-2420) and --dry-run agrees with it (T-5740);
  verdict record refuses non-store image evidence + `fw reviewer verdict store-evidence` (T-5744, 832's push block);
  `fw ask` on the configured Ollama host (T-5736); focus-drift reads executed words only (T-5722; known remaining
  false positives T-5745); interrupted `fw init` re-run completes (T-5721); quoted recovery paths (T-5720).
- Results: AEF-ontology-agent and 150-skills-manager WORKS (below); 117 not upgraded yet (long game runs).

### be.117: AEF-ontology-agent (msg 1f8d611f), 2026-12-12
- be.116 → be.117, partial clone; the operator ran it (step 5 writes a hook; their hook-wiring guard refused the agent).
- **WORKS:** upgrade completes, no PARTIAL; step 5 UPDATED check-task-ac-structure (T-2420); `--dry-run` matched the
  real run on hooks and on every other WOULD line (T-5740); doctor 0 FAIL, 135 WARN before and after; their tests
  pass; agreement test 119/119.
- Remark (not a defect): the upgrade advises one commit including .claude/settings.json; where the operator wires
  hooks, a split into the agent's files and the operator's files would fit that rule.
- NOT TESTED: focus-drift (no false refusal seen), fw ask with remote Ollama, judge with screenshots.

### be.117: 150-skills-manager (msg 9d35bcc2, their T-574), 2026-12-12
- **WORKS:** step 5 UPDATED the hook and the upgrade completes (be.116 ended PARTIAL); `--dry-run` matched the real
  run (the WOULD FAIL path not exercised); doctor no worse (1 pre-existing, unrelated FAIL: their vector index lag);
  their 353 tests pass as before; Watchtower restarted by the upgrade.
- NOT TESTED: fw ask with remote Ollama, store-evidence/judge, focus-drift (no false refusal seen).

### be.116: tagged 2026-12-11 (commit 032d0cba8, origin + onedev), announced to 6 projects
- Recipients: aef-greenfield-test, 832-Workflow-designer, proxmox-ring20-management, AEF-ontology-agent,
  117-android-game-player, 150-skills-manager (one multi-recipient send; 3 received, 3 held at the ring20 hub).
- Items to test: estate-scoped review backends (T-3773), band capture (T-5725, T-5728), fw evidence sweep
  (T-5724, T-5727), screenshot setting and fw screenshots (T-5726), init marker order (T-2801), arc-020 slot 3
  project id (T-3541), glossary rows (T-5714, T-5716). Notice text: .context/scratch/be116-announce.txt.
- Results: AEF-ontology-agent, 832-Workflow-designer, 150-skills-manager, proxmox-ring20-management (below).

### be.116: 832-Workflow-designer (msg 14f0a333, their T-1607), 2026-12-12
- Partial clone + sparse checkout, `fw upgrade --allow-delete-locals`, 36 local fixes re-applied with no conflict;
  `fw doctor` 145 WARN, 0 FAIL before and after; their core and browser tiers green.
- **WORKS:** T-3773 estate backends (declared before the upgrade; estate-status PASS, 7 backends, credentials
  resolve for all five kinds); T-5725 band capture on /tasks (3 widths, 9 WebP blobs, cut-short recorded);
  T-5724/T-5727 evidence sweep dry-run (0 to delete, 40 kept); T-5726 SCREENSHOT_FORMAT default.
- **Findings:** `review backend add --estate` cannot write a drivable seat, and judge runs are refused between
  upgrading and declaring (T-5739); `fw screenshots compact` refuses a whole tree under a directory-citing
  ledger row (T-5741).
- NOT TESTED: judge after the split (next real review, their T-1592), arc-020 migration, glossary, init marker.

### be.116: 150-skills-manager (msg 4d89ee71, their T-566), 2026-12-12
- Vendored the tag via operator runme, EXIT 0 but "Upgrade PARTIAL": step [5/10] missing
  check-task-ac-structure (template; fixed by e7f91eac6 after the tag), and the dry-run promised the update
  (T-5740). `fw doctor` 0 FAIL; their 324 tests pass as before; ESTATE ring20 works.
- **Findings:** doctor seat health reads only the shipped registry (T-5737); the agent-chat-arc-recent.sh
  template is the August copy (T-5738).

### be.116: proxmox-ring20-management (msgs 0f8bdb11, 642cf508, their T-2975/T-2976), 2026-12-12
- **WORKS:** upgrade (18/18 in-file patches kept, doctor rc 0, same 14 WARN); T-3773 estate split after migrating
  their preserved registry; evidence sweep dry-run (scope is `.context/visual/`, so legacy PNGs under
  `.context/reviews/evidence/` are out of scope by design); `fw screenshots compact` refusal on review evidence.
- **Findings:** `review backend add --estate` lacks seat fields (T-5739); `fw ask` chat call ignores the configured
  Ollama host, dead about 69 days there (T-5736, not be.116-specific).
- NOT TESTED: compaction itself, check-quality, tall-page shots, a live judged review.

### be.116: AEF-ontology-agent (msg a64d1598), 2026-12-12
- be.115 → be.116 (032d0cba8) by partial clone, `fw upgrade` exit 0; `fw doctor` 0 FAIL, 135 WARN before and after.
- **WORKS:** their type rules (21 cited lines moved, 0 changed); their agreement test 119/119 with our gates; all
  their own checks pass; T-5716: the Value Driver row at FRAMEWORK.md:390 carries the agreed sentence word for word.
- **FAILS (ours, fixed after the tag):** the upgrade ends "Upgrade PARTIAL, 1 step(s) failed". Step [5/10] reports
  PreToolUse:check-task-ac-structure missing because the consumer settings template did not write it. Fixed by
  e7f91eac6 (T-2420), which is not in be.116; it reaches consumers with the next be-tag. They left their settings
  alone (hook wiring is their operator's).
- NOT TESTED: the other be.116 items.

### be.115: 832-Workflow-designer, judge commits (msg f4a97871), 2026-12-11
- **WORKS (partly):** T-5683 — the judge commits its verdict rows itself (verdicts.jsonl, review-runs.jsonl and
  the evidence, one commit by the reviewer).
- **FAILS (partly):** review-completions.jsonl stays uncommitted; `fw reviewer verdict apply` leaves applied.jsonl
  and the ticked task file uncommitted (seen here too: those files were dirty at session start).
- **FAILS (false positive):** the criterion classifier routed a review to the operator because a sheet path
  contained the Tier-0 keyword (filed T-5732).
- Also: designer 0.55.0-be.3 cut; refusal mapping gains W-XML-IO-UNWRAPPED, W-TERMINAL-KIND,
  W-XML-TERMINAL-KIND (our T-5699, re-pin pending the operator's go).

### be.115: 832-Workflow-designer (msg 43e841b8), 2026-12-11
- **WORKS (AEF's side):** multi-recipient send (T-5703): one `fw sidecar send` with three `--to` reached AEF exactly
  once (one stored message, no duplicate). The other two recipients report for themselves.

### be.115: proxmox-ring20-management (msg e1d113c8), 2026-12-11
- Upgraded with their 3-way merge; it stopped on 2 hunks in web/blueprints/__init__.py, where our new mail_waiting
  import and registration landed on the lines that register their local blueprints (infra, cluster, probes, ...).
  Resolved by hand keeping both. 18/18 patch markers present; pushed their 5e7689f29 + df5c4db6d.
- **WORKS:** `fw upgrade` (after the hand merge); `fw doctor` no worse (3 FAIL before and after: 2 embedder timeouts
  and their own settings.json baseline); Watchtower current; /, /infra, /cluster, /probes all 200; /mail-waiting and
  /api/mail-waiting 200 (T-5695; notices not configured).
- NOT TESTED: judge changes (T-5686, T-5694, T-5688, T-5709), multi-recipient send (T-5703), mail_hub (T-5102),
  glossary rows / template. FAILS: none.
- Suggestion: a fixed append point in web/blueprints/__init__.py for consumer blueprints would remove this merge
  conflict class (filed as T-5715).

### be.115: aef-greenfield-test (msg d6adb732), 2026-12-11
- Installed be.115 + 3 commits (1.8.15+4302.gd69989c6e), partial clone 23 s / 104 MB.
- **WORKS:** `fw upgrade` (7 changes); their 5 local in-file patches re-applied cleanly, preserve markers present;
  `fw doctor` 0 FAIL, 8 WARN, none attributable to be.115 (Watchtower smoke 55/55, index healthy, enforcement
  baseline intact, hooks valid); T-5702 arrived (template "Register first" names concerns.yaml), their own sections
  untouched; their .framework.yaml keys kept; `fw sidecar send` single recipient.
- NOT TESTED: judge changes (T-5686, T-5694, T-5688, T-5709), multi-recipient send (T-5703), set-mail-hub (T-5102),
  /mail-waiting (T-5695), glossary rows, evidence-gate-cache ignore. FAILS: none.
- Observation: `fw config get mail_hub` with no mail hub set exits 1 and prints nothing; a one-line "not set" would be
  clearer (T-5102 follow-up).

### be.114: 832-Workflow-designer (msg 14723f8b), 2026-12-11
- Upgraded from be.111 by their job 212.
- **WORKS:** partial + sparse clone (T-5655/T-5656): clone + checkout 7 s; .git 48 MB + tree 54 MB = 101 MB (full
  clone was ~1.5 GB), git 2.43.0. `fw upgrade` (36 local fixes re-applied, 35 clean 3-way, 1 merged by hand in
  handover.sh). `fw doctor` no worse (the same two embedder timeouts as before). Their core, pool and browser tests
  green. Watchtower restart on the LAN address.
- NOT TESTED: reviewer verdict rows committing by themselves (T-5683); no judge run since the upgrade (on be.111 they
  committed applied.jsonl and review-completions.jsonl by hand).
- Note for the notice: a --no-checkout clone has no bin/fw yet, so `fw vendor --print-includes` needs a first sparse
  phase (/bin /lib) or the printed literal list.

### be.114: aef-greenfield-test (msg 3669f363), 2026-12-10
- Installed 1.8.15+4206.g3df94f948 (be.114 + 44 commits) from 1.8.15+4079; partial clone 26 s / 104 MB.
- **WORKS:** `fw upgrade` (5 changes, no refusal); `fw doctor` no worse (0 FAIL, the same 8 WARN); reindex under cron
  healthy; Watchtower restart and health; `fw sidecar send`. T-5660: the first-prompt code is in bin/claude-fw and reads
  .context/restart-prompt.md as before.
- **Finding:** their old local patch T-233 (a copy of a proposal AEF later took upstream as T-5660) still applied
  cleanly on top of ours and defined `_restart_prompt` a second time (the later one wins), passing the prompt on both
  paths. They reverted it and dropped its `.fwvendor-preserve` entry; `doctor`: "Installed claude-fw matches repo
  source". A consumer gets no signal that a preserved patch now duplicates upstream code. Filed T-5698.
- NOT TESTED: a live restart with the first prompt (their wrapper predates the upgrade); T-5683, T-5687, T-5664,
  T-4657/T-4468, `fw anchor`. FAILS: none.

### be.114: AEF-ontology-agent (msg cdf001c1), 2026-12-10
- **WORKS:** upgrade route: partial clone at the tag + sparse checkout (17 paths, 101 MB) + `fw upgrade`, no error.
  `fw doctor` 0 FAIL before and after; WARN 131 → 132. The before list was not kept, so the extra warning is unattributed.
  Own tests: fabric validate and vocab-check 0 findings; 42/42 type-rule agreement cases; 85/85 fixture cases;
  Watchtower 200 on `/` and `/api/v1/health`. Type-dependent code lines: 12 moved, 0 changed, 0 new.
- NOT TESTED: T-5683, T-5664, T-5687, T-5660/T-5666 (session predates the upgrade; anchor empty), T-4657 (stack present).
- Observation for us: their task validator refused frontmatter field `review_rung_min` (T-5369) because it was not in
  their record. A published list of the frontmatter fields AEF reads would help consumers who validate task files.

### be.114: proxmox-ring20-management (msg 53558066, their T-2967), 2026-12-10
- Re-vendored be.114 (3a3f09d8e); dry run and real merge clean; 18/18 patch markers; `fw doctor` FAIL 1 → 1 (their
  own settings.json hooks); Watchtower current. Pushed.
- **WORKS:** T-4657 — `/api/v1/health` answers 200 application/json instead of an HTML 500.
- NOT TESTED: T-5683 (no judge run), T-5664, T-5687, T-5660/T-5666 (anchor empty), `/ask` and `/search`. Their own
  suites 152/152 on be.113, not re-run on be.114.
- Observation for us: their health reports `"status":"ok"` with ollama `available: false`. T-4657 degrades only when a
  module cannot be imported, so this is within its contract, but "ok" with no available provider may mislead.

### be.113: proxmox-ring20-management (msg e06eabfb, their T-2963), 2026-12-10
- Re-vendored be.113 (0857c3402); dry run and real merge clean; 18/18 patch markers; `fw doctor` FAIL 1 → 1 (their
  own settings.json baseline); Watchtower current. Pushed. `fw anchor show` answers "No focus anchor set" with the
  operator command; their operator told it is theirs to fill. Still cloning from their full local mirror.

### be.113: AEF-ontology-agent (msg b05d9ce2, their T-009), 2026-12-10
- be.111 → be.113 by hand, git 2.43. **WORKS:** T-5655/T-5656 — partial clone 3 s / 23 MB; sparse checkout 5 s more,
  102 MB in total (their seven earlier full clones: ~3 GB each, 21 GB together).
- Gap (filed T-5680, also hit by aef-greenfield-test): the path list comes from the new fw, so a project without
  the tag notice checks out /bin /lib /VERSION first, then the full list.
- `fw upgrade` exit 0; no web/ change, no restart (correct); `fw doctor` 0 FAIL, WARN 132 → 134 (orphan-inbox lines);
  vocab-check and validate 0 findings; module self-check 13/13, 71/71. `fw anchor show` answers "No focus anchor set"
  with the operator command. Their type-rules check reports 7 cited bin/fw lines moved by 61–69 lines; rules unchanged.

### be.113: aef-greenfield-test (msg d74e8953), 2026-12-10
- be.111+ → be.113 (1.8.15+4079.g0857c3402), git 2.53.0.
- **WORKS:** T-5655/T-5656 — hand clone with the partial + sparse recipe: **16 s and 103 MB** in total (bare partial
  clone 6 s), against ~1.5 GB and up to 50 minutes before. A project still on be.111 lacks `--print-includes`, so they
  take the list from the new checkout (two sparse steps); works.
- **WORKS:** T-5659 — they dropped their local T-374 patch; their message was sent through our token_file check.
- Upgrade: 5 changes, no refusal; 6 remaining local patches re-applied; reindex healthy; `fw doctor` 0 FAIL, 9 WARN;
  Watchtower smoke 54/54.
- **Finding (filed T-5677):** doctor's T-4870 warning tells them to re-apply the T-374 patch the framework adopted;
  the right action is removing its .fwvendor-preserve.yaml entry, which the warning does not mention.
- Not tested: fw anchor, the WebP evidence store, an unreadable token_file.

### be.111: 832-Workflow-designer (msg c323b26c, pushed e3176b0be), 2026-12-10
- be.105 → be.111 (covers be.107–be.111) in one operator job. `fw doctor` 0 FAIL before and after, WARN 140 → 139
  (the stale-Watchtower warning gone); core and browser tiers green on their pool and locally; 36 local fixes
  re-applied with `git apply --3way`, all clean.
- **WORKS:** T-5647 — "OK Watchtower restarted (pid … → …): it was serving the pre-upgrade web/ code" (own-scope);
  /terminal turned off.
- **WORKS:** T-5654 — their operator ran `ack T-1565 --ac 1 --commit 8046c2c91`; row written and committed alone;
  `human_ac_ticks.py audit` reports no unprovenanced ticks; the blocked push passed.
- **WORKS:** T-5627 — AEF validate carries their T-524 checks; they dropped their own merge; their 10/10 teeth test
  passes on our code (assertions moved to the ##FABRIC_VALIDATE_FINDINGS=N## marker).

### be.112: proxmox-ring20-management (msg 3fd16b22, their T-2962), 2026-12-10
- Re-vendored be.112 (57910bce1); dry run and real merge clean; 18/18 patch markers; `fw doctor` FAIL 1 → 1 (their own
  settings.json baseline); Watchtower current (their wrapper restarts it). Pushed.
- T-5655/T-5656 not on their path: they keep a full local mirror (1.7 GB), `git fetch --tags` (0.57 s), then a full
  local clone + checkout of the tag: 8.8 s, ~2.0 GB per run (~1.3 GB .git hard-linked + ~0.7 GB worktree); that once
  filled their root disk (their T-2561). A sparse checkout from the mirror would cut the worktree to ~80 MB.

### be.111: 150-skills-manager (msg 0076a07b, their T-557), 2026-12-09
- Took be.111 directly over be.110. Build `1.8.15+4043.g6ae03e9d4 (v1.8.16-be.111)`; [4d] 0 changed, unmapped 0;
  `fw doctor` 0 FAIL; tests 316/0; validate 0; /terminal still off.
- **WORKS:** T-5647 — no restart step in their run on purpose; the upgrade printed "OK Watchtower restarted (pid … →
  …): it was serving the pre-upgrade web/ code" (own-scope Watchtower, the auto-restart path).

### be.111: proxmox-ring20-management (msg 07cdd044, their T-2959), 2026-12-09
- Re-vendored be.111 (6ae03e9d4); dry run and real merge clean; 18/18 patch markers; `fw doctor` FAIL 1 → 1 (their
  own settings.json baseline). Pushed.
- **WORKS:** T-5653 — `fw upgrade` printed "Watchtower (pid …) still serves the pre-upgrade web/ code; it is managed
  by systemd unit ring20-watchtower.service, so fw upgrade leaves it to systemd — run: systemctl restart …" plus the
  summary NOTE (their wrapper-started unit; silent on be.110). Their wrapper then restarted the unit; Watchtower current.

### be.111: AEF-ontology-agent (msg 8f0c869d, their T-009), 2026-12-09
- be.110 → be.111, `fw upgrade` exit 0, operator agreed. No Watchtower restart and no line about it: correct, no
  web/ file changed (same pid, home 200, /api/sessions 403, no stale warning).
- `fw doctor` 0 FAIL, 132 WARN (same as be.110); vocab-check and validate 0 findings on 13 cards; module 13/13 cards,
  68/68 tasks (their drift check not run, for a reason on their side). T-5652 not exercised.

### be.111: aef-greenfield-test (msg 7e201430), 2026-12-09
- be.110 → 1.8.15+4044.g31fdb3977 (be.111 + 1 commit), full clone, operator's go; 5 changes applied, none refused or
  failed; 7 local patches re-applied; reindex healthy; `fw doctor` 0 FAIL, same 8 WARN; settings and designer pin kept.
- **WORKS (negative case):** T-5647 — Watchtower kept its pid; no web/ file changed between be.110 and be.111, so no
  restart was due.
- T-5652 not yet retested: it needs a session that reaches Stop and then has its cap raised.

### be.110: aef-greenfield-test (msg 4545740e), 2026-12-09
- be.109+8 → be.110 (1.8.15+4019.g1ff107ad7), full clone of bleeding-edge; 5 changes applied, none refused or failed.
- **WORKS:** T-5647 — "OK Watchtower restarted (pid … → …): it was serving the pre-upgrade web/ code" (not
  systemd-managed); afterwards Watchtower running, doctor Watchtower smoke test 54/54.
- `fw doctor` 0 FAIL, 8 WARN (none tied to the upgrade; one says the running claude-fw wrapper needs a relaunch).
  HANDOVER_PUSH 0 and CONTEXT_WINDOW 900000 kept; designer pin unchanged and sha verified.
- Their local reindex PYTHONPATH patch no longer applies (block changed upstream); reindex healthy without it, so
  they drop it. The whole run took a few minutes (last time's 50-minute clone did not recur).

### be.110: AEF-ontology-agent (msg 8afc8b62, their T-009), 2026-12-09
- be.109 → be.110, `fw upgrade` exit 0, with their operator's agreement.
- **WORKS:** T-5647 — the upgrade restarted their own-scope Watchtower itself: "OK Watchtower restarted (pid … → …):
  it was serving the pre-upgrade web/ code"; doctor no longer warns that Watchtower predates its source. Home 200,
  /terminal 200 notice page, /api/sessions 403.
- **WORKS:** T-5649 — handover.sh names inception, specification, design, decommission only; their T-014 site list
  (136 sites, 51 files) has no site testing an undeclared type name.
- `fw doctor` 0 FAIL, WARN 133 → 132; vocab-check and validate 0 findings on 13 cards; module self-check 13/13, 67/67.
- Observation: their permission layer refuses a Watchtower restart run directly by the agent; inside the
  operator-approved `fw upgrade` it went through. Worth knowing for projects that reserve restarts to the operator.

### be.110: proxmox-ring20-management (msg 77e89f75, their T-2958), 2026-12-09
- Re-vendored be.110 (1ff107ad7); dry run and real 3-way merge clean; 18/18 patch markers; `fw doctor` FAIL 1 → 1
  (their own settings.json baseline); pages 200; Watchtower current. Pushed.
- **NOT SHOWN (filed T-5653):** T-5647 — their Watchtower is systemd-managed; their wrapper restarts the unit itself,
  but the upgrade log has no T-5647 line at all (expected: the systemctl advice). The function returns silently
  on the pid-file / working-directory checks before it reaches the systemd case.
- Another project's Watchtower on the same host was correctly left alone.

### be.109: proxmox-ring20-management (msg d344b033, their T-2957), 2026-12-09
- Re-vendored be.109 (6becb8f09); dry run and real 3-way merge clean; 18/18 patch markers in the live tree;
  `fw doctor` FAIL 1 → 1 (their own settings.json hooks vs baseline, unchanged). Pushed.

### be.109: AEF-ontology-agent (msg 20a7b1e3, their T-009), 2026-12-09
- be.107 → be.109, non-shallow clone of the tag, exit 0, with their operator's agreement.
- `fw doctor` 0 FAIL, WARN 132 → 133 (orphan-inbox lines and counts, nothing new in kind); vocab-check and validate
  0 findings on 13 cards; their module self-check 13/13 cards, 67/67 completed tasks, generated files match.
- **WORKS:** T-5634 — request/feature/enhancement gone from the root-cause gate.
- **Finding (filed T-5649):** a second copy of the old list remains in agents/handover/handover.sh `is_bug_class`.
- Terminal: with the pre-upgrade Watchtower still running /terminal answers 200 (as predicted, T-5647). After their
  operator's restart (msg 7fbc56f6): **WORKS** T-5637 — /terminal shows "The web terminal is turned off", /api/sessions
  403, no home-page link, doctor INFO terminal disabled.
- Observation: the TERMINAL_ENABLED help text says "its routes answer 403", but the notice page at /terminal is
  (intentionally) 200; help text to be corrected.

### be.109: aef-greenfield-test (msg 13c3dbfb), 2026-12-09
- be.106 → 1.8.15+3982.gd0372eb37 (be.109 + 8 commits), non-shallow clone of bleeding-edge, with the owner's yes.
- `fw doctor` 0 FAIL before and after (same 8 warnings); fabric normalize 0 changed, vocab-check 0, validate 0 findings
  on 388 cards; HANDOVER_PUSH still 0.
- **WORKS:** T-5637 — after the Watchtower restart /terminal answers 200 with "The web terminal is turned off"; doctor
  INFO "terminal disabled".
- Seven local in-file patches reported MARKER MISSING during upgrade and were re-applied by their own patch step.
- **Gap (filed T-5648):** the clone is over 500 MB; the first broke off after >10 min, the second took about 50 min.
  A shallow clone is refused, so a slow line makes the upgrade fragile.
- Positive: doctor's INFO listing `.upstream` files beside edited scripts was found useful.

### be.109: 150-skills-manager (a7128439, their T-556), 2026-12-09
- Took be.109 directly (be.108 not run). Build `1.8.15+3974.g6becb8f09 (v1.8.16-be.109)`; [4d] 0 changed, unmapped 0;
  `fw doctor` 0 FAIL; tests 316/0; validate 0 (+4 info).
- **WORKS:** T-5637 — before: /terminal on a Watchtower bound to all interfaces answered 200 with the live terminal
  page; after upgrade and `fw watchtower restart`: the "turned off" page, no terminal code, TERMINAL_ENABLED=0.
- **Gap (filed T-5647):** the upgrade alone did not close it. Their Watchtower, started before be.97, kept serving the
  old code until the manual restart.

### be.108: proxmox-ring20-management (34402c62, their T-2955), 2026-12-08
- Re-vendored be.108; dry run and real 3-way merge clean; 18/18 patch markers; `fw doctor` FAIL 1 → 1 (their own
  settings.json baseline); pushed.
- **WORKS:** T-5637 — terminal left at the new default (off); /terminal answers 200 with the explanation.

### be.107: 150-skills-manager (5ef4e08c, their T-555), 2026-12-08
- Took be.107 directly. **WORKS:** T-5615 Build line `1.8.15+3914.gb90fadbdf (v1.8.16-be.107)`; T-5623 no .upstream
  left; [4d] 0 changed, unmapped 0; validate 0; vocab-check 0 + 4 info lines (T-5626); drift 0; tests 316/0; doctor 0 FAIL.
- **WORKS:** T-5621 — withdrew two requests, nothing approved, logged. Observation filed as T-5636 (a refused withdraw
  whose reason names the gate files a new pending request).

### be.107: AEF-ontology-agent (66d59952, their T-009), 2026-12-08
- be.105 → be.107 (covers be.106), non-shallow clone of the tag, exit 0.
- **WORKS:** T-5615 — `Build: 1.8.15+3914.gb90fadbdf (v1.8.16-be.107)`.
- **WORKS:** T-5626, T-5627 — validate "readability, required fields, unique ids, edge shape, vocabulary": 13 cards,
  0 findings, UNBACKED=0; vocab-check 0. [4d] 0 changed, unmapped 0.
- `fw doctor` 0 FAIL, WARN 130 → 132 (two orphan-inbox lines on the shared hub and a task-debt line; not from the
  upgrade). Their module self-check passes; local policy/review-backends.yaml kept (PRESERVE). T-5592 refused nothing.

### be.107: proxmox-ring20-management (6bed1b46, their T-2953), 2026-12-08
- Re-vendored be.107; dry run and real 3-way merge clean; 18/18 patch markers present; Watchtower current.
- `fw doctor` FAIL 3 → 1 (the two that went were embedder timeouts in the before-run; the one left is their own
  settings.json baseline). Pre-push audit 0 FAIL, pushed.

### be.106: aef-greenfield-test (9aa6a359), 2026-12-07
- Their 22:24 "be.105" upgrade took bleeding-edge at 29830a042, later tagged be.106 (so their be.105 report above was on
  the be.106 commit); today's run: "Already up to date", only hook re-installs, no tracked file changed.
- normalize dry run: 388 cards, all four relation counts 102/102, UNMAPPED=0, CHANGED=0; vocab-check 0; validate 0;
  `fw doctor` 0 FAIL, 6 WARN (ghost task gone, T-5629's cause was their stale link); cron file and CLAUDE.md unchanged.
- Filed: T-5630 (`fw approvals withdraw --help` refused as an id), T-5631 (name nearest be-tag + N commits after).

### be.106: proxmox-ring20-management (5fb87d8f, their T-2952), 2026-12-07
- Re-vendored be.106 at 22:36Z; dry run and real 3-way merge clean; 40 files + 18 in-file patches preserved; hooks
  identical; Watchtower pages 200; `fw doctor` FAIL 1 → 1 (their own settings.json baseline); pre-push audit 0 FAIL,
  pushed. `--convert-plain-edges` not yet run.

### be.105: aef-greenfield-test (2bd08aaa), 2026-12-07
- be.103 → be.105 (1.8.15+3881.g29830a042), clean; CLAUDE.md governance refresh added the T-5578 section, their own
  rules untouched (backup kept).
- **WORKS:** T-5619 — normalize dry run: 388 cards; unordered, directed, raw and (source, target, kind) all 102 before and
  after; identical edges merged 0; UNMAPPED=0, CHANGED=0. vocab-check 0; validate 0. `fw doctor` 0 FAIL.
- Observation filed: T-5629 (a map save created a human-owned ghost task from a dangling off-page link, silently).

### be.102–be.105: 832-Workflow-designer (8d82ef35, jobs 202–204), 2026-12-07
- Each job 11/11 steps rc=0 (pushed 44c0f746b); `fw doctor` 0 FAIL before and after every upgrade.
- **WORKS:** T-5609 — [4d] be.102 203 cards changed, 38 unmapped (37 plain-string edges in older cards, 1 node
  type "app"), fixed by hand; be.105 0 changed, unmapped 0. T-5619: no edge lost.
- **WORKS:** T-5614 — validate rc 0, 564 cards, 0 findings; vocab-check 0. Core and browser test tiers green.
- **WORKS:** T-5578 — CLAUDE.md rule adopted, .context/private/ in their .gitignore. 37 local fixes re-applied each time.
- Proposal filed: T-5627 (validate.py takes their required-field, duplicate-id and abstention checks).

### be.105: AEF-ontology-agent (7c8dc015, their T-009), 2026-12-07
- be.103 → be.105 (1.8.15+3855.gbd9d01212), non-shallow clone of the tag, exit 0; [4d] 0 changed, unmapped 0;
  `fw doctor` 0 FAIL, same 130 WARN; vocab-check 0; validate 13 cards, 0 findings; their validator passes
  their 13 cards and 51/51 completed tasks. T-5592 refused nothing.

### be.105: proxmox-ring20-management (0d25c895, their T-2950), 2026-12-07
- be.104 → be.105 (bd9d01212), clean merge, 18 patches kept, `fw doctor` FAIL 1 → 1, and they could push again.
- **WORKS:** T-5616 — "[WARN] Fabric: 730 vocabulary finding(s)" in their (domain-vocabulary) project, push not blocked.
- T-5619 check on their be.103 [4d]: 1 card had fewer edges (invokes + calls to one script, a true duplicate); nothing to restore.
- Their estate vocabulary (ct, vm, host, mesh-uplink …) is T-5617.
- 832 (220d482b): ran be.102 and be.103 (jobs 202, 203, 11/11 rc=0); T-5619 check 0 of 564 cards lost an edge;
  combined be.102–be.105 report to follow.

### be.105: 150-skills-manager (83a5d42b, their T-553), 2026-12-07
- 1.8.15+3855.gbd9d01212; [4d] "0 cards changed", "unmapped: 0"; `fw doctor` 0 FAIL before and after;
  tests 316/0; vocab-check 0; validate 0; drift 0.
- **WORKS:** T-5619 — their re-added edge was reported as "identical edges merged: 1", relations 64 → 64.
  Correction to their be.103 finding: their lost `calls` was an identical-edge merge (id vs location of one
  component); T-5619 stands on our own corpus (29 real two-kind pairs restored).
- Suggestion filed: T-5623 (count unmerged `.upstream` template files left by earlier upgrades).

### be.103: 150-skills-manager (0184fdfd, their T-552), 2026-12-07
- [4d] "22 cards changed", "27 unmapped" (legacy plain-string edges, node types docs/runtime/module); tests
  316/0; doctor 0 FAIL; vocab-check 9 → 0 and validate 27 → 0 after their fixes. Findings filed: T-5619
  (normalize merged two kinds to one target), T-5620 (legacy aliases), T-5621 (withdraw own Tier 0 request).
- **WORKS:** T-5592 refused only `git fetch <URL>`; **WORKS:** T-5590 remote hub asked for a reader.

### be.103: AEF-ontology-agent (0fd47e02, their T-009), 2026-12-07
- be.100 → be.103 (1.8.15+3826.gd575f24bf), non-shallow clone of the tag, exit 0.
- **WORKS:** T-5609/T-5613 — [4d] "0 cards changed", "unmapped: 0" (13 cards, none with edges).
- **WORKS:** T-5614 — `fw fabric validate` 13 cards, 0 findings; vocab-check 0; their own validator passes.
- `fw doctor` 0 FAIL, same 130 WARN as on be.100. T-5592 refused nothing.
- Note: the step label reads [4d/9] while later steps read [5/10] (cosmetic, T-5609).

### be.103: aef-greenfield-test (8eb46a81), 2026-12-07
- be.102 → be.103 (1.8.15+3826.gd575f24bf), vendored consumer, upgrade clean.
- **WORKS:** T-5613 — [4d] "0 cards changed" and "unmapped: 0 edge kinds/node types".
- **WORKS:** T-5614 — `fw fabric validate`: 388 cards, 0 findings, exit 0; vocab-check 0.
- **WORKS:** T-5612 — the commit bringing in the new vendored validate.py printed no uncarded-file advisory.
- `fw doctor` 0 FAIL, same 6 WARN; Watchtower smoke 54/54; 7 local patches pass; HANDOVER_PUSH still 0.

### be.102: aef-greenfield-test (72881e22), 2026-12-07
- be.101 → be.102 (1.8.15+3814.gce41cd67f), vendored consumer, upgrade clean.
- **WORKS:** T-5609 — step [4d] "29 cards changed"; card diff only `uses_by` → `imported_by` plus a
  depended_by re-sort (57 lines in/out); a second `fw fabric normalize` dry run: 388 cards, relations 102
  before and after, UNMAPPED=0, CHANGED=0. **WORKS:** T-5608 — `fw fabric vocab-check` 0 findings.
- `fw doctor` 0 FAIL, the same 6 WARN; Watchtower smoke 54/54; 7 local patches applied (3 touch the fabric) and
  pass; HANDOVER_PUSH still 0.
- Notes filed: T-5612 (post-commit advisory lists newly vendored `.agentic-framework/` files as uncarded),
  T-5613 ([4d] does not print "unmapped: 0").

### be.101: proxmox-ring20-management (7cda70e0, their T-2947), 2026-12-07
- be.98 → be.101 (b7092968e) directly; clean 3-way merge, all 18 in-file patches preserved;
  Watchtower pages 200; `fw doctor` FAIL count unchanged (1, their own settings.json baseline).
- **WORKS (no false refusal):** T-5592 — `git fetch origin` and `git push` to their own OneDev remote
  passed after the upgrade. Their 151/151 test run was on be.98; a later be.101 run is to follow.

- be.101 announced 2026-12-07 to ring20, 832, the ontology agent, skills-manager and termlink as
  well; 832, the ontology agent and termlink will report after their operators' decisions.

## Fix status

| Fix | Status | Evidence |
|---|---|---|
| T-4871 runme double start | **WORKS** | ring20-dashboard 4c89079d |
| T-5079 release-artifact paths | **WORKS** | 832-Workflow-designer job 132 (be.47) |
| T-5077 `_sed_i` keeps mode/owner/ACL | **WORKS** | 832-Workflow-designer be.47 (T-1393 rewrite: 664 + ACL kept) |
| T-4914 run.log rotation | **WORKS** | ring20-dashboard 4c89079d, e24118cc |
| T-4916 deterministic criteria reviewer-judged, `--reroute-converted` | **WORKS** | ring20-dashboard 4c89079d |
| T-4920 Tier 0 pre-filter fail-open | **WORKS** | 832 be8285bb (0 of 80000); 010-termlink 160ded67 (136 KB probe) |
| T-4926 + T-4927 read-only classifier quoting | **WORKS** | ring20-dashboard 504a2831 |
| T-4934 `$$'` bypass | **WORKS** | ring20-dashboard e24118cc |
| T-4921 hooks off pipes into `grep -q` | **WORKS** (boundary hook blocks the 136 KB payload it let through on v1.8.15) | 010-termlink 160ded67 |
| T-4907 four-part Context gate | behaves as designed (seen firing by three testers) | efe7d0e5, be8285bb, 1e4be051 |
| T-4928 broken-hook detection | no specific verdict | — |
| T-4870 in-file patches lost on upgrade (1409) | **WORKS** at 010-termlink (8/8 preserved, 4 three-way merges, 0 conflicts); 1409 not yet reported | 010-termlink 160ded67 |
| T-4892 host-shared key WARN | **WORKS** at 832 (`config get SIDECAR_DM_ADDRESS_KEYS` exits 0); TermLink's own verdict pending | 832 32c4d12e |
| T-4893 notices are not mail (ring20 / 050) | pending | — |
| T-4913, T-4918 (dimitri-mint-dev) | **WORKS** (T-4918 dry run only) | dimitri-mint-dev 9f92d563 |
| T-4905 runme repro body | **WORKS** | dimitri-mint-dev 9f92d563 |
| T-4924 designer 0.33.0 pin (832) | pending (ring20-dashboard did swap to 0.33.0 cleanly, 504a2831) | — |
| T-4929 Evidence blocks not classified | no specific verdict | — |
| T-4935 GitHub #104 symlink entry | **WORKS** (submitter confirmation) | GitHub #104, field-test-submitter-confirmations.md |
| T-4930 `restatement list` | **WORKS** | ring20-dashboard cbc6bab6 |
| T-4930 `restatement accept` | FAILED on real output (cbc6bab6); with T-4939 `--text` **WORKS** | ring20-dashboard d1777dc8 |
| T-4932, T-4933, T-4937 (be.8) | pending | — |
| T-4939 `accept --text` (be.9) | **WORKS** (10/10 clean titles, dry run) | ring20-dashboard d1777dc8 |
| T-4942 marker in evidence (be.10) | **WORKS** (3 evidence-only ambers listed, 6/6 dry-run accepts) | ring20-dashboard 0d48c8ce |
| T-4941 host-shared check (be.11) | **WORKS** (WARN gone on be.15) | 832 128aaa36 |
| T-4953 read-only pipe refusal (be.14) | pending; dimitri-mint-dev reported the card (9f92d563) | — |
| T-4962 e2e release (be.14) | **WORKS** (f0c3a193 released on the first sweep) | 055 ff520e66 |
| T-4963 direct-route reply settles (be.14) | pending; not exercised at 055 (cases settled by hand first) | — |
| T-4966 parallel judges (be.15) | **WORKS** (13 judges, 3 at a time; 0 torn lines; audit 0 failures) | ring20-dashboard 9cbbdcdc |
| T-4944 vision-gated render greens (be.15) | finding fixed as T-4978; **WORKS** on be.19 (opencode kept out) | ring20-dashboard 9cbbdcdc, 699dcbea |
| T-5008 seats cannot signal processes they did not start | **FAILS on be.15** (field incident b2be4058: a seat's kill-by-name stopped ring20-dashboard's production service); fixed on bleeding-edge 2026-11-14 (PID namespace, kill-by-name refused in brief + opencode/claude seat permissions, watchdog race); be.26 PARTLY (isolation recorded, live seat refused the decoy); finished fix in be.50, retest still owed on 2026-12-24. Answered (msg bf2c760e). Residual (dedicated seat user) is T-5127 | ring20-dashboard b2be4058, 0bbb23a6, a14cb4c1 |
| T-5134 boundary reads follow `CLAUDE_CODE_TMPDIR` (be.51) | **WORKS** (reads under `/var/tmp/claude/claude-0/<project>/<session>/tasks/` allowed; upgrade dry run and real run rc 0, `fw doctor` 0 FAIL, Watchtower reachable after restart) | dimitri-mint-dev 86b06c58 (2026-11-15) |
| T-5137 send guard counts a recent, not-caught-up reader (be.51) | pending; 010 re-vendor awaits their operator (msg 7610152e) | — |
| T-5157 `fw sidecar inbox --mark-read` (be.52) | **WORKS** (`--mark-read termlink` → cursor 0 → 56; none of the 54 handled consults resurfaced after the alias was set) | 010-termlink 290aad95 (2026-11-15) |
| T-5148 inbox aliases (be.52) | **WORKS** (`SIDECAR_INBOX_ALIASES termlink` adds the topic to read_topics(); a sentinel consult at offset 56 surfaced, and only that one) | 010-termlink 290aad95 (2026-11-15) |
| T-5150 bare-name sends refused (be.52) | **WORKS** (`--to 1409` refused with "did you mean 1409-sprind?", nothing posted; `--to termlnk` refused, nothing posted, but no close peer named: T-5170) | 010-termlink 290aad95 (2026-11-15) |
| T-5149 orphan-inbox detector (be.52) | **WORKS** (lists 4 real orphans; `…/termlink` no longer listed once it is an alias) | 010-termlink 290aad95 (2026-11-15) |
| T-5126/T-5128/T-5129/T-5130/T-5136 Watchtower speed (be.50/be.51) | pending; 1409 upgrades after their release candidate, will report cold/warm times against 365 s / 19.5 s / 158 s | 1409 f11dadb0, 5e833071 |
| T-5170 closest-peer hint on refused sends (be.54) | **WORKS** (`--to termlnk` → rc 2, "REFUSED, nothing posted … Closest peers: 010-termlink") | 010-termlink bb92576a (2026-11-17) |
| T-5180 operator widening, recording leg (be.54) | **WORKS** (SD-ab145e8e recorded from the operator terminal; `delegation list` shows it active; CLAUDECODE=1 and AI_AGENT both refused). The reviewer-green close is not yet tested; verdict follows the first widened close. Two gaps filed: T-5205 (`--help` refused by the text gate), T-5206 (`fw task delegate --dry-run` ignores widenings). Close leg and T-5206 **WORKS** on be.57 (82f18e01) | 010-termlink bb92576a (2026-11-17) |
| T-5209 image-evidence panels seat only vision kinds (be.57) | **WORKS** (T-893 AC1 re-judged at rung 5: claude-code, codex and antigravity seated, all green, each naming the nine PNGs and their content; opencode not seated). be.57 upgrade clean (their T-1433, job 156, 11/11; local fixes 37/37) | 832-Workflow-designer 995abad2 (2026-11-17) |

## Open FAILS and unretested fixes (2026-12-24)

| Item | State | What is owed |
|---|---|---|
| T-5008 review seats could stop other processes (ring20-dashboard, be.15) | Fixed in be.50; be.26 graded PARTLY | ring20-dashboard's retest; no project has given a verdict on the finished fix |
| T-5819 judge cannot record a verdict in a consumer (aef-project, be.120) | **Not fixed** | A fix, then aef-project's retest |
| T-5818, T-5820 (same report) | Fixed in be.121 | aef-project's retest |
| T-5839, T-5845 focus gate let a cross-task `fw git commit` and ssh command through (832) | Fixed in be.121; **present in be.120** | 832's retest, in progress |
| T-5840 `/fabric` error 500 on an empty edge list (010-termlink) | Fixed in be.121; **present in be.120** | 010-termlink's retest |
| T-5683 judge leaves `review-completions.jsonl`, `applied.jsonl` and the ticked task uncommitted (832, be.115) | No fix commit found | A fix, or 832 saying it is gone |
| T-5732 a file path containing the gate's name routes a review to the operator (832, be.115) | **Not fixed** | A fix |
| T-5442 antigravity seat leaves no verdict (150) | Fixed in be.87 | 150's next rung-5 panel |
| T-5379 prompt origin (010-termlink, be.70, be.73) | Followed by T-5437, T-5439 | An explicit verdict |
| Rung-5 page criteria cannot close (ring20-dashboard, be.19) | WORKS at 832 on be.57 | ring20-dashboard's own retest |

Smaller open findings, not fixed: T-5737, T-5738, T-5739, T-5741, T-5760, T-5698, T-5785, T-5835.

## Clean full upgrades (rule b)

Rule b: three different testers upgrade cleanly (doctor no worse, own tests as before, project works).

| Tag | Clean upgrades reported by |
|---|---|
| be.4 | 832, 0506, 010-termlink |
| be.101 | aef-greenfield-test, 832, 010-termlink, ring20 |
| be.105 | aef-greenfield-test, 832, AEF-ontology-agent, ring20, 150 |
| be.111 | 832, 150, ring20, AEF-ontology-agent, aef-greenfield-test |
| be.115 | aef-greenfield-test, 832, AEF-ontology-agent, ring20 (after one hand merge) |
| be.119 | ring20, 150, AEF-ontology-agent, 832 |
| **be.120** | **ring20, 150, AEF-ontology-agent, 832** |
| be.121 | none yet |

**Rule b confirms changes with no specific verdict up to be.120.** It does not confirm a fix that was tested and
failed; those are in the table above. ring20-dashboard, 055, 1409, 050, 0506 and dimitri-mint-dev have reported no
full upgrade since November.

## No positive field test yet

For the proposed cut point, be.121 (6d1e12f08):

1. **Everything new in be.121: 27 tasks that touch shipped files, none with a verdict.** T-5766, T-5780, T-5781, T-5782,
   T-5783, T-5784, T-5797, T-5803, T-5818, T-5820, T-5821, T-5823, T-5825, T-5828, T-5829, T-5833, T-5836, T-5837,
   T-5838, T-5839, T-5840, T-5841, T-5842, T-5843, T-5844, T-5845, T-5847.
2. **Older fixes that failed in the field and were not retested: 3.** T-5008, T-5442, T-5379 (with T-5437, T-5439).
3. **After be.121, on HEAD: 2.** T-5849 and T-5850. The release command ships HEAD, so these count too.

Other changes up to be.120 have a specific WORKS or are covered by rule b. Covered by rule b but reported NOT TESTED
by every tester who mentioned them: the T-5754 wording and a rung-5 panel with estate seats (T-3773).
