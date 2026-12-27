# T-5980: designer re-pin 0.56.0-be.2 -> 0.56.0 stable

**Status:** stable 0.56.0 is pinned, installed and served. Every value 832 stated matches the tag. No map's findings
change. Not pushed; task not closed.

## Hashes verified (pull-at-tag, `designer-v0.56.0`, 832 commit `451b1f374`)

| Item | sha256 | Result |
|---|---|---|
| Artifact, 1578871 B | `5f6b1a8a27e39c0aa42ab992634b9b915ef96f6b03ec32efe49d5c9b9b826340` | equals announce, MANIFEST at the tag, and pin |
| Kit SHA256SUMS | `c45ff4ca219088df0878081c571643765003269b5ff9fe9ed80ed1905e12f7b1` | equals announce, MANIFEST and pin |
| Validator, 156315 B | `c6258e1fb7ef2da9f1a7d9d5ee3f252b05ae3b37e3f6be6f54fd1402a9457eea` | equals the kit's own line and pin; same as be.2 |
| 832's refusal mapping at the tag | `1a74e147a488aac64a7eb77665da128ac5b87265694f5c325982019c16f5e249` | equals the task's value; same as be.2 |
| Our refusal mapping | `b0f029df24857fa53715dfaa557d8bb24dd4fd65d5df7c1d65af7ea35991b337` | 832's file except three header lines |

All 18 kit files match their SHA256SUMS lines at the tag. Compared with the be.2 kit, only `CONFORMANCE.md` differs, as
832 said. The MANIFEST says channel `stable`, kit calibrated, supersedes 0.56.0-be.2.

As in T-5911, our mapping file does not itself hash to `1a74e147`: its header names the validator we vendor, 832's names
0.54.0. Putting 832's three lines back gives exactly `1a74e147…`; a verification command checks that. Only the path and
version in the header changed here.

The build Watchtower serves at `/designer/app` hashes to `5f6b1a8a…` (after a restart).

## Files changed

- `policy/designer-pin.yaml`, `policy/designer-published-shas.tsv` (two rows)
- `vendor/designer/aef-workflow-designer-0.56.0.html`, `vendor/designer/validate-workflow-0.56.0.py`
- `docs/research/executable-workflow/contracts/v2/validator-refusal-mapping.{yaml,md}` (header and version text only)
- `.agentic-framework/`: the same pin, shas, build and validator; the be.2 pair is removed there. The root
  `vendor/designer/` keeps be.2, as T-5911 kept 0.55.0.

No live reference names the be.2 files. The remaining mentions are history: pin comments and notes, the published-shas
rows, the mapping's provenance text, and the kept be.2 build itself.

## Map validation

Latest version of all 18 stored maps, 0.56.0-be.2 validator against 0.56.0, both with
`--field-catalog policy/aef-field-catalog.json`. No map was edited.

**No change on any map from the re-pin**, as expected from identical validator bytes: 5 clean, 12 with warnings only,
1 with the error that was already there (draft-inception-readiness v2, `E-INCEPTION-NOT-SOVEREIGN`).

**Against the T-5911 report, six warnings are gone:** the `W-XML-IO-TYPE-UNKNOWN` findings on aef-inception-flow v4,
aef-inception-lifecycle v4 and aef-task-lifecycle v7. T-5970 added `ResearchReport`, `Episodic` and `Pattern` to our
catalog since then; the be.2 validator reports none of them today either. Those three maps now exit 0 instead of 1.

## What is new since be.2

From 832's release notes at the tag: the io panel shows a v1.1 io as object, fields and rules in words (T-1943), shortens a
field path that repeats its object (T-1947), and keeps io text in its column (T-1949), all display only. An unedited
`aef:io` block keeps its source bytes through open and save (T-1948).

**These four changes have had no field test.** The notes say they shipped "untested in the field by the operator's
decision of 2026-12-27", on 832's own tests, dogfood pass and an independent review on AEF's maps. Our field test
covered be.2.

## Checks

- pytest, 33 designer/corpus/catalog/mapping files (`test_t5189` included): 574 passed.
- bats, 27 designer/corpus files: 214 ok, no failures, no skips.
- `bin/fw test invariants`, `lib/designer_store.py check`, `tools/field_catalog.py check`, `tools/corpus_lint.py`,
  `tools/designer-published-shas.sh --check`, `bin/fw vendor self --check`, `bin/fw watchtower current`: exit 0.
- The test run left `.context/designer` unchanged in git status.

## Not done

- No browser look at the new io panel or at an open-and-save of a stored map. Neither is in the acceptance criteria.
