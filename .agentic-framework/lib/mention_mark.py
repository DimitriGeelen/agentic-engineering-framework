#!/usr/bin/env python3
"""Operator-recorded "mention only" marks (T-5480; inception T-5479, GO option C, 2026-12-03).

`lib/delegation.py classify` puts a Human criterion in an OPERATOR-ONLY risk class on one
keyword hit (tier0-or-bypass, sovereignty-field, act-in-the-world; T-5482: act-outcome-observable
is reviewer-judged already and never marked). Often the word is only
MENTIONED: "the pending Tier 0 section on /approvals renders", "the sovereignty affordances
stay unambiguous". The keyword regexes stay as they are (option B was rejected: narrowing them
can under-route a real act, T-2054). Instead the operator marks, per criterion, that the hit
is a mention:

    fw reviewer mention record T-XXX --ac N --keyword "<the exact hit>" --note "<why>"

appends to `.context/reviews/mention-marks.jsonl`. The row is bound to the criterion's
current digest (`verdict_ledger.criterion_digest`, the digest a reviewer submits) AND to the
exact keyword hit `delegation.risk_hit` reports, so editing the criterion, or a different
keyword firing first, voids it.

WHAT A MARK DOES. With a valid mark the criterion is classified again with that one hit
removed from its text. If it then routes to REVIEWER-JUDGES it is reviewer-judged
("mention mark (MM-…)"); if another risk keyword still fires it stays OPERATOR-ONLY and the
reason says which. `[OPERATOR]` criteria are never affected. A criterion with no mark is
classified exactly as before.

THE ONE DECISION POINT is `lib/delegation_widening.active_widening`, which asks
`active_mark` after a recorded ruling; `fw task delegate`, `fw reviewer judge` and the
verdict ledger all call it.

VALIDATION. The ledger is the operator's: refused to agents by this module (even with
--i-am-human; agents may only --dry-run), by the Bash text gate (lib/shell_write_scan.py) and
by the Write/Edit guard (agents/context/check-human-ac-tick.py). On read it must be well formed
and append-only against its committed version; otherwise no mark applies and the reason says
why. A row recorded under agent control never applies.

NO LEDGER → `active_mark` returns (None, "") and every caller behaves as before.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import subprocess
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

MARKS = ".context/reviews/mention-marks.jsonl"
LEDGER_BASENAME = "mention-marks.jsonl"
MARKABLE_CLASSES = ("tier0-or-bypass", "sovereignty-field", "act-in-the-world")
ID_RE = re.compile(r"^MM-[0-9a-f]{8}$")
_DIGEST_RE = re.compile(r"^[0-9a-f]{12}$")
_TASK_RE = re.compile(r"^T-\d+$")
FIELDS = ("ts", "id", "task", "ac", "ac_digest", "keyword", "class", "note", "by")
MAX_LEN = 2000
# What a marked hit is replaced with before the criterion is classified again: neutral, so it
# cannot join its neighbours into a new keyword.
_NEUTRAL = " … "


class Refused(ValueError):
    pass


def _fwc(args, root=None):
    from lib.fw_command import user_command  # noqa: PLC0415
    return user_command(args, root)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _under_agent_control() -> bool:
    return os.environ.get("CLAUDECODE") == "1" or bool(os.environ.get("AI_AGENT", "").strip())


def _digest(crit) -> str:
    from lib.verdict_ledger import criterion_digest  # noqa: PLC0415 — verdict_ledger imports us
    return criterion_digest(crit)


def _row_problem(r) -> str:
    if not isinstance(r, dict):
        return "not an object"
    missing = [k for k in FIELDS if k not in r]
    if missing:
        return f"missing {', '.join(missing)}"
    if not ID_RE.match(str(r["id"])):
        return f"bad id {r['id']!r}"
    if not _TASK_RE.match(str(r["task"])):
        return f"bad task {r['task']!r}"
    if not isinstance(r["ac"], int) or isinstance(r["ac"], bool) or r["ac"] < 1:
        return f"bad ac {r['ac']!r}"
    if not _DIGEST_RE.match(str(r["ac_digest"])):
        return f"bad digest {r['ac_digest']!r}"
    if r["class"] not in MARKABLE_CLASSES:
        return f"bad class {r['class']!r}"
    for k in ("keyword", "note", "by"):
        if not isinstance(r[k], str) or not r[k].strip():
            return f"empty {k}"
    return ""


def _committed(root: Path) -> str | None:
    """The ledger as committed at HEAD; None when it is not tracked (or no git)."""
    try:
        p = subprocess.run(["git", "-C", str(root), "show", f"HEAD:{MARKS}"],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout if p.returncode == 0 else None


def load(root: Path) -> tuple[list[dict], str]:
    """(rows, problem). A non-empty problem means the ledger refuses as a whole: a malformed
    or duplicated row, or committed history that the working file does not extend."""
    p = Path(root) / MARKS
    if not p.is_file():
        return [], ""
    text = p.read_text(encoding="utf-8", errors="replace")
    committed = _committed(Path(root))
    if committed is not None and not text.startswith(committed):
        return [], f"{MARKS} is not append-only against its committed version"
    rows, seen = [], set()
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
        except (json.JSONDecodeError, ValueError):
            return [], f"{MARKS} line {n} is not JSON"
        why = _row_problem(r)
        if why:
            return [], f"{MARKS} line {n}: {why}"
        if r["id"] in seen:
            return [], f"{MARKS} line {n}: duplicate id {r['id']}"
        seen.add(r["id"])
        rows.append(r)
    return rows, ""


def without_hit(criterion, keyword: str):
    """A copy of `criterion` with every exact occurrence of `keyword` neutralised, title and
    lines alike. The copy is only ever classified; it is never written anywhere."""
    lines = [ln.replace(keyword, _NEUTRAL) for ln in criterion.lines]
    return replace(criterion, title=criterion.title.replace(keyword, _NEUTRAL), lines=lines)


def reclassify(criterion, keyword: str, workflow_type: str = "", render_surface: bool = False):
    from lib.delegation import classify  # noqa: PLC0415
    return classify(without_hit(criterion, keyword), workflow_type=workflow_type,
                    render_surface=render_surface)


def active_mark(root: Path, task_id: str, criterion, workflow_type: str = "",
                render_surface: bool = False) -> tuple[dict | None, str]:
    """(row, "") when a valid mention mark makes `criterion` reviewer-judged, else (None, why
    not). (None, "") when no mark names this criterion — the caller then behaves as before."""
    if not (Path(root) / MARKS).is_file():
        return None, ""
    rows, problem = load(root)
    if problem:
        return None, f"mention marks refused: {problem}"
    mine = [r for r in rows if r["task"] == task_id and r["ac"] == criterion.index]
    if not mine:
        return None, ""
    from lib.delegation import REVIEWER_JUDGES, _OPERATOR_MARK_RE, risk_hit  # noqa: PLC0415
    if _OPERATOR_MARK_RE.match(criterion.title):
        return None, (f"{mine[-1]['id']} is recorded, but an [OPERATOR] criterion is never "
                      f"affected by a mention mark")
    rcls, hit = risk_hit(criterion)
    digest = _digest(criterion)
    why = []
    for r in reversed(mine):
        if r["by"] == "agent-override":
            why.append(f"mention mark {r['id']} was recorded under agent control and never applies")
        elif r["ac_digest"] != digest:
            why.append(f"mention mark {r['id']} was recorded for digest {r['ac_digest']}; the "
                       f"criterion now reads {digest} (edited since), so it no longer applies")
        elif not hit:
            why.append(f"mention mark {r['id']} marks {r['keyword']!r}, but no risk keyword "
                       f"fires on the criterion")
        elif r["keyword"] != hit or r["class"] != rcls:
            why.append(f"mention mark {r['id']} marks {r['keyword']!r} ({r['class']}), but the "
                       f"hit that fires is {hit!r} ({rcls})")
        else:
            cl = reclassify(criterion, hit, workflow_type, render_surface)
            if cl.delegation_class == REVIEWER_JUDGES:
                return r, ""
            why.append(f"mention mark {r['id']} removes {hit!r}, but the criterion is still "
                       f"{cl.cls} ({cl.delegation_class}): {cl.reason}")
    return None, "; ".join(why)


def as_widening(r: dict) -> dict:
    """The row in the shape the widening consumers read (id, ruling, kind)."""
    return {**r, "kind": "mention", "ruling": f"mention only: {r['keyword']!r}"}


def note(r: dict) -> str:
    return f"mention mark ({r['id']})"


# ── the operator's verb ──────────────────────────────────────────────────────

def _find_task(root: Path, task_id: str) -> Path | None:
    hits = sorted((root / ".tasks" / "active").glob(f"{task_id}-*.md")) + \
        sorted((root / ".tasks" / "active").glob(f"{task_id}.md"))
    return hits[0] if hits else None


def record(root: Path, task_id: str, ac: int, keyword: str, note_text: str, *,
           dry_run: bool = False) -> dict:
    """Validate and append one mark row. Refused under agent control, always."""
    from lib.delegation import _OPERATOR_MARK_RE, human_criteria, risk_hit  # noqa: PLC0415
    if not dry_run and _under_agent_control():
        raise Refused("recording a mention mark is the operator's act (T-5480); it is refused "
                      "under agent control (CLAUDECODE / AI_AGENT), --i-am-human included. An "
                      "agent may only --dry-run. Operator: run it in your own terminal")
    keyword, note_text = (keyword or "").strip(), (note_text or "").strip()
    if not keyword or not note_text:
        raise Refused("--keyword and --note are both required (the exact hit, and why it is a "
                      "mention)")
    if len(keyword) > MAX_LEN or len(note_text) > MAX_LEN:
        raise Refused(f"--keyword / --note longer than {MAX_LEN} characters")
    path = _find_task(root, task_id)
    if path is None:
        raise Refused(f"{task_id} is not an active task")
    text = path.read_text(encoding="utf-8", errors="replace")
    crit = next((c for c in human_criteria(text) if c.index == ac), None)
    if crit is None:
        raise Refused(f"{task_id} has no Human criterion {ac}")
    if _OPERATOR_MARK_RE.match(crit.title):
        raise Refused(f"{task_id} Human AC#{ac} is marked [OPERATOR]: a mention mark never "
                      f"applies to it")
    rcls, hit = risk_hit(crit)
    if not hit:
        raise Refused(f"{task_id} Human AC#{ac} has no risk keyword hit: nothing to mark")
    if keyword != hit:
        raise Refused(f"the hit that fires on {task_id} Human AC#{ac} is {hit!r} ({rcls}), not "
                      f"{keyword!r}: a mark names exactly the hit the classifier reports")
    if rcls not in MARKABLE_CLASSES:
        # T-5482: an act-outcome-observable hit is already reviewer-judged; a mark would lift
        # nothing, and its row would carry a class the ledger does not accept.
        raise Refused(f"the hit on {task_id} Human AC#{ac} is {hit!r} ({rcls}), which is already "
                      f"reviewer-judged: nothing to mark")
    _rows, problem = load(root)
    if problem:
        raise Refused(f"the mention-mark ledger refuses: {problem}")
    row = {"ts": _now(), "id": f"MM-{secrets.token_hex(4)}", "task": task_id, "ac": ac,
           "ac_digest": _digest(crit), "criterion": crit.title.strip()[:200],
           "keyword": hit, "class": rcls, "note": note_text,
           "by": os.environ.get("USER") or "operator"}
    if dry_run:
        return {**row, "dry_run": True}
    p = root / MARKS
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")
    return row


# ── the operator's list ──────────────────────────────────────────────────────

def _watchtower_url(root: Path) -> str:
    f = Path(root) / ".context/working/watchtower.url"
    try:
        url = f.read_text(encoding="utf-8").strip()
    except OSError:
        url = ""
    if url.startswith(("http://", "https://")):
        return url.rstrip("/")
    return f"http://localhost:{os.environ.get('FW_PORT') or '3000'}"


def _context(text: str, hit: str, width: int = 50) -> str:
    flat = re.sub(r"\s+", " ", text)
    i = flat.find(hit)
    if i < 0:
        return flat[:2 * width]
    a, b = max(0, i - width), min(len(flat), i + len(hit) + width)
    return (("…" if a else "") + flat[a:i] + f">>{hit}<<" + flat[i + len(hit):b]
            + ("…" if b < len(flat) else ""))


def candidates(root: Path, task_id: str | None = None) -> list[dict]:
    """Open Human criteria of active tasks that are OPERATOR-ONLY on a keyword hit. Read-only.
    `lifts` says whether a mark of that hit would make the criterion reviewer-judged, and
    `remains` names what would still hold it when it would not."""
    from lib.delegation import (REVIEWER_JUDGES, classify, frontmatter,  # noqa: PLC0415
                                human_criteria, risk_hit)
    out: list[dict] = []
    base = _watchtower_url(root)
    for f in sorted((Path(root) / ".tasks" / "active").glob("T-*.md")):
        m = re.match(r"(T-\d+)", f.name)
        tid = m.group(1) if m else ""
        if not tid or (task_id and tid != task_id):
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        wt = str(frontmatter(text).get("workflow_type") or "")
        for c in human_criteria(text):
            if c.ticked:
                continue
            cl = classify(c, workflow_type=wt)
            if cl.cls not in MARKABLE_CLASSES:
                continue
            _rcls, hit = risk_hit(c)
            after = reclassify(c, hit, wt)
            mark, _why = active_mark(root, tid, c, wt)
            out.append({"task": tid, "ac": c.index, "class": cl.cls, "keyword": hit,
                        "context": _context(c.producer_text, hit), "title": c.title.strip()[:120],
                        "lifts": after.delegation_class == REVIEWER_JUDGES,
                        "remains": "" if after.delegation_class == REVIEWER_JUDGES
                        else f"{after.cls}: {after.reason}",
                        "marked": mark["id"] if mark else "",
                        "url": f"{base}/review/{tid}"})
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fw reviewer mention",
                                 description="mark a risk-keyword hit on a Human criterion as a "
                                             "mention only (T-5480)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    rc = sub.add_parser("record", help="record a mention mark (operator only)")
    rc.add_argument("task_id")
    rc.add_argument("--ac", type=int, required=True, help="Human criterion number")
    rc.add_argument("--keyword", required=True, help="the exact hit the classifier reports")
    rc.add_argument("--note", required=True, help="why it is a mention, not an act")
    rc.add_argument("--dry-run", action="store_true")
    rc.add_argument("--i-am-human", action="store_true",
                    help="accepted and ignored: it does not open this verb under agent control")
    ls = sub.add_parser("list", help="recorded mention marks")
    ls.add_argument("--task")
    ls.add_argument("--json", action="store_true")
    ca = sub.add_parser("candidates", help="open Human criteria operator-only on a keyword hit")
    ca.add_argument("--task")
    ca.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(os.environ.get("PROJECT_ROOT") or os.getcwd())
    try:
        if a.cmd == "list":
            rows, problem = load(root)
            if problem:
                print(f"REFUSED: {problem}", file=sys.stderr)
                return 2
            rows = [r for r in rows if not a.task or r["task"] == a.task]
            if a.json:
                print(json.dumps(rows, indent=2))
            else:
                for r in rows:
                    print(f"{r['id']}  {r['task']} AC#{r['ac']} digest {r['ac_digest']}  "
                          f"{r['class']} {r['keyword']!r}  by {r['by']}")
                    print(f"  note: {r['note']}")
                print(f"{len(rows)} mention mark(s).")
            return 0
        if a.cmd == "candidates":
            rows = candidates(root, a.task)
            if a.json:
                print(json.dumps(rows, indent=2))
                return 0
            for r in rows:
                state = (f"marked {r['marked']}" if r["marked"] else
                         "a mark would lift it" if r["lifts"] else
                         f"a mark would NOT lift it ({r['remains']})")
                print(f"{r['task']} AC#{r['ac']}  {r['class']}  hit {r['keyword']!r}  [{state}]")
                print(f"  {r['context']}")
                print(f"  {r['url']}")
                if not r["marked"] and r["lifts"]:
                    print("  mark: " + _fwc(f"reviewer mention record {r['task']} --ac {r['ac']} "
                                            f"--keyword {json.dumps(r['keyword'])} "
                                            f"--note \"<why it is a mention>\"", root))
            print(f"{len(rows)} criterion/criteria operator-only on a keyword hit.")
            return 0
        row = record(root, a.task_id, a.ac, a.keyword, a.note, dry_run=a.dry_run)
        if a.dry_run:
            print(f"DRY RUN: would mark {a.task_id} AC#{a.ac} {row['class']} hit "
                  f"{row['keyword']!r} (digest {row['ac_digest']}): nothing written")
            return 0
        print(f"Recorded {row['id']}: {a.task_id} AC#{a.ac} {row['keyword']!r} as a mention "
              f"(digest {row['ac_digest']}) in {MARKS}")
        print(f"Next: commit {MARKS}; then {_fwc('reviewer judge ' + str(a.task_id), root)}")
        return 0
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
