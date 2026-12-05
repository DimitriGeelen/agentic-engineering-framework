"""BVP telemetry ledger — T-5555 (step 1 of T-5539's plan).

The operator wants BVP estimates to become *judged* and to improve over time
(docs/reports/T-5539-bvp-judged-estimation.md). A later judged estimator can
only be shown to be better than today's heuristic if today's is measured first.
This module is that measurement, and nothing else: it changes no score and no
rank.

One ledger, append-only JSON lines, ``.context/bvp/telemetry.jsonl``. Four row
kinds, one writer (:func:`append`):

``estimate``  every proposal the estimator actually wrote: scores, rationale,
              estimator id, rubric_sha, and the digest of the task text it read.
``confirm``   every ``fw bvp confirm``: confirmed scores, who (agent | human |
              watchtower), and the per-driver delta (confirmed − estimate)
              against the latest ``estimate`` row for the same task AND text
              digest. The proposal is cleared on confirm (M3), so this pair would
              otherwise be lost.
``start``     a task moving to started-work: its rank and score in the
              ``fw bvp --include-proposed`` ranking at that moment, and whether
              it was in the top N.
``close``     a task reaching work-completed: the real cost inputs that are known.
              Unknown stays absent or ``None`` — never 0 (T-3068, bvp_outcomes).

**Telemetry never fails the calling verb.** :func:`append` and every ``record_*``
catch their own errors, print one line on stderr, and return. A verb that
refused to work because a ledger line could not be written would make the
measurement more important than the thing it measures.

Sibling, not replacement: ``.context/telemetry/bvp-confirmations.ndjson``
(T-4478) still records confirmations against the frontmatter proposal. That
ledger has no estimate rows and no text digest, so it cannot answer "which
estimate was corrected"; this one can.

Pure stdlib plus PyYAML (already a framework dependency) for frontmatter.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

LEDGER_REL = os.path.join(".context", "bvp", "telemetry.jsonl")
#: Size of the "top" band a start row is judged against. Recorded in every start
#: row, so a later change to this constant does not reinterpret old rows.
TOP_N = 10
#: Bump when the digest recipe changes; rows record it so mixed recipes never
#: compare as equal or unequal by accident.
DIGEST_VERSION = 1
ROW_KINDS = ("estimate", "confirm", "start", "close")

_FM_RE = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.DOTALL)
# Sections the framework appends to on its own (status updates, reviewer scans).
# Excluded from the digest, or every status change would orphan the estimate.
_UNAUTHORED_SECTIONS = ("Updates", "Reviewer Verdict")


def _utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _project_root(root=None) -> Path:
    return Path(root or os.environ.get("PROJECT_ROOT") or os.environ.get("FRAMEWORK_ROOT") or ".")


def ledger_path(root=None) -> Path:
    """The ledger. ``FW_BVP_TELEMETRY_LEDGER`` overrides it, so fixture runs
    never write into the real, append-only file."""
    override = os.environ.get("FW_BVP_TELEMETRY_LEDGER")
    if override:
        return Path(override)
    return _project_root(root) / LEDGER_REL


def project_of(task_path) -> Path | None:
    """The project a task file belongs to: ``<root>/.tasks/<sub>/T-*.md`` → root.
    None for a file outside that layout (a test fixture in a temp dir), which is
    not a project task and must not land in any project's ledger — whatever
    PROJECT_ROOT the calling process happens to carry."""
    try:
        tp = Path(task_path).resolve()
    except Exception:  # noqa: BLE001
        return None
    if tp.parent.parent.name != ".tasks":
        return None
    return tp.parent.parent.parent


def _warn(msg: str) -> None:
    try:
        print(f"WARNING: bvp telemetry: {msg}", file=sys.stderr)
    except Exception:  # noqa: BLE001 — even stderr may be gone
        pass


# ----------------------------------------------------------------- the writer
def _ensure_ignored(directory: Path) -> None:
    """The ledger is per-host runtime evidence, kept out of git (T-5555
    Decisions): every start, close, confirm and 15-minute cron sweep appends to
    it, and a tracked file there would leave every tree dirty — the class T-4676
    removed for task files. A self-ignoring `.gitignore` written beside it
    covers this repo, consumer projects and throwaway test repos alike, with no
    init/upgrade change."""
    gi = directory / ".gitignore"
    if not gi.exists():
        gi.write_text("# T-5555: BVP telemetry is per-host runtime evidence; not tracked.\n*\n",
                      encoding="utf-8")


def append(row: dict, root=None) -> bool:
    """Append one row. The only writer. Never raises; False (and a stderr line)
    on failure, so the caller can carry on."""
    try:
        kind = row.get("kind")
        if kind not in ROW_KINDS:
            raise ValueError(f"unknown row kind {kind!r}")
        out = dict(row)
        out.setdefault("ts", _utc_now())
        line = json.dumps(out, sort_keys=True, default=str)
        path = ledger_path(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.parent.name == "bvp" and path.parent.parent.name == ".context":
            _ensure_ignored(path.parent)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        return True
    except Exception as exc:  # noqa: BLE001 — telemetry must never fail the verb
        _warn(f"row not written ({type(exc).__name__}: {exc}); the verb continues")
        return False


def read_rows(root=None, path: Path | None = None) -> list[dict]:
    """Every parseable row. A torn or malformed line is skipped, not fatal."""
    p = path or ledger_path(root)
    rows: list[dict] = []
    try:
        with open(p, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict) and rec.get("kind") in ROW_KINDS:
                    rows.append(rec)
    except OSError:
        return []
    return rows


# --------------------------------------------------------------- task text
def split_task_text(text: str) -> tuple[dict, str]:
    """(frontmatter, body). Frontmatter is {} when it does not parse."""
    m = _FM_RE.match(text or "")
    if not m:
        return {}, text or ""
    fm: dict = {}
    try:
        import yaml  # noqa: PLC0415
        loaded = yaml.safe_load(m.group(1))
        if isinstance(loaded, dict):
            fm = loaded
    except Exception:  # noqa: BLE001 — a digest of the body still works
        fm = {}
    return fm, m.group(2)


def _strip_unauthored(body: str) -> str:
    out, skip = [], False
    for line in body.splitlines():
        h = re.match(r"^## (.+?)\s*$", line)
        if h:
            skip = h.group(1).strip() in _UNAUTHORED_SECTIONS
        if not skip:
            out.append(line.rstrip())
    return "\n".join(out).strip()


def text_digest(text: str) -> str:
    """Digest of what an estimate is made from: name, description and the
    authored body. Frontmatter scores, status and the framework-appended
    sections are left out, so writing a proposal or starting work does not
    change it, while editing the task's substance does."""
    fm, body = split_task_text(text)
    material = "\n".join([
        str(fm.get("name") or ""),
        str(fm.get("description") or ""),
        _strip_unauthored(body),
    ])
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:16]


def _int_scores(scores) -> dict:
    out = {}
    for k, v in (scores or {}).items():
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            out[str(k)] = int(v)
    return out


# ------------------------------------------------------------------ recorders
def record_estimate(task_id: str, task_text: str, entry: dict, root=None,
                    task_path=None) -> bool:
    """One row per proposal the estimator wrote. `entry` is the proposal entry
    exactly as written to `bvp_scores_proposed:`. With `task_path`, the ledger
    is the one of the project that file sits in, and nothing is written for a
    file outside any project."""
    if task_path is not None:
        root = project_of(task_path)
        if root is None:
            return False
    try:
        row = {
            "kind": "estimate",
            "task": task_id,
            "ts": entry.get("ts") or _utc_now(),
            "scores": _int_scores(entry.get("scores")),
            "rationale": entry.get("rationale"),
            "estimator": entry.get("estimator"),
            "rubric_sha": entry.get("rubric_sha"),
            "driver_set": entry.get("driver_set"),
            "backfill": entry.get("backfill"),
            "text_digest": text_digest(task_text),
            "digest_version": DIGEST_VERSION,
        }
    except Exception as exc:  # noqa: BLE001
        _warn(f"estimate row for {task_id} not built ({type(exc).__name__}: {exc})")
        return False
    return append(row, root)


def latest_estimate(task_id: str, digest: str, rows: list[dict] | None = None,
                    root=None) -> dict | None:
    """Newest estimate row for this task whose text digest matches."""
    rows = read_rows(root) if rows is None else rows
    best = None
    for r in rows:
        if (r.get("kind") == "estimate" and r.get("task") == task_id
                and r.get("text_digest") == digest
                and r.get("digest_version") == DIGEST_VERSION):
            if best is None or str(r.get("ts") or "") >= str(best.get("ts") or ""):
                best = r
    return best


def score_delta(estimate: dict | None, confirmed: dict) -> dict | None:
    """Per-driver confirmed − estimated, over the drivers both carry. None when
    there is no estimate to compare with — "no basis" is not "no correction"."""
    if not estimate:
        return None
    est = _int_scores(estimate)
    conf = _int_scores(confirmed)
    return {d: conf[d] - est[d] for d in sorted(conf) if d in est}


def record_confirm(task_id: str, task_text: str, confirmed: dict, *,
                   confirmed_via: str, overrides: dict | None = None,
                   frontmatter_proposal: dict | None = None, root=None,
                   task_path=None) -> bool:
    """One row per confirmation. Delta basis, in order: the latest ledger
    estimate for the same task and text digest; else the frontmatter proposal
    the confirm consumed (the text it was made from is unknown, so the basis
    says so); else none. `task_path` scopes the ledger as in record_estimate."""
    if task_path is not None:
        root = project_of(task_path)
        if root is None:
            return False
    try:
        digest = text_digest(task_text)
        est = latest_estimate(task_id, digest, root=root)
        if est is not None:
            basis, basis_scores = "ledger-estimate", est.get("scores")
            estimator, rubric = est.get("estimator"), est.get("rubric_sha")
        elif isinstance(frontmatter_proposal, dict) and frontmatter_proposal.get("scores"):
            basis, basis_scores = "frontmatter-proposal", frontmatter_proposal.get("scores")
            estimator = frontmatter_proposal.get("estimator")
            rubric = frontmatter_proposal.get("rubric_sha")
        else:
            basis, basis_scores, estimator, rubric = "none", None, None, None
        delta = score_delta(basis_scores, confirmed)
        operator = confirmed_via in ("human", "watchtower")
        row = {
            "kind": "confirm",
            "task": task_id,
            "confirmed": _int_scores(confirmed),
            "confirmed_via": confirmed_via,
            "overrides": _int_scores(overrides),
            "operator": operator,
            "operator_adjustment": bool(operator and (
                bool(overrides) or any(v != 0 for v in (delta or {}).values()))),
            "delta_basis": basis,
            "estimate_ts": est.get("ts") if est else None,
            "estimator": estimator,
            "rubric_sha": rubric,
            "delta": delta,
            "text_digest": digest,
            "digest_version": DIGEST_VERSION,
        }
    except Exception as exc:  # noqa: BLE001
        _warn(f"confirm row for {task_id} not built ({type(exc).__name__}: {exc})")
        return False
    return append(row, root)


def find_task_file(task_id: str, root=None) -> Path | None:
    base = _project_root(root) / ".tasks"
    for sub in ("active", "completed"):
        hits = sorted((base / sub).glob(f"{task_id}-*.md"))
        if hits:
            return hits[0]
    return None


def rank_position(task_id: str, rows: list[dict]) -> dict:
    """Where `task_id` sits in ranking rows (as `fw bvp` orders them: bvp_norm
    descending, stable). Pure, so it is tested without the corpus."""
    ordered = sorted(rows, key=lambda r: r.get("bvp_norm") or 0, reverse=True)
    for i, r in enumerate(ordered, start=1):
        if r.get("id") == task_id:
            return {"rank": i, "ranked": len(ordered), "bvp_norm": r.get("bvp_norm"),
                    "bvp_raw": r.get("bvp_raw"), "score_source": r.get("source"),
                    "in_top_n": i <= TOP_N}
    return {"rank": None, "ranked": len(ordered), "bvp_norm": None, "bvp_raw": None,
            "score_source": None, "in_top_n": None}


def _live_rank_rows():
    """The ranking `fw bvp --include-proposed` prints, via the one importable
    copy of its code (lib/bvp_py). Read-only."""
    lib = str(Path(__file__).resolve().parent)
    if lib not in sys.path:
        sys.path.insert(0, lib)
    import bvp_py  # noqa: PLC0415
    mod: Any = bvp_py.load()
    rows, _ = mod.rank_rows(include_proposed=True)
    return list(rows)


def record_start(task_id: str, root=None, rank_rows=None) -> bool:
    """One row when a task moves to started-work. `rank_rows` is injectable for
    tests; by default the live ranking is read. A ranking that cannot be read
    records the row with rank unknown, not a guessed rank. A task id with no
    file in this project records nothing."""
    if rank_rows is None and find_task_file(task_id, root) is None:
        return False
    try:
        err = None
        try:
            rows = rank_rows() if callable(rank_rows) else (
                rank_rows if rank_rows is not None else _live_rank_rows())
        except (Exception, SystemExit) as exc:  # noqa: BLE001 — bvp.sh's body sys.exit()s on a missing policy
            rows, err = None, f"{type(exc).__name__}: {exc}"
        pos = rank_position(task_id, rows) if rows is not None else {
            "rank": None, "ranked": None, "bvp_norm": None, "bvp_raw": None,
            "score_source": None, "in_top_n": None}
        row = {"kind": "start", "task": task_id, "top_n": TOP_N, **pos}
        if err:
            row["rank_error"] = err[:300]
    except Exception as exc:  # noqa: BLE001
        _warn(f"start row for {task_id} not built ({type(exc).__name__}: {exc})")
        return False
    return append(row, root)


def _known(d, keys) -> dict:
    """Only the keys that carry a real number; absent stays absent."""
    out = {}
    if isinstance(d, dict):
        for k in keys:
            v = d.get(k)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out[k] = v
            elif isinstance(v, str) and v.strip():
                out[k] = v.strip()
    return out


def record_close(task_id: str, root=None) -> bool:
    """One row when a task reaches work-completed: the cost inputs that are
    known. Token cost comes from dispatch records (bvp_outcomes); a task with
    none records ``tokens: None`` and ``tokens_attributable: False`` — never 0."""
    try:
        path = find_task_file(task_id, root)
        if path is None:
            return False  # not a task of this project: nothing to measure
        fm, _ = split_task_text(path.read_text(encoding="utf-8", errors="replace"))
        keys = ("blast_radius", "tier", "effort", "t_shirt", "size")
        confirmed_cost = _known(fm.get("cost_estimate"), keys)
        prop = fm.get("cost_estimate_proposed")
        if isinstance(prop, list) and prop:
            prop = prop[-1]
        proposed_cost = _known((prop or {}).get("cost_estimate", prop) if isinstance(prop, dict) else None, keys)
        tokens = None
        try:
            lib = str(Path(__file__).resolve().parent)
            if lib not in sys.path:
                sys.path.insert(0, lib)
            import bvp_outcomes  # noqa: PLC0415
            tokens = bvp_outcomes.cost_for_task(task_id, root=_project_root(root))
        except Exception:  # noqa: BLE001 — unmeasured, recorded as such below
            tokens = None
        comps = fm.get("components")
        row = {
            "kind": "close",
            "task": task_id,
            "workflow_type": fm.get("workflow_type"),
            "created": str(fm.get("created")) if fm.get("created") else None,
            "date_finished": str(fm.get("date_finished")) if fm.get("date_finished") else None,
            "cost_estimate": confirmed_cost or None,
            "cost_estimate_proposed": proposed_cost or None,
            "components_count": len(comps) if isinstance(comps, list) and comps else None,
            "tokens": tokens,
            "tokens_attributable": bool(tokens),
            "bvp_scores": _int_scores(fm.get("bvp_scores")) or None,
        }
    except Exception as exc:  # noqa: BLE001
        _warn(f"close row for {task_id} not built ({type(exc).__name__}: {exc})")
        return False
    return append(row, root)


# ------------------------------------------------------------------- report
def _mean(xs):
    return round(sum(xs) / len(xs), 3) if xs else None


def report(rows: list[dict]) -> dict:
    """Calibration over the ledger. Pure: takes rows, returns numbers."""
    counts = {k: 0 for k in ROW_KINDS}
    for r in rows:
        counts[r["kind"]] = counts.get(r["kind"], 0) + 1

    confirms = [r for r in rows if r["kind"] == "confirm"]
    per_driver: dict[str, list[float]] = {}
    per_est: dict[str, list[float]] = {}
    with_basis = 0
    for r in confirms:
        delta = r.get("delta")
        if not isinstance(delta, dict):
            continue
        with_basis += 1
        key = f"{r.get('estimator') or '?'}@{r.get('rubric_sha') or '?'}"
        for d, v in delta.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                per_driver.setdefault(d, []).append(abs(v))
                per_est.setdefault(key, []).append(abs(v))

    estimates = [r for r in rows if r["kind"] == "estimate"]
    never = 0
    for e in estimates:
        ets = str(e.get("ts") or "")
        if not any(c.get("task") == e.get("task") and str(c.get("ts") or "") >= ets
                   for c in confirms):
            never += 1

    starts = [r for r in rows if r["kind"] == "start"]
    ranked = [s for s in starts if s.get("in_top_n") is not None]
    outside = sum(1 for s in ranked if s.get("in_top_n") is False)

    return {
        "ledger_rows": len(rows),
        "counts": counts,
        "confirms_with_delta_basis": with_basis,
        "mean_abs_correction_per_driver": {
            d: {"mean": _mean(v), "n": len(v)} for d, v in sorted(per_driver.items())},
        "mean_abs_correction_per_estimator": {
            k: {"mean": _mean(v), "n": len(v)} for k, v in sorted(per_est.items())},
        "estimates_never_confirmed": {
            "count": never, "of": len(estimates),
            "share": round(never / len(estimates), 3) if estimates else None},
        "starts_outside_top_n": {
            "count": outside, "of_ranked": len(ranked), "starts": len(starts),
            "top_n": TOP_N,
            "share": round(outside / len(ranked), 3) if ranked else None},
    }


def _fmt_share(block) -> str:
    if block.get("share") is None:
        return "n/a (nothing to measure yet)"
    return f"{block['share'] * 100:.1f}%"


def format_report(rep: dict, path: Path) -> str:
    c = rep["counts"]
    lines = [
        f"BVP telemetry — {path}",
        f"  rows: {rep['ledger_rows']}  (estimate {c['estimate']}, confirm {c['confirm']}, "
        f"start {c['start']}, close {c['close']})",
        "",
        f"Mean absolute correction at confirm (over {rep['confirms_with_delta_basis']} "
        f"confirm(s) with an estimate to compare):",
    ]
    if rep["mean_abs_correction_per_driver"]:
        for d, v in rep["mean_abs_correction_per_driver"].items():
            lines.append(f"  {d:<14} {v['mean']:>6}  (n={v['n']})")
    else:
        lines.append("  none yet")
    lines.append("")
    lines.append("Per estimator@rubric_sha:")
    if rep["mean_abs_correction_per_estimator"]:
        for k, v in rep["mean_abs_correction_per_estimator"].items():
            lines.append(f"  {k:<40} {v['mean']:>6}  (n={v['n']})")
    else:
        lines.append("  none yet")
    n = rep["estimates_never_confirmed"]
    s = rep["starts_outside_top_n"]
    lines += [
        "",
        f"Estimates never confirmed: {n['count']}/{n['of']}  {_fmt_share(n)}",
        f"Started tasks outside the top {s['top_n']}: {s['count']}/{s['of_ranked']} ranked "
        f"({s['starts']} start row(s))  {_fmt_share(s)}",
    ]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    args = argv[1:]
    if not args or args[0] in ("-h", "--help", "help"):
        print("usage: bvp_telemetry.py report [--json] | start T-XXX | close T-XXX")
        return 0
    verb = args[0]
    if verb == "report":
        path = ledger_path()
        rep = report(read_rows(path=path))
        if "--json" in args:
            print(json.dumps({"ledger": str(path), **rep}, indent=2, sort_keys=True))
        else:
            print(format_report(rep, path))
        return 0
    if verb in ("start", "close") and len(args) >= 2:
        # Hook entry points: always exit 0. A telemetry miss is reported on
        # stderr by the recorder; the calling verb must carry on.
        try:
            (record_start if verb == "start" else record_close)(args[1])
        except (Exception, SystemExit) as exc:  # noqa: BLE001
            _warn(f"{verb} row for {args[1]} failed ({type(exc).__name__}: {exc})")
        return 0
    print(f"bvp_telemetry: unknown verb {verb!r}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
