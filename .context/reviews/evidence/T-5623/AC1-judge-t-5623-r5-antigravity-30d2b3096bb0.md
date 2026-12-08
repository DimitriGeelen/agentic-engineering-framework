# Reviewer evidence — T-5623 AC#1

- dispatch: `judge-t-5623-r5-antigravity-30d2b3096bb0`
- worker kind: `antigravity` (vendor `google`, model `worker default`)
- seat: `antigravity`
- reviewed revision: `ccf7e606fd12a245eec28953651c36f97c577a2c`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `aae57ffa46e444e655bb8b6a7ff58fde198d1f1b687ed68d554c9df4bfe3ae70`
- result.md sha256: `49f29bf396a5dbb45f90ad327ab29e05fb2949f0862197de0e17aabcd70cd54d`

## The worker's verdict block

```
## AC1 The new UPSTREAM_LEFTOVER_WARN_DAYS row on the config page reads in line with its neighbours
Vote: green
Evidence: image: .context/working/judge-evidence/T-5623/01-config.png selector .config-table>tbody>tr:nth-child(56)
Location: .context/working/judge-evidence/T-5623/01-config.png selector .config-table>tbody>tr:nth-child(56)
Evidence: image: .context/visual/T-5623/config@1024.png selector .config-table>tbody>tr:nth-child(56)
Location: .context/visual/T-5623/config@1024.png selector .config-table>tbody>tr:nth-child(56)
Evidence: image: .context/visual/T-5623/config@1440.png selector .config-table>tbody>tr:nth-child(56)
Location: .context/visual/T-5623/config@1440.png selector .config-table>tbody>tr:nth-child(56)
Evidence: image: .context/visual/T-5623/config@1920.png selector .config-table>tbody>tr:nth-child(56)
Location: .context/visual/T-5623/config@1920.png selector .config-table>tbody>tr:nth-child(56)
Evidence: "Days a <file>.upstream template copy written by fw upgrade beside a customised template may sit in a project before fw doctor WARNs; younger copies are INFO; advisory, consumers only (T-5623)"
Location: web/blueprints/config.py:75
Evidence: "UPSTREAM_LEFTOVER_WARN_DAYS|14|Days a <file>.upstream template copy"
Location: lib/config.sh:426
Rule: criterion: "Find the row UPSTREAM_LEFTOVER_WARN_DAYS (next to SCRATCH_WARN_GB and TMP_USE_WARN_PCT); Expected: default 14, description fits the row like its neighbours, no layout break"
Conclusion: Cannot reproduce live page in this read-only seat, and across all four supplied /config captures (01-config.png and 1024/1440/1920 px widths) plus web/blueprints/config.py:74-76 and lib/config.sh:426, FW_UPSTREAM_LEFTOVER_WARN_DAYS appears directly between FW_SCRATCH_WARN_GB and FW_TMP_USE_WARN_PCT with Current 14, Default 14, Source DEFAULT, literal <file>.upstream text, and cleanly wrapped description matching its neighbours with no clipping, overlap, or layout break.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-5623
reviewer: antigravity
round: 1
vote: green
failed: []

## AC1 The new UPSTREAM_LEFTOVER_WARN_DAYS row on the config page reads in line with its neighbours
Vote: green
Evidence: image: .context/working/judge-evidence/T-5623/01-config.png selector .config-table>tbody>tr:nth-child(56)
Location: .context/working/judge-evidence/T-5623/01-config.png selector .config-table>tbody>tr:nth-child(56)
Evidence: image: .context/visual/T-5623/config@1024.png selector .config-table>tbody>tr:nth-child(56)
Location: .context/visual/T-5623/config@1024.png selector .config-table>tbody>tr:nth-child(56)
Evidence: image: .context/visual/T-5623/config@1440.png selector .config-table>tbody>tr:nth-child(56)
Location: .context/visual/T-5623/config@1440.png selector .config-table>tbody>tr:nth-child(56)
Evidence: image: .context/visual/T-5623/config@1920.png selector .config-table>tbody>tr:nth-child(56)
Location: .context/visual/T-5623/config@1920.png selector .config-table>tbody>tr:nth-child(56)
Evidence: "Days a <file>.upstream template copy written by fw upgrade beside a customised template may sit in a project before fw doctor WARNs; younger copies are INFO; advisory, consumers only (T-5623)"
Location: web/blueprints/config.py:75
Evidence: "UPSTREAM_LEFTOVER_WARN_DAYS|14|Days a <file>.upstream template copy"
Location: lib/config.sh:426
Rule: criterion: "Find the row UPSTREAM_LEFTOVER_WARN_DAYS (next to SCRATCH_WARN_GB and TMP_USE_WARN_PCT); Expected: default 14, description fits the row like its neighbours, no layout break"
Conclusion: Cannot reproduce live page in this read-only seat, and across all four supplied /config captures (01-config.png and 1024/1440/1920 px widths) plus web/blueprints/config.py:74-76 and lib/config.sh:426, FW_UPSTREAM_LEFTOVER_WARN_DAYS appears directly between FW_SCRATCH_WARN_GB and FW_TMP_USE_WARN_PCT with Current 14, Default 14, Source DEFAULT, literal <file>.upstream text, and cleanly wrapped description matching its neighbours with no clipping, overlap, or layout break.

## Counter-search
Searched: all four /config screenshots (01-config.png, config@1024.png, config@1440.png, config@1920.png) for HTML-unescaped <file> stripping, horizontal overflow, column clipping, Env Var mid-word wrapping, or row misalignment at 1024 px; web/templates/config.html CSS rules; lib/config.sh, lib/doctor-upstream-leftovers.sh, and lib/upstream_leftovers.py for default-value mismatch against 14
Found: <file>.upstream renders literally with angle brackets across all captures, FW_UPSTREAM_LEFTOVER_WARN_DAYS stays unbroken on one line with comfortable right padding at 1024/1440/1920 px, description length (189 chars) sits squarely between neighbouring rows (140-227 chars), and all four code locations agree on default 14 with zero console or page errors recorded

## Change-my-mind
A /config capture at 1024, 1440, or 1920 px where FW_UPSTREAM_LEFTOVER_WARN_DAYS clips, overlaps an adjacent cell, strips <file>, shows a default other than 14, or sits away from FW_SCRATCH_WARN_GB and FW_TMP_USE_WARN_PCT.
===END===
Summary: 1 green, 0 amber, 0 red, 0 escalate, 0 not-evaluated
```
