# T-5809: an upgrade verify step (release tests on the installed copy vs a pristine copy)

Status: exploring. Task: T-5809. Source: 832-Workflow-designer proposal, 2026-12-13 (msgs 4fe78788, 273ba85e;
their report docs/reports/T-1893-aef-unit-suite-on-832.md, not yet read).

## The proposal

Run the release tag's fast unit tier twice, in identical scratch trees: once against the consumer's installed
vendored copy (with its local changes), once against the tag's pristine vendored tree. Report only the tests
that fail on the installed copy, named by the local change they hit.

## The proposer's evidence (832, be.120)

| | Count |
|---|---|
| Failures, installed copy alone | 270 |
| Fail in both trees (environment) | 228 |
| Fail only on the installed copy | 42 |
| Fail only on pristine | 0 |
| Local changes the 42 fall in | 7 of 43 |
| Fixed on their side since | 15 (handover wrapper around the T-3210 selector) |
| Deliberate difference | 1 (`--owner human` needs `--human-ac`) |

Cost on their host: ~5 min per tree (12 jobs; 4,908 bats + 3,990 pytest), ~10 min both; 23 files hit the
120 s per-file cap in both trees. Tests come from a sparse checkout of `/tests/` at the tag (~20 MB, seconds).

## What exists here (checked 2026-12-13)

- `fw upgrade` already makes a `--filter=blob:none --no-checkout` clone with a sparse checkout of what it
  vendors: lib/upgrade.sh `_upgrade_sparse_checkout` (T-5655). `/tests/` would be one more path.
- The unit-suite runner takes `FW_UNIT_SUITE_TIER=fast` (membership tests/unit/tiers.yaml) and
  `FW_UNIT_SUITE_DIR` (T-5775).

## Open questions

IW-1 to IW-5 in the task file.

## Dialogue Log

- 2026-12-13, 832 proposed it with their be.120 report; agent filed T-5809 and recorded their answers on
  source, cost and opt-in. Operator: "1" (explore T-5809 now). Template filled; the spike waits for the
  operator's look at the template (inception rule).
