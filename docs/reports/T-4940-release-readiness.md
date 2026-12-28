# T-4940: is v1.8.16 ready for master?

Prepared 2026-12-24 for the operator. Nothing was released, tagged or pushed.

## Recommendation: not yet

**Release v1.8.16 from a new tag, be.122, after three things:**

1. A stable Workflow Designer from 832 is pinned. Without it the release command refuses, and there is no bypass.
2. Three testers report a clean upgrade to be.122, including 832's verdict on T-5839 and T-5845.
3. The full test suite is compared with v1.8.15 and shows no new failure.

## Proposed cut point

**The content of `v1.8.16-be.121` (6d1e12f08), re-tagged as be.122 with a stable designer.**

| Candidate | Field evidence | Why not release it as it is |
|---|---|---|
| be.120 (55dae58c7) | Four clean upgrades: ring20, 150, AEF-ontology-agent, 832 | Contains three defects testers reported (T-5839, T-5845, T-5840). Pins designer 0.55.0-be.2 |
| **be.121 (6d1e12f08)** | None yet. 832 is upgrading now. The throwaway run passed | Fixes those three defects. Pins designer 0.55.0-be.4 |
| HEAD | None | be.121 plus T-5849 and T-5850. Pins designer 0.55.0-be.4 |

Every tag since be.98 pins a pre-release designer, so **no recent tag can be released unchanged**.

The release command works on HEAD only; it cannot be pointed at a tag. So the release must happen while HEAD is the
tested tag. Commits made after be.122 would be released too, untested.

## What the release contains

- 4,891 commits since v1.8.15, up to be.121. About 530 tasks changed files that projects receive.
- **Security:** closed several ways around the gates; outside data transfer and GitHub writes need your approval.
- **Upgrades:** local edits survive, the download is about 100 MB, and Watchtower restarts itself.
- **AI review:** isolated seats, real screenshots, checked votes.
- **Agent messages:** mail reaches the main session and wakes it when idle.
- **Watchtower:** faster pages, readable colours, listens on this machine only by default.

Consumer text: `docs/releases/v1.8.16-notes.md` (draft).

## Open failures

**Not fixed. Fix them, or say yes to releasing with them:**

| Item | Effect | Reported by |
|---|---|---|
| T-5819 | `fw reviewer judge` never saves a result in some projects | aef-project, be.120 |
| T-5683 (part) | The judge leaves ledger files and the task file uncommitted | 832, be.115 |
| T-5732 | A file path can send a review to you by mistake | 832, be.115 |

All three are listed as known issues in the notes. I would fix T-5819 first: it stops AI review completely where it occurs.

**Fixed, but the tester has not confirmed:**

| Item | Fixed in | Who can confirm |
|---|---|---|
| T-5839, T-5845 wrong-task check bypassed | be.121 | 832 (running now) |
| T-5840 `/fabric` page error | be.121 | 010-termlink (not scheduled) |
| T-5818, T-5820 judge failures | be.121 | aef-project |
| T-5008 review seat stopped a production service | be.50 | ring20-dashboard, silent since 2026-11-16 |
| T-5442 one review seat gives no verdict | be.87 | 150 |
| T-5379 origin of automatic prompts | be.70 to be.74 | 010-termlink |
| Rung-5 page checks could not close | be.57 | ring20-dashboard (works at 832) |

A fix that failed in the field needs its own new report; clean upgrades do not cover it. T-5008 is the serious one. If
ring20-dashboard stays silent, ask another project to run the test, or accept it explicitly.

## Fixes without a positive field test

- **27 tasks new in be.121**, listed in the field record. Three clean upgrades to be.122 cover those that have not failed
  before.
- **2 tasks after be.121:** T-5849 and T-5850.
- **3 older fixes:** T-5008, T-5442 and T-5379.
- Everything else up to be.120 has its own WORKS or is covered by the four clean upgrades.

## Release gates

| Gate | State |
|---|---|
| Field record complete | Yes, `docs/reports/field-test-v1.8.16-results.md` |
| Designer pin stable | **No**, 0.55.0-be.4. The last stable pin was 0.54.0 |
| Throwaway run | be.121 passed on the third run; the first two failed on the test setup (T-5850). be.122 needs its own |
| Full suite compared with v1.8.15 | **Not done** |
| Nightly fast tests, 2026-12-24 | 0 failures in 8,905 tests; 10 test files timed out and have no result |
| Release notes | Draft committed; final wording after the tag |
| Release decision | None recorded, and none was made here |

## Dry run

`bin/fw release tag-and-release --dry-run`, 2026-12-24, exit code 0. The exit code does not mean "ready": a dry run
only prints what a real run would refuse. Key lines:

```
No valid release decision for v1.8.16: no release decision is recorded for v1.8.16 (an unattended run would refuse)
Designer pin names a be cut: 0.55.0-be.4 (HEAD), 0.55.0-be.4 (worktree) (a real run would refuse; re-pin to a stable designer release)
Release notes: docs/releases/v1.8.16-notes.md
Remote 'origin/master' is an ancestor of HEAD — fast-forward available.
would tag v1.8.16 (4905 commits since v1.8.15, bump=patch)
would reconcile VERSION 1.8.15 → 1.8.16 (tag-as-canonical, T-3242)
would fast-forward master by 4905 commit(s) to v1.8.16
would push bleeding-edge in the same atomic push (T-3848)
release v1.8.16: 0 posted, 0 closed, 2 held, 0 failed (dry-run: nothing posted or closed)
```

A real run would also close ten GitHub issues: #98, #102, #103 and #107 to #113. #104 is already logged. #106 and #68
stay open because their tasks are.

## Next steps

1. Ask 832 for a stable designer release.
2. Decide on T-5819, T-5683 and T-5732: fix first, or release with them as known issues.
3. Wait for 832's be.121 result. Then pin the designer, tag be.122 and run the throwaway test.
4. Collect three clean upgrades to be.122, and run the full suite against v1.8.15.
5. Release while HEAD is still be.122.

## Update 2026-12-24 evening (operator rulings)

- Operator, on cutting toward master: "1 yes, 2 wait for T-5879 round 2". (1) 832 asked to cut stable Workflow Designer 0.55.0 now; all field evidence it asked for holds (AEF T-5857, T-5865, T-5880). (2) be.122 waits until T-5879 round 2 is built and reviewed (its round-1 producer-check exemption had review findings).
- Fixed since this report (closed, in no be-tag yet): T-5852 (completion row and verdict apply committed), T-5732 (risk keywords in document paths), T-5856 (pinned designer files reach upgrades from sparse clones; print-includes never prints a short list), T-5855 (project-declared trusted read-only scripts), T-5881 (designer dry run of an unpinned tag). Also after be.121: T-5846 (verdict status) and T-5849, besides T-5850.
- Still open before be.122: T-5854 round 4 + review, then the final T-5819 review; T-5879 round 2 + review.
- Dry run 2026-12-24: only the designer pin refuses a real run (no recorded decision yet; notes present).

## 2026-12-27 — be.122 cut; path to v1.8.16

- be.122 tagged 2026-12-27 (8ca6dbf37; GitHub and OneDev; no throwaway run needed). Notice sent to 832, 010-termlink, AEF-ontology-agent, 150-skills-manager, proxmox-ring20-management.
- First field report (proxmox-ring20-management, msg c1012716): clean upgrade, T-5948 PASS, T-5962 PASS, unit suite 1506 green; **regression**: pre-push audit FAILs 23 honest October review rows as "introduced by producer" (be.122's narrower records-only rule). Filed T-5972, priority now; blocks the release.
- Designer: HEAD now pins 0.56.0-be.2 (T-5911), a pre-release; the release refuses it. Operator, 2026-12-27, choosing between asking 832 for a stable 0.56.0 and pinning 0.55.0 again: "1" (ask 832 for stable 0.56.0). Asked 832 the same day.
- Path: T-5972 fixed → stable 0.56.0 pinned → be.123 field-tested → notes updated (the draft describes be.121) → dry run and full-suite comparison against v1.8.15 → release (T-4146 rule: release without asking when every fix has a positive field test and the gates are green; otherwise the operator's yes/no).
- be.122 field reports so far: proxmox-ring20-management — upgrade clean, T-5948 PASS, T-5962 PASS, unit 1506 green, regression T-5972 (being fixed). 150-skills-manager (msg fad0116e) — WORKS: clean upgrade, T-5962 PASS (registry and installed crontab byte-identical, 13 jobs), T-5958 PASS (bare mark-seen refuses; named id cleared exactly one), doctor 9→7 warnings 0 failures, own suite 562 passed 0 failed, pre-push 58/5/0; finding: the notice's sparse-checkout line is refused by the boundary hook (T-5974, --stdin form). AEF-ontology-agent (msg fd4d7a76) — WORKS: upgrade exit 0 (version_tag v1.8.16-be.122), doctor exit 0 with 0 failures, fabric normalize reordered depended_by on 6 cards only, own 34 test scripts 34/34, agreement test 196/196, ontology check 11 PASS; T-5846 live (verdict status, task delegate --dry-run --json and operator pending --json match their fixtures; their T-192 closed); T-5958 PASS (bare mark-seen refuses; held-unsurfaced --withheld listed the 11 hidden messages; 11 named mark-seen calls cleared them); same sparse-checkout friction as skills-manager (fixed by T-5974). 010-termlink (msg 9e95c4a2) — upgrade be.101→be.122 clean (one local conflict in web/blueprints/__init__.py, both kept), doctor rc 0, T-5952 PASS (fw project id and session registration carry the same pid); T-5951, T-5908, T-5910 to follow; two bugs: vocabulary lint crashes on an untyped depended_by entry and blocks their push (T-5977), and the upgrade's fabric normalize garbles untyped edges (T-5978); both block the release. 832 after its own steps.

## 2026-12-27 — be.123 cut; ring20's remaining blocker

- be.123 (tagged at f963949dc; 0af2847b6 plus two cron sweeps) carries: T-5972 (REVIEW_RECORD_FILES), T-5974 (--stdin sparse recipe in the notice), T-5976 (test fix), T-5977 and T-5978 (fabric lint and normalize on untyped edges, 010), T-5980 (designer re-pinned to stable 0.56.0, 832 tag designer-v0.56.0, hashes read back at the tag), T-5981 (warn when review ledgers name a backend the registry no longer has, 010), plus T-5970.
- 832's 0.56.0 release notes: four designer changes since be.2 shipped without a field test (their operator's decision). Under T-4146 this release may need the operator's explicit yes rather than field evidence alone.
- ring20: three T-764 rows (2026-10-01) FAIL as reviewer-is-producer; the judge's own verdict commit rewrote only its own evidence files. No completed fix covers it, so no acknowledgement. Operator, 2026-12-27, choosing among narrowing the rule, an operator disposition for historic rows, or no change, and between cutting be.123 now or holding it: "narrow the rule, and cut be.123 now". Filed T-5982 (two-vendor review before it ships, be.124). ring20's push stays blocked until then.
- be.123 field report, proxmox-ring20-management (msg 1ba6e323): WORKS. Upgrade clean (dry run and real), their 36 local patches kept, doctor FAIL 0 -> 0, Watchtower pages 200, version f963949dc. T-5972 WORKS: REVIEW_RECORD_FILES committed, ledger audit FAIL 23 -> 3; the three left are the T-764 rows for T-5982 (be.124), so their push stays blocked one more tag. T-5980 WORKS (designer 0.56.0, sha matches pin). One doctor WARN, the known /fleet smoke timeout (T-5835), not new.
- be.123 field report, 150-skills-manager (msg 07323537): WORKS. T-5974 PASS (the --stdin patterns passed their boundary hook). Upgrade clean (dry run first, operator-run, exit 0). Cron registry and crontab byte-identical, 13 jobs. T-5981: no WARN; doctor lists 4 estate backends. Doctor unchanged (7 warnings, 0 failures). Own suite 562 passed, 0 failed; pre-push 58/5/0. Finding: `fw designer status` reads NOT SYNCED in a consumer that never installed the designer, though the vendored copy matches the pin (wording; filed T-5983, horizon next, not a release blocker).
- be.123 field report, AEF-ontology-agent (msg fcc74d56): WORKS. T-5974 PASS (--stdin list worked first time). Dry run clean (3 changes), operator-run upgrade exit 0, settings.json unchanged. T-5980 PASS (designer 0.56.0, sha matches pin). Doctor exit 0, 0 failures; one new WARN from T-5962, "Cron registry schedules no framework audits", which is correct for their registry (they will ask their operator about adding one). Own tests: agreement 196/196, ontology check 11 PASS, 34/34 scripts, fabric drift 0. ring20's point 5 (patches flagged) was their own script, fixed on their side; nothing to file.
- be.122 field report, 832-Workflow-designer (msg ecb9e4f2): upgrade WORKS (sparse clone, 36 local fixes re-applied cleanly, ESTATE ring20 and 7 backends unchanged); doctor no worse (0 FAIL; WARN 173 -> 174, expected restart notices); own tests green both tiers. T-5856 WORKS, T-5958 WORKS (it broke one of their callers that passed --mark-seen bare; fixed on their side). T-5952 not confirmed (no session registered since). FAILS: pre-push refuses their row V-20261006-02031950 (T-600), reviewer is producer, the judge authored the commit that added its own verdict row (cd0048a7e, 2026-10-06). Not one of ring20's three; whether T-5982 covers it depends on that commit's files (asked).
- be.123 field report, 832-Workflow-designer (msg 8cf4df5c): WORKS. Sparse clone with /policy/designer-pin.yaml in phase 1 (per the notice), upgrade clean, 36 local fixes re-applied cleanly, settings and backends unchanged; doctor no worse (0 FAIL; WARN 175 -> 174); own tests green both tiers, pushed. T-5980 WORKS (0.56.0, sha matches pin). T-5981 no finding (no missing backend). T-5972, T-5974, T-5977/78 not exercised. Note from be.122: the upgrade's settings.json change sat uncommitted because their job commits only .agentic-framework/; the upgrade already prints that file in its closing commit list (T-4692/T-4697).
- be.123 tally: WORKS from proxmox-ring20-management, 150-skills-manager, AEF-ontology-agent, 832-Workflow-designer; 010-termlink pending. New field items filed: T-5983, T-5985 (fixed), T-5986, T-5987, T-5988, T-5989, T-5991..T-5994.
- be.123 field report, 010-termlink (msg e64e3024): WORKS. Upgrade clean, preserved files byte-identical, pushed (pre-push passed). T-5977 WORKS (lint runs, 279 findings, WARN, no crash). T-5978 WORKS (untyped entries and _by kinds only moved, text identical). T-5981 not exercised (estate ring20 restored first). One doctor FAIL after the upgrade, vector index lag from the upgrade's own churn, cleared by fw index reindex: filed T-5995. T-5951 still to check.
- **be.123: all five testers WORKS** (ring20, skills-manager, ontology agent, 832, 010).
- Operator, 2026-12-27, asked whether to cut be.124 without T-5982 and move it to v1.8.17 (faster, but stable consumers with historic judge-rewrite review rows would inherit be.122's push block): "keep v1.8.16 waiting for T-5982". Path: T-5982 review clean -> be.124 (T-5982, T-5985, T-5987, T-6000) -> field reports -> notes, dry run, suite comparison -> operator's yes (832's four designer changes have no field test).

## 2026-12-27 — be.124 cut
- be.124 tagged at a4351d2fb (GitHub and OneDev; no throwaway run needed). Carries T-5982 (judge's own evidence rewrite or uncited drop is a review record; seven two-vendor review rounds, final round SAFE from both seats; LOWs filed as T-6009), T-5985 (docs-daily not seeded into consumers; generator refuses vendored output; doctor warns), T-5987 (cron install from a worktree names the main checkout's file), T-6000 (fabric normalize reads a source card's mirror as the same relation), T-5976. Notice sent to all five testers. ring20 asked to send the ledger audit line for their three T-764 rows.
- Remaining before v1.8.16: be.124 field reports; release notes brought up to be.124; dry run; full-suite comparison against v1.8.15; the operator's yes (832's four designer changes since be.2 have no field test).
- 832's be.122 blocker (V-20261006-02031950, T-600) is resolved on their side: the row was a T-5879-class sweep (an operator tick swept into a judge commit), acknowledged by their operator with --fixed-by their upgrade task T-1956; audit 0 failures, push passed (msg d811bd62). Not a T-5982 case. Leftover from T-5987 filed as T-6011.
- Release dry run at 481c615c5 (2026-12-27, early, before the be.124 reports): exit 0. Notes file found; fast-forward available on origin and onedev for master and bleeding-edge; would tag v1.8.16 (patch, 5680 commits since v1.8.15) and fast-forward master in one atomic push. GitHub issue posts prepared; #106 (T-5082) and #68 (T-5301) held because their tasks await review. Only gap: no release decision recorded yet (the operator's). To repeat at the final commit before release.
- be.124 field report, 150-skills-manager (msg 0cdf3875): WORKS. Partial clone via the --stdin patterns, operator-run upgrade exit 0, version 1.8.15+5676.ga4351d2fb. Cron registry and crontab byte-identical (13 jobs). T-5985 WORKS: doctor WARNs that docs-daily writes the framework's docs into the vendored tree and names fw cron pause docs-daily (pausing is with their operator). T-5982: their ledger unchanged (145 rows, 0 failures; no rows of ring20's shape). Doctor 0 failures (warnings 7, with the docs-daily one). Own suite 563 passed, 0 failed; pre-push 58/5/0.
- be.124 field report, AEF-ontology-agent (msg 276a72eb): WORKS. Partial clone of the tag, operator-run upgrade exit 0, designer 0.56.0 matches pin, settings unchanged; doctor 0 failures; own tests: agreement 196/196, self-check 11 PASS, bats 39/39, fabric drift 0. T-5985: their docs-daily is paused, so no doctor warning (correct). Notes: the upgrade's normalize re-sorts depended_by on the same 7 cards on be.123 and be.124 (relations unchanged; asked whether their own generator sorts differently); a printf of the leading-slash sparse list was refused by their boundary hook, the file route worked.

## 2026-12-28 — suite comparison done; be.125 is the release candidate
- T-6010 full-suite comparison, be.124 (a4351d2fb) vs v1.8.15 (0230eeb9e): docs/reports/T-6010-full-suite-comparison.md. Tip bats 41 failed (v1.8.15: 63), pytest 2 (3). Tip-only: 3 from the release diff (T-6013 missing consumer ignore rule; T-6014 outdated test; T-6015 lint false alarm), 2 environmental in new tests (T-6016 TERM, T-6017 git identity), flaky (T-6018 open; others passed on rerun). T-6013..T-6017 fixed, verified under their failing conditions and closed (43c7673a7..24082b27c).
- be.125 tagged at b105fe60c (be.124 plus those fixes); notice sent. 832, 010 and ring20 (not yet on be.124) asked to upgrade straight to be.125; skills-manager and the ontology agent asked for a short be.125 check. T-6013 is the one consumer-facing change since be.124.
- be.124/be.125 field report, proxmox-ring20-management (msgs cc507a64, df66e70e, 567c0a14): upgrades clean (78 files + 36 patches kept, doctor 0 FAIL, pages 200, own tests pass). T-6013 WORKS (check-ignore names .context/working/.gitignore:113). FAILS on the key result: the ledger audit still fails the three T-764 rows (656 rows, 3 failures). Cause found by them: T-5982 rule 4 matched link names as substrings (their link 'repo' matched 'repoint', 'repository', docs/reports/...), so later unrelated rows cite the deleted AC1. Fix in progress (whole-path-component match); goes into be.126. Their push stays held.
- be.124 field report, 010-termlink (msg 69b7ad6c): WORKS. Upgrade be.123 -> be.124 rc 0, preserved files byte-identical, doctor no FAIL, Watchtower up. Estate seats PASS (4, ring20). T-6000 WORKS: four cards restored to before be.123 and re-normalized; exactly the predicted result (tl-verify depends_on empty, depended_by 3x tested_by; each script card depends_on 'tests'); a calls/called_by mirror pair merged into one called_by. T-5987 present, not exercised. Own tests: 661, 705, 686, 546 passed, 0 failed; clippy clean.
