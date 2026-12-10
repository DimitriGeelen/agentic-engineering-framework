#!/usr/bin/env python3
"""Focus anchor, slice 1 (T-5665; T-5016 GO 2026-11-17, operator answers IW-1..IW-5).

One operator-owned file holds what the project is for right now, in the operator's own
words, so task focus, arc focus and the handover have something to be checked against:

    .context/project/anchor.yaml          the current anchor (schema below)
    .context/project/anchor-history.jsonl every previous version, append-only (1409 (g):
                                          history in its own file, never in the anchor)

SCHEMA (schema: 1)
  check_question  the question every proposal answers ("What helps us most right now?")
  operator        {words, date}  the operator's verbatim words and date of the last change
  confirmed       date the operator last confirmed the anchor is current (1409 (e))
  goals[0..3]     ranked 1..n: {rank, text, words, date, measure?: {ref, date},
                  arcs?: [slug], tasks?: [T-NNN]}. Counts and states are never written as
                  text; a goal refers to a dated measurement instead (1409 lesson a).
  asks[]          {id A-NNN, date, words (verbatim), restatement, source, kind, status,
                  answer_to?, serving_task?, closed?: {date, words}}
                  kind: ask | decision | delegation | commitment | request-to-other (1409
                  (b)-(d)); status: open | done | dropped | delegated (1409 (c)).
  parked[]        {item, reason, date}
  never[]         {item, date}
  revision        number of changes; equals the number of history rows

WHO WRITES. Every verb that changes the file (goal, drop-goal, park, unpark, never,
close-ask, confirm, question, set) is the operator's act. It is refused under agent
control (CLAUDECODE / AI_AGENT), --i-am-human included, like the recorded-ruling ledger
(T-5235); the Bash text gate and the Write/Edit guard refuse agent writes to both files.
Agents may --dry-run. Recording a new open ask is slice 4 (T-5668), not here.

CHECK. `fw anchor check` asks whether the current task focus and arc focus SERVE a goal
(a link, not equality — 1409 lesson c): the task is listed on a goal, its arc_id is one of
a goal's arcs, or it is the serving task of an open ask; the arc focus serves when it is
one of a goal's arcs. It names the focus file it read (per-session focus, 1409 (f)). It
informs and never blocks. Exit: 0 serves, or nothing to check (no anchor, no goals, no
focus); 1 something focused serves no goal (information: ask the operator once whether to
continue, park, or change the anchor); 2 the anchor or its history is invalid.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

ANCHOR = ".context/project/anchor.yaml"
HISTORY = ".context/project/anchor-history.jsonl"
SCHEMA = 1
MAX_GOALS = 3
ASK_KINDS = ("ask", "decision", "delegation", "commitment", "request-to-other")
ASK_STATUSES = ("open", "done", "dropped", "delegated")
CLOSE_STATUSES = ("done", "dropped", "delegated")
DEFAULT_QUESTION = "What helps us most right now?"
CONFIRM_STALE_DAYS = 14
ASK_STALE_HOURS = 48
MAX_LEN = 2000

_TASK_RE = re.compile(r"^T-\d+$")
_ASK_RE = re.compile(r"^A-\d{3,}$")
_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ][0-9:.]+Z?)?$")
# A count written as text ("64 unscanned units"): 1409 lesson (a). Warned, not refused.
_COUNT_RE = re.compile(r"\b\d{2,}\b")


class Refused(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _under_agent_control() -> bool:
    return os.environ.get("CLAUDECODE") == "1" or bool(os.environ.get("AI_AGENT", "").strip())


def _fwc(args: str) -> str:
    try:
        from lib.fw_command import user_command  # noqa: PLC0415
        return user_command(args)
    except Exception:  # noqa: BLE001 — printing a hint must never fail the verb
        return f"bin/fw {args}"


def empty() -> dict:
    return {"schema": SCHEMA, "revision": 0, "check_question": DEFAULT_QUESTION,
            "operator": {"words": "", "date": ""}, "confirmed": "", "goals": [],
            "asks": [], "parked": [], "never": []}


# ── validation ────────────────────────────────────────────────────────────────

def _s(v) -> bool:
    return isinstance(v, str) and bool(v.strip()) and len(v) <= MAX_LEN


def _date(v) -> bool:
    return isinstance(v, str) and bool(_DATE_RE.match(v.strip()))


def validate(a) -> tuple[list[str], list[str]]:
    """(errors, warnings). Errors make the anchor invalid; warnings only inform."""
    errs: list[str] = []
    warns: list[str] = []
    if not isinstance(a, dict):
        return ["anchor is not a mapping"], []
    known = set(empty())
    extra = sorted(set(a) - known)
    if extra:
        errs.append(f"unknown field(s): {', '.join(extra)}")
    if a.get("schema") != SCHEMA:
        errs.append(f"schema must be {SCHEMA}, got {a.get('schema')!r}")
    rev = a.get("revision")
    if not isinstance(rev, int) or isinstance(rev, bool) or rev < 0:
        errs.append(f"revision must be a non-negative integer, got {rev!r}")
    if not _s(a.get("check_question")):
        errs.append("check_question is required")
    op = a.get("operator")
    if not isinstance(op, dict) or set(op) - {"words", "date"}:
        errs.append("operator must be {words, date}")
    elif rev:
        if not _s(op.get("words")):
            errs.append("operator.words (verbatim) is required")
        if not _date(op.get("date")):
            errs.append(f"operator.date is not a date: {op.get('date')!r}")
    conf = a.get("confirmed")
    if conf not in ("", None) and not _date(conf):
        errs.append(f"confirmed is not a date: {conf!r}")
    for key in ("goals", "asks", "parked", "never"):
        if not isinstance(a.get(key), list):
            errs.append(f"{key} must be a list")
    if errs:
        return errs, warns

    goals = a["goals"]
    if len(goals) > MAX_GOALS:
        errs.append(f"at most {MAX_GOALS} goals, got {len(goals)}")
    for i, g in enumerate(goals, 1):
        if not isinstance(g, dict):
            errs.append(f"goal {i} is not a mapping")
            continue
        extra = set(g) - {"rank", "text", "words", "date", "measure", "arcs", "tasks"}
        if extra:
            errs.append(f"goal {i}: unknown field(s) {', '.join(sorted(extra))}")
        if g.get("rank") != i:
            errs.append(f"goal {i}: rank must be {i} (ranked 1..n in order), got {g.get('rank')!r}")
        for k in ("text", "words"):
            if not _s(g.get(k)):
                errs.append(f"goal {i}: {k} is required")
        if not _date(g.get("date")):
            errs.append(f"goal {i}: date is not a date: {g.get('date')!r}")
        m = g.get("measure")
        if m is not None:
            if not isinstance(m, dict) or not _s(m.get("ref")) or not _date(m.get("date")):
                errs.append(f"goal {i}: measure must be {{ref, date}}")
        elif isinstance(g.get("text"), str) and _COUNT_RE.search(g["text"]):
            warns.append(f"goal {i} states a number as text; refer to a dated measurement "
                         "(measure: {ref, date}) instead (1409 lesson a)")
        for k, rx in (("arcs", _SLUG_RE), ("tasks", _TASK_RE)):
            v = g.get(k, [])
            if not isinstance(v, list) or not all(isinstance(x, str) and rx.match(x) for x in v):
                errs.append(f"goal {i}: {k} must be a list of {'arc slugs' if k == 'arcs' else 'T-NNN'}")

    seen: set[str] = set()
    for i, k in enumerate(a["asks"], 1):
        if not isinstance(k, dict):
            errs.append(f"ask {i} is not a mapping")
            continue
        extra = set(k) - {"id", "date", "words", "restatement", "source", "kind", "status",
                          "answer_to", "serving_task", "closed"}
        if extra:
            errs.append(f"ask {i}: unknown field(s) {', '.join(sorted(extra))}")
        aid = k.get("id")
        if not isinstance(aid, str) or not _ASK_RE.match(aid):
            errs.append(f"ask {i}: id must be A-NNN, got {aid!r}")
        elif aid in seen:
            errs.append(f"ask {i}: duplicate id {aid}")
        else:
            seen.add(aid)
        for f in ("words", "source"):
            if not _s(k.get(f)):
                errs.append(f"ask {aid}: {f} is required")
        if k.get("restatement") is not None and not isinstance(k.get("restatement"), str):
            errs.append(f"ask {aid}: restatement must be text")
        if not _date(k.get("date")):
            errs.append(f"ask {aid}: date is not a date: {k.get('date')!r}")
        if k.get("kind", "ask") not in ASK_KINDS:
            errs.append(f"ask {aid}: kind must be one of {', '.join(ASK_KINDS)}")
        st = k.get("status")
        if st not in ASK_STATUSES:
            errs.append(f"ask {aid}: status must be one of {', '.join(ASK_STATUSES)}, got {st!r}")
        st_task = k.get("serving_task")
        if st_task not in (None, "") and not (isinstance(st_task, str) and _TASK_RE.match(st_task)):
            errs.append(f"ask {aid}: serving_task must be T-NNN")
        cl = k.get("closed")
        if st in CLOSE_STATUSES:
            if not isinstance(cl, dict) or not _s(cl.get("words")) or not _date(cl.get("date")):
                errs.append(f"ask {aid}: status {st} needs closed: {{date, words}} (the operator's words)")
        elif cl not in (None, {}):
            errs.append(f"ask {aid}: an open ask has no closed block")

    for key, fields in (("parked", ("item", "reason")), ("never", ("item",))):
        for i, p in enumerate(a[key], 1):
            if not isinstance(p, dict):
                errs.append(f"{key} {i} is not a mapping")
                continue
            extra = set(p) - set(fields) - {"date"}
            if extra:
                errs.append(f"{key} {i}: unknown field(s) {', '.join(sorted(extra))}")
            for f in fields:
                if not _s(p.get(f)):
                    errs.append(f"{key} {i}: {f} is required")
            if not _date(p.get("date")):
                errs.append(f"{key} {i}: date is not a date: {p.get('date')!r}")
    return errs, warns


# ── storage ───────────────────────────────────────────────────────────────────

def _committed(root: Path, rel: str) -> str | None:
    try:
        p = subprocess.run(["git", "-C", str(root), "show", f"HEAD:{rel}"],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout if p.returncode == 0 else None


def load_history(root: Path) -> tuple[list[dict], str]:
    """(rows, problem). The history only grows: the committed version must be a prefix."""
    p = root / HISTORY
    if not p.exists():
        return [], ""
    raw = p.read_text(encoding="utf-8", errors="replace")
    committed = _committed(root, HISTORY)
    if committed and not raw.startswith(committed):
        return [], f"{HISTORY} differs from its committed version (history is append-only)"
    rows = []
    for n, line in enumerate(raw.splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except ValueError:
            return [], f"{HISTORY} line {n} is not JSON"
        if not isinstance(r, dict) or not {"ts", "revision", "action", "words", "previous"} <= set(r):
            return [], f"{HISTORY} line {n} is missing fields"
        rows.append(r)
    for i, r in enumerate(rows, 1):
        if r["revision"] != i:
            return [], f"{HISTORY} line {i} has revision {r['revision']!r}, expected {i}"
    return rows, ""


def load(root: Path) -> tuple[dict | None, list[str], list[str]]:
    """(anchor or None when absent, errors, warnings)."""
    p = root / ANCHOR
    if not p.exists():
        return None, [], []
    try:
        a = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        return None, [f"{ANCHOR} is not YAML: {e}"], []
    errs, warns = validate(a)
    rows, problem = load_history(root)
    if problem:
        errs.append(problem)
    elif not errs and len(rows) != a["revision"]:
        errs.append(f"anchor revision {a['revision']} but {len(rows)} history row(s): "
                    "a change was made outside `fw anchor`")
    return a, errs, warns


def _write(root: Path, new: dict, action: str, words: str, dry_run: bool) -> dict:
    if not dry_run and _under_agent_control():
        raise Refused("changing the focus anchor is the operator's act (T-5665, T-5016 IW-2); it "
                      "is refused under agent control (CLAUDECODE / AI_AGENT), --i-am-human "
                      "included. An agent may only --dry-run. Operator: run it in your own "
                      "terminal")
    words = (words or "").strip()
    if not words or len(words) > MAX_LEN:
        raise Refused("--words is required: the operator's verbatim words for this change")
    cur, errs, _w = load(root)
    if errs:
        raise Refused("the anchor refuses: " + "; ".join(errs))
    prev = cur if cur is not None else None
    new = copy.deepcopy(new)
    new["revision"] = (prev or {}).get("revision", 0) + 1
    new["operator"] = {"words": words, "date": _today()}
    errs, warns = validate(new)
    if errs:
        raise Refused("the new anchor would be invalid: " + "; ".join(errs))
    row = {"ts": _now(), "revision": new["revision"], "action": action, "words": words,
           "by": os.environ.get("USER") or "operator", "previous": prev}
    if dry_run:
        return {"anchor": new, "history": row, "warnings": warns, "dry_run": True}
    (root / ANCHOR).parent.mkdir(parents=True, exist_ok=True)
    with (root / HISTORY).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")
    tmp = root / (ANCHOR + ".tmp")
    tmp.write_text("# Focus anchor (T-5665). Operator-owned: change it only with `fw anchor`.\n"
                   + yaml.safe_dump(new, sort_keys=False, allow_unicode=True), encoding="utf-8")
    os.replace(tmp, root / ANCHOR)
    return {"anchor": new, "history": row, "warnings": warns}


def _base(root: Path) -> dict:
    cur, errs, _w = load(root)
    if errs:
        raise Refused("the anchor refuses: " + "; ".join(errs))
    return copy.deepcopy(cur) if cur is not None else empty()


# ── operator verbs ────────────────────────────────────────────────────────────

def set_goal(root: Path, rank: int, text: str, words: str, *, measure_ref: str = "",
             measure_date: str = "", arcs=(), tasks=(), dry_run: bool = False) -> dict:
    a = _base(root)
    goals = a["goals"]
    if not isinstance(rank, int) or rank < 1 or rank > min(len(goals) + 1, MAX_GOALS):
        raise Refused(f"--rank must be 1..{min(len(goals) + 1, MAX_GOALS)} "
                      f"(up to {MAX_GOALS} ranked goals, no gaps)")
    g = {"rank": rank, "text": (text or "").strip(), "words": words.strip() if words else "",
         "date": _today()}
    if measure_ref or measure_date:
        g["measure"] = {"ref": measure_ref, "date": measure_date}
    if arcs:
        g["arcs"] = list(arcs)
    if tasks:
        g["tasks"] = list(tasks)
    if rank <= len(goals):
        goals[rank - 1] = g
    else:
        goals.append(g)
    return _write(root, a, f"goal {rank}", words, dry_run)


def drop_goal(root: Path, rank: int, words: str, *, dry_run: bool = False) -> dict:
    a = _base(root)
    if not 1 <= rank <= len(a["goals"]):
        raise Refused(f"no goal {rank}")
    del a["goals"][rank - 1]
    for i, g in enumerate(a["goals"], 1):
        g["rank"] = i
    return _write(root, a, f"drop-goal {rank}", words, dry_run)


def park(root: Path, item: str, reason: str, words: str, *, dry_run: bool = False) -> dict:
    a = _base(root)
    a["parked"].append({"item": (item or "").strip(), "reason": (reason or "").strip(),
                        "date": _today()})
    return _write(root, a, "park", words, dry_run)


def unpark(root: Path, item: str, words: str, *, dry_run: bool = False) -> dict:
    a = _base(root)
    keep = [p for p in a["parked"] if p.get("item") != item]
    if len(keep) == len(a["parked"]):
        raise Refused(f"nothing parked as {item!r}")
    a["parked"] = keep
    return _write(root, a, "unpark", words, dry_run)


def never(root: Path, item: str, words: str, *, dry_run: bool = False) -> dict:
    a = _base(root)
    a["never"].append({"item": (item or "").strip(), "date": _today()})
    return _write(root, a, "never", words, dry_run)


def close_ask(root: Path, ask_id: str, status: str, words: str, *, dry_run: bool = False) -> dict:
    if status not in CLOSE_STATUSES:
        raise Refused(f"--status must be one of {', '.join(CLOSE_STATUSES)}")
    a = _base(root)
    k = next((x for x in a["asks"] if x.get("id") == ask_id), None)
    if k is None:
        raise Refused(f"no ask {ask_id}")
    if k.get("status") != "open":
        raise Refused(f"ask {ask_id} is already {k.get('status')}")
    k["status"] = status
    k["closed"] = {"date": _today(), "words": (words or "").strip()}
    return _write(root, a, f"close-ask {ask_id} {status}", words, dry_run)


def confirm(root: Path, words: str, *, dry_run: bool = False) -> dict:
    a = _base(root)
    a["confirmed"] = _today()
    return _write(root, a, "confirm", words, dry_run)


def set_question(root: Path, question: str, words: str, *, dry_run: bool = False) -> dict:
    a = _base(root)
    a["check_question"] = (question or "").strip()
    return _write(root, a, "question", words, dry_run)


def set_from_file(root: Path, path: str, words: str, *, dry_run: bool = False) -> dict:
    try:
        new = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
        raise Refused(f"cannot read {path}: {e}") from e
    if not isinstance(new, dict):
        raise Refused(f"{path} is not a YAML mapping")
    base = empty()
    base.update({k: v for k, v in new.items() if k not in ("revision", "operator")})
    return _write(root, base, "set", words, dry_run)


# ── reading: show / check ─────────────────────────────────────────────────────

def _parse_day(s: str) -> datetime | None:
    try:
        return datetime.strptime(str(s)[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def open_asks(a: dict, now: datetime | None = None) -> list[tuple[dict, float | None]]:
    """Open asks, oldest first, with their age in hours."""
    now = now or datetime.now(timezone.utc)
    out = []
    for k in a.get("asks", []):
        if k.get("status") == "open":
            d = _parse_day(k.get("date", ""))
            out.append((k, (now - d).total_seconds() / 3600 if d else None))
    return sorted(out, key=lambda t: -(t[1] or 0))


def render(a: dict, history: list[dict] | None = None, warnings=()) -> str:
    L = ["FOCUS ANCHOR (operator-owned; change with `fw anchor`)", ""]
    if a["goals"]:
        L.append("Goals (ranked):")
        for g in a["goals"]:
            L.append(f"  {g['rank']}. {g['text']}")
            L.append(f"     operator, {g['date']}: \"{g['words']}\"")
            if g.get("measure"):
                L.append(f"     measured: {g['measure']['ref']} ({g['measure']['date']})")
            links = [f"arc {x}" for x in g.get("arcs", [])] + list(g.get("tasks", []))
            if links:
                L.append(f"     served by: {', '.join(links)}")
    else:
        L.append("Goals: none set")
    L += ["", f"Check question: {a['check_question']}"]
    oa = open_asks(a)
    L.append("")
    if oa:
        L.append("Open asks (oldest first):")
        for k, h in oa:
            age = f"{h:.0f}h" if h is not None else "?"
            L.append(f"  {k['id']} [{k.get('kind', 'ask')}] {k['date']} ({age}, {k['source']}): \"{k['words']}\"")
            if k.get("answer_to"):
                L.append(f"     answer to: {k['answer_to']}")
            if k.get("restatement"):
                L.append(f"     restated: {k['restatement']}")
    else:
        L.append("Open asks: none")
    closed = [k for k in a["asks"] if k.get("status") != "open"]
    if closed:
        L.append(f"Closed asks: {len(closed)} ({', '.join(k['id'] + ' ' + k['status'] for k in closed[-5:])})")
    if a["parked"]:
        L += ["", "Parked (never propose these):"]
        L += [f"  - {p['item']} — {p['reason']} ({p['date']})" for p in a["parked"]]
    if a["never"]:
        L += ["", "Never:"]
        L += [f"  - {p['item']} ({p['date']})" for p in a["never"]]
    op = a["operator"]
    L += ["", f"Last change: revision {a['revision']}, {op.get('date') or '-'}: \"{op.get('words') or ''}\"",
          f"Confirmed: {a.get('confirmed') or 'never'}"]
    if history:
        L.append("Recent changes:")
        L += [f"  r{r['revision']} {r['ts']} {r['action']}: \"{r['words']}\"" for r in history[-3:]]
    for w in warnings:
        L.append(f"WARN: {w}")
    return "\n".join(L)


def focus_file(root: Path) -> tuple[Path, str]:
    """The focus file this session reads, mirroring lib/paths.sh fw_focus_file (T-3422)."""
    d = root / ".context" / "working"
    if os.environ.get("FW_SESSION_SCOPED_FOCUS", "0") == "1":
        key = os.environ.get("FW_FOCUS_SESSION_KEY") or os.environ.get("TERMLINK_SESSION") \
            or str(os.getppid())
        key = re.sub(r"[^a-zA-Z0-9_-]", "-", key)
        p = d / f"focus.{key}.yaml"
        if p.exists():
            return p, f"session {key}"
        return d / "focus.yaml", f"shared (session {key} has no own focus)"
    return d / "focus.yaml", "shared"


def _yaml_field(path: Path, key: str) -> str:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return ""
    v = data.get(key) if isinstance(data, dict) else None
    return str(v).strip() if v not in (None, "null") else ""


def _task_arc(root: Path, task_id: str) -> str:
    for sub in ("active", "completed"):
        for p in sorted((root / ".tasks" / sub).glob(f"{task_id}-*.md")):
            text = p.read_text(encoding="utf-8", errors="replace")
            m = re.match(r"^---\n(.*?)\n---", text, re.S)
            if not m:
                return ""
            try:
                fm = yaml.safe_load(m.group(1)) or {}
            except yaml.YAMLError:
                return ""
            return str(fm.get("arc_id") or "").strip()
    return ""


def check(root: Path) -> tuple[int, list[str]]:
    a, errs, warns = load(root)
    if errs:
        return 2, ["anchor invalid: " + e for e in errs]
    if a is None:
        return 0, ["No focus anchor set: nothing to check. Operator: "
                   + _fwc('anchor goal --rank 1 --text "..." --words "..."')]
    lines: list[str] = []
    rc = 0
    goals = a["goals"]
    ff, scope = focus_file(root)
    task = _yaml_field(ff, "current_task")
    arc = _yaml_field(root / ".context" / "working" / "arc-focus.yaml", "current_arc")
    if not goals:
        lines.append("Anchor has no goals: nothing to check against.")
    else:
        def serving_goal_for_arc(slug: str):
            return next((g for g in goals if slug and slug in g.get("arcs", [])), None)
        if task:
            g = next((g for g in goals if task in g.get("tasks", [])), None)
            how = "listed on the goal"
            if g is None:
                t_arc = _task_arc(root, task)
                g = serving_goal_for_arc(t_arc)
                how = f"via its arc {t_arc}"
            ask = next((k for k in a["asks"] if k.get("status") == "open"
                        and k.get("serving_task") == task), None)
            if g is not None:
                lines.append(f"Task focus {task} ({scope}, {ff.name}): serves goal {g['rank']} ({how}).")
            elif ask is not None:
                lines.append(f"Task focus {task} ({scope}, {ff.name}): serves open ask {ask['id']}.")
            else:
                rc = 1
                lines.append(f"Task focus {task} ({scope}, {ff.name}): serves no anchor goal or open ask.")
        else:
            lines.append(f"Task focus: none ({scope}, {ff.name}).")
        if arc:
            g = serving_goal_for_arc(arc)
            if g is not None:
                lines.append(f"Arc focus {arc}: serves goal {g['rank']}.")
            else:
                rc = 1
                lines.append(f"Arc focus {arc}: serves no anchor goal.")
        else:
            lines.append("Arc focus: none.")
        if rc:
            lines.append("Ask the operator once: continue, park it, or change the anchor? "
                         f"Check question: {a['check_question']}")
    now = datetime.now(timezone.utc)
    conf = _parse_day(a.get("confirmed") or "")
    if conf is None or (now - conf).days > CONFIRM_STALE_DAYS:
        lines.append(f"Note: anchor not confirmed in the last {CONFIRM_STALE_DAYS} days "
                     f"(confirmed: {a.get('confirmed') or 'never'}).")
    stale = [k for k, h in open_asks(a, now) if h is not None and h > ASK_STALE_HOURS]
    if stale:
        lines.append(f"Note: {len(stale)} open ask(s) older than {ASK_STALE_HOURS}h: "
                     + ", ".join(k["id"] for k in stale))
    lines += [f"WARN: {w}" for w in warns]
    return rc, lines


# ── slice 2 (T-5666): session start, handover, operator pending ──────────────
# Everything below reads the anchor and renders at call time: ages, day counts and the
# number of goals are computed here, never stored as text (1409 lesson a).

def _is_empty(a: dict | None) -> bool:
    return a is None or not (a.get("goals") or a.get("parked") or a.get("never")
                             or any(k.get("status") == "open" for k in a.get("asks", [])))


def _short(s: str, n: int = 140) -> str:
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def stale_notes(a: dict, now: datetime | None = None) -> list[str]:
    """One line per thing the operator should see first: an anchor not confirmed for
    CONFIRM_STALE_DAYS, and each open ask older than ASK_STALE_HOURS."""
    now = now or datetime.now(timezone.utc)
    out = []
    conf = _parse_day(a.get("confirmed") or "")
    if conf is None:
        out.append("! Anchor not confirmed (confirmed: never). Operator: "
                   + _fwc('anchor confirm --words "..."'))
    elif (now - conf).days > CONFIRM_STALE_DAYS:
        out.append(f"! Anchor not confirmed for {(now - conf).days} days (since {a['confirmed']}). "
                   "Operator: " + _fwc('anchor confirm --words "..."'))
    for k, h in open_asks(a, now):
        if h is not None and h > ASK_STALE_HOURS:
            out.append(f"! Open ask {k['id']} waiting {h:.0f}h (since {k['date']}): \"{_short(k['words'], 100)}\"")
    return out


def brief(root: Path, now: datetime | None = None) -> list[str]:
    """The short anchor block printed first at session start and at the top of the handover.
    Empty anchor: one line. Invalid anchor: one line. Otherwise stale notes, goals, open asks."""
    a, errs, _warns = load(root)
    if errs:
        return [f"Focus anchor: invalid ({_short(errs[0], 160)}). Run: {_fwc('anchor check')}"]
    if _is_empty(a):
        return ["Focus anchor: not set. Operator: "
                + _fwc('anchor goal --rank 1 --text "..." --words "..."')]
    assert a is not None
    now = now or datetime.now(timezone.utc)
    L = ["## Focus Anchor (operator-owned; `fw anchor show`)"]
    L += stale_notes(a, now)
    if a["goals"]:
        L.append("Goals:")
        L += [f"  {g['rank']}. {_short(g['text'])}" for g in a["goals"]]
    else:
        L.append("Goals: none set")
    oa = open_asks(a, now)
    if oa:
        L.append("Open asks (oldest first):")
        L += [f"  {k['id']} ({h:.0f}h): \"{_short(k['words'], 100)}\"" if h is not None
              else f"  {k['id']}: \"{_short(k['words'], 100)}\"" for k, h in oa]
    if a["parked"]:
        L.append("Parked (do not propose): " + "; ".join(_short(p["item"], 60) for p in a["parked"]))
    L.append(f"Check question: {a['check_question']}")
    return L


def _active_tasks(root: Path) -> list[dict]:
    out = []
    for p in sorted((root / ".tasks" / "active").glob("T-*.md")):
        text = p.read_text(encoding="utf-8", errors="replace")
        m = re.match(r"^---\n(.*?)\n---", text, re.S)
        if not m:
            continue
        try:
            fm = yaml.safe_load(m.group(1)) or {}
        except yaml.YAMLError:
            continue
        if not isinstance(fm, dict) or fm.get("status") == "work-completed":
            continue
        if re.search(r"^\*\*Decision\*\*:\s*(DEFER|NO-GO)", text, re.M):
            continue
        out.append({"id": str(fm.get("id") or "").strip(), "name": " ".join(str(fm.get("name") or "").split()),
                    "horizon": str(fm.get("horizon") or "now").strip(),
                    "status": str(fm.get("status") or "").strip(),
                    "fm": fm, "last_update": str(fm.get("last_update") or "")})
    return out


def _serving_arc(root: Path, t: dict, arcs) -> str:
    """The goal arc this task belongs to, by the canonical membership rule (arc_id in either
    the slug or arc-NNN form, or a legacy arc:<slug> tag; T-1880, T-3516), else ""."""
    from lib.arc_membership import arc_identities, task_dict_in_arc  # noqa: PLC0415
    for name in arcs:
        slug, numeric = arc_identities(root, name)
        if task_dict_in_arc(t["fm"], slug, numeric) or (slug != name and task_dict_in_arc(t["fm"], name)):
            return name
    return ""


def first_action(root: Path) -> dict | None:
    """Suggested first action from the anchor's goals: the first active task serving goal 1,
    then 2, then 3. A task the operator listed on the goal counts in the listed order whatever
    its horizon; a task serving through its arc counts when its horizon is now or next (the
    handover never suggests `later`), most recently updated first. None when there is no anchor
    or no goal (the caller keeps its own fallback); {"task": None, ...} when no task serves."""
    a, errs, _w = load(root)
    if errs or a is None or not a.get("goals"):
        return None
    tasks = _active_tasks(root)
    by_id = {t["id"]: t for t in tasks}
    for g in a["goals"]:
        for tid in g.get("tasks", []):
            if tid in by_id:
                t = by_id[tid]
                return {"task": tid, "name": t["name"], "goal": g["rank"], "goal_text": g["text"],
                        "how": "listed on the goal"}
        arcs = g.get("arcs", [])
        cands = []
        for t in tasks:
            if arcs and t["horizon"] in ("now", "next"):
                via = _serving_arc(root, t, arcs)
                if via:
                    cands.append((t, via))
        cands.sort(key=lambda c: c[0]["last_update"], reverse=True)
        cands.sort(key=lambda c: (c[0]["horizon"] != "now", c[0]["status"] != "started-work"))
        if cands:
            t, via = cands[0]
            return {"task": t["id"], "name": t["name"], "goal": g["rank"], "goal_text": g["text"],
                    "how": f"via its arc {via}"}
    return {"task": None, "goals": len(a["goals"]), "question": a["check_question"]}


def render_first_action(fa: dict) -> str:
    if fa.get("task"):
        return (f"Continue {fa['task']}: {fa['name']}\n\n"
                f"_Derived from the focus anchor: serves goal {fa['goal']} ({fa['how']}): "
                f"\"{_short(fa['goal_text'])}\"._")
    n = fa["goals"]
    rng = "goal 1" if n == 1 else f"goals 1-{n}"
    return (f"No active task serves an anchor goal ({rng}). Do not pick one: ask the operator "
            f"\"{fa['question']}\" (`fw anchor show`).")


def pending_asks(root: Path, now: datetime | None = None) -> list[dict]:
    """Open asks for `fw operator pending`, oldest first, age computed now. [] when no anchor;
    an invalid anchor yields one row naming the problem rather than hiding the asks silently."""
    a, errs, _w = load(root)
    if errs:
        return [{"id": "-", "age_h": None, "kind": "invalid", "date": "", "source": "",
                 "words": "anchor invalid: " + errs[0]}]
    if a is None:
        return []
    return [{"id": k["id"], "age_h": None if h is None else round(h), "kind": k.get("kind", "ask"),
             "date": k["date"], "source": k["source"], "words": k["words"]}
            for k, h in open_asks(a, now)]


# ── CLI ───────────────────────────────────────────────────────────────────────

def _write_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--words", required=True, help="the operator's verbatim words for this change")
    p.add_argument("--dry-run", action="store_true", help="show the result, write nothing")
    p.add_argument("--i-am-human", action="store_true",
                   help="accepted and ignored: it does not open this verb under agent control")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fw anchor", description=(
        "the operator-owned focus anchor (T-5665). show and check read it; every other "
        "verb is the operator's and is refused under agent control except with --dry-run. "
        "check exit: 0 serves or nothing to check, 1 focus serves no goal (information, "
        "never a gate), 2 anchor invalid."))
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show", help="print the anchor, goals first")
    s.add_argument("--json", action="store_true")
    c = sub.add_parser("check", help="does the task / arc focus serve a goal? (informs only)")
    c.add_argument("--json", action="store_true")
    sub.add_parser("brief", help="short block printed first at session start and in the handover (T-5666)")
    fa = sub.add_parser("first-action", help="first active task serving goal 1, 2, 3 (T-5666); "
                        "exit 0 found, 1 none serves, 3 no anchor goals")
    fa.add_argument("--json", action="store_true")
    h = sub.add_parser("history", help="previous versions")
    h.add_argument("--last", type=int, default=10)
    g = sub.add_parser("goal", help="set goal RANK (operator)")
    g.add_argument("--rank", type=int, required=True)
    g.add_argument("--text", required=True)
    g.add_argument("--measure-ref", default="")
    g.add_argument("--measure-date", default="")
    g.add_argument("--arc", action="append", default=[])
    g.add_argument("--task", action="append", default=[])
    _write_args(g)
    dg = sub.add_parser("drop-goal", help="remove goal RANK (operator)")
    dg.add_argument("--rank", type=int, required=True)
    _write_args(dg)
    pk = sub.add_parser("park", help="park an item (operator)")
    pk.add_argument("item")
    pk.add_argument("--reason", required=True)
    _write_args(pk)
    up = sub.add_parser("unpark", help="unpark an item (operator)")
    up.add_argument("item")
    _write_args(up)
    nv = sub.add_parser("never", help="add a never-item (operator)")
    nv.add_argument("item")
    _write_args(nv)
    ca = sub.add_parser("close-ask", help="close an ask (operator)")
    ca.add_argument("ask_id")
    ca.add_argument("--status", required=True, choices=CLOSE_STATUSES)
    _write_args(ca)
    cf = sub.add_parser("confirm", help="confirm the anchor is current (operator)")
    _write_args(cf)
    q = sub.add_parser("question", help="set the check question (operator)")
    q.add_argument("text")
    _write_args(q)
    st = sub.add_parser("set", help="replace the anchor from a YAML file (operator)")
    st.add_argument("--file", required=True)
    _write_args(st)
    a = ap.parse_args(argv)
    root = Path(os.environ.get("PROJECT_ROOT") or os.getcwd())

    if a.cmd == "show":
        anchor, errs, warns = load(root)
        if errs:
            print("REFUSED: anchor invalid: " + "; ".join(errs), file=sys.stderr)
            return 2
        if anchor is None:
            print("No focus anchor set. Operator: "
                  + _fwc('anchor goal --rank 1 --text "..." --words "..."'))
            return 0
        if a.json:
            print(json.dumps(anchor, indent=2, ensure_ascii=False))
            return 0
        rows, _p = load_history(root)
        print(render(anchor, rows, warns))
        return 0
    if a.cmd == "check":
        rc, lines = check(root)
        if a.json:
            print(json.dumps({"exit": rc, "lines": lines}, indent=2, ensure_ascii=False))
        else:
            print("\n".join(lines))
        return rc
    if a.cmd == "brief":
        print("\n".join(brief(root)))
        return 0
    if a.cmd == "first-action":
        res = first_action(root)
        if a.json:
            print(json.dumps(res, ensure_ascii=False))
        elif res is not None:
            print(render_first_action(res))
        return 3 if res is None else (0 if res.get("task") else 1)
    if a.cmd == "history":
        rows, problem = load_history(root)
        if problem:
            print(f"REFUSED: {problem}", file=sys.stderr)
            return 2
        for r in rows[-a.last:]:
            print(f"r{r['revision']} {r['ts']} by {r.get('by', '?')} {r['action']}: \"{r['words']}\"")
        print(f"{len(rows)} change(s).")
        return 0
    try:
        if a.cmd == "goal":
            res = set_goal(root, a.rank, a.text, a.words, measure_ref=a.measure_ref,
                           measure_date=a.measure_date, arcs=a.arc, tasks=a.task, dry_run=a.dry_run)
        elif a.cmd == "drop-goal":
            res = drop_goal(root, a.rank, a.words, dry_run=a.dry_run)
        elif a.cmd == "park":
            res = park(root, a.item, a.reason, a.words, dry_run=a.dry_run)
        elif a.cmd == "unpark":
            res = unpark(root, a.item, a.words, dry_run=a.dry_run)
        elif a.cmd == "never":
            res = never(root, a.item, a.words, dry_run=a.dry_run)
        elif a.cmd == "close-ask":
            res = close_ask(root, a.ask_id, a.status, a.words, dry_run=a.dry_run)
        elif a.cmd == "confirm":
            res = confirm(root, a.words, dry_run=a.dry_run)
        elif a.cmd == "question":
            res = set_question(root, a.text, a.words, dry_run=a.dry_run)
        else:
            res = set_from_file(root, a.file, a.words, dry_run=a.dry_run)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    if a.dry_run:
        print(f"DRY RUN: would write revision {res['anchor']['revision']} ({res['history']['action']}); "
              "nothing written")
        print(render(res["anchor"], None, res["warnings"]))
        return 0
    print(f"Anchor revision {res['anchor']['revision']} written ({res['history']['action']}); "
          f"previous version kept in {HISTORY}.")
    for w in res["warnings"]:
        print(f"WARN: {w}")
    print(f"Next: commit {ANCHOR} and {HISTORY}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
