# T-5828: designer re-pin 0.55.0-be.2 -> 0.55.0-be.4

**Status:** be.4 is pinned, installed and served. One item is open: the refusal mapping lacks two codes the be.4
validator emits, so one mapping test fails and criterion 4 is not ticked.

## Completed (2026-12-22, second run)

The operator accepted mapping sha `57ed3935…` ("yes, option 1"). Re-pin commit: `beac1cdd4`. Not pushed, task not
closed.

| Item | Value | Result |
|---|---|---|
| Artifact, 1559144 B | `2fa6d91eafda18ca295ce93bb3ba88d5ef3a1657ba91dff5228d8b58950bac10` | matches pin and MANIFEST |
| Kit SHA256SUMS | `c730bd32963f570cdafe7b4d2ba2a79c43e74b7aa6e75e9bf6a1e6e0f4bb62e4` | matches pin and MANIFEST |
| Validator, 144654 B (measured) | `ef0409c4a78130209ec5e3744ccdd0b686021512cd6afd0a2d247149579ea77b` | matches pin and kit line |
| Refusal mapping (yaml) | `57ed39356bda9e818f30e843ea864311b5cf274503a1d4f21583ac5a1bfc9a6d` | matches the amended criterion |

- The be.2 build and validator are removed, as T-5601 did for be.1. `policy/designer-published-shas.tsv` is
  regenerated and gains the two be.4 rows.
- `fw designer status`, `fw vendor self --check` and `fw watchtower current` exit 0. Watchtower was restarted.
- Screenshots at 1024, 1440 and 1920 show badge v0.55.0-be.4. On the investigate map the id `agt_3_search-2` touches
  the step below it (stored positions; 832's T-1556 fixes that only through Clean layout).
- Tests: all 15 designer bats files pass (94 tests, none skipped), and both designer pytest files pass (35 tests).
  Two bats files were red before the commit and passed when rerun after it: they check the committed pin and the
  published-shas list.

### Open: two validator codes have no mapping entry

`tests/unit/test_t5189_validator_refusal_mapping.py`: 6 pass, 1 fails (`test_every_validator_code_exactly_once`).

The be.4 validator emits three codes that be.2 did not, and T-5699 covers only `W-XML-IO-UNWRAPPED`. The other two are
`W-TERMINAL-KIND` (YAML) and `W-XML-TERMINAL-KIND` (XML): a `terminalKind` that is not `success` or `error` (832
T-1587). `docs/reports/field-test-v1.8.16-results.md` (be.3 cut) already lists all three as additions to the mapping.
Any new entry changes the yaml's sha, so none was added. The md twin names the gap.

**Decision needed:**

1. **Accept a new mapping sha with both entries added (recommended).** `prevents: []`, `design_only: true` looks
   right; 832 should confirm the text.
2. Push with this test red until 832 sends the entries. The unit suite fails on it until then.

## First run (stopped, since resolved)

The first run stopped because 832's mapping pin `5bd2ecb0a3ea2653ab692136de8d903dd63f1e18224a6a3d84eafd95275c9e86` did
not match our be.4 result.

The mapping file names its validator (`sources.validator`: path, version, sha256), so its own sha changes at every
re-pin. The entry was inserted, in memory, at every position in each of the 12 committed versions of the yaml. One
combination gives 832's sha exactly: **our 0.54.0 mapping (`fd0c0827b`) plus the entry directly after
`W-XML-IO-MISSING`**. That confirms the entry's text and position byte for byte, and shows that 832 pinned against our
0.54.0 copy. With the be.4 header the same entry gives `57ed3935…`, which the operator accepted. 832 still has to be
told the new value.
