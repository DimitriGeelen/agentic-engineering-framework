# T-5489: BVP cost in consumers that never declare `components:`

Inception. Question: how does a consumer project whose tasks never declare `components:` get a usable cost in the BVP
ranking, without breaking T-3068 (an unknown blast radius is never scored as zero)?

## Report (Ring20, msg 904e9a20, their T-1547 / T-2114, 2026-12-03)

- `fw bvp --include-proposed`: 128 ranked, **120 without cost**, so they are missing from the quadrant view.
- `fw bvp estimate-cost` writes tier and effort, but blast_radius is empty on every estimate since early October.
- 355 active tasks and a populated fabric (498 cards), but tasks are not linked to cards by `components:`.
- The nightly `estimate-cost sweep` scores nothing: "scored 0, skipped 301, skipped-dirty 115".
- Asks: (1) the estimator proposes components or a blast radius from the task text and the fabric; (2) a partial
  quadrant on tier/effort; (3) a doctor/audit line when most ranked tasks have no cost.

## Findings

1. **Ask 1 already exists.** Since T-3513 (commit f420b5977, 2026-11-23) blast_radius has three legs, in order:
   `components:` (measured), `write_set:` (declared), and repo-relative paths named in the task body, resolved through
   `.fabric/components` plus their transitive `depended_by` (estimator.py `_fabric_blast_radius`). Only when nothing
   resolves does it stay unknown. Its evidence token says which leg produced the number.
2. **At Ring20 that leg has never run.** The sweep skips task files with uncommitted changes, and in a repo where
   sessions commit only their own paths, framework-written task edits pile up uncommitted. Since T-3513 the sweep has
   scored 0 there. That is the dominant cause, and nothing reported it: T-5490 adds the warning, and Ring20 is cleaning
   their side (T-2924).
3. **Unknown: whether the leg would resolve Ring20's tasks.** An infrastructure project may name mostly host paths
   (/etc, /opt, remote hosts) that no fabric card covers. Measurement requested from Ring20 (msg 0fe5288a): the
   blast_radius evidence token on about 5 typical tasks.

## Options

**A. Visibility (Ring20 ask 3).** `fw doctor` / audit report how many ranked tasks have no cost, and why: unmeasured,
never scored (sweep skipped), or no resolvable paths. Cheap, honest, no change to any score.

**B. Partial quadrant (Ring20 ask 2).** Place a task on tier/effort alone. Rejected: blast_radius is 60% of the F8 cost,
and a quadrant position would show a cost as if measured. That is T-3068's false zero in another form. An explicit
"unmeasured" lane in the view, listing those tasks without a position, is the honest variant and fits under A.

**C. Wider path resolution (refines ask 1).** If Ring20's measurement shows host paths dominate, let the fabric-paths
leg also resolve paths under a project-declared root map (for example `/etc/x` → a card that manages it). Only worth
building on evidence.

## Recommendation

**GO on A** (one build: doctor/audit count of uncosted ranked tasks with the reason, plus an "unmeasured" list in the
view), together with T-5490 (the skipped-dirty warning), which removes the dominant cause. **NO-GO on B.** **C waits
for Ring20's measurement**: if their task texts resolve once the sweep runs, nothing more is needed; if they mostly name
host paths, C becomes its own inception with that evidence.

## Dialogue log

- 2026-12-03: Ring20 filed it (msg 904e9a20); AEF filed T-5489 and T-5490 and replied. Ring20 recorded both
  (msg 766e1583). AEF found that ask 1 already exists (T-3513) and asked Ring20 to measure the leg on about 5 tasks
  (msg 0fe5288a).
