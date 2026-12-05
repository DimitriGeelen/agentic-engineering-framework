# T-5571 — 010-termlink's 14 filed-upstream divergences, checked against AEF

**Task:** T-5571 · **Date:** 2026-12-05 · **Input:** 010-termlink peer message b6063387 (untrusted list of claims)
**Method:** our repo only — `.tasks/` grep for their ids and symptom words, current code (file:line),
`git tag --contains <sha> | grep be. | sort -V | head -1` for the first be-tag, and reproductions in a
throwaway fixture under `/tmp/t5571/` (not committed).

## Top finding — item 4: one redirect form still bypasses the Tier-1 write scan

Items 1–11 reached us as pickup proposals 341–350 and were triaged in
`docs/reports/T-4472-termlink-proposals-triage.md`. 010's item 4 (T-3178: `2> file`, herestrings) was
adapted by **T-4479** and its `2>`/`&>` case was already covered by **T-3746**. All of the forms 010 named
are now detected. One form that nobody named is not detected.

`has_bash_write_pattern` (`agents/context/lib/safe-commands.sh:2187`) run at HEAD:

| Command | Scan says | Correct? |
|---|---|---|
| `ls 2> err.log`, `ls 2>err.log` | WRITE | yes |
| `ls 2>> err.log`, `ls 2>>err.log` | WRITE | yes |
| `ls &> out.log`, `ls &>out.log`, `ls &>> out.log` | WRITE | yes |
| `ls >| out.log`, `ls >|out.log` | WRITE | yes |
| `ls 1> f`, `ls 1>> f`, `ls 3> f`, `ls 9>>f`, `exec 3>f`, `ls>f`, `ls >"f"`, `ls 2>'err'` | WRITE | yes |
| `cat > f <<< "data"`, `tr a b <<< x > f`, `cat<<<x>f` | WRITE | yes |
| `cat <<< "hello"`, `cat <<<"$HOME"`, `grep -q x <<< "$v"` | read | yes (a herestring alone writes nothing) |
| `ls 2>&1`, `ls 2>/dev/null`, `ls >/dev/null 2>&1`, `ls 2>&1 \| cat`, `cat a.txt`, `[ 1 -gt 0 ]` | read | yes |
| `ls 2>/dev/nullx` | WRITE | yes |
| **`ls >& out.log`, `ls >&out.log`, `echo hi 1>&out.log`** | **read** | **no: bash writes the file** |

Bash reads `>&WORD`, where WORD is not a number or `-`, as `&>WORD`. Reproduced: `ls >& o1` and
`echo hi 1>&o3` both created the file. (`2>&word` is an "ambiguous redirect" error and writes nothing.)
Both scan rules exclude `&` right after `>`, so these forms count as fd duplication.

**Through the gate** (`agents/context/check-active-task.sh`, JSON on stdin, fixture project with focus null):

| Command | Exit | |
|---|---|---|
| `echo hi >& out.log`, `echo hi 1>&out.log`, `ls >&out.log` | 2 | blocked: the allowlist (`is_bash_safe_command`) refuses them |
| `echo hi &> out.log`, `echo hi 2> out.log` | 2 | blocked |
| `cat <<< hi`, `cat a.txt` | 0 | allowed reads (correct) |
| **`fw inception status >& out.log`** | **0** | **admitted** |
| **`bin/fw context focus T-1 >&out.log`** | **0** | **admitted** |
| **`fw task create --name x 1>&out.log`** | **0** | **admitted** |
| `fw inception status &> out.log` (control) | 2 | blocked |

The bootstrap-verb branch (`check-active-task.sh:277`) admits a command when the scan finds no write. It
does not consult the allowlist. With no task in focus, a bootstrap `fw` verb followed by `>& FILE` writes
an arbitrary file. The bypass is narrow (the content is that verb's output), but it is a live Tier-1 bypass.
**Filed as T-5572 (bug, not fixed here).** 010's own redirect rewrite (`>>?($|[^&])`, rejected in T-4479)
would not catch it either, so 010 is exposed too.

## Per-item table

Verdicts: **landed** = taken as proposed · **landed differently** = taken with changes, or a different
mechanism · **declined** = assessed and refused, decision recorded · **open** = known, not built ·
**never received** = no record here.

| # | Their id | File | Verdict | Ours (task · commit · first be-tag) | Evidence |
|---|---|---|---|---|---|
| 1 | T-2687 (+T-2813, T-2839) | lib/pickup.sh | landed | T-4480 · 4638269ff · v1.8.15-be.1 | proposal 350. `pickup_dedup_hash` refuses an unreadable envelope and the constant `sha256("\|\|")` (pickup.sh:111-133); `pickup_create_inception` refuses empty fields (pickup.sh:414-424); a refusal stops the pipeline (pickup.sh:554). Bats `t4480_pickup_constant_hash.bats`. Their ids T-2813/T-2839 are not cited here; the two symptoms are covered. |
| 2 | T-2882 | agents/handover/handover.sh | landed differently | T-4476 · 056573e34 · v1.8.15-be.1 | proposal 346. `enrichment_status: pending` (handover.sh:489, 922) and the mechanical-fallback disclosure (handover.sh:1874) are taken. **Differs:** the Gotchas placeholder has no `[TODO]` token: theirs would push audit D8/D8b to FAIL on every unfilled handover (T-4476 Decisions). |
| 3 | T-3176 | lib/bvp.sh | landed | T-4478 · f27921748 · v1.8.15-be.1 | proposal 348, telemetry hunk only: `_append_confirmation_row` (bvp.sh:135, 1577). Their note that the confirm switch is superseded by our T-3487 matches. |
| 4 | T-3178 (amended T-3187) | agents/context/lib/safe-commands.sh | landed differently, plus a new gap | T-4479 · 46888dabc · v1.8.15-be.1 (also T-3746 · c670fa5b2 · v1.8.14-be.1) | proposal 349. Herestrings replace `echo \| grep -q` (fail-open under pipefail), the `sed -i` flag is anchored (stricter than theirs: also `-iE`, `--in`), and the `/dev/stdout\|stderr` strip is taken. Their redirect-rule rewrite was declined: T-3746's two-rule form already catches `2>`/`&>`. See the top finding: `>&WORD` is still missed → **T-5572**. Their T-3187 amendment was not received as such. |
| 5 | T-3184 | lib/bvp.sh | declined | T-4478 (Decisions) · not built | `BVP_HUMAN_APPROVAL` does not exist in lib/bvp.sh. Opening all five ACD-gated verbs goes beyond our D-661 (agent may confirm scores and arc drivers; global weights and drivers stay human). Widening it is an operator call here, so no task was filed. 010's own operator ruling stands on their side. |
| 6 | T-3185 | lib/bvp.sh | landed | T-4486 · aa6ab3db1 · v1.8.15-be.2 | `_proposal_is_all_no_signal` (bvp.sh:441, used at :566). All-no-signal proposals are excluded from medians and quadrants and listed separately (operator decision 2026-10-20). Re-implemented, not applied as a diff. |
| 7 | T-3189 | agents/termlink/bvp-estimator/estimator.py | open (decision not taken) | T-4477 · b35adf6c5 · v1.8.15-be.1 (evaluation only, nothing applied) → **T-5576** | proposal 347. T-4477 called their `target_blast_radius`-for-all-types leg superseded by T-3512 `write_set:`. It left the body-derived tier as an operator policy call and recommended declining it. No follow-up existed, so filed T-5576. estimator.py:3220-3233 still reads `target_blast_radius` for inceptions only; there is no body-derived tier. |
| 8 | T-3269 | agents/handover/handover.sh, .claude/commands/resume.md | declined | T-4476 (Decisions) | `scripts/commit-pending.sh` does not exist in AEF. `grep -c commit-pending agents/handover/handover.sh` = 0, and the same grep of `.claude/commands/resume.md` finds nothing. Declined as a hook for a helper we don't have. |
| 9 | T-3270 | agents/context/check-active-task.sh | declined | T-4472 triage, offset 345 | Same helper. A safety-gate exception for a script AEF does not ship was declined. No `commit-pending` in check-active-task.sh. |
| 10 | T-3464 | bin/claude-fw | landed (re-merged) | T-4474 · da84de85c · v1.8.15-be.1 | proposal 342, re-merged onto T-4462's `command claude…` line. bin/claude-fw:506 passes `TERMLINK_SIDECAR_SOCKET` / `TERMLINK_SIDECAR_STATUS_SOCKET`. |
| 11 | T-3472 | lib/arc.sh | landed | T-4473 · 60f87bac9 · v1.8.15-be.1 | proposal 341. `_arc_persist_scoring` (arc.sh:1911-1922 attach, :2005-2009 validate before the entry exists). |
| 12 | T-3533 | lib/sidecar/inject.py | never received | **T-5573** (peer proposal, G-020) | No task, report or code mentions `pty notify`. inject.py:737 still types with `termlink pty inject … --enter` (or tmux send-keys). The installed termlink has `pty notify` ("needs only the notify scope, never Control"). |
| 13 | T-3536 | lib/sidecar/inject.py | never received; symptom present | **T-5574** (bug) | No `ring_failure_reason` here. Same symptom: when the **tmux** route fails, `report["reason"]` is still `"termlink pty inject failed: …"` (inject.py:768). The tmux branch is at inject.py:727-735. The `INJECT_ATTEMPT` event records the route correctly. |
| 14 | T-3533 | lib/sidecar_cli.py | never received | **T-5575** (peer proposal, G-020) | No `doorbell_warning` in lib/. `cmd_status` (sidecar_cli.py:789) prints `several_sessions_warning()` (T-3900), but nothing about whether the doorbell can ring. Depends on item 12. |

**Summary:** landed as-is 5 (1, 3, 6, 10, 11) · landed differently 2 (2, 4) · declined 3 (5, 8, 9) ·
open 1 (7) · never received 3 (12, 13, 14). All of items 1–11 reached us as pickup offsets 341–350
(offset 343 is a discovery.py item that is not on 010's list; offset 344 is the embedding change, also
not on it). Items 12–14 (the sidecar doorbell trio) are the filings that never arrived.

## What 010 can drop at pickup (landed as-is, in v1.8.15-be.1 / be.2, so in their be.49)

- Item 1 — lib/pickup.sh fail-open guards (T-4480)
- Item 3 — lib/bvp.sh confirmation telemetry (T-4478)
- Item 6 — lib/bvp.sh all-no-signal exclusion (T-4486)
- Item 10 — bin/claude-fw sidecar socket prefix (T-4474)
- Item 11 — lib/arc.sh `_arc_persist_scoring` (T-4473)

## Keep until we land it

- Item 7 — body-derived blast-radius tier (T-5576, awaiting an operator decision; recommended decline)
- Item 12 — doorbell via `pty notify` (T-5573)
- Item 13 — failure reason names the route (T-5574)
- Item 14 — `fw sidecar status` doorbell warning (T-5575)
- Items 5, 8, 9 — declined here. If 010 needs them, they stay local divergences permanently, unless
  either the operator widens D-661 (item 5) or the commit-pending helper itself is proposed (items 8, 9).

## Ours differs: check before dropping

- Item 2 — our Gotchas placeholder deliberately has no `[TODO]` token (audit D8 grading). The other
  hunks are the same in intent; diff their file against ours before dropping.
- Item 4 — our scanner keeps T-3746's two-rule redirect form, not their `>>?($|[^&])` rewrite, and our
  `sed -i` anchor is stricter. Neither version catches `>&WORD` (T-5572). Keep a local fix for that
  until T-5572 lands, or take ours plus T-5572 together.

## Reproduction scripts (not committed)

- `/tmp/t5571/item4.sh`, `/tmp/t5571/item4b.sh` — source our `safe-commands.sh`, classify each form.
- `/tmp/t5571/gate.sh` — fixture project with `current_task: null`, feeds Bash tool JSON to our
  `check-active-task.sh` and prints the exit code.
