# T-5479: operator-only routing fires on a mentioned keyword

Inception. Question: when a Human criterion only mentions a risk word ("Tier 0", "sovereignty", a `--no-verify` or
`FW_SKIP_*` name) and does not ask the operator to perform or approve that act, should it still be operator-only? And if
not, who decides that it is a mention?

## Evidence (T-5476 triage, 2026-12-03, docs/reports/T-5476-operator-queue-triage.md)

All 54 open Human checks classify operator-only in `lib/delegation.py classify`. 21 of them land there on one keyword:

| Class | Keyword hits | Typical trigger |
|---|---|---|
| tier0-or-bypass | 6 | "pending Tier 0" as a section on /approvals (T-2102, T-3078, T-4363); a flag or env name mentioned in a description (`--no-verify` T-2054, `--skip-inception-scope-trace` T-1984, `FW_SKIP_SELF_VENDOR_CHECK` T-2240) |
| sovereignty-field | 11 | the bare word "sovereignty" (9: e.g. T-2025 "the sovereignty affordances stay unambiguous", a palette contrast check); "close the arc" / "arc close" as a button label (T-2741, T-3843) |
| act-in-the-world | 4 | words like "pays", "live", "install" in a description (T-2010, T-4394, T-4407, T-4657) |

Read per criterion (sample of six): T-2555, T-2025, T-2102, T-4394 and T-2741 are visual or render checks of a page or a
diagram, and the risk word is part of what is shown, not an act. **T-2054 is different:** it asks the operator to
confirm that loosening a gate does not weaken governance. The trigger is only `--no-verify`, but the judgement truly
belongs to the operator. So a keyword hit is usually a mention, but not always.

## What exists today

- `fw reviewer ruling record` (T-5235, operator-only) lifts a criterion the operator already ruled on, but only for
  act-in-the-world and operator-marked (`lib/delegation_widening.py` LIFTABLE_CLASSES). tier0-or-bypass and
  sovereignty-field stay operator-only whatever is recorded.
- Nothing lets the operator say "this criterion only mentions the word".

## Options

**A. Keep it as is.** The operator works through the 21 by hand. Safe, but a one-off backlog that new criteria keep
refilling: every page check that shows the approvals page will mention Tier 0.

**B. Narrow the regexes** (e.g. require an approve/run verb near "Tier 0", or match only the criterion title, not its
Steps). Cuts the queue automatically, but it can under-route a real act, which is the dangerous direction. T-2054 shows
that a mention-shaped hit can still be a real operator judgement. Rejected.

**C. Operator marks a hit as "mention only" (recommended).** A new operator-only verb records, per criterion, that the
keyword hit is a mention. Like a recorded ruling, it is bound to the criterion's digest, so editing the criterion voids
it, and agents may only `--dry-run` it. With that record, the criterion is classified on its other words (usually
render or taste), so the reviewer judges it. The operator still decides every case, but the decision is a classification
click on a list, not performing the check; the reviewer then does the actual page or diagram check. The first use is a
list of the 21 with the triggering words highlighted, where the operator keeps T-2054-like ones.

**D. Have the reviewer decide whether the hit is a mention.** Rejected: it would delegate the risk classification
itself to an agent, which is exactly what the operator-only classes exist to prevent.

## Recommendation

**GO, option C**, as one build task: the verb (operator-only, digest-bound, append-only ledger, agents `--dry-run` only),
the classifier reading it, a list view of keyword-only hits (CLI first, with the trigger shown), and tests that a
real-act criterion without a record is still operator-only. Option A stays the fallback for anything the operator does
not mark.

## Dialogue log

- 2026-12-03: T-5476 triage showed 0 reviewer-judgeable checks among the 54; the operator approved filing this question
  as an inception ("proceed as suggested").
