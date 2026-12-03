# T-5476 — Operator queue triage: who may close each open Human check

Date: 2026-12-03. Read-only: every classification came from `bin/fw task delegate T-XXX --dry-run --json`, and every rung lookup from `bin/fw reviewer judge T-XXX --dry-run`. Nothing was ticked, judged, dispatched or proposed.

## Scope

The queue is the **"Human checks (ready)"** section of `bin/fw operator pending` (2026-12-03 ~08:00Z): **52 tasks, 54 open Human criteria** (T-2433 and T-544 have two each). The same command also reported "333 task(s) with open Human checks are still waiting on the agent, not listed"; those are outside this report (see §Next step).

Side observation: the first `fw operator pending` run crashed with `FileNotFoundError` on `.tasks/active/T-5473-…md`. Another worker renamed that file while the command was scanning, so `lib/operator_pending.py:162` (`partial_complete`) has a race: it reads files it listed a moment earlier. The second run succeeded.

## Totals

| | Criteria | Tasks |
|---|---:|---:|
| **Open Human criteria** | **54** | **52** |
| Operator-only: tier-0-or-bypass | 11 | 11 |
| Operator-only: sovereignty | 24 | 24 |
| Operator-only: act-in-the-world | 17 | 15 |
| Operator-only: operator-marked | 0 | 0 |
| Not seen by the classifier (T-2200, T-2202) | 2 | 2 |
| **Reviewer-judged (any rung)** | **0** | **0** |

Check: 11 + 24 + 17 + 0 + 2 + 0 = 54 criteria; 11 + 24 + 15 + 2 = 52 tasks.

**Rung split:** rung 1: 0, rung 3: 0, rung 5: 0. `fw reviewer judge --dry-run` answered "No REVIEWER_JUDGES criteria found" for all 52 tasks, so no rung was computed.

**Judge dispatch estimate:** **0 dispatches, 0 cost.** As currently classified, no criterion in this queue can be closed by a reviewer. For future runs, the cost classes in `policy/review-backends.yaml` are: claude-code, codex, antigravity, opencode, mistral-vibe and local-gpu are `internal` (no approval needed); the pay-per-use backend is `paid` and needs approval per request. For comparison, the same `operator pending` output lists 20 pending paid proposals (about $2–3 each), all for rung-5 or rung-3 seats on other tasks.

**This is expected, not a surprise.** `operator pending` lists a task as "ready" only when `web.shared.task_review_state` finds nothing left for the agent to do, so this section is the operator-only queue by construction. The reviewer-judgeable criteria are in the 333 "waiting on the agent" tasks.

## Findings

1. **Obsolete (2):** T-2395 (its branch is gone, and a direct fast-forward of master was superseded by the release train, T-3185) and T-2479 (its worktree is gone, and landing on master was superseded by T-3185 and the Worktree Policy). **Likely obsolete (1):** T-2463, which can only be verified from a linked worktree; worktrees have been opt-in only since 2026-08-25.
2. **Out of date (6 tasks, 7 criteria):**
   - T-2167: stash `254e9028` no longer exists.
   - T-2741: `/appearance` returns 404; the route is now `/settings/appearance`.
   - T-2787: `/.tasks` and `/.context` are already gone from the filesystem root.
   - T-4706: evidence it is already met (`watchtower-ensure-5m` is active and `fw doctor` says "Cron registry in sync").
   - T-544 AC2 and AC3: `/tmp/homebrew-termlink/` no longer exists.

   Three of these (T-2787, T-4706, T-2167) look **already done**. If so, the operator only needs to confirm and tick.
3. **Classifier gap (2):** in T-2200 and T-2202 the `### Human` criterion sits under `## Status: COMPLETED`, outside `## Acceptance Criteria`. `operator pending` counts it, but `delegate` and `judge` do not see it, so no tool can route it. Judged by its content it is act-in-the-world (an audit run in another project).
4. **Probable keyword over-routing (21 criteria; a hint, not a judgement):** these were classed operator-only because of a single word, but what they ask for looks reviewer-judgeable (a render, wording or fidelity check). If the operator agrees, rewording them, or a classifier that reads context, would move them to reviewer judging.
   - tier-0-or-bypass (6): T-1984 and T-2240 (the block message *names* a bypass flag); T-2054 (`--no-verify` is mentioned only as *excluded*); T-2102 and T-4363 ("Tier 0" is a section name on /approvals); T-3078 (wording on Tier 0 cards).
   - sovereignty (11): T-2025, T-2026, T-2741, T-3843 (render checks on a "sovereignty surface" or arc page); T-2555, T-2558, T-2561, T-2563, T-2565, T-2618 (diagram fidelity; the diagrams have a "sovereignty lane"); T-1985 (tests the sovereignty rail itself).
   - act-in-the-world (4): T-2010 ("live :3000"; a screenshot exists), T-4394 (matched the word "pays"), T-4407 (a screenshot already exists), T-4657 (a deterministic JSON health check).

   Their rung is **unknown**: the judge does not plan criteria it classes operator-only.

## Per-task table

| Task | Title | Criterion | Class — reason given by the tool | Rung | Notes |
|---|---|---|---|---|---|
| T-1843 | T-1603 smarter hook + mirror-sync stderr capture (T-1829 bui | AC1: [REVIEW] Confirm the ancestor-check semantics are right — that allowing forward-in-time pu | tier-0-or-bypass — tier-0 / bypass approval ('--no-verify') | n/a |  |
| T-1984 | T-1983A: inception GO-scope traceability — schema + hook + c | AC1: [REVIEW] Block message rhythm reads cleanly — when the gate fires, the message states (1)  | tier-0-or-bypass — tier-0 / bypass approval ('--skip-inception-scope-trace') | n/a | (kw) |
| T-1985 | T-1950A reviewer auto-tick [REVIEWER] Agent ACs v1.0 — dogfo | AC1: [REVIEW] Auto-tick rhythm respects sovereignty in a real session — manually `- [x] → - [ ] | sovereignty — sovereignty field ('sovereignty') | n/a | (kw) |
| T-2010 | arc-007 S2c pinned-pages model — star nav destinations, surf | AC1: [REVIEW] The pin toggle and pinned-nav strip read cleanly and feel intuitive | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('live  | n/a | (kw) |
| T-2025 | arc-007 S3c — approvals page style block to semantic tokens | AC1: [REVIEW] Approvals page reads cleanly under the selected palette; badges/buttons keep adeq | sovereignty — sovereignty field ('sovereignty') | n/a | (kw); Steps use `$(bin/fw watchtower url)` (pre-T-4624 style); `/settings/appearance` still answers 200 |
| T-2026 | arc-007 S3c2 — approvals content inline styles to semantic t | AC1: [REVIEW] Approvals content reads cleanly under the selected palette; verdict pills, filter | sovereignty — sovereignty field ('sovereignty') | n/a | (kw); as T-2025 |
| T-2054 | work-completed clears focus, no-active-task gate then blocks | AC1: [REVIEW] Confirm loosening the no-active-task allowlist to admit `git add`/`git commit` do | tier-0-or-bypass — tier-0 / bypass approval ('--no-verify') | n/a | (kw) |
| T-2102 | Watchtower /approvals page renders in 14.8s — aggregation pe | AC1: [REVIEW] `/approvals` reads correctly with the cache active — pending GO list, close-ready | tier-0-or-bypass — tier-0 / bypass approval ('Tier 0') | n/a | (kw) |
| T-2136 | arc-006 demo_evidence capture — wire-level artefact for valu | AC1: [REVIEW] The captured artefacts faithfully represent the headline_mechanic firing on your  | sovereignty — sovereignty field ('arc close') | n/a |  |
| T-2167 | investigate OBS-034 orphan stash 254e9028 — drop or restore  | AC1: [REVIEW] Action the agent's Recommendation via Watchtower (or override) — operator-soverei | sovereignty — sovereignty field ('sovereign') | n/a | OUT OF DATE: stash `254e9028` is no longer in `git stash list`; only the OBS-034 dismissal step may remain |
| T-2171 | BVP T-NEW-E: F-AUTONOMY activation gate — uncomment carve wh | AC1: [REVIEW] F-AUTONOMY activation is the right call right now (preconditions genuinely met, n | sovereignty — sovereignty field ('Sovereignty') | n/a |  |
| T-2200 | dispatch AEF setup worker on /opt/fan-dashboard | (1 criterion, not seen by classifier) | — | — | CLASSIFIER GAP: the criterion sits under `## Status: COMPLETED`, outside `## Acceptance Criteria`; operator pending counts it, delegate and judge see nothing. By content: act-in-the-world (audit in another project) |
| T-2202 | dispatch AEF setup worker on /opt/832-Workflow-designer | (1 criterion, not seen by classifier) | — | — | CLASSIFIER GAP: as T-2200 (criterion outside `## Acceptance Criteria`). By content: act-in-the-world |
| T-2205 | T-2204 Slice B — PreToolUse Write/Edit hook refuses save whe | AC1: [RUBBER-STAMP] Wire the hook into the Claude settings file. The agent is hard-blocked from editing it | sovereignty — sovereignty field ('sovereign') | n/a | still valid: hook script exists and is not wired yet (the operator wires hooks, T-5403) |
| T-2240 | Wire 'fw vendor self --dry-run' into pre-push hook — close F | AC1: [REVIEW] Pre-push block message reads cleanly to the framework dev — message names the byp | tier-0-or-bypass — tier-0 / bypass approval ('FW_SKIP_SELF_VENDOR_CHECK') | n/a | (kw) |
| T-2306 | T-2305 GO: implement 3 BVP drivers (V_PROMPT_QUALITY w=7, V_ | AC1: [REVIEW] Global BVP recompute confirmation | sovereignty — sovereignty field ('Sovereign') | n/a |  |
| T-2369 | arc-012 continuous-mode live-fire runbook — operator end-to- | AC1: [REVIEW] Operator runs the runbook end-to-end and observes a multi-cycle continuous sessio | sovereignty — sovereignty field ('arc close') | n/a |  |
| T-2395 | Execute T-2393 consolidation: merge master into branch + ven | AC1: [REVIEW] Step 2 — fast-forward master to the branch and push, once the live master-checkou | tier-0-or-bypass — tier-0 / bypass approval ('--no-verify') | n/a | OBSOLETE: branch `worktree-arc012-continuous-run-s4s5` no longer exists; a direct ff of master is superseded by the release train (T-3185) |
| T-2433 | payload-mediation: OS sandbox profile emit/install (net-pin  | AC1: [REVIEW] Install the static floor and run the deciding validation (design §7a) — covers | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('Insta | n/a |  |
| T-2433 | payload-mediation: OS sandbox profile emit/install (net-pin  | AC2: [REVIEW] Decide whether the agent may install a VMM on this host for the A1 feasibility sp | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('insta | n/a |  |
| T-2463 | fix: active-task gate resolves PROJECT_ROOT to main repo in  | AC1: [REVIEW] End-to-end worktree unblock confirmed after merge to master | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('merge | n/a | LIKELY OBSOLETE: only verifiable from a linked worktree; worktrees are opt-in only since 2026-08-25 |
| T-2479 | land session worktree commits to master via fw integrate run | AC1: [REVIEW] Authorize the live `fw integrate run master --push` (branch→master is operator au | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('Autho | n/a | OBSOLETE: worktree `.claude/worktrees/inception-gov-payload-mediation` is gone; landing on master superseded by T-3185 + Worktree Policy (2026-08-25) |
| T-2555 | designer-corpus D1: task-lifecycle process diagram (draft BP | AC1: [REVIEW] Diagram truthfully represents the task lifecycle as you operate it (corpus-fideli | sovereignty — sovereignty field ('sovereignty') | n/a | (kw) |
| T-2558 | designer-corpus D2: inception-flow process diagram (explore  | AC1: [REVIEW] Diagram truthfully represents the inception flow as you operate it (corpus-fideli | sovereignty — sovereignty field ('sovereignty') | n/a | (kw) |
| T-2561 | designer-corpus D3: session-lifecycle process diagram (init  | AC1: [REVIEW] D3 session-lifecycle diagram reads as a faithful picture of how sessions actually | sovereignty — sovereignty field ('sovereignty') | n/a | (kw) |
| T-2563 | designer-corpus D4: dispatch-orchestration loop process diag | AC1: [REVIEW] D4 dispatch-loop diagram reads as a faithful picture of the v1 orchestration subs | sovereignty — sovereignty field ('sovereignty') | n/a | (kw) |
| T-2565 | designer-corpus D5: audit cron process diagram (scheduled co | AC1: [REVIEW] D5 audit-cron diagram reads as a faithful picture of the daily compliance loop | sovereignty — sovereignty field ('sovereignty') | n/a | (kw) |
| T-2618 | aef-task-lifecycle map review+extend — document the full tas | AC1: [REVIEW] The extended map reads as accurate, complete documentation of the task workflow | sovereignty — sovereignty field ('sovereignty') | n/a | (kw) |
| T-2716 | Draft the arc lifecycle + exit workflow map (pair-draft) | AC1: [REVIEW] The drawn workflow matches how you actually intend arcs to run | sovereignty — sovereignty field ('sovereignty') | n/a | possibly superseded: the driver-approval conflict it raises was later settled by T-3429 (D-586, reviewer-gated addition) |
| T-2741 | arc_detail close-arc button reintroduced a hardcoded semanti | AC1: [REVIEW] The close-arc CTA still reads as a button you'd press, across palettes | sovereignty — sovereignty field ('close the arc') | n/a | (kw); OUT OF DATE: step 3 link `:3001/appearance` returns 404 (the route is `/settings/appearance`) |
| T-2787 | test fixtures escaped to filesystem root — guard against fra | AC1: [REVIEW] Clear the framework markers from filesystem root | tier-0-or-bypass — tier-0 / bypass approval ('Tier 0') | n/a | OUT OF DATE (likely done): `/.tasks` and `/.context` no longer exist at filesystem root; only the step-4 re-run remains |
| T-2809 | installer fetches framework bytes into the target project in | AC1: [REVIEW] The onboarding prompt's STEP 2 no longer asks whether to skip | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('insta | n/a |  |
| T-2870 | ratify from the text: laneMeta authority class + workflowMet | AC1: [REVIEW] These are AEF's **ratification positions**, not just the agent's analysis | sovereignty — sovereignty field ('sovereignty') | n/a |  |
| T-2896 | Watchtower secret key is gitignored in the framework but not | AC1: [REVIEW] Decide whether already-created consumer projects need their signing key rotated | tier-0-or-bypass — tier-0 / bypass approval ('Tier 0') | n/a |  |
| T-3030 | dispatched workers run in the live checkout, not a worktree  | AC1: [REVIEW] The default is the tradeoff you want: unattended autonomy now declines to dispatc | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('insta | n/a |  |
| T-3046 | Message triage slice 1 — static msg_type router for typed me | AC1: [REVIEW] The routing policy is the one you want — specifically, which message types | sovereignty — sovereignty field ('sovereignty') | n/a |  |
| T-3065 | Watchtower session cookie is named for FW_PORT, not the port | AC1: [REVIEW] Watchtower's buttons still work in your actual browser after a | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('authe | n/a |  |
| T-3078 | Tier 0 approval cards carry no provenance and assert an agen | AC1: [REVIEW] The origin line reads clearly on a real card and gives you what | tier-0-or-bypass — tier-0 / bypass approval ('Tier 0') | n/a | (kw) |
| T-3096 | Task gate blocks read-only Bash: safe-list is an enumerated  | AC1: [REVIEW] The widened read-only set is an acceptable blast-radius trade for this repo and i | sovereignty — sovereignty field ('sovereignty') | n/a |  |
| T-3142 | 24 commits on 3 branches exist only on this disk — no remote | AC1: [REVIEW] Decide what happens to the seven branches of unlanded work | tier-0-or-bypass — tier-0 / bypass approval ('Tier 0') | n/a | branch counts (5 RECLAIM / 7 KEEP) may be stale; `t2417-fw-sessions` still exists |
| T-3242 | VERSION file is non-monotonic and disagrees with release tag | AC1: [REVIEW] Tag-as-canonical is the right ruling for the release train | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('tag-a | n/a |  |
| T-3263 | ship worktree bgIsolation setting alongside CLAUDE.md worktr | AC1: [REVIEW] The `bgIsolation: "none"` default is the behavior you want, and holds on this har | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('insta | n/a |  |
| T-3340 | arc-020 headline demo G1 leg: distinct co-resident agents st | AC1: [REVIEW] The G1 headline mechanic reads as *demonstrated*, not asserted — and is this the  | sovereignty — sovereignty field ('arc close') | n/a |  |
| T-3356 | T-1856 anchor-task audit tests: 4 reds + file exceeds 500s ( | AC1: [REVIEW] The audit.sh extraction is the right call, and the Sovereign question it surfaces | sovereignty — sovereignty field ('Sovereign') | n/a |  |
| T-3843 | Arc close must carry the agent's close recommendation (055 i | AC1: [REVIEW] Close-recommendation card wording and placement read right on the arc close page | sovereignty — sovereignty field ('arc close') | n/a | (kw) |
| T-4363 | Cold Watchtower: first GET /approvals takes 13 s, and fw doc | AC1: [REVIEW] The /approvals page looks and behaves unchanged, only the first load is faster | tier-0-or-bypass — tier-0 / bypass approval ('Tier 0') | n/a | (kw) |
| T-4394 | /approvals readiness cache is discarded on every commit by a | AC1: [REVIEW] /approvals looks and groups exactly as before | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('pays' | n/a | (kw) |
| T-4407 | test_operator_facing_stderr flags approvals.py:643 (sidecar  | AC1: [REVIEW] The sidecar-waiting error card on /approvals shows `exit N: <reason>` and no bypa | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('on th | n/a | (kw) |
| T-4657 | /api/v1/health, /search, /ask, /ask/stream return 500 HTML w | AC1: [REVIEW] Live API health still reports ok on this host after the change | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('insta | n/a | (kw) |
| T-4706 | Watchtower was killed at 15:27:36 on 2026-10-23 and stayed d | AC1: [RUBBER-STAMP] Install the regenerated crontab so the Watchtower keep-alive (`watchtower-e | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('Insta | n/a | OUT OF DATE (evidence it is met): `watchtower-ensure-5m` is active in `fw cron status`; `fw doctor` says "Cron registry in sync" |
| T-4749 | Watchtower Anthropic LLM provider (official SDK, streaming c | AC1: [REVIEW] A live chat through the Anthropic provider streams correctly in Watchtower | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('Insta | n/a |  |
| T-5021 | GitHub contributions role chain, step 1: Requirements collec | AC1: [REVIEW] Step 1 output approved: the requirements and the sign-off list | sovereignty — sovereignty field ('Sovereignty') | n/a | depends on inception T-5006, itself still undecided |
| T-544 | Create TermLink Homebrew tap with GitHub Actions builds | AC2: [REVIEW] Fix remaining GitHub Actions release build errors | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('gh au | n/a | OUT OF DATE: `/tmp/homebrew-termlink/` (step 3 of AC3) no longer exists |
| T-544 | Create TermLink Homebrew tap with GitHub Actions builds | AC3: [RUBBER-STAMP] Create Homebrew tap repo and publish formula | act-in-the-world — the agent cannot perform it and no scan can verify it happened ('publi | n/a | OUT OF DATE: `/tmp/homebrew-termlink/` (step 3 of AC3) no longer exists |

## Operator-only list (all 52 tasks)

Obsolete and out-of-date tasks are marked; the 21 probable keyword over-routes are marked *(kw)*.

- tier-0-or-bypass (11): [T-1843](http://192.168.10.107:3000/review/T-1843) · [T-1984](http://192.168.10.107:3000/review/T-1984) *(kw)* · [T-2054](http://192.168.10.107:3000/review/T-2054) *(kw)* · [T-2102](http://192.168.10.107:3000/review/T-2102) *(kw)* · [T-2240](http://192.168.10.107:3000/review/T-2240) *(kw)* · [T-2395](http://192.168.10.107:3000/review/T-2395) **obsolete** · [T-2787](http://192.168.10.107:3000/review/T-2787) *likely done* · [T-2896](http://192.168.10.107:3000/review/T-2896) · [T-3078](http://192.168.10.107:3000/review/T-3078) *(kw)* · [T-3142](http://192.168.10.107:3000/review/T-3142) · [T-4363](http://192.168.10.107:3000/review/T-4363) *(kw)*
- sovereignty (24): [T-1985](http://192.168.10.107:3000/review/T-1985) *(kw)* · [T-2025](http://192.168.10.107:3000/review/T-2025) *(kw)* · [T-2026](http://192.168.10.107:3000/review/T-2026) *(kw)* · [T-2136](http://192.168.10.107:3000/review/T-2136) · [T-2167](http://192.168.10.107:3000/review/T-2167) *out of date* · [T-2171](http://192.168.10.107:3000/review/T-2171) · [T-2205](http://192.168.10.107:3000/review/T-2205) · [T-2306](http://192.168.10.107:3000/review/T-2306) · [T-2369](http://192.168.10.107:3000/review/T-2369) · [T-2555](http://192.168.10.107:3000/review/T-2555) *(kw)* · [T-2558](http://192.168.10.107:3000/review/T-2558) *(kw)* · [T-2561](http://192.168.10.107:3000/review/T-2561) *(kw)* · [T-2563](http://192.168.10.107:3000/review/T-2563) *(kw)* · [T-2565](http://192.168.10.107:3000/review/T-2565) *(kw)* · [T-2618](http://192.168.10.107:3000/review/T-2618) *(kw)* · [T-2716](http://192.168.10.107:3000/review/T-2716) *possibly superseded (T-3429)* · [T-2741](http://192.168.10.107:3000/review/T-2741) *(kw), out of date* · [T-2870](http://192.168.10.107:3000/review/T-2870) · [T-3046](http://192.168.10.107:3000/review/T-3046) · [T-3096](http://192.168.10.107:3000/review/T-3096) · [T-3340](http://192.168.10.107:3000/review/T-3340) · [T-3356](http://192.168.10.107:3000/review/T-3356) · [T-3843](http://192.168.10.107:3000/review/T-3843) *(kw)* · [T-5021](http://192.168.10.107:3000/review/T-5021)
- act-in-the-world (15 tasks / 17 criteria): [T-2010](http://192.168.10.107:3000/review/T-2010) *(kw)* · [T-2433](http://192.168.10.107:3000/review/T-2433) (2) · [T-2463](http://192.168.10.107:3000/review/T-2463) *likely obsolete* · [T-2479](http://192.168.10.107:3000/review/T-2479) **obsolete** · [T-2809](http://192.168.10.107:3000/review/T-2809) · [T-3030](http://192.168.10.107:3000/review/T-3030) · [T-3065](http://192.168.10.107:3000/review/T-3065) · [T-3242](http://192.168.10.107:3000/review/T-3242) · [T-3263](http://192.168.10.107:3000/review/T-3263) · [T-4394](http://192.168.10.107:3000/review/T-4394) *(kw)* · [T-4407](http://192.168.10.107:3000/review/T-4407) *(kw)* · [T-4657](http://192.168.10.107:3000/review/T-4657) *(kw)* · [T-4706](http://192.168.10.107:3000/review/T-4706) *likely done* · [T-4749](http://192.168.10.107:3000/review/T-4749) · [T-544](http://192.168.10.107:3000/review/T-544) (2) *out of date*
- not seen by the classifier (2): [T-2200](http://192.168.10.107:3000/review/T-2200) · [T-2202](http://192.168.10.107:3000/review/T-2202)

## Next step (step 2, for the operator to decide)

1. For this queue, judging buys nothing until the 21 *(kw)* criteria are reworded or the classifier is changed. Until then every one of them stays the operator's.
2. Quick wins: close or withdraw the 2 obsolete tasks, and confirm the 3 that look already done (T-2167, T-2787, T-4706).
3. The reviewer-judgeable work is in the 333 "waiting on the agent" tasks. A follow-up triage of that set is where a dispatch and rung estimate becomes meaningful.
