"""T-5449 (T-5444 GO option C, slice 2): reviewer seat health and rung-5 re-seating.

A rung-5 seat that is dispatched but never lands a counted vote stays a required panel member,
so the panel never completes. This module makes the escape a recorded rule the LEDGER decides:

* **Health is computed, never stored** (Safeguard 3). It is derived each time from the signed
  review-dispatch registry, the signed runtime start/completion records and the verdict/refusal
  rows. There is no state file to edit.
* **Only non-verdict outcomes count** (Safeguard 1): a started run-seat dispatch that ended with
  no verdict (signed completion listing none: no output, harness error), that timed out (no
  completion by its signed `complete_by`), or whose format correction round (T-5448) was refused
  on format again. A counted vote of ANY outcome — green, amber, red, escalate, not-evaluated —
  is a verdict and resets the count; so does a refusal that is not a pure format refusal (an
  evidence-content refusal is the reviewer being wrong, not absent). Disagreeing never removes a
  seat. An original format refusal counts only through its correction round (counted once); one
  that never had a correction round is not counted at all. A dispatch that never started is not
  counted: registering a dispatch and not launching it must not make a healthy kind unavailable.
* **Three vendors stay mandatory** (Safeguard 2): an unavailable kind's seat goes to the next
  registry kind whose vendor is not already on the panel; when none is left the panel is short,
  the judge reports the existing degraded state and the criterion stays open. No rung changes.
* **Recovery** (Safeguard 4): REVIEW_SEAT_RECOVERY_DAYS after the last failure the kind is seated
  for one probe (while a probe dispatch is in flight it stays off further panels); immediately
  when its committed registry entry differs from the one its failing dispatches ran under.
* **Thresholds are config keys** (Safeguard 5): REVIEW_SEAT_UNAVAILABLE_AFTER (default 3) and
  REVIEW_SEAT_RECOVERY_DAYS (default 7).

`expected_panel` is the ONE seat-selection function: the judge plans with it and `register_run`
recomputes it and refuses a rung-5 run whose seats differ, so a caller can neither keep an
unavailable kind nor drop a healthy one, nor pick a reviewer.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

UNAVAILABLE_AFTER_KEY = "REVIEW_SEAT_UNAVAILABLE_AFTER"
RECOVERY_DAYS_KEY = "REVIEW_SEAT_RECOVERY_DAYS"
DEFAULT_UNAVAILABLE_AFTER = 3
DEFAULT_RECOVERY_DAYS = 7

AVAILABLE, UNAVAILABLE, PROBE = "available", "unavailable", "probe"
#: Event classes for one dispatch, as seat health sees it.
FAIL, PRESENT, SKIP, IN_FLIGHT = "fail", "present", "skip", "in-flight"

_WORKER_KIND_RE = re.compile(r"--worker-kind\[= \]([A-Za-z0-9_-]+)")


# ── configuration ────────────────────────────────────────────────────────────

def _int_key(root: Path, key: str, default: int, minimum: int) -> int:
    from lib import review_policy
    raw = review_policy.config_value(Path(root), key, str(default)).strip()
    try:
        v = int(raw)
    except ValueError:
        return default
    return v if v >= minimum else default


def unavailable_after(root: Path) -> int:
    """N consecutive non-verdict outcomes that take a kind off rung-5 panels (>= 1, else default)."""
    return _int_key(root, UNAVAILABLE_AFTER_KEY, DEFAULT_UNAVAILABLE_AFTER, 1)


def recovery_days(root: Path) -> int:
    """Days after the last failure before one probe dispatch (>= 1, else default)."""
    return _int_key(root, RECOVERY_DAYS_KEY, DEFAULT_RECOVERY_DAYS, 1)


# ── registry ─────────────────────────────────────────────────────────────────

def seat_backends(registry: list[dict]) -> list[dict]:
    """The registry's SEAT backends, in registry order: internal, no approval required, and a
    worker kind declared in `match:` (`--worker-kind[= ]<kind>`); each carries `kind`. The judge
    (`judge_cli._backends`) and the ledger read seats through this one rule."""
    out = []
    for b in registry or []:
        if not isinstance(b, dict) or b.get("cost_class") == "paid" or b.get("approval_required"):
            continue
        kind = next((m.group(1) for pat in b.get("match") or []
                     for m in [_WORKER_KIND_RE.search(str(pat))] if m), "")
        if kind:
            out.append({**b, "kind": kind})
    return out


_REG_CACHE: dict[tuple[str, str], list[dict] | None] = {}


def committed_registry(root: Path, revision: str = "") -> list[dict] | None:
    """policy/review-backends.yaml AS COMMITTED at `revision` (the ledger's view; T-3580 round 6),
    parsed; None when there is no valid committed registry."""
    from lib import review_cost
    from lib import verdict_ledger as vl
    blob, _where = vl._registry_blob(Path(root), revision)
    if not blob:
        return None
    key = (hashlib.sha256(blob.encode()).hexdigest(), "")
    if key not in _REG_CACHE:
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as fh:
            fh.write(blob)
            tmp = Path(fh.name)
        try:
            _REG_CACHE[key] = review_cost.load_registry(tmp)
        except (review_cost.CostError, OSError, ValueError):
            _REG_CACHE[key] = None
        finally:
            tmp.unlink(missing_ok=True)
    return _REG_CACHE[key]


def entry_fingerprint(registry: list[dict] | None, kind: str) -> str:
    """sha256 over every committed registry entry that runs worker kind `kind` (binary, argv,
    version, model … — the whole entry). '' when the kind has no entry."""
    if not registry:
        return ""
    ents = [b for b in registry if isinstance(b, dict)
            and (b.get("worker_kind") == kind
                 or any(m and m.group(1) == kind for m in
                        (_WORKER_KIND_RE.search(str(p)) for p in b.get("match") or [])))]
    if not ents:
        return ""
    return hashlib.sha256(json.dumps(ents, sort_keys=True, default=str).encode()).hexdigest()


def registry_vendors(registry: list[dict] | None) -> dict[str, str]:
    """{worker kind: vendor} declared by the registry (the one mapping, T-3580 round 5)."""
    return {b["worker_kind"]: b["vendor"] for b in registry or []
            if isinstance(b, dict) and b.get("worker_kind") and b.get("vendor")}


# ── outcomes ─────────────────────────────────────────────────────────────────

def _signed_dispatches(root: Path) -> dict[str, dict]:
    """{dispatch id: first registration} for every correctly signed review dispatch, read once
    (same rule as `verdict_ledger.dispatch_record`: the first registration wins)."""
    import hmac
    from lib import verdict_ledger as vl
    key = vl._dispatch_key(root)
    if key is None:
        return {}
    first: dict[str, dict] = {}
    for r in vl._read(vl.DISPATCHES, root):
        did = str(r.get("dispatch_id") or "")
        if did and did not in first:
            first[did] = r
    out = {}
    for did, rec in first.items():
        try:
            good = hmac.compare_digest(str(rec.get("sig", "")), vl._sign(key, rec))
        except KeyError:
            good = False
        if good and rec.get("task_type") == vl.REVIEW_TASK_TYPE:
            out[did] = rec
    return out


def _row_signed(key: bytes | None, row: dict) -> bool:
    import hmac
    from lib import verdict_ledger as vl
    return bool(key) and hmac.compare_digest(str(row.get("sig", "")), vl._sign_row(key, row))


def _format_only(refs: list[dict]) -> bool:
    from lib import verdict_ledger as vl
    return bool(refs) and all(
        r.get("class") == "verdict-format"
        and str(r.get("reason") or "").startswith(vl._FORMAT_REASON_PREFIXES) for r in refs)


def _classify(key: bytes | None, drec: dict, rows: set[str], refusals: dict[str, list[dict]],
              starts: dict[str, list[dict]], comps: dict[str, list[dict]], now: int
              ) -> tuple[str, str, int]:
    """(class, reason, epoch) for one signed run-seat dispatch."""
    did = str(drec.get("dispatch_id") or "")
    st = [s for s in starts.get(did, []) if _row_signed(key, s) and s.get("wdir") == drec.get("wdir")]
    if len(st) != 1:
        return SKIP, "never started", 0
    epoch = int(st[0].get("epoch") or 0)
    if did in rows:
        return PRESENT, "counted vote", epoch
    refs = refusals.get(did, [])
    if refs:
        if not _format_only(refs):
            return PRESENT, "refused vote (not a format refusal)", epoch
        if drec.get("correction_of"):
            return FAIL, "format refusal after its correction round", epoch
        return SKIP, "format refusal without a correction round", epoch
    cs = [c for c in comps.get(did, []) if _row_signed(key, c) and c.get("source") == "runtime"
          and c.get("session") == did and c.get("wdir") == drec.get("wdir")]
    if len(cs) == 1:
        c = cs[0]
        if c.get("verdicts"):
            return PRESENT, "completion lists verdicts", epoch
        ec = c.get("exit_code")
        return FAIL, (f"no verdict (exit {ec})" if ec == 0 else f"harness error (exit {ec})"), epoch
    if len(cs) > 1:
        return SKIP, "ambiguous completions", epoch
    try:
        due = int(drec.get("complete_by") or "")
    except (TypeError, ValueError):
        return SKIP, "no signed deadline", epoch
    if now > due:
        return FAIL, "timeout (no completion by its signed deadline)", epoch
    return IN_FLIGHT, "in flight", epoch


def _events(root: Path, now: int) -> dict[str, list[dict]]:
    """{worker kind: [event, …]} in signed start order, one per signed, started run-seat review
    dispatch; a format-refused original that has a correction round is represented by its
    correction (counted once)."""
    from lib import verdict_ledger as vl
    root = Path(root)
    key = vl._dispatch_key(root)
    signed = {did: rec for did, rec in _signed_dispatches(root).items()
              if str(rec.get("run_id") or "") and str(rec.get("seat") or "")}
    corrected = {str(r.get("correction_of")) for r in signed.values() if r.get("correction_of")}
    rows = {str(r.get("dispatch_id") or "") for r in vl._read(vl.VERDICTS, root)}
    refusals: dict[str, list[dict]] = {}
    for r in vl._read(vl.REFUSALS, root):
        if r.get("dispatch_id"):
            refusals.setdefault(str(r["dispatch_id"]), []).append(r)
    starts: dict[str, list[dict]] = {}
    comps: dict[str, list[dict]] = {}
    for c in vl._read(vl.COMPLETIONS, root):
        tgt = starts if c.get("kind") == "start" else comps if c.get("kind") == "completion" else None
        if tgt is not None and c.get("dispatch_id"):
            tgt.setdefault(str(c["dispatch_id"]), []).append(c)
    out: dict[str, list[dict]] = {}
    for did, rec in signed.items():
        if did in corrected:
            continue
        cls, why, epoch = _classify(key, rec, rows, refusals, starts, comps, now)
        if cls == SKIP:
            continue
        out.setdefault(str(rec.get("worker_kind") or "claude"), []).append(
            {"dispatch_id": did, "class": cls, "reason": why, "epoch": epoch,
             "revision": str(rec.get("revision") or "")})
    for evs in out.values():
        evs.sort(key=lambda e: (e["epoch"], e["dispatch_id"]))
    return out


def _now(now: float | None) -> int:
    from lib import verdict_ledger as vl
    return int(vl._clock() if now is None else now)


def _iso(epoch: int) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(int(epoch), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if epoch else ""


def _kind_state(root: Path, kind: str, evs: list[dict], n: int, days: int, now: int,
                registry: list[dict] | None) -> dict:
    streak: list[dict] = []
    in_flight_after = False
    for e in reversed(evs):
        if e["class"] == IN_FLIGHT:
            if not streak:
                in_flight_after = True
            continue
        if e["class"] != FAIL:
            break
        streak.append(e)
    streak.reverse()
    out = {"kind": kind, "consecutive": len(streak), "since": "", "reason": "", "state": AVAILABLE}
    if len(streak) < n:
        if streak:
            out["reason"] = f"{len(streak)} consecutive non-verdict outcome(s): {streak[-1]['reason']}"
        return out
    last = streak[-1]
    out["since"] = _iso(streak[n - 1]["epoch"])
    out["reason"] = (f"{len(streak)} consecutive non-verdict outcomes; last: {last['reason']} "
                     f"(dispatch {last['dispatch_id']})")
    now_fp = entry_fingerprint(registry, kind)
    ran_fp = entry_fingerprint(committed_registry(root, last["revision"]), kind) if last["revision"] else ""
    if now_fp and ran_fp and now_fp != ran_fp:
        state, why = PROBE, "registry entry changed since its last failure"
    elif now - int(last["epoch"]) >= days * 86400:
        state, why = PROBE, f"{days} day(s) since its last failure"
    else:
        state, why = UNAVAILABLE, ""
    if state == PROBE and in_flight_after:
        state, why = UNAVAILABLE, "probe dispatch in flight"
    out["state"] = state
    if why:
        out["reason"] += f"; {why}" + ("" if state == UNAVAILABLE else " — seated for one probe")
    return out


def seat_health(root: Path, now: float | None = None, revision: str = "") -> list[dict]:
    """Read API (T-5450 `fw doctor`): one entry per seat kind in the registry committed at
    `revision` (default HEAD) — {kind, vendor, state, consecutive, since, reason}. `state` is
    `available`, `unavailable` (off rung-5 panels) or `probe` (seated again once)."""
    root = Path(root)
    t = _now(now)
    reg = committed_registry(root, revision)
    n, days = unavailable_after(root), recovery_days(root)
    evs = _events(root, t)
    vend = registry_vendors(reg)
    seen, out = set(), []
    for b in seat_backends(reg or []):
        k = b["kind"]
        if k in seen:
            continue
        seen.add(k)
        st = _kind_state(root, k, evs.get(k, []), n, days, t, reg)
        st["vendor"] = vend.get(k, "")
        out.append({key: st[key] for key in ("kind", "vendor", "state", "consecutive", "since", "reason")})
    return out


def unavailable_kinds(root: Path, now: float | None = None, revision: str = "") -> dict[str, str]:
    """{kind: reason} for the kinds currently off rung-5 panels."""
    return {h["kind"]: h["reason"] for h in seat_health(root, now, revision) if h["state"] == UNAVAILABLE}


# ── panel selection (the ONE function) ───────────────────────────────────────

def panel_seats(backends: list[dict], want: int, unavailable: set[str] | dict,
                vendors: dict[str, str]) -> list[dict]:
    """The rung-5 panel's backends from `backends` (registry order, exclusions applied): the first
    `want`, unchanged when none is unavailable. Otherwise the unavailable kinds' seats are dropped
    and filled from the rest of the registry, in order, by kinds that are not unavailable and whose
    declared vendor is not already on the panel. May return fewer than `want` (degraded)."""
    base = backends[:want]
    if not any(b["kind"] in unavailable for b in base):
        return list(base)
    chosen = [b for b in base if b["kind"] not in unavailable]
    have = {vendors.get(b["kind"], "") for b in chosen} - {""}
    for b in backends[want:]:
        if len(chosen) >= want:
            break
        v = vendors.get(b["kind"], "")
        if b["kind"] in unavailable or not v or v in have:
            continue
        chosen.append(b)
        have.add(v)
    order = {id(b): i for i, b in enumerate(backends)}
    return sorted(chosen, key=lambda b: order[id(b)])


def expected_panel(root: Path, revision: str, want: int, excluded: set[str] | frozenset = frozenset(),
                   now: float | None = None, backends: list[dict] | None = None) -> dict:
    """{'backends': [...], 'seats': [seat ids incl. `seat-N` placeholders], 'unavailable': {kind:
    reason}} for a rung-5 panel at `revision`. `backends` defaults to the committed registry's
    seat backends (the ledger's view)."""
    reg = committed_registry(root, revision)
    seats = seat_backends(reg or []) if backends is None else list(backends)
    seats = [b for b in seats if b["kind"] not in set(excluded)]
    unav = unavailable_kinds(root, now, revision)
    chosen = panel_seats(seats, want, unav, registry_vendors(reg))
    ids = [b["id"] for b in chosen] + [f"seat-{i + 1}" for i in range(len(chosen), want)]
    return {"backends": chosen, "seats": ids,
            "unavailable": {k: v for k, v in unav.items() if k in {b["kind"] for b in seats}}}


# ── ledger checks for run registration ───────────────────────────────────────

def _image_run(root: Path, task_id: str, acs: list[int]) -> bool:
    """Is any of the run's criteria judged on images? Asked through the judge's own partition."""
    from lib.reviewer import judge_cli
    data = judge_cli._load_task(task_id, Path(root))
    if not data:
        return False
    judged, _op = judge_cli._partition(data, Path(root), task_id)
    return any(c["ac_index"] in set(acs) and judge_cli.is_image_evidence(c) for c in judged)


def _outcome_run(root: Path, task_id: str, acs: list[int]) -> bool:
    """T-5485: is any of the run's criteria act-outcome-observable? Asked through the judge's own
    partition, the same way as `_image_run`."""
    from lib.reviewer import judge_cli
    data = judge_cli._load_task(task_id, Path(root))
    if not data:
        return False
    judged, _op = judge_cli._partition(data, Path(root), task_id)
    return any(c["ac_index"] in set(acs) and c.get("class") == judge_cli.OUTCOME_CLASS
               for c in judged)


def _not_checkable(root: Path, row: dict) -> bool:
    """T-5294: a verdict/1 vote that fails its own evidence check counts as no evaluation."""
    from lib import verdict_ledger as vl
    ctx = vl._task_ctx(root, str(row.get("task") or ""))
    if ctx is None:
        return False
    crit = next((c for c in vl.human_criteria(ctx.text) if c.index == row.get("ac")), None)
    return bool(vl.not_checkable_reasons(row, ctx, crit))


def exclusion_fault(root: Path, task_id: str, acs: list[int], kind: str, revision: str) -> str:
    """'' when excluding worker kind `kind` from a rung-5 run is justified by signed records:
    (vision, T-4944/T-5209) the run judges images and the registry committed at `revision` does
    not declare the kind `vision: true`; (no shell, T-5485) the run judges an act-outcome-observable
    criterion and the kind is in verdict_ledger.NO_SHELL_KINDS; or (reassignment, T-3986/T-3852/T-5294) a signed, started
    dispatch of that kind for this task left no counted vote for one of the run's criteria other
    than not-evaluated or a vote that fails its own evidence check, in a signed run of this task that
    judged that criterion (T-5456). Otherwise why not — an exclusion is never the caller's choice."""
    from lib import verdict_ledger as vl
    root = Path(root)
    if vl.kind_vision(root, revision).get(kind) is not True and _image_run(root, task_id, acs):
        return ""
    # T-5485: (no shell) the run judges an act-outcome-observable criterion, which goes green only
    # on read-only command evidence, and the kind's pinned launch cannot run commands.
    if kind in vl.NO_SHELL_KINDS and _outcome_run(root, task_id, acs):
        return ""
    rows: dict[str, list[dict]] = {}
    for r in vl._read(vl.VERDICTS, root):
        rows.setdefault(str(r.get("dispatch_id") or ""), []).append(r)
    key = vl._dispatch_key(root)
    starts: dict[str, list[dict]] = {}
    for c in vl._read(vl.COMPLETIONS, root):
        if c.get("kind") == "start" and c.get("dispatch_id"):
            starts.setdefault(str(c["dispatch_id"]), []).append(c)
    runs: dict[str, dict | None] = {}
    for did, rec in _signed_dispatches(root).items():
        if rec.get("task") != task_id or str(rec.get("worker_kind") or "claude") != kind \
                or not rec.get("run_id"):
            continue
        st = starts.get(did, [])
        if len(st) != 1 or not _row_signed(key, st[0]) or st[0].get("wdir") != rec.get("wdir"):
            continue
        # T-5456: the dispatch must have sat a SIGNED run of this task that judged the criterion.
        # No row for a criterion its run never asked about says nothing about that criterion.
        rid = str(rec["run_id"])
        if rid not in runs:
            runs[rid] = vl._verified_run(root, rid)[0]
        run = runs[rid]
        if not run or run.get("task") != task_id:
            continue
        for ac in acs:
            if ac not in set(run.get("acs") or []):
                continue
            mine = [x for x in rows.get(did, []) if x.get("ac") == ac]
            if all(x.get("outcome") == vl.NOT_EVALUATED or _not_checkable(root, x) for x in mine):
                return ""
    return (f"worker kind {kind!r} is excluded from this run, but no signed record justifies it "
            f"(it can see images, or the run judges none; it can run commands, or the run judges "
            f"no act-outcome-observable criterion; and no started dispatch of it for "
            f"{task_id}, in a run that judged criteria {sorted(acs)}, failed to vote on them)")


def run_seats_fault(root: Path, task_id: str, acs: list[int], seats: list[dict], revision: str,
                    excluded: list[str], want: int) -> tuple[str, dict]:
    """('', expected) when a rung-5 run's `seats` are exactly the panel `expected_panel` computes;
    (why, expected) otherwise."""
    for k in excluded:
        why = exclusion_fault(root, task_id, acs, k, revision)
        if why:
            return why, {}
    exp = expected_panel(root, revision, want, set(excluded))
    got = [str(s.get("seat") or "") for s in seats]
    if sorted(got) != sorted(exp["seats"]):
        unav = "; ".join(f"{k}: {v}" for k, v in sorted(exp["unavailable"].items())) or "none"
        return (f"a rung-5 panel's seats are the ledger's decision: expected {exp['seats']}, got "
                f"{got} (unavailable kinds: {unav}; excluded: {sorted(excluded) or 'none'}) — "
                f"T-5449"), exp
    return "", exp
