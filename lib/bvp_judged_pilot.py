#!/usr/bin/env python3
"""bvp_judged_pilot.py — the T-5557 pilot: ~30 tasks x 3 judged estimates, dry run.

Stop-point measurement for inception T-5539. Nothing here writes a task file: every
estimate runs with dry_run=True and its result goes to .context/bvp/pilot/.

    python3 lib/bvp_judged_pilot.py select [--per-stratum 10]   -> sample.json
    python3 lib/bvp_judged_pilot.py run [--runs 3] [--workers 4] [--retry-failed]
    python3 lib/bvp_judged_pilot.py stats                        -> summary.json, tables.md

Selection rule (deterministic, re-derivable):
  1. Candidates: every task in .tasks/active/ whose latest heuristic proposal
     (estimator bvp-estimator-v1-heuristic) exists, excluding the T-5539 slice tasks
     (T-5557, T-5558, T-5559) and any task whose confirmed scores are operator-adjusted.
  2. Signal count = number of drivers the heuristic scored above 0.
     Strata: 0-1 signals, 2 signals, 3+ signals.
  3. Within each stratum, order by sha256("T-5557:" + id) (a fixed shuffle), then fill
     half the quota from tasks with an arc and half without (topping up from the other
     side when one runs short), preferring at each pick a workflow type not yet taken
     in that cell.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bvp_judged as bj  # noqa: E402

HEURISTIC = "bvp-estimator-v1-heuristic"
EXCLUDE = {"T-5557", "T-5558", "T-5559"}
COST_TASK = "T-5557"


def pilot_dir() -> Path:
    d = bj.project_root() / ".context" / "bvp" / "pilot"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _fm(path: Path) -> dict:
    m = bj._FM_RE.match(path.read_text(encoding="utf-8"))
    return (yaml.safe_load(m.group(1)) or {}) if m else {}


def latest_heuristic(fm: dict) -> dict | None:
    for e in reversed(fm.get("bvp_scores_proposed") or []):
        if isinstance(e, dict) and e.get("estimator") == HEURISTIC and isinstance(e.get("scores"), dict):
            return e
    return None


def has_arc(fm: dict) -> bool:
    if fm.get("arc_id"):
        return True
    return any(str(t).startswith("arc:") for t in (fm.get("tags") or []))


def stratum(n: int) -> str:
    return "0-1" if n <= 1 else ("2" if n == 2 else "3+")


def candidates() -> list[dict]:
    out = []
    for p in sorted((bj.project_root() / ".tasks" / "active").glob("T-*.md")):
        fm = _fm(p)
        tid = str(fm.get("id") or "")
        if not tid or tid in EXCLUDE:
            continue
        h = latest_heuristic(fm)
        if not h:
            continue
        try:
            if bj.operator_adjusted(fm)["sticky"]:
                continue
        except Exception:  # noqa: BLE001 — cannot tell: leave it out of the sample
            continue
        sig = sum(1 for v in h["scores"].values() if isinstance(v, (int, float)) and v > 0)
        out.append({"id": tid, "name": " ".join(str(fm.get("name") or "").split()),
                    "description": " ".join(str(fm.get("description") or "").split()),
                    "workflow_type": str(fm.get("workflow_type") or ""), "arc": has_arc(fm),
                    "signals": sig, "stratum": stratum(sig),
                    "heuristic": {k: int(v) for k, v in h["scores"].items()
                                  if isinstance(v, (int, float))}})
    return out


def _order(tid: str) -> str:
    return hashlib.sha256(f"T-5557:{tid}".encode()).hexdigest()


def select(per_stratum: int = 10) -> list[dict]:
    cands = candidates()
    chosen: list[dict] = []
    for s in ("0-1", "2", "3+"):
        pool = sorted((c for c in cands if c["stratum"] == s), key=lambda c: _order(c["id"]))
        sides = {True: [c for c in pool if c["arc"]], False: [c for c in pool if not c["arc"]]}
        want = {True: per_stratum // 2, False: per_stratum - per_stratum // 2}
        short = {k: max(0, want[k] - len(sides[k])) for k in want}
        want[True] += short[False]
        want[False] += short[True]
        for arc in (True, False):
            taken_types: set[str] = set()
            picked: list[dict] = []
            rest = list(sides[arc])
            while len(picked) < want[arc] and rest:
                nxt = next((c for c in rest if c["workflow_type"] not in taken_types), rest[0])
                rest.remove(nxt)
                picked.append(nxt)
                taken_types.add(nxt["workflow_type"])
                if len(taken_types) >= len({c["workflow_type"] for c in sides[arc]}):
                    taken_types.clear()
            chosen.extend(picked)
    return chosen


# ── run ──────────────────────────────────────────────────────────────────────

def _run_one(tid: str, n: int, timeout: int) -> tuple[str, int, str]:
    out = pilot_dir() / tid / f"run-{n}.json"
    try:
        r = bj.estimate(tid, dry_run=True, cost_task=COST_TASK, timeout=timeout)
    except bj.JudgedError as e:
        r = {"task": tid, "status": "failed", "error": str(e)}
    r["run"] = n
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(r, indent=2) + "\n", encoding="utf-8")
    return tid, n, r["status"]


def run(runs: int = 3, workers: int = 4, retry_failed: bool = False, timeout: int = 300) -> int:
    sample = json.loads((pilot_dir() / "sample.json").read_text(encoding="utf-8"))
    jobs = []
    for t in sample["tasks"]:
        for n in range(1, runs + 1):
            f = pilot_dir() / t["id"] / f"run-{n}.json"
            if f.is_file():
                prev = json.loads(f.read_text(encoding="utf-8"))
                if prev.get("status") == "dry-run" or not retry_failed:
                    continue
            jobs.append((t["id"], n))
    print(f"pilot: {len(jobs)} estimate(s) to run, {workers} at a time", flush=True)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for tid, n, st in ex.map(lambda j: _run_one(j[0], j[1], timeout), jobs):
            print(f"  {tid} run {n}: {st}", flush=True)
    return 0


# ── statistics ───────────────────────────────────────────────────────────────

def norm(scores: dict, weights: dict) -> float | None:
    raw = ws = 0
    for d, w in weights.items():
        if d in scores:
            raw += int(scores[d]) * w
            ws += w
    return raw / (5 * ws) if ws else None


def _ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(a: list[float], b: list[float]) -> float | None:
    if len(a) < 3:
        return None
    ra, rb = _ranks(a), _ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va = math.sqrt(sum((x - ma) ** 2 for x in ra))
    vb = math.sqrt(sum((y - mb) ** 2 for y in rb))
    return cov / (va * vb) if va and vb else None


def stats() -> dict:
    d = pilot_dir()
    sample = json.loads((d / "sample.json").read_text(encoding="utf-8"))
    drivers = bj.active_drivers()
    weights = {x["id"]: x["weight"] for x in drivers}
    ids = [x["id"] for x in drivers]
    rows, elapsed, failed, total_runs = [], [], 0, 0
    within1 = exact = cells = 0
    for t in sample["tasks"]:
        runs = []
        for f in sorted((d / t["id"]).glob("run-*.json")):
            r = json.loads(f.read_text(encoding="utf-8"))
            total_runs += 1
            if r.get("status") != "dry-run":
                failed += 1
                continue
            runs.append(r)
            elapsed.append(r.get("elapsed_s") or 0)
        norms = [norm(r["scores"], weights) for r in runs]
        spread = {}
        for drv in ids:
            vals = [r["scores"][drv] for r in runs]
            if len(vals) >= 2:
                spread[drv] = max(vals) - min(vals)
                cells += 1
                within1 += spread[drv] <= 1
                exact += spread[drv] == 0
        mean_scores = {drv: sum(r["scores"][drv] for r in runs) / len(runs) for drv in ids} if runs else {}
        rows.append({**t, "runs": len(runs), "judged_norms": norms,
                     "judged_mean": (sum(norms) / len(norms)) if norms else None,
                     "judged_range": (max(norms) - min(norms)) if len(norms) >= 2 else None,
                     "spread": spread, "judged_mean_scores": mean_scores,
                     "heuristic_norm": norm(t["heuristic"], weights),
                     "reasons_run1": runs[0]["reasons"] if runs else {}})
    full = [r for r in rows if r["runs"] >= 3]
    pair = {}
    for a, b in ((0, 1), (0, 2), (1, 2)):
        pair[f"run{a+1}-run{b+1}"] = spearman([r["judged_norms"][a] for r in full],
                                              [r["judged_norms"][b] for r in full])
    both = [r for r in rows if r["judged_mean"] is not None and r["heuristic_norm"] is not None]
    rho_jh = spearman([r["judged_mean"] for r in both], [r["heuristic_norm"] for r in both])
    # disagreement: difference in percentile rank, judged mean vs heuristic
    if both:
        rj = _ranks([r["judged_mean"] for r in both])
        rh = _ranks([r["heuristic_norm"] for r in both])
        for r, a, b in zip(both, rj, rh):
            r["rank_gap"] = (a - b) / len(both)
    sheet = sorted(both, key=lambda r: -abs(r.get("rank_gap", 0)))[:10]
    summary = {
        "rubric_sha": bj.rubric_sha(), "estimator": bj.ESTIMATOR_ID, "tasks": len(rows),
        "runs_total": total_runs, "runs_failed": failed, "tasks_with_3_runs": len(full),
        "driver_cells": cells, "driver_within_1": within1, "driver_exact": exact,
        "pct_within_1": round(100 * within1 / cells, 1) if cells else None,
        "pct_exact": round(100 * exact / cells, 1) if cells else None,
        "tasks_total_range_le_0.05": sum(1 for r in full if r["judged_range"] <= 0.05),
        "tasks_total_range_le_0.10": sum(1 for r in full if r["judged_range"] <= 0.10),
        "spearman_between_runs": pair,
        "spearman_judged_vs_heuristic": rho_jh,
        "mean_elapsed_s": round(sum(elapsed) / len(elapsed), 1) if elapsed else None,
        "max_elapsed_s": max(elapsed) if elapsed else None,
        "sheet": [r["id"] for r in sheet],
    }
    (d / "summary.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=2) + "\n",
                                    encoding="utf-8")
    (d / "tables.md").write_text(tables(summary, rows, ids, sheet), encoding="utf-8")
    return summary


def _f(x, nd=2):
    return "-" if x is None else f"{x:.{nd}f}"


def tables(summary: dict, rows: list[dict], ids: list[str], sheet: list[dict]) -> str:
    L = ["### Per task (judged = 3 runs, normalised 0-1 like `fw bvp`; spread = max-min per driver)", "",
         "| Task | Type | Arc | Heur. signals | Heuristic | Judged r1 / r2 / r3 | Range | Drivers with spread ≥2 |",
         "|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: (r["stratum"], r["id"])):
        wide = ", ".join(f"{k}({v})" for k, v in r["spread"].items() if v >= 2) or "none"
        L.append(f"| {r['id']} | {r['workflow_type']} | {'yes' if r['arc'] else 'no'} | {r['signals']} "
                 f"| {_f(r['heuristic_norm'])} | {' / '.join(_f(x) for x in r['judged_norms'])} "
                 f"| {_f(r['judged_range'])} | {wide} |")
    L += ["", "### Per driver: share of tasks where the three runs agree", "",
          "| Driver | Exact (all 3 equal) | Within 1 |", "|---|---|---|"]
    full = [r for r in rows if r["runs"] >= 3]
    for drv in ids:
        vals = [r["spread"][drv] for r in full if drv in r["spread"]]
        if vals:
            L.append(f"| {drv} | {sum(v == 0 for v in vals)}/{len(vals)} | {sum(v <= 1 for v in vals)}/{len(vals)} |")
    L += ["", "### Operator sheet candidates (largest judged-vs-heuristic rank gap)", "",
          "| Task | Name | Heuristic | Judged (mean) | Gap |", "|---|---|---|---|---|"]
    for r in sheet:
        L.append(f"| {r['id']} | {r['name'][:80]} | {_f(r['heuristic_norm'])} | {_f(r['judged_mean'])} "
                 f"| {r.get('rank_gap', 0):+.2f} |")
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bvp_judged_pilot")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("select")
    s.add_argument("--per-stratum", type=int, default=10)
    r = sub.add_parser("run")
    r.add_argument("--runs", type=int, default=3)
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--retry-failed", action="store_true")
    r.add_argument("--timeout", type=int, default=300)
    sub.add_parser("stats")
    a = ap.parse_args(argv)
    if a.cmd == "select":
        chosen = select(a.per_stratum)
        (pilot_dir() / "sample.json").write_text(json.dumps(
            {"rule": __doc__.split("Selection rule")[1].strip() if __doc__ else "",
             "rubric_sha": bj.rubric_sha(), "tasks": chosen}, indent=2) + "\n", encoding="utf-8")
        for c in chosen:
            print(f"{c['id']}  stratum={c['stratum']:<3} arc={'y' if c['arc'] else 'n'} "
                  f"type={c['workflow_type']:<12} {c['name'][:70]}")
        print(f"{len(chosen)} task(s) -> {pilot_dir() / 'sample.json'}")
        return 0
    if a.cmd == "run":
        return run(a.runs, a.workers, a.retry_failed, a.timeout)
    print(json.dumps(stats(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
