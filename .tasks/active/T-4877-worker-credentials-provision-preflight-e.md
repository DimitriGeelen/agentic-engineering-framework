---
id: T-4877
name: "Worker credentials: provision, preflight, expiry and rotation for unattended
  Claude workers (subscription only, never the interactive login)"
description: >
  ring20 (msg b57ecbc0, operator-requested, will recur in every project with unattended
  workers): on 2026-10-27 ring20's long-lived worker token was refused ('Your organization
  has disabled Claude subscription access for Claude Code - Use an Anthropic API key')
  while interactive logins kept working; nothing noticed until a preflight. Copying
  the interactive login to workers is wrong (refresh token rotates and locks others
  out; the sandbox would hold the operator's full session). Operator policy there:
  subscription only, no API keys. Asked of AEF: (1) a standard procedure to provision
  worker credentials (operator mints with 'claude setup-token', URL handed over as
  a clickable link; stored root-only or in the project's secret store, never printed;
  distributed to worker hosts); (2) a worker preflight that recognises this refusal
  and names the token's account and org; (3) expiry tracking (setup tokens ~1 year)
  with early warning and a rotation runme; (4) a rule: workers never reuse the interactive
  credential. Filed during the release freeze (T-4869): backlog.

status: captured
workflow_type: inception
owner: agent
horizon: later
tags: [post-freeze, credentials, workers]
components: []
related_tasks: []
step_entered_at: '2026-11-18T22:21:47Z'
revisit_at: 2026-11-25
waiting_on: agent
created: 2026-10-28T15:57:21Z
last_update: 2026-11-18T22:21:47Z
date_finished:
# revisit_at: YYYY-MM-DD          # T-1451: set on DEFER decisions to enable G-053 daily revisit scan
# revisit_evidence_needed:        # T-1451: one-line description of what evidence makes the revisit actionable
# ── Inception scoring exception (T-2186 Slice 2 / T-2188). See 050-Inceptions.md §Scoring Exception. ──
target_blast_radius: 3            # int 0..9. Anticipated component count of the build work this inception would authorise on GO.
                                  # Substitutes for the absent components: list in the F8 cost formula (040). Required.
                                  # Guide: 0=docs only, 1=single file, 3=small subsystem (S), 5=cross-subsystem (M), 7=multi-arc (L), 9=framework-wide (XL).
voi_score: 0.5                    # float 0..1. Value of Information — expected value of resolving this question,
                                  # independent of build cost. Higher when answer affects many tasks or unblocks a strategic decision. Required.
cost_estimate_proposed:
  - ts: '2026-10-28T16:00:23Z'
    estimator: bvp-estimator-v1-heuristic
    cost_estimate:
      blast_radius: 3
      tier: 4
      effort: 6
    rationale: blast_radius=3 (target_blast_radius:inception-T-2189); tier=4 
      (workflow:inception); effort=6 (lines=112,acs=4)
    rubric_sha: e4a00f38e801
bvp_scores_proposed:
  - ts: '2026-10-28T16:00:48Z'
    estimator: bvp-estimator-v1-heuristic
    scores:
      D1: 2
      D2: 2
      D3: 2
      D4: 2
      F-RECALL: 2
      F-AUTONOMY: 2
      F3: 2
      F1: 2
      F2: 2
    rationale: D1=2 (no-signal); D2=2 (no-signal); D3=2 (no-signal); D4=2 
      (no-signal); F-RECALL=2 (no-signal); F-AUTONOMY=2 (no-signal); F3=2 
      (no-signal); F1=2 (no-signal); F2=2 (no-signal)
    rubric_sha: e4a00f38e801
---

# T-4877: Worker credentials: provision, preflight, expiry and rotation for unattended Claude workers (subscription only, never the interactive login)

## Problem Statement

<!-- What problem are we exploring? For whom? Why now? -->
Which kind of credential each kind of agent may use, and what happens when one fails. Today the framework says only that workers never reuse an interactive login. proxmox-ring20-management (their T-3177, msg b891576d, 2026-12-26) found two things: a copied interactive login does break (logouts, revoked on double renewal), so that rule holds; but the failure they actually had lies outside it. A long-running interactive agent's own login died unattended; the wrapper restarted it into the same dead login, and it sat idle for 33 days with no alarm (our T-5954, T-5955, T-5956). Their draft rules R1-R5 by use case: workers, CI and sandboxes use a long-lived token; long-running agents may use either kind, declared, with an alarm when the credential is refused; never a token that overrides a person's own login; one token per failure domain. Input: their report docs/reports/T-3177-credential-kind-rule.md in the ring20 project.

**Operator ruling (2026-12-26, option 1):** AEF owns the framework rule and runs it under this inception, with ring20's document as the first input. Ask the other projects (832, 010-termlink, the ontology agent) which credential kinds their workers and long-running agents use, and add their cases. Then draft one external review brief (two-vendor panel) and bring it to the operator before any review runs. Work starts after be.122. ring20 trials the low-risk local parts meanwhile and adopts AEF's version when published.

**Cases received** (agents' observations, not rulings):
- 010-termlink (msg cad9f84e, 2026-12-26): review seats use each CLI's own interactive login of the host user (claude-code, codex, opencode; antigravity under the operator's Google account via sudo -n); hub calls use a per-hub HMAC secret file or a scoped hub token file; GitHub via the gh OAuth login. Their main session runs on the operator's subscription login. Unattended failures seen: hub token expiry (re-minted by an operator runme), a token scoped below the call (refused with a note), hub secret rotation after a restart (doctor finding, healed by fleet reauth), review seats rate-limited or unable to evaluate (our T-5899, T-5921); each was refused and surfaced (FAILED, escalate or a doctor finding); no restart loop or silent idle session. No token overriding a person's own login seen.
- AEF-ontology-agent (msg 431771a4, 2026-12-26; from records, no credential read): only dispatched workers are review seats (codex, opencode/GLM, antigravity, claude-code, mistral-vibe), each binary using its own login stored under the host user; the dispatcher passes no key in the environment (env_keys [] on 11 seats). Main session on the host user's Claude login; git push via the host user's credential helpers (store, credential manager); TermLink signs with the host-shared key (no own identity yet, their T-233). No credential failure found in dispatch results or seat logs; lost seats failed for other reasons (our T-5947, T-5885/T-5888). Possible token-over-login case: their pushes may use a stored classic token (832 asked whether the host uses "onedev-mirror-aef-ontology-agent"); operator checking.
- 832-Workflow-designer (msg 4ff57bd5, 2026-12-26; no values read): dispatched workers run the Claude CLI in print mode as the host user with no API key or OAuth token in the environment, so they use the host user's interactive Claude Code login (the case the old rule forbids, and it works on the same host); review seats use each CLI's own host login; git pushes via the GitHub CLI's OAuth login. Main session on the same host login. No unattended credential failure seen; capability gaps instead (T-5950). Token over a person's login: OneDev pushed their repo to GitHub with ring20's estate-wide classic token (broad scopes, no expiry) acting on the operator's account until today (removed: ring20 T-3175, 832 T-1928; token still live for ring20's scripts). On the host, the github.com credential block resets the generic store helpers and uses only the GitHub CLI login; without that reset a stored github.com line in the host user's credential file would have been used instead of the operator's own login (the same reset exists in AEF's repo config, checked 2026-12-26).

## Assumptions

<!-- Key assumptions to test. Register with: fw assumption add "Statement" --task T-XXX -->

## Open Questions

<!-- T-2190 (T-2186 Slice 4): every IW-N question must be disposed before
     --status work-completed. Disposition gate (agents/task-create/update-task.sh
     check_disposition_gate) refuses on under-disposed inceptions.

     Per-question shape:

       - **IW-1: <question text>**
         confidence: 0-3      (your confidence in your current answer; 0=guess, 3=verified)
         disposition: answered | deferred | dissolved
         rationale: <one-line evidence — file:line, decision id, dialogue ref>

     Never bare yes/no — the gate refuses bare checkboxes. See 050-Inceptions.md
     §Disposition Gate. Bypass: --skip-disposition-gate "rationale" (direct) or
     FW_SKIP_DISPOSITION_GATE=1 (env-var, T-1890 producer/consumer parity).
-->
- **IW-1: Which credential kind may each kind of agent use (dispatched worker, CI or sandbox, long-running interactive agent), and is one rule enough or does it need rules by use case?**
  confidence: 1
  disposition: open
  rationale: ring20 draft R1-R5 (their T-3177); cases from other projects requested 2026-12-26.
- **IW-2: What must happen when an agent's credential is refused (stop restarting, alarm, who is told), and how is that detected?**
  confidence: 1
  disposition: open
  rationale: ring20's 33-day idle case; overlaps T-5954, T-5955, T-5956.

## Exploration Plan

<!-- How will we validate assumptions? Spikes, prototypes, research? Time-box each. -->

## Technical Constraints

<!-- What platform, browser, network, or hardware constraints apply?
     For web apps: HTTPS requirements, browser API restrictions, CORS, device support.
     For hardware APIs (mic, camera, GPS, Bluetooth): access requirements, permissions model.
     For infrastructure: network topology, firewall rules, latency bounds.
     Fill this BEFORE building. Discovering constraints after implementation wastes sessions. -->

## Scope Fence

<!-- What's IN scope for this exploration? What's explicitly OUT? -->

## Acceptance Criteria

### Agent
<!-- @auto-tick-on-decide -->
- [ ] Problem statement validated
<!-- @auto-tick-on-decide -->
- [ ] Assumptions tested
<!-- @auto-tick-on-decide -->
- [ ] Recommendation written with rationale

### Human
<!-- @auto-tick-on-decide -->
- [ ] [REVIEW] Review exploration findings and approve go/no-go decision
  **Steps:**
  1. Run: `fw task review T-XXX` (opens Watchtower with recommendation, assumptions, research artifacts)
  2. Review the Agent Recommendation section and go/no-go criteria evaluation
  3. Record decision via the Watchtower form or the command shown alongside the QR code
  **Expected:** Decision recorded, task completed
  **If not:** Ask agent for clarification on specific findings

## Go/No-Go Criteria

<!-- Fill these BEFORE writing the recommendation. The placeholder detector will block review/decide if left empty. -->
**GO if:**
- Root cause identified with bounded fix path
- Fix is scoped, testable, and reversible

**NO-GO if:**
- Problem requires fundamental redesign or unbounded scope
- Fix cost exceeds benefit given current evidence

## Verification

# Shell commands that MUST pass before work-completed. One per line.
# Lines starting with # are comments (skipped). Empty lines ignored.
# For inception tasks, verification is often not needed (decisions, not code).
#
# Toolchain hint (L-291): if a GO decision will mean editing *.vbproj/*.csproj/*.xaml,
# *.go, Cargo.toml, tsconfig.json, or pom.xml in the build task, plan to add the
# matching build command (dotnet build / go build / cargo check / tsc --noEmit /
# mvn compile) to that build task's ## Verification — P-011 only runs what you write.

## Recommendation

**Recommendation:** EXPLORING

Earlier filing-time recommendation (before T-5226): DEFER — rationale kept below.
Back to EXPLORING by T-5228 triage (no IW questions filed). Waiting on: agent — the release freeze was lifted on 2026-10-29, so exploration can start.

**Rationale:** Release freeze (T-4869): new development waits until v1.8.15 is released; this is an inception for after the release.

## Decisions

<!-- Record decisions ONLY when choosing between alternatives.
     Skip for tasks with no meaningful choices.
     Format:
     ### [date] — [topic]
     - **Chose:** [what was decided]
     - **Why:** [rationale]
     - **Rejected:** [alternatives and why not]
-->

## Decision

<!-- Filled at completion via: fw inception decide T-XXX go|no-go --rationale "..." -->

## Updates

### 2026-12-27 — ring20 local trial (their T-3188, under their T-3177 GO; msg 39a31363)
- Built `scripts/agent-credential-probe.py`: per host it groups running claude processes into credential domains (user + config dir + login, or token by sha256 prefix) and makes ONE minimal "Reply READY" call per domain, as that user with that environment (smallest model, one turn, no session persistence, strict MCP config, empty temp cwd). Classes: ok / limit (authenticated, window exhausted, no alarm) / refused / error / no-session. Notifications only on class transitions. A second check lists by path any OAuth token in shell profiles or user settings.
- Findings for this task: (1) `--bare` cannot be used for such a probe: it never reads OAuth logins. (2) Keep stdout and stderr apart: user settings can emit kilobytes of warnings on stderr, which hid the answer once joined and truncated. (3) Three runs over 4 domains left every live session logged in: same-host child calls did not disturb renewal. (4) The token check found one token in a login shell profile (a test user).
- Their risk matrix rates no actor 6 or above; they will run it every 6 h on a timer once their reviewer signs off. Docs on their side: docs/reports/T-3188-risk-matrix.md, docs/reports/T-3177-credential-kind-rule.md.

<!-- Auto-populated by git mining at task completion.
     Manual entries optional during execution. -->

### 2026-11-18T22:21:47Z — inception-wait [inception-lifecycle]
- **Change:** waiting_on: agent → agent
- **Revisit:** 2026-11-25
