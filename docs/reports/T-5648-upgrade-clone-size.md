# T-5648: Why a consumer upgrade needs a 500 MB+ clone, and a route that does not

**Question (IW-1):** Can a consumer upgrade from a clone that carries the full history but only the vendored
framework files, and what does it cost against today's full clone?

**Trigger:** aef-greenfield-test, be.109 field result (msg 13c3dbfb): the hand clone broke off after more than
10 minutes and took about 50 minutes on the retry.

## Measurements (2026-12-09, tag v1.8.16-be.111)

| What | Size |
|---|---|
| Local pack, everything | 1.11 GiB |
| History without file contents (17,673 commits + 93,629 trees, compressed) | ~21 MB |
| One checkout of the tag: 29,495 files | 1,914 MB uncompressed, ~1,466 MB compressed |
| — of which `.context/reviews` (review evidence, mostly screenshots), 3,989 files | 1,528 MB |
| — `.context/handovers` / `.tasks/completed` / `.context/message-archive` | 109 / 68 / 41 MB |
| What `fw vendor` copies to a consumer (bin, lib, agents, web, docs, policy, tools, task templates and workflow, designer maps, FRAMEWORK.md, VERSION, vendor/, data files): 4,693 files | 80 MB uncompressed, ~21 MB compressed |

The size is not the history. It is this repository's own committed working state, above all the review evidence,
in every checkout. A consumer receives about 1.4 % of the tree's bytes.

## Spike (real clone of the public mirror, from this host)

1. `git clone --filter=blob:none --no-checkout --branch v1.8.16-be.111 <public mirror>` then
   `git sparse-checkout set --no-cone --stdin` with the vendored paths, then checkout:
   **6 s, `.git` 49 MB, 91 MB on disk in total.** All 17,671 commits present; an older be.100 commit is reachable.
2. Fresh project created with `fw init` from that clone at be.110, then `fw upgrade` from the same clone moved to
   be.111: **exit 0**, `version_sha` recorded.
3. Same project with `version_sha` set back to be.100's commit (the case the shallow-clone guard exists for),
   upgraded from the filtered clone: **exit 0, not called foreign**; version_sha moved to be.111.
4. Control: `git clone --depth 1` of the same tag: **2.9 GB on disk** (the full tree is checked out). The upgrade
   did not refuse: it fetched the missing history itself (`fetch --unshallow`) and went on. A shallow clone never
   helped, because history was never the cost.

## Findings

- F1. A partial clone (no file contents) plus a sparse checkout of the vendored paths keeps every guard working
  and is about 1/30 of today's download (≈50 MB against ≈1.5 GB).
- F2. `fw upgrade`'s own internal clone (lib/upgrade.sh:1902) already uses `--filter=blob:none` but checks out the
  whole tree, so it pays the same ~1.5 GB of file contents. Adding the sparse step there gives the same saving to
  every `fw upgrade` that clones by itself.
- F3. The instruction `fw release be-tag` prints (lib/release-tags.sh:60: "a shallow clone ... fw upgrade refuses
  it") is out of date: the upgrade now unshallows on its own. The hand-clone recipe it prints has no filter and no
  sparse step, which is the route that hurt aef-greenfield-test.
- F4. A sparse path list duplicated from `do_vendor`'s includes would drift. It must come from one list
  (do_vendor's `includes`, exposed by a small `fw vendor --print-includes`, or read by the upgrade directly).
- F5. Not decided here: whether this repository should keep 1.5 GB of review evidence in the public tree at all.
  That is a separate question (evidence is provenance for the verdict ledger) and the operator's call.

## Dialogue Log

- 2026-12-09, operator: "proceed as you see fit" — I chose this task among the open ones; it was filed as build,
  the G-020 gate refused build work without criteria, and it was converted to an inception because the route is a
  design choice.
