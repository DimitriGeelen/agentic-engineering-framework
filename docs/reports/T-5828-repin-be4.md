# T-5828: designer re-pin 0.55.0-be.2 -> 0.55.0-be.4 (STOPPED, not complete)

**Status:** stopped on the mapping checksum, as the task brief requires. Nothing is installed or vendored.
No acceptance criterion is ticked.

## Checksums

| Item | Expected | Found | Result |
|---|---|---|---|
| Artifact, 1559144 B | `2fa6d91eafda18ca295ce93bb3ba88d5ef3a1657ba91dff5228d8b58950bac10` (announce) | same in the MANIFEST at tag `designer-v0.55.0-be.4` and computed | match |
| Kit SHA256SUMS | `c730bd32963f570cdafe7b4d2ba2a79c43e74b7aa6e75e9bf6a1e6e0f4bb62e4` (MANIFEST) | computed: same | match; our pin still has be.2's `cabe6754…` |
| Validator | `ef0409c4a78130209ec5e3744ccdd0b686021512cd6afd0a2d247149579ea77b` (kit SHA256SUMS line) | computed: same | match; our pin still has be.2's `68dad584…` |
| Refusal mapping (yaml) | `5bd2ecb0a3ea2653ab692136de8d903dd63f1e18224a6a3d84eafd95275c9e86` (832's pin) | `57ed39356bda9e818f30e843ea864311b5cf274503a1d4f21583ac5a1bfc9a6d` with the entry and a be.4 header | **MISMATCH** |

The dry run (`fw designer sync --from-tag --dry-run`) exited 1 because the pin's kit and validator values are
still be.2's. Unlike be.1 -> be.2, the validator changed in this cut, so `validator_sha256` and
`validator_bytes` must be bumped as well as the kit value.

## Why the mapping differs

The mapping file names its validator (`sources.validator`: path, version, sha256), so its own sha changes at
every re-pin. Checked in memory, writing nothing: the entry was inserted at every position in each of the 12
committed versions of the yaml. One combination gives 832's sha exactly: **our 0.54.0 mapping (`fd0c0827b`)
plus the entry directly after `W-XML-IO-MISSING`**.

- The entry text and its position are therefore confirmed byte for byte.
- 832 pinned against our 0.54.0 copy. The be.1 and be.2 re-pins changed only the header since then.
- `5bd2ecb0…` cannot hold for a be.4 mapping. Keeping the 0.54.0 header would make `fw designer status` report
  STALE and would name a validator that is no longer the pinned one.

## Decision needed

1. **Accept `57ed3935…` (recommended).** Add the entry after `W-XML-IO-MISSING`, name validator 0.55.0-be.4 with
   sha `ef0409c4…`, amend the third acceptance criterion, and tell 832 the new sha.
2. Ask 832 to re-pin the mapping against a be.4 header first, then continue.

## State left behind

- `policy/designer-pin.yaml` is **modified and uncommitted**: version, sha256, bytes, `source_artifact`,
  `source_tag`, `vendored_path`, and the be.4 paths in `validator_source`, `validator_sums`, `validator_path`.
  `validator_kit_sha256`, `validator_sha256` and `validator_bytes` still hold be.2 values.
- While that edit stands, `fw designer status` exits 1 (NOT SYNCED, refusal map STALE), because the be.4 build is
  not installed. The effect on Watchtower `/designer` was not checked. The be.2 files are untouched.
- Do not commit the pin as it is. Either finish the re-pin or restore the committed be.2 pin.

## Not done

Real sync, mapping edit (yaml and md), `fw vendor self`, Watchtower restart, and designer tests. None were run.
When finishing: the md twin's coverage line (40 `W-` codes) becomes 41, and its "byte-identical" sentence about
the validator no longer holds for be.4. be.3's mapping and validator were not looked at.
