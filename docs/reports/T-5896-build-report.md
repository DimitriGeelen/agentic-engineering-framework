# T-5896 build report: the designer source origin is host-local

The shipped designer pin no longer carries an internal address. `fw designer` works as before on this host: the output of `status` and of `sync --from-tag --dry-run` is identical before and after the change.

## What changed

| File | Change |
|---|---|
| `policy/designer-pin.yaml:27` | `source_origin:` removed; the comment names where the origin comes from. No other field changed. |
| `agents/designer/designer.sh:72` | `_designer_origin`: the one resolver, used by `status` (:122, :155), `sync --from-tag` (:409) and `check-currency` (:542). |
| `agents/designer/designer.sh:87` | `_origin_setup_hint`: the exact `config set` command, plus the untracked alternative. |
| `lib/config.sh:474`, `web/blueprints/config.py:147` | New config key `DESIGNER_SOURCE_ORIGIN`. |
| `web/blueprints/designer.py` | The "not yet synced" page names the setting instead of printing the address. |
| `policy/lan-address-allowlist.yaml` | The exemption for the pin removed, so the T-4516 lint now covers it. |
| `docs/reports/T-2757-designer-consumer-vendoring.md` (and its vendored copy) | Address replaced by a placeholder. |
| `lib/doctor-drift.sh` | Comment only. |

**Resolution order:** `FW_DESIGNER_SOURCE_ORIGIN`, then the `DESIGNER_SOURCE_ORIGIN` config key, then `designer_source_origin:` in `.context/settings.yaml`, then `source_origin:` in a pin vendored before this change (with a one-line deprecation note).

**With no origin set:** `sync --from-tag` exits 3 with the command to run; `status` prints INFO and `check-currency` prints SKIP, both with exit 0; `install` works.

## Where the origin lives on this host

In `.context/settings.yaml`, key `designer_source_origin`. The file is gitignored (`.gitignore:54`) and untracked. The estate overlay was not usable, because `.context/estate/` is tracked. A fresh clone of this repo has no origin until someone sets one.

## Tests

Run on the committed tree, after `fw vendor self`:

- Designer, upgrade and config bats: 20 files, 145 passed, 0 failed, 0 skipped. This includes the new `tests/unit/t5896_designer_source_origin.bats` (14) and `config-registry-parity.bats` (3).
- Pytest, 5 files: 79 passed.
- `bin/fw test invariants`: exit 0, 175 passed.
- `tools/lan-address-lint.py`: clean.
- `bin/fw vendor self --check --task T-5896`: in sync.
- Watchtower restarted; `bin/fw watchtower current` is OK and `/config` lists the new key.

`t3119` and `t3158` now pass their fixture origin through the environment. Otherwise this host's own setting would win over the fixture pin and the tests would contact the real origin.

## Open points

1. **The address is still in tracked history files:** 59 handovers, `.context/inbox.yaml` and 5 task files, plus git history. These are outside this task's scope and are not vendored to consumers, but they are in this repo's public mirror.
2. **The leak can recur through command output:** `check-currency` prints the origin, and `fw doctor` repeats it, so pasting that output into a handover or task publishes it again.
3. **Closing needs a render review:** two files under `web/blueprints/` changed, so the close gate (P-013) will ask for a `[REVIEW]` criterion. None was added and the task is not closed.
4. **Unrelated:** `check-currency` reports a newer designer release, 0.55.0-be.5. Nothing was re-pinned.
