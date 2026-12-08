# Reviewer evidence — T-5623 AC#1

- dispatch: `judge-t-5623-r5-codex-54f3ad8dc4fb`
- worker kind: `codex` (vendor `openai`, model `gpt-6-astra`)
- seat: `codex`
- reviewed revision: `ccf7e606fd12a245eec28953651c36f97c577a2c`
- recorded by: the dispatch runtime on the worker's behalf (T-3582)
- result.jsonl sha256: `39529ce446d2bbe384145232a4779b5abd596994a8120617fe75127b97465af8`
- result.md sha256: `d4fb1589bf6de9c11e248c0877dc0751fdf25de2eb8ec8eb81383a436a7f736d`

## The worker's verdict block

```
## AC1 UPSTREAM_LEFTOVER_WARN_DAYS reads in line with its neighbours
Vote: green
Evidence: image: .context/working/judge-evidence/T-5623/01-config.png region 40,5943,1200,292
Location: .context/working/judge-evidence/T-5623/01-config.png region 40,5943,1200,292
Evidence: image: .context/visual/T-5623/config@1024.png region 37,9713,950,484
Location: .context/visual/T-5623/config@1024.png region 37,9713,950,484
Evidence: image: .context/visual/T-5623/config@1440.png region 120,5943,1200,292
Location: .context/visual/T-5623/config@1440.png region 120,5943,1200,292
Evidence: image: .context/visual/T-5623/config@1920.png region 235,4745,1450,219
Location: .context/visual/T-5623/config@1920.png region 235,4745,1450,219
Rule: Default 14, description fits the row like its neighbours, no layout break.
Conclusion: All four screenshots show default 14 between the SCRATCH_WARN_GB and TMP_USE_WARN_PCT rows, with aligned columns and a fully visible description wrapping within its cell without clipping or overlap.
```

## The worker's full output (result.md)

```
===VERDICT===
format: verdict/1
task: T-5623
reviewer: codex
round: 1
vote: green
failed: []

## AC1 UPSTREAM_LEFTOVER_WARN_DAYS reads in line with its neighbours
Vote: green
Evidence: image: .context/working/judge-evidence/T-5623/01-config.png region 40,5943,1200,292
Location: .context/working/judge-evidence/T-5623/01-config.png region 40,5943,1200,292
Evidence: image: .context/visual/T-5623/config@1024.png region 37,9713,950,484
Location: .context/visual/T-5623/config@1024.png region 37,9713,950,484
Evidence: image: .context/visual/T-5623/config@1440.png region 120,5943,1200,292
Location: .context/visual/T-5623/config@1440.png region 120,5943,1200,292
Evidence: image: .context/visual/T-5623/config@1920.png region 235,4745,1450,219
Location: .context/visual/T-5623/config@1920.png region 235,4745,1450,219
Rule: Default 14, description fits the row like its neighbours, no layout break.
Conclusion: All four screenshots show default 14 between the SCRATCH_WARN_GB and TMP_USE_WARN_PCT rows, with aligned columns and a fully visible description wrapping within its cell without clipping or overlap.

## Counter-search
Searched: Inspected the target row and both neighbouring rows in every supplied screenshot, especially wrapping at 1024 pixels.
Found: The narrower description wraps to seven lines with adequate row height; the label, values, badge, and description remain separated and unclipped at every width.

## Change-my-mind
A supplied screenshot showing a default other than 14, truncated description, overlapping cells, or displaced neighbouring rows would change this vote.
===END===
```
