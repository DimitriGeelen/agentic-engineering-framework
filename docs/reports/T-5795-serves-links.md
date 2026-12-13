# T-5795: "serves" links for the component map (T-5780 step c)

Status: exploring. Task: T-5795. Parent: T-5780 (map repair).

## Why this exists

The component map's prediction of what a task changes failed the shared ontology's O-1 measure
(T-5758: 143 tasks from T-5000, recall 0.33, precision 0.05). Steps a and b of T-5780 repair links
between files. Step c asks whether the map should also record which feature or process step each
component serves, because most misses are files that serve one feature with no link between them.

## Evidence so far

| Source | What it says |
|---|---|
| Ontology agent T-159 (msg 95df196d) | 84% of missed pairs are script+script serving one feature with no call between them (audit.sh with handover.sh, init.sh, upgrade.sh; init.sh with upgrade.sh). |
| Step b measured (msg 54fe77da) | Fixed maps 3a006e411^ vs 3a006e411: recall 0.329 → 0.362, precision 0.051 → 0.058. |
| Step c estimate (msg 983f7280) | Co-change stand-in (K or more shared tasks before T-5000), scored on the 143 later tasks: K≥2 0.588 / 0.051, K≥3 0.537 / 0.058 (median 22 files predicted), K≥5 0.423 / 0.054. An estimate, not a measurement. |

Caveat (theirs): declared serves links will differ from co-change. History can propose candidate
groups; people confirm and name them.

## Open questions

IW-1 to IW-4 are in the task file.

## Dialogue Log

(empty: the operator dialogue has not started)
