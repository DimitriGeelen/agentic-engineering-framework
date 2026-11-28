# T-5444: Reviewer seat health — options and recommendation

Inception. Question: when a review seat cannot land a counted vote, how does a rung-5 panel still
complete, without weakening the review it represents?

## What happens today

- High-impact criteria need rung 5: three reviewers from three different vendors (IW-7,
  `lib/review_policy.py`). Seats come from `policy/review-backends.yaml` in registry order.
- When fewer kinds can be dispatched than the panel needs, the run is reported
  "degraded: single-vendor panel" and the ledger refuses to let it close the criterion
  (`lib/reviewer/judge_cli.py:35-41`). That is deliberate: no quiet downgrade.
- A seat that is dispatched but **fails every time** is not "undispatchable", so it stays a
  required member. The panel never completes.

## Evidence (150-skills-manager, 2026-11-28)

| Seat | Vendor | Failure | Class | Task |
|---|---|---|---|---|
| antigravity | google | no verdict: shell (run_command) auto-denied headless; brief told it to run code | harness | T-5442 (fixed, awaiting field proof) |
| mistral-vibe | mistral | green vote refused: note after `path:line` in Location | format | T-5443 (shipped be.76) |
| opencode | zai | vote refused: free-text line in a block; Evidence "(no output)" | format | T-5447 (in progress); earlier T-5301 |

claude-code and codex were green. 3 of 4 other-vendor seats could not land a vote. The operator's
stopgap at 150: mark both seats `approval_required` so the judge skips them. No record, no way back.

## Options

**A. Seat health with re-seating.** Count consecutive non-verdict outcomes per kind; at N, mark the
kind unavailable for rung-5 seating and take the next kind in registry order (still three vendors).
Report it in `fw doctor`. Fixes harness and format failures alike, and the operator stops editing
registries by hand. Risk: if badly scoped it could be used to choose reviewers (see safeguards).

**B. Format correction round.** When a vote is refused only on format, re-dispatch the same seat
once with its own refusal reasons added to its brief (the brief is the sanctioned per-seat channel,
T-5442). Same vendor, same reviewer, no change to panel composition. Fixes format failures (2 of 3
here), not harness ones. Costs one extra dispatch per refused vote.

**C. Both (recommended).** B first, since it keeps the reviewer; A for what B cannot fix (harness
failures, or a seat that stays refused after its correction round).

**D. Status quo + continued per-seat fixes** (T-5301, T-5443, T-5447). Each fix arrives after the
damage; every new seat version can break again; the hand stopgap remains.

## Safeguards (apply to A and C)

1. **Only non-verdict outcomes count**: no verdict printed, format refusal after its correction
   round, harness error or timeout. A red, amber or escalate vote is a verdict and never counts, so
   disagreeing cannot remove a seat.
2. **Three vendors stay mandatory.** Re-seating draws the next kind of a vendor not already on the
   panel. If none is left, the existing degraded rule applies and the criterion stays open.
3. **Health comes from signed records** (dispatch and completion ledgers, T-3580), not from an
   editable state file.
4. **Recovery is automatic and visible**: after 7 days one probe dispatch, or immediately when the
   kind's registry entry changes (version, argv). `fw doctor` lists unavailable kinds with reason
   and since-when.
5. **Thresholds are config keys** (N, recovery days), defaults N = 3, 7 days; the operator owns them.

Accepted residual: someone who can break one vendor's harness can swap that vendor for the next one
in registry order. They cannot reduce the panel below three vendors or pick a specific reviewer.

## Recommendation

**GO, option C**, as three build slices:

1. **Correction round** for format-only refusals (one retry, same seat, refusal reasons in the brief).
2. **Seat health ledger + re-seating** with safeguards 1–5.
3. **`fw doctor` surface** for unavailable kinds, plus removing the need for the hand stopgap.

Rationale: two of three failures are recoverable without changing the reviewer (B); the third class
needs re-seating (A); together they keep rung 5 at three vendors, never let a vote's content remove a
seat, and replace an unrecorded manual workaround with a recorded, self-healing rule.

## Dialogue log

- 2026-11-28, 150 (msgs 028d73f6, 07614ded, 8e1c321f) reported the three seat failures and proposed
  seat health with N consecutive failures.
- 2026-11-28, operator: T-5442 "go" (antigravity read-only brief); T-5444 left for a decision on the
  options, which this document provides.
