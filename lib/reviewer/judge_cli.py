#!/usr/bin/env python3
"""Dispatch an independent reviewer on REVIEWER-JUDGES criteria (T-3580, T-3557 slice 3).

fw reviewer judge T-XXX [--criterion N] [--dry-run] [--json]

WHO WRITES WHAT (T-3581). The parent that runs `judge` NEVER writes a verdict. It builds a
brief, dispatches a review worker (`fw termlink dispatch --task-type review`, which registers
the dispatch with the ledger), and reads the ledger afterwards. The WORKER computes the
criterion digest, runs `fw reviewer verdict record --dispatch-id <its id>` and commits its own
row under its own identity. The reviewer's printed text is parsed for REPORTING only; the
authoritative record is the ledger row. A missing or malformed row is `unknown`, never green.

Hard human classes (tier0-or-bypass, act-in-the-world, sovereignty-field) are never dispatched;
they are reported as operator-only. T-5482: an act whose outcome a read-only command can observe
(`act-outcome-observable`) IS dispatched, with OUTCOME_EVIDENCE_INSTRUCTION in its brief.

Rung follows IW-7 (docs/reports/T-3557-agent-reviewer-default.md): impact = max(cost_if_wrong,
value_at_stake) over reversibility, blast radius, audience, value and uncertainty picks rung 1
(low: same-vendor independent agent), 3 (medium: one TermLink-dispatched reviewer) or 5 (high:
panel of 3 vendors). A weekly spend ceiling (config REVIEWER_JUDGE_WEEKLY_SPEND_CEILING) drops the
rung one step, and the brief and the result say so.

THE LEDGER ENFORCES, NOT THIS CLI (T-3580 round 2). Anything promised here is refused by
lib/verdict_ledger.py's shared validator or it does not exist: the worker's signed completion
(session, revision, digest, evidence hashes, verdict hash, introducing commit), the pages a render
criterion needs with the capture result of each, and a panel's required seats are all registered
in a signed review run BEFORE dispatch, and `apply` / `check-render` / `audit` read them.

BACKENDS COME FROM THE REGISTRY (T-3583, round 3). No vendor is named here. The seats are the
backends in policy/review-backends.yaml (read through lib/review_cost.py, the registry's only
parser) that declare a `--worker-kind` match; the ones `fw termlink worker-kinds` can actually
dispatch run. Every dispatched seat logs one cost record (`fw review cost log`). A seat that no
internal backend can fill is offered to a PAID backend by `fw review propose` — and then waits for
the operator: the judge never dispatches a paid backend.

SINGLE-VENDOR HONESTY. T-3582 made codex (openai), opencode (zai) and antigravity (google) real
worker kinds, so a rung-5 panel of claude + codex + opencode can be dispatched; a harness seat gets
a brief that asks it to PRINT its verdicts, which its runtime records (verdict_ledger
record_for_worker). When fewer kinds can be dispatched than the panel needs, the run registers all
three seats as required, dispatches the ones it can, proposes the paid alternative for the others,
and is reported "degraded: single-vendor panel"; the ledger refuses to let it satisfy the criterion. We chose "leave the criterion open" over "downgrade the requirement":
a high-impact criterion is not quietly closed on a weaker review than the impact model asked for.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

_HERE = Path(__file__).resolve().parent.parent
if str(_HERE.parent) not in sys.path:
    sys.path.insert(0, str(_HERE.parent))

from lib import dispatch_tokens  # noqa: E402
from lib import evidence_need  # noqa: E402
from lib import evidence_store  # noqa: E402
from lib import large_file_limit  # noqa: E402
from lib import review_model_preflight  # noqa: E402
from lib import review_policy  # noqa: E402
from lib import review_seat_evidence  # noqa: E402
from lib import review_seat_health  # noqa: E402
from lib import commit_records  # noqa: E402
from lib import task_commits  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib import verdict_format  # noqa: E402
from lib.reviewer import restatement_cli  # noqa: E402
from lib.delegation import (  # noqa: E402
    OPERATOR_ONLY,
    REVIEWER_JUDGES,
    human_criteria,
)

# T-4214: the T-4202 visual evidence (shot naming, width validation, checklist) is owned by the
# capture verb and the commit gate; the judge reads the same helpers, so the three cannot drift.
sys.path.insert(0, str(_HERE.parent / "agents" / "ux-review"))
sys.path.insert(0, str(_HERE.parent / "agents" / "context"))
import ux_shots  # noqa: E402
import visual_checklist  # noqa: E402


COST_LEDGER = review_policy.COST_LEDGER
EVIDENCE_DIR = Path(".context/working/judge-evidence")
REPORT_DIR = ".context/reviews/evidence"
CEILING_KEY = review_policy.CEILING_KEY
DEFAULT_CEILING = review_policy.DEFAULT_CEILING
RUNG_COST = review_policy.RUNG_COST
#: IW-7: a rung-5 panel is three reviewers from three different vendors. WHICH vendors is the
#: registry's business (policy/review-backends.yaml), not this module's.
PANEL_SIZE = review_policy.PANEL_SIZE
#: Seconds a review seat runs before the dispatcher stops it (T-4933: the brief states it, so a
#: harness seat prints its verdicts before the stop instead of recording nothing).
HARNESS_SEAT_TIMEOUT = 900
DEGRADED_SINGLE_VENDOR = "degraded: single-vendor panel"
UNKNOWN = "unknown"
#: Seat outcomes that let a sequential panel go on to its next seat (T-3986).
_CLEARS = (vl.GREEN, vl.NOT_EVALUATED)
#: How many times the judge reassigns a not-evaluated criterion to other seat kinds before it
#: hands it to the operator (operator ruling 2026-10-07: fix → upstream → reassign → operator).
MAX_REASSIGN = 2
#: T-3852: an unavailable seat stops the panel at once, so each reassignment excludes one more kind.
#: The bound is the registry's seat kinds, not this number: a kind already excluded is never
#: seated again, so the loop also ends when a re-run excludes nothing new.
MAX_UNAVAILABLE_REASSIGN = 8
COST_PURPOSE = review_policy.SPEND_PURPOSE


def _root() -> Path:
    return Path(os.environ.get("PROJECT_ROOT") or os.getcwd())


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_task(task_id: str, root: Path) -> dict | None:
    """Load an active task file; return frontmatter + body + text or None."""
    matches = sorted(root.glob(f".tasks/active/{task_id}-*.md"))
    if not matches:
        return None
    path = matches[0]
    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.startswith("---"):
        return None
    lines = text.split("\n")
    end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end_idx is None:
        return None
    try:
        import yaml

        fm = yaml.safe_load("\n".join(lines[1:end_idx]))
        return {"frontmatter": fm or {}, "body": "\n".join(lines[end_idx + 1:]),
                "path": path, "text": text}
    except Exception as e:
        print(f"Error parsing task {task_id}: {e}", file=sys.stderr)
        return None


# T-4978 (ring20) / T-5353: `names_page` (does the criterion name a route of the app?) lives in
# lib/evidence_need.py, the one decision point the judge, the ledger and the vote checker share.
names_page = evidence_need.names_page


# T-5209 (T-5199 GO): a criterion whose evidence is images — an image file or a screenshot — is
# sat only by kinds that can see images, like a render or page criterion, even when it names no
# route. `image` (render or page or this) decides who may sit it; the ledger's rules are unchanged.
_IMAGE_EVIDENCE_RE = re.compile(r"\.(?:png|jpe?g|gif|webp|svg)\b|\bscreen[- ]?shots?\b", re.IGNORECASE)


def names_image(text: str) -> bool:
    """True when `text` names an image file (png, jpg, jpeg, gif, webp, svg) or a screenshot."""
    return bool(_IMAGE_EVIDENCE_RE.search(text))


# T-5352: the ONE test for "this criterion is judged on screenshots of pages" (render, or names a
# page whatever its class). `_gather_evidence` captures the pages and gathers the Visual
# Verification shots for exactly these, the brief lists them, and `is_image_evidence` builds on it.
# T-5353: it lives in lib/evidence_need.py so the ledger (`_run_fault`) and the vote checker
# (`checkable`, ATTACHED_ONLY) ask the same question; this name delegates, it does not copy.
needs_screenshots = evidence_need.needs_screenshots


def is_image_evidence(c: dict) -> bool:
    """The judge's image-evidence test for a planned criterion (older dicts carry no `image`):
    screenshots of pages (`needs_screenshots`), or image files the criterion names."""
    return bool(needs_screenshots(c) or c.get("image"))


def _partition(task_data: dict, root: Path, task_id: str,
               criterion_n: int | None = None) -> tuple[list[dict], list[dict]]:
    """Split the open Human criteria into (judged, operator_only).

    Classification is the ledger's own (`_Ctx.classify`), so a criterion `judge` dispatches is
    one `record` will accept and one it would refuse is never dispatched. `ac_index` is the
    Human criterion number that `verdict record --ac` takes.
    """
    ctx = vl._Ctx(root, task_id, task_data["path"], task_data["text"])
    judged: list[dict] = []
    operator: list[dict] = []
    origin = evidence_need.own_origin(root)   # T-5367: only this project's Watchtower URLs are pages
    for crit in human_criteria(task_data["text"]):
        if crit.ticked or (criterion_n is not None and crit.index != criterion_n):
            continue
        cl = ctx.classify(crit)
        item = {"index": len(judged) + 1, "ac_index": crit.index, "text": crit.title.strip(),
                # T-5484: `body` is what the reviewer is shown and what the image/page/render tests
                # read, so it carries no HTML comment; `raw_body` (the digest input) feeds the IW-7
                # rung exactly as the ledger computes it, so dropping a comment never lowers a rung.
                "body": vl.criterion_text(crit), "raw_body": vl.criterion_body(crit), "class": cl.cls,
                "render": cl.cls == "render-surface" and bool(vl._RENDER_REVIEW_RE.search(vl.criterion_text(crit)))}
        item["page"] = item["render"] or names_page(f"{crit.title}\n{item['body']}", origin)
        item["image"] = item["page"] or names_image(f"{crit.title}\n{item['body']}")
        if cl.delegation_class == REVIEWER_JUDGES:
            judged.append(item)
        elif cl.delegation_class == OPERATOR_ONLY:
            # T-5180: an operator widening (lib/delegation_widening.py) makes a MEASURED
            # act-in-the-world criterion reviewer-judged; the ledger asks the same function.
            wide, why = ctx.widening(crit)
            if wide is not None:
                item["widened"] = {"id": wide["id"], "ruling": str(wide.get("ruling") or "")}
                if wide.get("kind") == "ruling":   # T-5235: a recorded operator ruling
                    item["widened"].update(kind="ruling", ref=str(wide.get("ref") or ""))
                elif wide.get("kind") == "mention":   # T-5480: an operator's mention mark
                    item["widened"].update(kind="mention", keyword=str(wide.get("keyword") or ""),
                                           note=str(wide.get("note") or ""))
                judged.append(item)
                continue
            item["reason"] = cl.reason + (f" [widening: {why}]" if why else "")
            operator.append(item)
    return judged, operator


def _select_criteria(task_data: dict, criterion_n: int | None = None,
                     root: Path | None = None) -> list[dict]:
    root = root or _root()
    return _partition(task_data, root, task_data["frontmatter"].get("id", ""), criterion_n)[0]


# ── backends: the registry decides, the dispatcher says what can run ──────────────

_WORKER_KIND_RE = re.compile(r"--worker-kind\[= \]([A-Za-z0-9_-]+)")


class _Env:
    """Run lib/review_cost.py (the registry's only parser, and the cost/proposal helper) against
    `root`: it reads PROJECT_ROOT / FRAMEWORK_ROOT from the environment."""

    def __init__(self, root: Path):
        self.vals = {"PROJECT_ROOT": str(root), "FRAMEWORK_ROOT": str(_HERE.parent)}
        self.old: dict = {}

    def __enter__(self):
        self.old = {k: os.environ.get(k) for k in self.vals}
        os.environ.update(self.vals)
        from lib import review_cost
        return review_cost

    def __exit__(self, *exc):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def _backends(root: Path) -> tuple[list[dict], list[dict]]:
    """(seat backends, paid backends) from the registry, in registry order.

    A seat backend is internal and declares the worker kind that runs it in its `match:` list
    (`--worker-kind[= ]<kind>`); it carries `kind`. A paid backend needs an approved proposal."""
    with _Env(root) as rc:
        # T-3773: a backend bound to another estate is never planned (its dispatch is refused).
        reg = [b for b in rc.load_registry() if not rc.estate_refusal(b)]
    paid = [dict(b) for b in reg if b.get("cost_class") == "paid" or b.get("approval_required")]
    # T-5449: the one seat rule, shared with the ledger's own panel check.
    return review_seat_health.seat_backends(reg), paid


def _dispatchable_kinds(root: Path) -> set[str]:
    """The worker kinds `fw termlink dispatch` accepts (`fw termlink worker-kinds`)."""
    sh = _HERE.parent / "agents" / "termlink" / "termlink.sh"
    try:
        out = subprocess.run(["bash", str(sh), "worker-kinds"], capture_output=True, text=True,
                             timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return {w for w in out.split() if w}


def _kind_vendors(root: Path) -> dict[str, str]:
    """{worker kind: vendor} from the dispatcher's own table (`fw termlink worker-kinds
    --vendors`, T-3580 round 4). The same table registers each review dispatch's vendor, which is
    what the ledger counts; a kind the table does not know has no vendor."""
    sh = _HERE.parent / "agents" / "termlink" / "termlink.sh"
    try:
        out = subprocess.run(["bash", str(sh), "worker-kinds", "--vendors"], capture_output=True,
                             text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    pairs = (ln.split() for ln in out.splitlines())
    return {p[0]: p[1] for p in pairs if len(p) == 2}


def _log_seat_cost(root: Path, task_id: str, backend: str, purpose: str, evidence: str,
                   cost: float | None = None) -> str:
    """One cost record per dispatched seat via the helper. '' on success, else the refusal.
    `cost` is the seat's ESTIMATED USD (RUNG_COST); once committed, it is the spend the weekly
    ceiling reads (round 7: the cost ledger replaced the untracked judge-spend log)."""
    try:
        with _Env(root) as rc:
            rc.log_cost(task=task_id, backend=backend, purpose=purpose, tokens=None, cost=cost,
                        proposal_id=None, evidence=evidence)
        return ""
    except Exception as e:  # noqa: BLE001 - reported, never swallowed
        return str(e)


def _propose_paid(root: Path, task_id: str, backend: str, why: str, estimate: float) -> dict:
    """Propose a paid seat (`fw review propose`), or reuse this run-seat's open proposal. Returns
    the proposal; the judge only ever waits on it."""
    with _Env(root) as rc:
        used = rc._consumed()
        for p in rc.proposals().values():
            if (p.get("task") == task_id and p.get("backend") == backend and p["id"] not in used
                    and p.get("why") == why and p.get("status") != "withdrawn"):
                return p
        return rc.propose(task=task_id, backend=backend, why=why, est_cost=estimate, est_tokens=None)


#: The `why` the judge writes on a paid proposal: "<task> AC#<n>[,<n>…]: rung …".
_PROPOSAL_WHY = re.compile(r"^(T-\d+) AC#(\d+(?:,\d+)*): rung ")


def withdraw_settled_proposals(root: Path) -> list[dict]:
    """T-5549: withdraw every PENDING paid proposal the judge filed whose criteria have all closed
    since: the task is completed, or each named Human criterion is ticked. A proposal nobody needs
    must not sit in the operator's approval queue. Approved proposals are the operator's and are
    left alone. Returns [{id, task, acs, reason}] for what was withdrawn."""
    out: list[dict] = []
    with _Env(root) as rc:
        pending = [p for p in rc.proposals().values() if p.get("status") == "pending"]
        for p in pending:
            m = _PROPOSAL_WHY.match(str(p.get("why") or ""))
            if not m or m.group(1) != p.get("task"):
                continue
            tid, acs = m.group(1), [int(x) for x in m.group(2).split(",")]
            if sorted(root.glob(f".tasks/completed/{tid}-*.md")):
                reason = f"{tid} is completed; AC#{m.group(2)} needs no paid seat (T-5549)"
            else:
                files = sorted(root.glob(f".tasks/active/{tid}-*.md"))
                if not files:
                    continue
                crit = {c.index: c for c in human_criteria(files[0].read_text(errors="replace"))}
                if not all(a in crit and crit[a].ticked for a in acs):
                    continue
                reason = f"{tid} AC#{m.group(2)} closed; it needs no paid seat (T-5549)"
            try:
                rc.withdraw(pid=p["id"], reason=reason)
            except Exception:  # noqa: BLE001 - a proposal that changed state meanwhile is left as is
                continue
            out.append({"id": p["id"], "task": tid, "acs": acs, "reason": reason})
    return out


def _paid_seats(root: Path, plan: dict, rung: int, kinds: set[str], kind_vendors: dict | None,
                exclude_kinds: set[str] | frozenset, evaluated_out: set[str] | frozenset,
                other_excluded: set[str], revision: str) -> int:
    """T-5549: how many of `plan`'s unfilled seats may be offered to a paid backend — only those no
    internal kind could fill even if the kinds excluded for having said not-evaluated
    (`evaluated_out`, from the reassignment ladder) sat again. Those kinds are healthy; their
    seats left empty are the operator's next rung, not a spend request."""
    if not plan["unfilled"]:
        return 0
    if not evaluated_out:
        return len(plan["unfilled"])
    try:
        alt = _plan_seats(root, rung, kinds,
                          _kind_vendors(root) if kind_vendors is None else dict(kind_vendors),
                          exclude_kinds=(set(exclude_kinds) - set(evaluated_out)) | other_excluded,
                          revision=revision)
    except Exception:  # noqa: BLE001 - the plan above read the same registry; be conservative
        return 0
    return min(len(plan["unfilled"]), len(alt["unfilled"]))


# ── rung (IW-7): lib/review_policy.py, the ONE implementation the ledger also enforces ────────


def _impact(task_data: dict, criteria: list[dict] | None = None) -> dict:
    """IW-7 impact over the task's frontmatter and the criteria under review (review_policy)."""
    return review_policy.impact(task_data.get("frontmatter") or {},
                                [c.get("raw_body", c.get("body", "")) for c in (criteria or [])])


def _calculate_rung(task_data: dict, criteria: list[dict] | None = None) -> tuple[int, str]:
    """IW-7: low -> rung 1, medium -> rung 3, high -> rung 5. Returns (rung, reason)."""
    return review_policy.required_rung(task_data.get("frontmatter") or {},
                                       [c.get("raw_body", c.get("body", "")) for c in (criteria or [])])


_config_value = review_policy.config_value
_ceiling = review_policy.ceiling
_weekly_spend = review_policy.weekly_spend
_apply_ceiling = review_policy.apply_ceiling
_rung_label = review_policy.rung_label


# ── evidence: screenshots of the pages the task touched ──────────────────────

_ROUTE_RE = re.compile(r"""@\w+\.route\(\s*["'](/[^"'<>]*)["']([^)]*)\)""")
_METHODS_RE = re.compile(r"""methods\s*=\s*[\[(]([^\])]*)[\])]""")


def _get_routes(src: str) -> list[str]:
    """Paths of the routes a browser GET can render. T-4932: a route declared with
    `methods=` that lacks GET (`/api/task/create`, POST only) answers 405, and requiring
    a screenshot of it made every seat return not-evaluated. No `methods=` is Flask's GET."""
    out = []
    for path, rest in _ROUTE_RE.findall(src):
        m = _METHODS_RE.search(rest)
        if m and "GET" not in re.findall(r"[A-Za-z]+", m.group(1).upper()):
            continue
        out.append(path)
    return out


_RENDER_CALLS = {"render_page", "render_template", "render_template_string"}
_JSON_CALLS = {"jsonify", "dumps"}


def _json_only_routes(src: str) -> set[str]:
    """T-5646: route paths whose view answers JSON and never renders a page. A JSON endpoint
    (designer_api.py's /api/health, /api/list, ...) has no HTML document to screenshot, so
    requiring it made every seat return not-evaluated. A view is JSON-only when neither it nor
    a module function it calls (transitively) calls a render function, and one of them
    produces JSON (`jsonify`, `json.dumps`, or an `application/json` mimetype). A redirect, a
    bare Response or a static bundle has no JSON signal and stays a page. Unparsable
    source drops nothing."""
    import ast
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return set()
    funcs = {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

    def name(f):
        return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None

    def signals(fn) -> tuple[bool, bool]:
        renders = json_out = False
        seen, todo = {fn.name}, [fn]
        while todo:
            for node in ast.walk(todo.pop()):
                if isinstance(node, ast.Constant) and node.value == "application/json":
                    json_out = True
                if not isinstance(node, ast.Call):
                    continue
                k = name(node.func)
                if k in _RENDER_CALLS:
                    renders = True
                elif k in _JSON_CALLS:
                    json_out = True
                elif k in funcs and k not in seen:
                    seen.add(k)
                    todo.append(funcs[k])
        return renders, json_out

    out: set[str] = set()
    for fn in funcs.values():
        paths = [d.args[0].value for d in fn.decorator_list
                 if isinstance(d, ast.Call) and name(d.func) == "route" and d.args
                 and isinstance(d.args[0], ast.Constant) and isinstance(d.args[0].value, str)]
        if not paths:
            continue
        renders, json_out = signals(fn)
        if json_out and not renders:
            out.update(paths)
    return out
# T-4455: a criterion names pages as a backticked path with a query (`/search?q=a b`) or as
# a full URL on this project's Watchtower, backticked or bare (http://<host>:3000/cron).
_BACKTICK_RE = re.compile(r"`([^`\n]+)`")
_PATH_QUERY_RE = re.compile(r"/[a-z][\w/.-]*(?:\?.*)?")
_FULL_URL_RE = re.compile(r"https?://(?:<watchtower>|[\w.-]+)(?::\d+)?(?:/[^\s`<>()\[\]'\"]*)?")
_LOCAL_HOSTS = evidence_need.LOCAL_HOSTS


def _page_of(path: str, query: str) -> str:
    from urllib.parse import quote
    page = path or "/"
    if query:
        page += "?" + quote(query.strip(), safe="=&+%/:,;@!$'*~-._")
    return page


def _own_page(url: str, own_netloc: str, own_port: str) -> str | None:
    """Path+query of `url` when its origin is this project's Watchtower, else None (never foreign)."""
    m = re.match(r"https?://((?:<watchtower>|[\w.-]+))(?::(\d+))?(/[^?#]*)?(?:\?([^#]*))?", url.strip())
    if not m:
        return None
    host, port, path, query = m.group(1), m.group(2) or "", m.group(3) or "/", m.group(4) or ""
    # T-5367: the same origin test `names_page` uses (lib/evidence_need.py), never a copy.
    if not evidence_need.is_own_url(host, port, (own_netloc, own_port)):
        return None
    return _page_of(path, query)


def _names_a_page(page: str) -> bool:
    """T-5646: the rule `names_page` applies (lib/evidence_need.py `_NOT_A_PAGE`): an /api/
    endpoint is not a page. The backticked and full-URL branches below used to skip it, so
    `/api/save` quoted in a criterion's evidence became a required screenshot nobody can take."""
    first = page.lstrip("/").split("/", 1)[0].split("?", 1)[0].lower()
    return first not in evidence_need._NOT_A_PAGE


def _criterion_pages(root: Path, body: str) -> list[str]:
    own_netloc, own_port = evidence_need.own_origin(root)
    pages: list[str] = []
    consumed = []
    for span in _BACKTICK_RE.findall(body):
        raw, span = span, span.strip()
        if _PATH_QUERY_RE.fullmatch(span):
            path, _, query = span.partition("?")
            if _names_a_page(path):
                pages.append(_page_of(path, query))
            consumed.append(raw)
        elif re.match(r"https?://", span):
            p = _own_page(span, own_netloc, own_port)
            if p and _names_a_page(p):
                pages.append(p)
            consumed.append(raw)
    for url in _FULL_URL_RE.findall(_BACKTICK_RE.sub(" ", body)):
        p = _own_page(url.rstrip(".,;:!?"), own_netloc, own_port)
        if p and _names_a_page(p):
            pages.append(p)
    # T-5493: the bare routes `names_page` counts (`/approvals looks as before`, `<url>/approvals`).
    # Without them a criterion the judge classes as a page criterion had no page to capture, and
    # every seat returned not-evaluated (T-4394). Spans already read above are left out.
    rest = body
    for raw in consumed:
        rest = rest.replace(f"`{raw}`", " ")
    pages += evidence_need.page_routes(rest)
    return pages


def _names_pages(root: Path, c: dict) -> bool:
    """T-5709: the criterion names at least one page (a route, an own-Watchtower URL, or a route
    template the judge resolves), so the pages it names are what it is judged on."""
    text = _named_text(c)
    return bool(_criterion_pages(root, text) or evidence_need.route_templates(text))


def _named_text(c: dict) -> str:
    """The text a criterion names its pages in: title and body, as `names_page` reads it."""
    return f"{c.get('text') or ''}\n{c.get('body') or ''}"


def _changed_web_files(root: Path, task_id: str, text: str) -> list[str]:
    """The web files the task changed, by its text and by git. Raises HistoryRecordError when git cannot
    say (T-5892): the pages they render would be missing from what the reviewers see."""
    files = set(re.findall(r"\b(web/(?:templates|blueprints|static)/[\w./-]+|web/(?:shared|app)\.py)", text))
    try:
        if commit_records.no_repository(root):
            return sorted(files)
        # T-3189: only commits that BELONG to the task (subject prefix), not ones that cite it.
        files |= {f for f in task_commits.owned_files(root, task_id, timeout=30)
                  if f.startswith("web/")}
    except (OSError, subprocess.SubprocessError) as e:
        raise commit_records.HistoryRecordError(f"git cannot say which web files {task_id} changed: {e}")
    return sorted(files)


def _pages_for(root: Path, task_id: str, task_text: str, criteria: list[dict]) -> list[str]:
    """URL paths to screenshot: `/paths` quoted in the criteria, plus the routes of the
    changed blueprints and of the blueprints rendering the changed templates."""
    pages: list[str] = []
    for c in criteria:
        pages += _criterion_pages(root, _named_text(c))
    changed = _changed_web_files(root, task_id, task_text)
    bp_dir = root / "web" / "blueprints"
    if bp_dir.is_dir():
        for bp in sorted(bp_dir.glob("*.py")):
            rel = f"web/blueprints/{bp.name}"
            src = bp.read_text(errors="replace")
            hit = rel in changed or any(
                Path(f).name in src for f in changed if f.startswith("web/templates/"))
            if hit:
                # T-5646: a JSON endpoint is not a page; a criterion naming it still adds it above.
                not_pages = _json_only_routes(src)
                pages += [r for r in _get_routes(src) if "<" not in r and r not in not_pages]
    seen, out = set(), []
    for p in pages:
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out          # every required page, and every one is captured (T-4943)


def _watchtower_url(root: Path) -> str:
    f = root / ".context/working/watchtower.url"
    return f.read_text().strip() if f.exists() else ""


def _shot_name(i: int, page: str) -> str:
    return f"{i + 1:02d}-{re.sub(r'[^a-z0-9]+', '-', page.lower()).strip('-') or 'root'}.png"


# T-4960: a full-page shot of /approvals (81,749 px) ran past Playwright's 30 s screenshot
# timeout, so every render review of it was PARTIAL, and a finished one is unreadable anyway.
# T-5728: pages are shot as viewport-height bands (ux_shots.shoot_bands, T-5725), never one
# full-page image. A page gets at most as many bands as one review seat is given
# (review_seat_evidence.MAX_ATTACHED); below that the page is cut short and says so.
CAPTURE_VIEWPORT = {"width": 1280, "height": ux_shots.VIEWPORT_HEIGHT}
MAX_PAGE_BANDS = review_seat_evidence.MAX_ATTACHED
MAX_FULL_PAGE_PX = MAX_PAGE_BANDS * ux_shots.VIEWPORT_HEIGHT
CAPTURE_NOTES = "capture-notes.json"
MAX_CONSOLE_ERRORS = 20


def _apply_appearance(page, palette: str, mode: str) -> None:
    """T-5513: the way /settings/appearance previews a palette (web/templates/appearance.html):
    attributes on <html>, nothing saved. No-op for the default appearance."""
    if not palette:
        return
    page.evaluate("([pal, mode]) => { const d = document.documentElement;"
                  " d.setAttribute('data-wt-palette', pal);"
                  " if (mode) d.setAttribute('data-theme', mode); }", [palette, mode])
    page.wait_for_timeout(150)


def _project_root_of(outdir: Path) -> Path:
    """The project root an EVIDENCE_DIR output directory lives under (the dir holding `.context`);
    outdir itself when there is none, so bands never land in another project's store (cwd)."""
    for p in outdir.parents:
        if p.name == ".context":
            return p.parent
    return outdir


def _shoot_page_bands(page, key: str, f: Path, root: Path) -> dict:
    """T-5728: the open page as viewport-height bands (ux_shots.shoot_bands, T-5725), each put in
    the evidence store; `f` gets the first band only (the git-ignored working copy). Returns the
    page's capture note: height, captured rows, `cut_short`, and the bands' store `segments`."""
    shot = ux_shots.Shot(state=key, url="", width=CAPTURE_VIEWPORT["width"], path=f,
                         band_limit=MAX_PAGE_BANDS)
    pieces, info = ux_shots.shoot_bands(page, shot)
    if not pieces:
        raise RuntimeError("the page has no rows to capture")
    segs = []
    for top, bottom, png in pieces:
        blob = evidence_store.put(png, root)[0]
        segs.append({"sha256": blob.sha256, "path": evidence_store.rel(blob.path, root),
                     "top": top, "bottom": bottom})
    f.write_bytes(pieces[0][2])
    height = int(info["page_height"])
    captured = int(info["captured"]["bottom"])
    note = {"height": height, "captured_px": captured, "cut_short": captured < height,
            "clipped": captured < height, "bands": len(segs), "segments": segs}
    if info.get("overflow_x_px"):
        note["overflow_x_px"] = info["overflow_x_px"]
    return note


def _capture_playwright(base_url: str, pages: list[str], outdir: Path) -> tuple[list[Path], str]:
    """Real capturer. Returns (paths, error); shots are named `_shot_name(i, page)` so each page's
    result can be told apart, and a partial failure comes back as 'partial: <page>: <why>; ...'.
    Per-page notes (height, captured rows, cut short, store segments, console errors) go to
    `CAPTURE_NOTES` in outdir. T-5728: each page is shot as bands into the evidence store; the
    returned path holds the first band, never a full-page image."""
    if not base_url:
        return [], "no running Watchtower (.context/working/watchtower.url missing)"
    if not pages:
        return [], "no page could be derived from the task or criterion text"
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:  # noqa: BLE001
        return [], f"playwright unavailable: {e}"
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / CAPTURE_NOTES).unlink(missing_ok=True)
    root = _project_root_of(outdir.resolve())
    shots: list[Path] = []
    errs: list[str] = []
    notes: dict[str, dict] = {}
    console: list[str] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport=dict(CAPTURE_VIEWPORT))
            page.on("console", lambda m: m.type == "error" and console.append(f"console: {m.text}"))
            page.on("pageerror", lambda e: console.append(f"page error: {e}"))
            for i, p in enumerate(pages):
                console.clear()
                try:
                    path, palette, mode = split_key(p)
                    resp = page.goto(base_url.rstrip("/") + path, timeout=30000)
                    if resp is None or resp.status >= 400:
                        errs.append(f"{p}: HTTP {getattr(resp, 'status', '?')}")
                        continue
                    _apply_appearance(page, palette, mode)
                    f = outdir / _shot_name(i, p)
                    note = _shoot_page_bands(page, p, f, root)
                    shots.append(f)
                    notes[p] = {**note,
                                "console_errors": [c[:300] for c in console[:MAX_CONSOLE_ERRORS]],
                                "console_error_count": len(console)}
                except Exception as e:  # noqa: BLE001
                    errs.append(f"{p}: {str(e).splitlines()[0][:300] if str(e) else e!r}")
            browser.close()
    except Exception as e:  # noqa: BLE001
        return shots, f"browser failure: {e}"
    if notes:
        (outdir / CAPTURE_NOTES).write_text(json.dumps(notes, indent=1), encoding="utf-8")
    if not shots:
        return [], "; ".join(errs) or "no screenshot captured"
    return shots, ("partial: " + "; ".join(errs)) if errs else ""


Capturer = Callable[[str, list[str], Path], "tuple[list[Path], str]"]


# ── T-5541: element crops ────────────────────────────────────────────────────
# T-2026 AC#1 named verdict pills, a filter-button row and severity tags on /approvals (~56,900
# px); the page capture stops at MAX_FULL_PAGE_PX, so none of them was in range and the reviewer
# returned not-evaluated. A criterion that names elements now also gets a crop of each one, where
# it is on the page, per palette/mode key. Crops are extra evidence: not ledger-required pages.

_ELEMENT_NOUN = r"(?:pills?|buttons?|tags?|badges?|chips?|labels?|tabs?|links?|cards?|row)"
_ELEMENT_LIST_RE = re.compile(
    r"(?<![\w-])((?:[a-z][\w-]*\s+)?" + _ELEMENT_NOUN + r"(?:\s+row)?)\s*\(([^()\n]*/[^()\n]*)\)",
    re.IGNORECASE)
_SELECTOR_RE = re.compile(r"`([.#][A-Za-z_][\w-]*(?:[.#][A-Za-z_][\w-]*)*)`")
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{3,8}$")
_ARTICLES = {"the", "a", "an", "and", "or", "each", "every", "all"}
MAX_CROP_HEIGHT = 860          # a group taller than this is cropped item by item
CropCapturer = Callable[[str, list, Path, int], list]
OVER_CAP = "over the cap (REVIEWER_JUDGE_MAX_CAPTURES), NOT cropped"
NOT_FOUND = "not found on the page"


def element_targets(text: str) -> list[dict]:
    """T-5541: elements a criterion names, in text order: `{kind: 'text', name, alts}` for an
    element noun followed by an (A/B/C) list ("verdict pills (GO/DEFER/NO-GO)"), and
    `{kind: 'selector', name, selector}` for a backticked CSS class or id (never a hex colour)."""
    found: list[tuple[int, dict]] = []
    for m in _ELEMENT_LIST_RE.finditer(text or ""):
        words = m.group(1).split()
        if words and words[0].lower() in _ARTICLES:
            words = words[1:]
        alts = [a.strip() for a in m.group(2).split("/") if a.strip()]
        if len(alts) >= 2 and all(len(a) <= 24 for a in alts):
            found.append((m.start(), {"kind": "text", "name": " ".join(words), "alts": alts}))
    for m in _SELECTOR_RE.finditer(text or ""):
        if not _HEX_RE.match(m.group(1)):
            found.append((m.start(), {"kind": "selector", "name": m.group(1), "selector": m.group(1)}))
    out: list[dict] = []
    for _, t in sorted(found, key=lambda x: x[0]):
        if t["name"] not in [o["name"] for o in out]:
            out.append(t)
    return out


def target_label(t: dict) -> str:
    return f"{t['name']} ({'/'.join(t['alts'])})" if t["kind"] == "text" else f"`{t['name']}`"


def _crop_name(i: int, key: str, t: dict, j: int | None = None) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", f"{key} {t['name']}".lower()).strip("-")
    return f"crop-{i + 1:02d}-{slug}" + (f"-{j + 1}" if j is not None else "") + ".png"


# Rects (page coordinates) of the elements to crop: the ancestor of a match, at most
# MAX_CROP_HEIGHT tall, that holds the most alternatives (at least 2; the rest are named as not
# found in it); else each alternative's first match on its own.
_FIND_GROUP_JS = """([alts, maxh]) => {
  const norm = s => s.replace(/^[\\[(]+|[\\])]+$/g, '').toUpperCase();
  const esc = s => s.replace(/[.*+?^${}()|[\\]\\\\]/g, '\\\\$&');
  const res = alts.map(a => new RegExp('^\\\\W*' + esc(norm(a)) + '(?![\\\\w-])', 'i'));
  const first = alts.map(() => []);
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const v = n.nodeValue.trim();
    if (!v || v.length > 40) continue;
    const e = n.parentElement;
    const t = e ? (e.textContent || '').trim() : '';
    if (!t || t.length > 40 || !e.getClientRects().length) continue;
    res.forEach((re, k) => { if (first[k].length < 50 && t.length <= alts[k].length + 14 && re.test(t)) first[k].push(e); });
  }
  const present = first.map((l, k) => l.length ? k : -1).filter(k => k >= 0);
  const missing = alts.filter((a, k) => !first[k].length);
  if (!present.length) return {rects: [], missing};
  const rect = e => { const r = e.getBoundingClientRect();
    return {x: r.x + scrollX, y: r.y + scrollY, width: r.width, height: r.height}; };
  let best = null, bestIn = [];
  for (const k0 of present) for (const start of first[k0]) {
    let a = start.parentElement;
    for (let d = 0; a && d < 8; d++, a = a.parentElement) {
      if (a.getBoundingClientRect().height > maxh) break;
      const inside = present.filter(k => first[k].some(e => a.contains(e)));
      if (inside.length > bestIn.length) { best = a; bestIn = inside; }
      if (inside.length === present.length) break;
    }
    if (bestIn.length === present.length) break;
  }
  if (best && bestIn.length >= Math.min(2, present.length))
    return {rects: [rect(best)], missing, outside: present.filter(k => !bestIn.includes(k)).map(k => alts[k])};
  return {rects: present.map(k => rect(first[k][0])), missing};
}"""


def _capture_crops_playwright(base_url: str, plan: list, outdir: Path, cap: int) -> list[dict]:
    """Real crop capturer: [{key, target, paths, error}] for each (key, target) of `plan`. At most
    `cap` crops are taken; a target not found on a page is not tried on that page's other keys."""
    out = [{"key": k, "target": t["name"], "paths": [], "error": ""} for k, t in plan]
    absent: set[tuple[str, str]] = set()
    taken = 0
    if not plan:
        return out
    if not base_url:
        return [dict(o, error="no running Watchtower") for o in out]
    try:
        from playwright.sync_api import sync_playwright
    except Exception as e:  # noqa: BLE001
        return [dict(o, error=f"playwright unavailable: {e}") for o in out]
    outdir.mkdir(parents=True, exist_ok=True)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            loaded = ""
            for i, (key, t) in enumerate(plan):
                if (split_key(key)[0], t["name"]) in absent:
                    out[i]["error"] = NOT_FOUND
                    continue
                if taken >= cap:
                    out[i]["error"] = OVER_CAP
                    continue
                try:
                    if key != loaded:
                        path, palette, mode = split_key(key)
                        resp = page.goto(base_url.rstrip("/") + path, timeout=30000)
                        if resp is None or resp.status >= 400:
                            out[i]["error"] = f"HTTP {getattr(resp, 'status', '?')}"
                            loaded = ""
                            continue
                        _apply_appearance(page, palette, mode)
                        loaded = key
                    if t["kind"] == "selector":
                        loc = page.locator(t["selector"]).first
                        if loc.count() == 0:
                            out[i]["error"] = NOT_FOUND
                            absent.add((split_key(key)[0], t["name"]))
                            continue
                        outside = []
                        rects, missing = [loc.evaluate(
                            "e => { const r = e.getBoundingClientRect(); return {x: r.x + scrollX,"
                            " y: r.y + scrollY, width: r.width, height: r.height}; }")], []
                    else:
                        got = page.evaluate(_FIND_GROUP_JS, [t["alts"], MAX_CROP_HEIGHT])
                        rects, missing = got.get("rects") or [], got.get("missing") or []
                        outside = got.get("outside") or []
                    if not rects:
                        out[i]["error"] = NOT_FOUND
                        absent.add((split_key(key)[0], t["name"]))
                        continue
                    taken += 1
                    for j, r in enumerate(rects):
                        # Scroll it to the top of the viewport and clip there: a full-page clip
                        # of /approvals (57,000 px) took 31 s per crop.
                        pad = 12
                        top = float(page.evaluate("y => { window.scrollTo(0, y); return scrollY; }",
                                                  max(0, r["y"] - pad)))
                        x, y = max(0, r["x"] - pad), max(0.0, r["y"] - pad - top)
                        clip = {"x": x, "y": y, "width": max(1, min(1280 - x, r["width"] + 2 * pad)),
                                "height": max(1, min(900 - y, min(r["height"], MAX_CROP_HEIGHT) + 2 * pad))}
                        f = outdir / _crop_name(i, key, t, j if len(rects) > 1 else None)
                        page.screenshot(path=str(f), clip=clip, timeout=30000)
                        out[i]["paths"].append(f)
                    out[i]["error"] = "; ".join(
                        ([f"{NOT_FOUND}: " + "/".join(missing)] if missing else [])
                        + (["on the page but not in this crop: " + "/".join(outside)] if outside else []))
                except Exception as e:  # noqa: BLE001
                    out[i]["error"] = str(e)[:300]
            browser.close()
    except Exception as e:  # noqa: BLE001
        return [dict(o, error=o["error"] or f"browser failure: {e}") for o in out]
    return out


_FRAMEWORK_ROOT = Path(__file__).resolve().parents[2]
VISUAL_DIR = ".context/visual"   # T-4212 convention: <state>@<width>.png per task


def _ux_widths(root: Path) -> list[int]:
    """UX_SHOT_WIDTHS, resolved the way `fw_config` resolves it (env > .framework.yaml > registry).
    Raises PlanError when the value is not a valid width list, so a bad config is a refusal."""
    raw = os.environ.get("FW_UX_SHOT_WIDTHS", "")
    if not raw:
        fw_root = os.environ.get("FRAMEWORK_ROOT") or str(_FRAMEWORK_ROOT)
        raw = subprocess.run(
            ["bash", "-c", 'source "$1/lib/config.sh" && PROJECT_ROOT="$2" fw_config UX_SHOT_WIDTHS',
             "_", fw_root, str(root)], capture_output=True, text=True, timeout=30).stdout.strip()
    return ux_shots.parse_widths(raw)


def _gather_visual(root: Path, task_id: str, task_data: dict) -> dict:
    """T-4214: the T-4202 evidence a render criterion is judged on. Every state of the task's
    Visual Verification checklist at every configured width ({state, width, path, sha256}; sha256
    empty when the shot is missing), and the checklist's own problems (`visual_checklist.check`:
    widths, blank or invalid cells, unnoted non-ok cells, fewer than 3 shots per state)."""
    try:
        widths = _ux_widths(root)
    except Exception as e:  # noqa: BLE001 - an unreadable width config refuses the evidence
        return {"widths": [], "shots": [], "problems": [f"UX_SHOT_WIDTHS unreadable: {e}"]}
    header, rows = visual_checklist.parse_table(
        visual_checklist.section_body(task_data["text"]) or "")
    states = list(dict.fromkeys(cells[0] for cells in rows if cells and cells[0]))
    shots = []
    problems = visual_checklist.check(task_data["path"], root, task_id, widths)
    for st in states:
        steps, recorded = _steps_record(root, task_id, st, problems)
        for w in widths:
            # T-5662: a shot `fw ux shots` put into the evidence store is cited by its blob;
            # one captured before the store is read where it always was.
            stored = ux_shots.stored_shot(root, task_id, st, w)
            rel = stored["path"] if stored else f"{VISUAL_DIR}/{task_id}/{st}@{w}.png"
            f = root / rel
            sh = {"state": st, "width": w, "path": rel,
                  "sha256": vl._hash_path(f) if f.is_file() else ""}
            if stored and len(stored["segments"]) > 1:
                sh["segments"] = stored["segments"]
            if steps:
                # T-4391: an interaction state carries the hash of the steps that produced it, and
                # its shot must be the one `fw ux shots` recorded for those steps.
                sh["steps_sha256"] = steps
                if sh["sha256"] and recorded.get(w) != sh["sha256"]:
                    problems.append(f"state '{st}': {sh['path']} is not the one `fw ux shots` captured "
                                    f"from its steps file at {w}px — re-run fw ux shots")
            shots.append(sh)
    return {"widths": widths, "shots": shots, "problems": problems}


def _steps_record(root: Path, task_id: str, state: str, problems: list[str]) -> tuple[str, dict]:
    """T-4391: (steps_sha256, {width: shot sha256}) from the state's `fw ux shots` capture manifest
    when it was captured from a steps file; ('', {}) for a URL state or no manifest. A manifest
    that cannot be read, or whose steps file no longer hashes to the recorded value, is a problem."""
    m = root / VISUAL_DIR / task_id / f"{state}.capture.json"
    if not m.is_file():
        return "", {}
    try:
        rec = json.loads(m.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        problems.append(f"state '{state}': capture manifest {m.name} is unreadable ({e})")
        return "", {}
    if rec.get("source") != "steps":
        return "", {}
    want = str(rec.get("steps_sha256") or "")
    sf = Path(str(rec.get("steps_file") or ""))
    sf = sf if sf.is_absolute() else root / sf
    have = vl._hash_path(sf) if sf.is_file() else ""
    if not want or have != want:
        problems.append(f"state '{state}': steps file {rec.get('steps_file')!r} "
                        + ("is missing" if not have else "changed since capture")
                        + " — re-run fw ux shots")
    # T-5662: a shot stored in the evidence store is compared by its blob's hash (the file the
    # judge cites); one captured before the store by its PNG's.
    shots = {int(x.get("width", 0)): str(((x.get("store") or {}).get("sha256")
                                          if isinstance(x.get("store"), dict) else "")
                                         or x.get("sha256") or "")
             for x in rec.get("shots") or []}
    return want or "missing", shots


def _capture_notes(path: Path, pages: list[str]) -> dict:
    """T-4960: the capturer's per-page notes for the pages planned now; {} when absent or bad."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {p: raw[p] for p in pages if isinstance(raw, dict) and isinstance(raw.get(p), dict)}


def cut_short_lines(ev: dict) -> list[str]:
    """T-5728: one line per captured page whose bands stop above its bottom (page, captured vs
    total px), for the judge's output; the run record carries the same fields per capture."""
    return [f"CUT SHORT — {c.get('page')}: captured the top {int(c.get('captured_px') or 0):,} of "
            f"{int(c.get('page_height') or 0):,} px ({len(c.get('segments') or [])} bands, the most "
            f"one review seat is given)"
            for c in (ev.get("captures") or []) + (ev.get("context_captures") or [])
            if c.get("cut_short")]


def _note_lines(notes: dict) -> list[str]:
    """Brief lines for the capture notes: tall pages shown from the top, and console errors."""
    out: list[str] = []
    for p, n in notes.items():
        if n.get("cut_short") or n.get("clipped") or n.get("viewport_only"):
            shown = int(n.get("captured_px") or MAX_FULL_PAGE_PX)
            out.append(f"- `{p}` is {n.get('height', '?'):,} px tall, over the {MAX_FULL_PAGE_PX:,} px "
                       f"a review seat can be given ({MAX_PAGE_BANDS} bands): its screenshots show the "
                       f"first {shown:,} px of the page only. Judge sections further down from the "
                       "task's own visual evidence (fw ux shots crops) below.")
        errs = n.get("console_errors") or []
        count = n.get("console_error_count", len(errs))
        if count:
            out.append(f"- `{p}`: the browser reported {count} console/page error(s):")
            out += [f"  - {e}" for e in errs]
        else:
            out.append(f"- `{p}`: the browser reported no console or page errors.")
    return out


def _bare_get_refusals(base_url: str, pages: list[str]) -> dict[str, str]:
    """T-5151: {page: "HTTP <code>"} for pages that answer a bare GET with 4xx. Pages that answer
    2xx/3xx/5xx, or that cannot be asked, are left in (never excluded on a guess)."""
    out: dict[str, str] = {}
    if not base_url:
        return out
    import urllib.error
    import urllib.request
    for p in pages:
        try:
            with urllib.request.urlopen(base_url.rstrip("/") + p, timeout=15) as r:
                code = r.status
        except urllib.error.HTTPError as e:
            code = e.code
        except Exception:  # noqa: BLE001 — unreachable: keep the page required
            continue
        if 400 <= code < 500:
            out[p] = f"HTTP {code}"
    return out


# ── T-5513: what to capture, beyond one default-palette shot per page ────────
# Reviewer verdicts on T-2025/T-3078/T-3843 (2026-12-04) came back amber or not-evaluated on thin
# evidence: one palette, the top of a tall page, unstyled fragment routes, `/arcs/<slug>/close`
# never resolved (its tail `/close` captured as a page instead), and no word that the state the
# criterion asks about (a pending Tier 0 card) did not exist. The plan below is general: palette
# fan-out when a criterion mentions palettes, fragment routes left out, placeholder routes resolved
# to real instances, absent state named, and a cap on the number of captures.

PALETTES = ("slate", "linen", "stone", "paper", "bone", "console")   # web/blueprints/settings.py
MODES = ("light", "dark")
MAX_CAPTURES_KEY = "REVIEWER_JUDGE_MAX_CAPTURES"
MAX_CAPTURES_DEFAULT = 24
_PALETTE_RE = re.compile(r"\bpalettes?\b", re.IGNORECASE)
_DARK_RE = re.compile(r"\bdark\b", re.IGNORECASE)
_KEY_RE = re.compile(r"^(.*?) \[palette=([a-z]+)(?: mode=([a-z]+))?\]$")


def max_captures(root: Path) -> int:
    """REVIEWER_JUDGE_MAX_CAPTURES (env FW_ > .framework.yaml > 24); 1-200, else the default."""
    raw = _config_value(root, MAX_CAPTURES_KEY, str(MAX_CAPTURES_DEFAULT))
    try:
        n = int(str(raw).strip())
    except ValueError:
        return MAX_CAPTURES_DEFAULT
    return n if 1 <= n <= 200 else MAX_CAPTURES_DEFAULT


def wants_palettes(text: str) -> bool:
    return bool(_PALETTE_RE.search(text or ""))


def wants_modes(text: str) -> bool:
    """Light AND dark are captured only when the criterion talks about dark mode."""
    return bool(_DARK_RE.search(text or ""))


def capture_key(path: str, palette: str = "", mode: str = "") -> str:
    """The page key the ledger requires a screenshot for: the path, plus the appearance it was
    captured in when not the default (`/approvals [palette=linen mode=dark]`)."""
    if not palette:
        return path
    return f"{path} [palette={palette}" + (f" mode={mode}" if mode else "") + "]"


def split_key(key: str) -> tuple[str, str, str]:
    """(path, palette, mode) of a capture key; palette/mode '' for the default appearance."""
    m = _KEY_RE.match(key)
    return (m.group(1), m.group(2), m.group(3) or "") if m else (key, "", "")


def _http_get(base_url: str, page: str, limit: int = 8192) -> tuple[int, str]:
    """(status, first `limit` bytes as text) of a bare GET; (0, '') when it cannot be asked."""
    import urllib.error
    import urllib.request
    try:
        with urllib.request.urlopen(base_url.rstrip("/") + page, timeout=15) as r:
            return r.status, r.read(limit).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001
        return 0, ""


def _fragment_routes(base_url: str, pages: list[str]) -> dict[str, str]:
    """{page: why} for pages that answer 2xx with an HTML fragment (no <html> document): an HTMX
    partial (`/approvals-content`) renders unstyled on its own, and its content is captured inside
    its parent page. Pages that cannot be asked are kept (never excluded on a guess)."""
    out: dict[str, str] = {}
    if not base_url:
        return out
    for p in pages:
        code, head = _http_get(base_url, p)
        low = head.lstrip().lower()
        if 200 <= code < 300 and low and not low.startswith("<!doctype") and "<html" not in low[:4096]:
            out[p] = "a fragment route: no <html> document, it renders unstyled on its own"
    return out


def _fragment_parent(path: str) -> str:
    """The page a fragment route most likely renders inside: its first path segment without a
    `-suffix` (`/approvals-content`, `/approvals/continuous-state` -> `/approvals`); '' if none."""
    seg = path.split("?")[0].split("/")[1] if path.count("/") else ""
    parent = "/" + seg.split("-")[0] if seg else ""
    return parent if parent and parent != path else ""


def _arc_record(f: Path) -> dict | None:
    import yaml
    try:
        data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001
        return None
    return data if isinstance(data, dict) else None


def _in_progress_arcs(root: Path) -> list[str]:
    return [f.stem for f in sorted((root / ".context" / "arcs").glob("*.yaml"))
            if str((_arc_record(f) or {}).get("status") or "") == "in-progress"]


_ARC_PAGE_RE = re.compile(r"^/arcs/([\w-]+)((?:/[\w-]+)*)$")


def _named_arc_states(root: Path, pages: list[str]) -> tuple[list[str], list[str], dict[str, str]]:
    """T-5542: arc pages a criterion names literally (`/arcs/<real-slug>/close`) whose arc is not
    in progress (T-5517 named an arc closed the same day). Returns (templates, notes, labels): the
    page's placeholder form, so an in-progress arc in the needed state is captured too, a note
    saying the named arc is not in progress, and a label for its page. Read-only."""
    templates: list[str] = []
    notes: list[str] = []
    labels: dict[str, str] = {}
    for pg in pages:
        m = _ARC_PAGE_RE.match(pg)
        if not m or not (root / ".context" / "arcs" / f"{m.group(1)}.yaml").is_file():
            continue
        slug = m.group(1)
        rec = _arc_record(root / ".context" / "arcs" / f"{slug}.yaml") or {}
        status = str(rec.get("status") or "").strip() or "unknown"
        if status == "in-progress":
            continue
        at = rec.get("closed_at")
        if hasattr(at, "strftime"):   # YAML reads an ISO timestamp as a datetime
            at = at.strftime("%Y-%m-%dT%H:%M:%SZ")
        since = f" (since {at})" if at else ""
        labels[pg] = f"arc {slug}, {status}{since}, not in progress"
        templates.append(f"/arcs/<slug>{m.group(2)}")
        note = (f"state changed: arc {slug} that the criterion names is {status}{since}, not in "
                f"progress, so its pages show a {status} arc, not the state the steps describe; "
                "judge that state on the in-progress arc pages labelled above, if any")
        if note not in notes:
            notes.append(note)
    return list(dict.fromkeys(templates)), notes, labels


def _arc_close_recommendation(base_url: str, slug: str) -> bool | None:
    """Whether /arcs/<slug>/close shows a close recommendation (web/templates/arc_close.html):
    True, False, or None when the page cannot be read. Read-only."""
    code, html = _http_get(base_url, f"/arcs/{slug}/close", limit=400_000)
    if not (200 <= code < 300) or not html:
        return None
    if "No close recommendation yet" in html:
        return False
    return True if "Agent Recommendation" in html else None


_TASK_ROUTES = {"tasks", "task", "review", "inception"}
_PLACEHOLDER_RE = re.compile(r"<[\w:]+>")


def _resolve_arcs(root: Path, base_url: str, contrast: bool) -> tuple[list[tuple[str, str]], list[str]]:
    arcs = _in_progress_arcs(root)
    if not arcs:
        return [], ["state not present: no in-progress arc in .context/arcs to open"]
    if not contrast:
        return [(arcs[0], f"arc {arcs[0]}")], []
    if not base_url:
        return [(arcs[0], f"arc {arcs[0]}")], [
            "state not checked: no running Watchtower, so arcs with and without a close "
            "recommendation could not be told apart; only one arc is captured"]
    found: dict[bool, str] = {}
    for slug in arcs:
        has = _arc_close_recommendation(base_url, slug)
        if has is not None and has not in found:
            found[has] = slug
        if len(found) == 2:
            break
    out, notes = [], []
    for has, label in ((True, "with a close recommendation"), (False, "without a close recommendation")):
        if has in found:
            out.append((found[has], f"arc {found[has]}, {label}"))
        else:
            notes.append(f"state not present: no in-progress arc {label} "
                         f"(checked {len(arcs)} arc(s) on /arcs/<slug>/close)")
    return out, notes


def _resolve_templates(root: Path, base_url: str, task_id: str, templates: list[str],
                       text: str) -> tuple[list[tuple[str, str]], list[str]]:
    """T-5513: [(page, label)] for each placeholder route, resolved to real instances of the
    project, and notes for those that cannot be. Arcs: one in-progress arc, or one with and one
    without a close recommendation when the criterion talks about the recommendation. Task routes:
    the task under review. Anything else is named as not resolvable, never guessed."""
    pages: list[tuple[str, str]] = []
    notes: list[str] = []
    arcs_cache: tuple | None = None
    for t in templates:
        seg = t.split("/")[1].lower()
        if len(_PLACEHOLDER_RE.findall(t)) != 1:
            notes.append(f"state not present: `{t}` has more than one placeholder; not resolved")
            continue
        if seg == "arcs":
            if arcs_cache is None:
                arcs_cache = _resolve_arcs(root, base_url, bool(re.search(r"recommendation", text, re.I)))
                notes += arcs_cache[1]
            # T-5565: a function replacement, so the slug is data and never a template (T-2730).
            pages += [(_PLACEHOLDER_RE.sub(lambda _m, s=slug: s, t), label) for slug, label in arcs_cache[0]]
        elif seg in _TASK_ROUTES:
            pages.append((_PLACEHOLDER_RE.sub(lambda _m: task_id, t), f"this task ({task_id})"))
        else:
            notes.append(f"state not present: `{t}` names a placeholder the judge cannot resolve "
                         "to a real page; it is not captured")
    return pages, notes


def _pending_tier0(root: Path, need_origin: bool) -> int:
    """Pending, unexpired Tier 0 approval cards /approvals would show (read-only)."""
    import yaml
    n = 0
    now = datetime.now(timezone.utc).timestamp()
    for f in (root / ".context" / "approvals").glob("pending-*.yaml"):
        try:
            data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
            ts = datetime.fromisoformat(str(data.get("timestamp") or "").replace("Z", "+00:00"))
        except Exception:  # noqa: BLE001
            continue
        if data.get("status", "pending") != "pending" or now - ts.timestamp() > 3600:
            continue
        if need_origin and not ((data.get("origin") or {}).get("task")):
            continue
        n += 1
    return n


def _tier0_state(root: Path, text: str) -> str:
    if not (re.search(r"\btier[ -]?0\b", text, re.I) and re.search(r"\b(card|pending)\b", text, re.I)):
        return ""
    need_origin = bool(re.search(r"\borigin\b", text, re.I))
    if _pending_tier0(root, need_origin):
        return ""
    return ("state not present: /approvals shows no pending Tier 0 approval card"
            + (" with an origin task" if need_origin else "")
            + " (no unexpired .context/approvals/pending-*.yaml); the screenshots cannot show one")


# (criterion text) -> '' or a "state not present: ..." note. Read-only probes only: the judge never
# creates state (an approval, a ledger row) to make a page show something.
STATE_PROBES: list[Callable[[Path, str], str]] = [_tier0_state]


# T-5529: a page the criterion mentions only as where a setting is changed ("cycling the six
# palettes ... at /settings/appearance") or as where to navigate from ("navigate from /") is not
# what is judged. Words in the same clause, just before the mention.
_SETTING_RE = re.compile(r"\b(cycl\w*|switch\w*|chang\w*|toggl\w*|select\w*|pick\w*|choos\w*|"
                         r"set|setting|flip\w*)\b[^\n]*\b(at|in|on|via|using|from)\s*$", re.IGNORECASE)
_NAV_RE = re.compile(r"\b(from|navigat\w*|via|through|reached|reach)\s*$", re.IGNORECASE)
_CLAUSE_RE = re.compile(r"[\n;]|[.,!?:](?=\s)")
_HOST_TAIL_RE = re.compile(r"(?:https?://[^\s/`'\"()<>]+|\bWT)$")


def _mentions(text: str, path: str) -> list[str]:
    """The clause text before each exact mention of `path` (`/arcs` in `/arcs/x` is not one),
    with any scheme://host:port before the path removed."""
    out = []
    for m in re.finditer(re.escape(path) + r"(?![\w/<>-])", text):
        before = text[:m.start()]
        host = _HOST_TAIL_RE.search(before)
        if host:
            before = before[:host.start()]
        elif before and before[-1] not in " \t\n`'\"(":
            continue                                       # inside a longer path or word
        cut = list(_CLAUSE_RE.finditer(before))
        out.append(before[cut[-1].end():] if cut else before)
    return out


def _incidental_pages(text: str, pages: list[str]) -> dict[str, str]:
    """T-5529: {page: why} for pages captured once, not per palette/mode: every mention of the
    page sits in a clause that changes a setting there or navigates from it, or the page is never
    mentioned and is the parent list page of another page in the plan (`/arcs` of `/arcs/x`).
    Empty when that would leave no judged page (nothing changes then)."""
    out: dict[str, str] = {}
    for pg in pages:
        clauses = _mentions(text, pg)
        if clauses:
            kinds = ["setting" if _SETTING_RE.search(c) else "nav" if _NAV_RE.search(c) else ""
                     for c in clauses]
            if all(kinds):
                out[pg] = ("where a setting is changed" if "setting" in kinds
                           else "a page navigated from")
            continue
        child = next((o for o in pages if o != pg and o.startswith(pg.rstrip("/") + "/")), "")
        if child:
            out[pg] = f"the page {child} is reached from"
    return out if len(out) < len(pages) else {}


def _plan_captures(criteria: list[dict], pages: list[str], cap: int,
                   incidental: dict[str, str] | None = None) -> dict:
    """T-5513: {'keys', 'dropped'} — every page once (in the first palette when
    a criterion mentions palettes), then the other palette/mode variants round-robin across pages
    up to `cap`. Every page's first capture is required whatever the cap (T-4943); only the extra
    variants are capped, and the ones left out are named.

    T-5529: an `incidental` page (where a setting is changed, a page navigated from) is captured
    once and gets no variants; when the judged pages' captures do not fit the cap, the incidental
    captures are dropped first, before any variant of a judged page."""
    text = "\n".join(_named_text(c) for c in criteria)
    incidental = incidental or {}
    variants: list[tuple[str, str]] = [("", "")]
    if wants_palettes(text):
        modes = MODES if wants_modes(text) else ("",)
        variants = [(p, m) for p in PALETTES for m in modes]
    judged = [pg for pg in pages if pg not in incidental]
    first = [capture_key(pg, *variants[0]) for pg in judged]
    once = [capture_key(pg, *variants[0]) for pg in pages if pg in incidental]
    extra = [capture_key(pg, *v) for v in variants[1:] for pg in judged]
    room = max(0, cap - len(first))
    keep_extra = extra[:room]
    room_once = max(0, room - len(extra))
    keys = first + keep_extra + once[:room_once]
    order = {k: i for i, k in enumerate(capture_key(pg, *variants[0]) for pg in pages)}
    keys.sort(key=lambda k: order.get(k, len(order)))          # first captures in page order
    return {"keys": keys, "dropped": extra[room:] + once[room_once:]}


NOT_DISPATCHED = "not dispatched: no screenshots for a render criterion"


def _no_checklist_render(task_data: dict, criteria: list[dict]) -> dict[int, str]:
    """T-5493: {ac: reason} for render criteria (the ledger's `_is_render_review`, mirrored in
    `render`) on a task with NO Visual Verification section. The ledger refuses every render green
    without that checklist (`_visual_fault`, T-4214), and a seat cannot write it, so a seat could
    only return not-evaluated: such a criterion is not dispatched."""
    if visual_checklist.section_body(task_data.get("text") or "") is not None:
        return {}
    return {c["ac_index"]: ("render-surface criterion: the verdict ledger needs the task's "
                            "'## Visual Verification' checklist and its fw ux shots (T-4214), "
                            "and the task has none — add them, then judge again")
            for c in criteria if c.get("render")}


def _never_capture(base_url: str, pages: list[str], outdir: Path) -> tuple[list[Path], str]:
    raise AssertionError("re-planning evidence after dropping criteria never captures")


def _checklist_complete(ev: dict) -> bool:
    """T-5687: the task's Visual Verification checklist passes and has a shot for every state at
    every configured width (the evidence `verdict_ledger._visual_fault` judges a render green on)."""
    vis = ev.get("visual") or {}
    shots = vis.get("shots") or []
    return bool(shots) and not vis.get("problems") and all(s.get("sha256") for s in shots)


def _unseeable(ev: dict, criteria: list[dict], *, dry_run: bool) -> dict[int, str]:
    """T-5493: {ac: reason} for screenshot criteria the judge holds no usable screenshot for: no
    page could be derived, or (after a real capture) not one page was captured. A seat given none
    can only return not-evaluated, so these are not dispatched. A partial capture still goes out:
    the brief names the pages not seen and the ledger refuses a green that depends on them."""
    screened = [c for c in criteria if needs_screenshots(c)]
    if not screened:
        return {}
    why = ""
    if not ev.get("pages") and _checklist_complete(ev):
        # T-5687: no page of the app was derived (an API-only change: /api/ routes are not pages,
        # T-5646), but the task's own checklist has every state at every width. The criterion is
        # judged on those shots; the ledger applies `_visual_fault` (every shot exists, is cited).
        return {}
    if not ev.get("pages"):
        why = "no page of this project's Watchtower is named by the criterion or rendered by the task's web/ changes"
        if ev.get("not_pages"):
            why += " (left out, not pages on their own: " + ", ".join(sorted(ev["not_pages"])) + ")"
        if ev.get("fragments"):
            why += " (left out, fragment routes: " + ", ".join(sorted(ev["fragments"])) + ")"
        if ev.get("state_notes"):
            why += " (" + "; ".join(ev["state_notes"]) + ")"
    elif not dry_run and not ev.get("shots"):
        why = f"screenshot capture failed: {ev.get('error') or 'no screenshot captured'}"
    return {c["ac_index"]: why for c in screened} if why else {}


def _oversized_evidence(root: Path, evidence: dict) -> list[tuple[str, int]]:
    """T-5173: [(path, size)] for evidence the verdict commit would carry that is over the
    large-file limit: the judge's own page captures and the task's Visual Verification shots."""
    paths = list(evidence.get("shots") or [])
    paths += [s.get("path") for s in (evidence.get("visual") or {}).get("shots") or []
              if s.get("path")]
    seen, found = set(), []
    for rel in paths:
        if rel in seen:
            continue
        seen.add(rel)
        p = Path(rel) if Path(rel).is_absolute() else root / rel
        for _, size in large_file_limit.oversized([p]):
            found.append((rel, size))
    return found


def _last_page_segments(root: Path, task_id: str) -> dict[str, int]:
    """T-5694: {page: stored segment count} from the task's most recent registered review run,
    read-only. A dry run captures nothing, so this is the best estimate of how many images each
    planned page will be (T-4458: 10 pages planned, 37 segments stored by the previous run)."""
    try:
        runs = [r for r in vl._read(vl.RUNS, root)
                if r.get("kind") == "run" and r.get("task") == task_id]
    except Exception:  # noqa: BLE001 - no estimate is the plain lower bound, not a refusal
        return {}
    for r in reversed(runs):
        got = {c.get("page"): len(c.get("segments") or []) or 1
               for c in r.get("captures") or [] if c.get("ok") and c.get("page")}
        if got:
            return got
    return {}


def _page_capture_images(evidence: dict, estimate: dict[str, int] | None = None
                         ) -> list[tuple[str, list[str]]]:
    """T-5694: [(page, image paths)] for the judge's own captures of the required pages, which the
    ledger needs every seat to cite (`_run_fault` "required page"). After capture: the stored
    segments of each verified capture (a tall page is several); a failed capture is no image. On a
    dry run nothing is captured yet: each planned page counts as the segments the last run stored
    for it (`estimate`), else as one image. Element crops (T-5541) are extra evidence, never
    required, and are not counted."""
    caps = evidence.get("captures") or []
    if not caps:
        return [(p, [""] * max(1, (estimate or {}).get(p, 1))) for p in evidence.get("pages") or []]
    return [(c.get("page") or "", [g.get("path") or "" for g in (c.get("segments") or [c])])
            for c in caps if c.get("ok")]


def _seat_image_overflow(evidence: dict, criteria: list[dict],
                         page_estimate: dict[str, int] | None = None) -> str:
    """T-5686: the refusal when a screenshot criterion's evidence cannot all reach one review seat, else ''.

    A seat is attached at most review_seat_evidence.MAX_ATTACHED images, in brief order. The ledger
    needs, for a render green, every Visual Verification shot cited (`_visual_fault`), and for every
    render or page criterion a cited screenshot of each required page (T-5694). Counted per
    criterion: checklist shot segments (render criteria only; a tall state is stored as several),
    the images the criterion itself cites, and the judge's page captures (`_page_capture_images`).
    Over the cap a panel is spent on evidence no seat sees (T-3580: 49 segments, two rung-5 panels;
    T-4458: 37 page segments + 12 checklist shots)."""
    screened = [c for c in criteria if needs_screenshots(c)]
    if not screened:
        return ""
    per: list[tuple[str, int]] = []
    shot_paths: set[str] = set()
    for s in (evidence.get("visual") or {}).get("shots") or []:
        if not s.get("sha256"):
            continue  # a missing shot is named MISSING in the brief, not attached
        segs = s.get("segments") or []
        per.append((f"{s.get('state')}@{s.get('width')}", max(1, len(segs))))
        shot_paths.add(s.get("path") or "")
        shot_paths.update(g.get("path") or "" for g in segs)
    n_shots = sum(n for _, n in per)
    pages = _page_capture_images(evidence, page_estimate)
    page_paths = {p for _, paths in pages for p in paths if p}
    n_pages = sum(len(paths) for _, paths in pages)
    planned = not (evidence.get("captures") or [])
    cap = review_seat_evidence.MAX_ATTACHED
    out = []
    for c in screened:
        text = c.get("raw_body") or c.get("body") or ""
        own = [r for r in review_seat_evidence.cited(text) if r.lower().endswith(review_seat_evidence.IMAGE_EXTS)]
        own += review_seat_evidence.cited_images(text)
        checklist = n_shots if c.get("render") else 0
        own = [r for r in dict.fromkeys(own)
               if r not in page_paths and not (c.get("render") and r in shot_paths)]
        total = checklist + len(own) + n_pages
        if total > cap:
            out.append(f"AC#{c['ac_index']} needs {total} images ({checklist} checklist segments, "
                       f"{len(own)} cited by the criterion, {n_pages} page captures)"
                       + (f" (cited by the criterion: {', '.join(own)})" if own else ""))
    if not out:
        return ""
    msg = ("evidence over the seat attach cap — nothing dispatched: "
           + "; ".join(out) + f", a seat is given at most {cap} (review_seat_evidence.MAX_ATTACHED) "
           "and the ledger needs every checklist shot and a screenshot of every required page cited.")
    if per:
        msg += (" Checklist shots: "
                + ", ".join(f"{sw}: {n} segment{'s' if n != 1 else ''}" for sw, n in per)
                + f" ({n_shots} in total).")
    if pages:
        msg += (" Page captures: " + ", ".join(
            f"{pg}: {len(paths)} segment{'s' if len(paths) != 1 else ''}" for pg, paths in pages)
            + (f" ({n_pages} planned: the segments the last run stored for the page, else one; "
               "a tall page is stored as several)"
               if planned else f" ({n_pages} in total)") + ".")
    return msg + (" Re-shoot the tall state(s) with a steps file ending in a crop step (fw ux shots, "
                  "T-4958), or name fewer pages in the criterion, then judge again.")


def _stored_capture(root: Path, page: str, f: Path, note: dict | None = None) -> dict:
    """T-5662: a captured page put into the evidence store (lib/evidence_store.py). The capture
    record names the store blob (sha256 = the stored bytes' hash, path = the blob) of the page's
    first segment, and `segments` every stored piece with the page rows it covers: a page taller
    than EVIDENCE_SEGMENT_CAP_PX is stored as viewport-height segments. The raw capture under
    EVIDENCE_DIR stays as the git-ignored working copy; nothing cites it.

    T-5728: when the capturer already stored the page as bands (its note carries `segments`, each
    blob present in the store), those are cited as they are, with the page height, the rows
    captured and `cut_short`; the working copy (first band only) is not re-stored."""
    segs = _noted_segments(root, note)
    if segs:
        return {"page": page, "ok": True, "sha256": segs[0]["sha256"], "path": segs[0]["path"],
                "segments": segs, "page_height": int(note.get("height") or 0),
                "captured_px": int(note.get("captured_px") or 0),
                "cut_short": bool(note.get("cut_short")), "error": ""}
    try:
        segs = evidence_store.segment_records(evidence_store.put_page(f, root), root)
    except Exception as e:  # noqa: BLE001
        # An image the store cannot hold losslessly (it refuses rather than convert) is cited
        # as it was before the store, by its own bytes; the refusal is recorded, not hidden.
        return {"page": page, "ok": True, "sha256": vl._hash_path(f),
                "path": str(f.resolve().relative_to(root.resolve())), "error": "",
                "store_error": f"evidence store refused the capture: {e}"}
    return {"page": page, "ok": True, "sha256": segs[0]["sha256"], "path": segs[0]["path"],
            "segments": segs, "error": ""}


def _noted_segments(root: Path, note: dict | None) -> list[dict]:
    """T-5728: the band segments a capture note names, when every one is a present store blob
    whose name is its hash; [] otherwise (the caller then stores the working copy itself)."""
    segs = (note or {}).get("segments") if isinstance(note, dict) else None
    if not isinstance(segs, list) or not segs:
        return []
    out = []
    for g in segs:
        if not isinstance(g, dict):
            return []
        sha, rel = str(g.get("sha256") or ""), str(g.get("path") or "")
        if not (evidence_store.is_store_path(rel) and Path(rel).stem == sha
                and (root / rel).is_file()):
            return []
        out.append({"sha256": sha, "path": rel, "top": int(g.get("top", 0)),
                    "bottom": int(g.get("bottom", 0))})
    return out


def _store_crops(root: Path, paths: list[Path]) -> tuple[list[str], str]:
    """T-5662: element crops put into the evidence store: (store paths, error)."""
    out, errs = [], []
    for p in paths:
        try:
            out += [evidence_store.rel(b.path, root) for b in evidence_store.put(p, root)]
        except Exception as e:  # noqa: BLE001 - kept as before the store, and said
            out.append(str(p.resolve().relative_to(root.resolve())))
            errs.append(f"evidence store refused {p.name}, cited as captured: {e}")
    return out, "; ".join(errs)


def _gather_evidence(root: Path, task_id: str, task_data: dict, criteria: list[dict],
                     capture: Capturer, *, dry_run: bool, crop: CropCapturer | None = None) -> dict:
    """{'needed', 'pages', 'shots', 'error', 'captures', 'partial'}.

    T-5541: `crop_plan`/`crops` are element crops (named by the criterion) per palette/mode key,
    taken by `crop` when given; extra evidence, never a ledger-required page.

    `captures` is the per-page result the ledger will be given: {'page', 'ok', 'sha256', 'path',
    'error'}. A page with no verified screenshot is `ok: False` whatever else was captured, so a
    partial capture is preserved rather than collapsed into a single pass/fail."""
    screened = [c for c in criteria if needs_screenshots(c)]   # T-5352: render OR page
    needed = bool(screened)
    ev = {"needed": needed, "pages": [], "shots": [], "error": "", "captures": [], "partial": [],
          "labels": {}, "state_notes": [], "fragments": {}, "dropped": [], "cap": 0,
          "incidental": {}, "crop_plan": [], "crops": [], "context_pages": [],
          "context_captures": []}
    if not needed:
        return ev
    base = _watchtower_url(root)
    ev["pages"] = _pages_for(root, task_id, task_data["text"], screened)
    named = {p for c in screened for p in _criterion_pages(root, _named_text(c))}
    # T-5513: routes named with a placeholder (`/arcs/<slug>/close`) resolve to real instances,
    # each labelled in the brief; what cannot be resolved is said, not guessed.
    text = "\n".join(_named_text(c) for c in screened)
    templates = list(dict.fromkeys(t for c in screened
                                   for t in evidence_need.route_templates(_named_text(c))))
    # T-5542: a named arc page whose arc is not in progress is kept, labelled and said; its
    # placeholder form is resolved too, so an in-progress arc in the needed state is captured.
    arc_templates, arc_notes, arc_labels = _named_arc_states(root, ev["pages"])
    ev["labels"].update(arc_labels)
    templates = list(dict.fromkeys(templates + arc_templates))
    resolved, notes = _resolve_templates(root, base, task_id, templates, text)
    notes = notes + arc_notes
    for pg, label in resolved:
        if pg not in ev["pages"]:
            ev["pages"].append(pg)
        ev["labels"][pg] = label
        named.add(pg)
    # T-5151: a route found only as a changed blueprint's GET route (not named by the
    # criterion) that answers a bare GET with 4xx needs a query or a body (/ask, /ask/stream,
    # /search/load-conversation): it is not a page on its own. Requiring a screenshot of it made
    # every seat return not-evaluated on T-3786. Pages the criterion names stay required.
    ev["not_pages"] = _bare_get_refusals(base, [p for p in ev["pages"] if p not in named])
    ev["pages"] = [p for p in ev["pages"] if p not in ev["not_pages"]]
    # T-5513: a fragment route renders unstyled on its own (T-2025's /approvals-content); it is
    # left out and its parent page captured in its place.
    ev["fragments"] = _fragment_routes(base, ev["pages"])
    for frag in list(ev["fragments"]):
        parent = _fragment_parent(frag)
        if parent and parent not in ev["pages"] and not _fragment_routes(base, [parent]):
            ev["pages"].insert(ev["pages"].index(frag), parent)
            ev["labels"][parent] = f"the page {frag} renders inside"
    ev["pages"] = [p for p in ev["pages"] if p not in ev["fragments"]]
    # T-5709 (T-5700 GO, option a): when every screenshot criterion names a page, the pages named
    # (with the parents of named fragments) are required, and routes derived only from the task's
    # changed web files are context: captured once, never ledger-required, not counted by the seat
    # cap (T-5694). A criterion naming no page keeps the derived routes required (T-4943).
    named |= {_fragment_parent(f) for f in ev["fragments"] if f in named} - {None, ""}
    if all(_names_pages(root, c) for c in screened):
        required = [p for p in ev["pages"] if p in named]
        if required:
            ev["context_pages"] = [p for p in ev["pages"] if p not in named]
            ev["pages"] = required
    ev["state_notes"] = notes + [n for probe in STATE_PROBES for n in [probe(root, text)] if n]
    ev["cap"] = max_captures(root)
    # T-5529: pages only mentioned as where a setting is changed or navigated from: once each.
    ev["incidental"] = _incidental_pages(text, ev["pages"]) if wants_palettes(text) else {}
    plan = _plan_captures(screened, ev["pages"], ev["cap"], ev["incidental"])
    ev["pages"], ev["dropped"] = plan["keys"], plan["dropped"]
    for k in ev["pages"] + ev["dropped"]:
        path, pal, mode = split_key(k)
        bits = [b for b in (ev["labels"].get(path, ""), f"palette {pal}" if pal else "",
                            f"{mode} mode" if mode else "") if b]
        if ev["labels"].get(path) and k != path:
            ev["labels"][k] = ", ".join(bits)
    # T-5541: elements the criterion names, cropped where they are (a tall page's capture stops at
    # MAX_FULL_PAGE_PX), once per palette/mode key; incidental pages are not where they are judged.
    # Page-major (each page's palette/mode keys together). The cap counts crops TAKEN: a target
    # not found on a page is not tried on that page's other keys, so a wrong page costs nothing.
    targets = element_targets(text)
    paths = list(dict.fromkeys(split_key(k)[0] for k in ev["pages"]
                               if split_key(k)[0] not in ev["incidental"]))
    crop_plan = [(k, t) for p in paths for k in ev["pages"] if split_key(k)[0] == p
                 for t in targets]
    ev["crop_plan"] = crop_plan
    ev["visual"] = _gather_visual(root, task_id, task_data)
    if dry_run:
        return ev
    if ev["crop_plan"] and crop is not None:
        try:
            got = crop(base, ev["crop_plan"], root / EVIDENCE_DIR / task_id, ev["cap"])
        except Exception as e:  # noqa: BLE001
            got = [{"key": k, "target": t["name"], "paths": [], "error": f"crop crashed: {e}"}
                   for k, t in ev["crop_plan"]]
        for (k, t), r in zip(ev["crop_plan"], got):
            paths = [Path(x) for x in r.get("paths") or [] if Path(x).exists()]
            stored, why = _store_crops(root, paths)
            err = "; ".join(x for x in (r.get("error") or "", why) if x)
            ev["crops"].append({"key": k, "target": target_label(t), "error": err, "paths": stored})
    # T-4943: every required page is captured. A cap below the required set (6, from T-3580
    # round 3) recorded the rest as not captured, so the ledger refused every render green on
    # a plan larger than the cap and no reviewer could ever close it.
    if not ev["pages"]:
        # T-5687: no page to capture; a render criterion here is judged on the checklist shots.
        return ev
    # T-5709: context pages are captured in the same browser run, after the required pages.
    keys = ev["pages"] + ev["context_pages"]
    try:
        shots, err = capture(_watchtower_url(root), keys, root / EVIDENCE_DIR / task_id)
    except Exception as e:  # noqa: BLE001
        shots, err = [], f"capture crashed: {e}"
    by_name = {Path(x).name: Path(x) for x in shots if Path(x).exists()}
    errs = err[len("partial: "):].split("; ") if err.startswith("partial: ") else []
    raw_notes = _capture_notes(root / EVIDENCE_DIR / task_id / CAPTURE_NOTES, keys)
    for i, pg in enumerate(keys):
        f = by_name.get(_shot_name(i, pg))
        dest = ev["captures"] if i < len(ev["pages"]) else ev["context_captures"]
        if f is not None:
            dest.append(_stored_capture(root, pg, f, raw_notes.get(pg)))
        else:
            why = next((e for e in errs if e.startswith(f"{pg}:")), err or "not captured")
            dest.append({"page": pg, "ok": False, "sha256": "", "path": "", "error": why})
    ev["shots"] = [seg["path"] for c in ev["captures"] if c["ok"]
                   for seg in (c.get("segments") or [{"path": c["path"]}])]
    ev["partial"] = [c["page"] for c in ev["captures"] if not c["ok"]]
    # Segment lists live in the capture records; the brief's notes keep heights and errors.
    ev["notes"] = {k: {x: v for x, v in n.items() if x != "segments"} for k, n in raw_notes.items()}
    ev["error"] = err if (err and not ev["shots"]) else ""
    if not ev["shots"] and not ev["error"]:
        ev["error"] = "no screenshot captured"
    return ev


# ── the brief ────────────────────────────────────────────────────────────────

def record_command(task_id: str, seat: str, rung: int, run_id: str,
                   root: Path | None = None) -> str:
    """The exact `verdict record` line a worker runs. It names neither the reviewer nor the dispatch
    id: the verb reads both from the seat's signed environment (T-5819). Claude Code refuses a
    command with a `$VAR` in it even when an allow rule matches, and the id cannot be written here
    because the brief is signed before the dispatcher gives the id its suffix."""
    run = f" --run-id {run_id}" if run_id else ""
    # T-5819: a vendored project has no bin/fw at its root; name the fw this project has.
    # T-5854: by absolute path, exactly as the seat's derived settings allow it.
    return (f'{vl.seat_launcher(root)} reviewer verdict record {task_id} --ac <N> --outcome <OUTCOME> '
            f'--rung {_rung_label(rung, seat)}{run} '
            f'--digest <DIGEST> --evidence <REPORT> --commit')
    # T-3940: `--commit` appends AND commits this row under the ledger lock, as
    # reviewer-<dispatch id>. The old separate `git add .context/reviews && git commit
    # -- .context/reviews` step could not separate rows inside the ONE shared verdicts.jsonl:
    # a worker that committed first took the rows of workers still running (ring20's
    # permanent 'introduced by other' FAILs). T-3654's pathspec and T-3655's per-dispatch
    # email still hold — they now live in verdict_ledger._commit_rows.


IMAGE_JUDGE_LINE = ("Judge the supplied images; do not re-run the harness, the app or the "
                    "capture to reproduce them.")


#: T-5442: the antigravity seat's replacement for the "scratch space" / "running project code"
#: paragraphs. agy 1.5.x in headless plan mode cannot run commands (the "command" permission is
#: auto-denied), so the seat is told to judge by reading only.
ANTIGRAVITY_READ_ONLY_LINES = [
    "Reading only: this seat cannot run commands. Judge by reading files, using only "
    "`view_file`, `grep_search`, `list_dir` and `find_by_name`. Do not try `run_command` or any "
    "other shell tool: it is unavailable here, and a denied tool call ends your run with no "
    "verdict recorded.",
    "",
    "Where a criterion needs command output (a test run, a build, a live page) that is not "
    "already in a file you can read, say so in your verdict: return `not-evaluated` and name "
    "the command you would have needed, or judge on the recorded output you can read and say "
    "that is what you judged. Never guess what a command would print.",
    "",
]


def image_evidence_lines(imaged: list[dict]) -> list[str]:
    """T-5209: the brief's instruction for criteria whose evidence is images (832 T-893 AC1: a
    seat whose sandbox refused the harness returned not-evaluated on images it could see)."""
    return [
        "## Image evidence",
        "",
        "The evidence for " + ", ".join(f"Criterion {c['index']}" for c in imaged) + " is images "
        "(screenshots or image files named in the criterion, or the screenshots listed below). "
        + IMAGE_JUDGE_LINE + " Open each image and judge the criterion on what it shows, as given.",
        "- If you cannot re-run something (your sandbox refuses a server, a browser or a "
        "command), write \"cannot reproduce\" in WHY and STILL judge the images: not being "
        "able to reproduce a run is not a reason to return not-evaluated.",
        "- Only if you cannot open or see the images themselves, return `not-evaluated` with a "
        "reason that starts \"cannot view\" and names the file.",
        "",
    ]


#: T-5482: the class of a criterion that names an act whose outcome is observable read-only.
OUTCOME_CLASS = "act-outcome-observable"

#: T-5482 (T-5481 GO, option B): the fixed instruction for an act-outcome-observable criterion.
OUTCOME_EVIDENCE_INSTRUCTION = (
    "**Outcome check (act-outcome-observable, T-5482).** This criterion names an act outside the "
    "repository (an install, a publish, a deploy, a push, a release, a change on a live system). "
    "Do NOT perform the act, and do not run anything that changes state: you judge only whether "
    "its OUTCOME is already there. Vote green ONLY with read-only command evidence that observes "
    "the outcome: `Location: command: <the read-only command>` and its output quoted verbatim as "
    "Evidence. The output of such a command recorded in the task (a runme log quoted verbatim, a "
    "Measured block naming its command) is command evidence too: judge it, quote it, and cite it "
    "by the task file's `<path>:<line>` (T-5883). When the outcome cannot be observed read-only, or "
    "the command shows it absent, vote amber and name exactly what is missing. When only YOUR seat "
    "cannot observe it (no network, no access, no shell) and the task records no output, return "
    "not-evaluated and say so; never escalate for that. A criterion that turns out to need a login, a "
    "credential, a payment or an account at another service is not yours: `escalate:secret-account`.")


def _crop_lines(ev: dict) -> list[str]:
    """T-5541: brief lines naming each element crop taken, each target not found on a page, and
    the crops left out over the cap; on a dry run, what is planned."""
    plan = ev.get("crop_plan") or []
    if not plan:
        return []
    out = ["Element crops (T-5541): the criterion names these elements; each is cropped where it "
           "is on the page, whatever the page height, in each palette/mode captured. Open each "
           "with Read and cite it as --evidence:"]
    pairs = list(dict.fromkeys((split_key(k)[0], target_label(t)) for k, t in plan))
    if not ev.get("crops"):
        for path, label in pairs:
            n = sum(1 for k, t in plan if split_key(k)[0] == path and target_label(t) == label)
            out.append(f"- planned: {label} on `{path}` ({n} palette/mode key(s))")
        out.append(f"At most {ev.get('cap')} crops are taken ({MAX_CAPTURES_KEY}); a target not "
                   "found on a page is not tried again on that page.")
        return out
    said: set[tuple[str, str]] = set()
    over: list[str] = []
    for c in ev["crops"]:
        where = f"{c['target']} on `{c['key']}`"
        for path in c["paths"]:
            out.append(f"- `{path}`: {where}")
        err = c["error"]
        if err == OVER_CAP:
            over.append(where)
        elif err.startswith(NOT_FOUND) and not c["paths"]:
            pair = (split_key(c["key"])[0], c["target"])
            if pair not in said:
                said.add(pair)
                out.append(f"- {c['target']} on `{pair[0]}`: {NOT_FOUND}")
        elif err:
            out.append(f"- {where}: {err}" if c["paths"] else f"- {where}: NOT cropped ({err})")
    if over:
        out.append(f"Element crops {OVER_CAP}: " + ", ".join(over))
    return out


def shot_lines(ev: dict) -> list[str]:
    """T-5662: one line per stored screenshot; a page stored as segments names each segment's rows."""
    out: list[str] = []
    for c in ev.get("captures") or []:
        if not c.get("ok"):
            continue
        segs = c.get("segments") or [{"path": c["path"]}]
        if len(segs) == 1:
            out.append(f"- `{segs[0]['path']}`")
            continue
        out += [f"- `{s['path']}`: `{c['page']}`, segment {j + 1} of {len(segs)}, page rows "
                f"{s['top']}-{s['bottom']}" for j, s in enumerate(segs)]
    known = {s["path"] for c in ev.get("captures") or [] for s in c.get("segments") or []}
    known |= {c.get("path") for c in ev.get("captures") or []}
    out += [f"- `{p}`" for p in ev.get("shots") or [] if p not in known]
    return out


def _cited_image_count(text: str) -> int:
    """How many images `text` cites, counted as review_seat_evidence attaches them (brief order)."""
    return len([r for r in review_seat_evidence.cited(text)
                if r.lower().endswith(review_seat_evidence.IMAGE_EXTS)]
               + review_seat_evidence.cited_images(text))


CONTEXT_HEADING = "context — not required; judge the criterion on the required pages"


def context_lines(ev: dict, before: str) -> list[str]:
    """T-5709: the brief's context pages (routes derived only from the task's changed web files,
    when the criterion names its own pages), after all required evidence. A context capture is
    cited only while every one of its segments still fits under review_seat_evidence.MAX_ATTACHED
    after the images `before` cites; the rest are named by page, not cited, so nothing a seat is
    not given is listed as evidence."""
    pages = ev.get("context_pages") or []
    if not pages:
        return []
    out = ["", f"### Pages for context ({CONTEXT_HEADING})", "",
           "Routes of the task's changed web files that the criterion does not name. They are "
           "not required: the ledger checks only the required pages above. Use them only where "
           "they show something the criterion asks about, and cite one as --evidence only if you "
           "relied on it."]
    caps = ev.get("context_captures") or []
    if not caps:                       # a dry run, or nothing captured yet
        return out + ["Planned: " + ", ".join(f"`{p}`" for p in pages)]
    room = review_seat_evidence.MAX_ATTACHED - _cited_image_count(before)
    shown, left, failed = [], [], []
    for c in caps:
        if not c.get("ok"):
            failed.append(c.get("page") or "")
            continue
        segs = c.get("segments") or [{"path": c.get("path") or ""}]
        if len(segs) > room:
            left.append(c.get("page") or "")
            continue
        room -= len(segs)
        if len(segs) == 1:
            shown.append(f"- `{segs[0]['path']}`: `{c['page']}`")
        else:
            shown += [f"- `{g['path']}`: `{c['page']}`, segment {j + 1} of {len(segs)}, page rows "
                      f"{g.get('top')}-{g.get('bottom')}" for j, g in enumerate(segs)]
    out += shown
    if left:
        out.append("Pages for context, not attached (over the seat attach cap of "
                   f"{review_seat_evidence.MAX_ATTACHED}): " + ", ".join(f"`{p}`" for p in left))
    if failed:
        out.append("Pages for context, not captured: " + ", ".join(f"`{p}`" for p in failed))
    return out


def _visual_shot_lines(s: dict) -> list[str]:
    if not s.get("sha256"):
        return [f"- MISSING: `{s['path']}`"]
    segs = s.get("segments") or []
    if len(segs) <= 1:
        return [f"- `{s['path']}`"]
    return [f"- `{g['path']}`: state `{s['state']}` at {s['width']}px, segment {j + 1} of "
            f"{len(segs)}, page rows {g['top']}-{g['bottom']}" for j, g in enumerate(segs)]


def plan_lines(ev: dict) -> list[str]:
    """T-5513: the brief's (and the dry-run's) account of the capture plan: what each capture is,
    the fragment routes left out, the variants over the cap, and page state that is not there."""
    out: list[str] = []
    labels = ev.get("labels") or {}
    named = [k for k in ev.get("pages") or [] if labels.get(k)]
    if named:
        out.append("What each capture shows:")
        out += [f"- `{k}`: {labels[k]}" for k in named]
    if ev.get("fragments"):
        out.append("Not captured on its own (its content is in the page it renders inside): "
                   + ", ".join(f"`{p}` ({why})" for p, why in sorted(ev["fragments"].items())))
    if ev.get("incidental"):
        out.append("Captured once, not per palette (the criterion does not judge it): "
                   + ", ".join(f"`{p}` ({why})" for p, why in ev["incidental"].items()))
    if ev.get("cap"):
        out.append(f"Captures: {len(ev.get('pages') or [])} planned, cap {ev['cap']} "
                   f"({MAX_CAPTURES_KEY})"
                   + (f"; over the cap, NOT captured: " + ", ".join(f"`{k}`" for k in ev["dropped"])
                      + ". Return `not-evaluated` for what depends on them." if ev.get("dropped") else ""))
    out += _crop_lines(ev)
    for n in ev.get("state_notes") or []:
        if n.startswith("state changed:"):   # T-5542: the replacement pages are in the plan
            out.append(f"**{n[0].upper() + n[1:]}.** Where no such page is listed, return "
                       "`not-evaluated` for what depends on it, quoting this line.")
            continue
        out.append(f"**{n[0].upper() + n[1:]}.** Do not guess what the page would show: return "
                   "`not-evaluated` for what depends on it, quoting this line.")
    return out


def _build_brief(task_id: str, criteria: list[dict], *, rung: int = 1, rung_reason: str = "",
                 ceiling_note: str = "", evidence: dict | None = None, seat: str = "",
                 operator_only: list[dict] | None = None, run_id: str = "",
                 degraded: str = "", revision: str = "", kind: str = "",
                 root: Path | None = None) -> str:
    ev = {"needed": False, "shots": [], "error": "", "pages": [], "partial": [],
          **(evidence or {})}
    lines = [
        "You are an INDEPENDENT REVIEWER for the Agentic Engineering Framework.",
        "You did not produce any of the work below and owe its authors nothing.",
        "You are read-only EXCEPT for your own evidence report and your verdict rows.",
        "",
        "## Your role",
        "",
        "The operator has ruled that a human is needed only for RISK:",
        "- Tier 0 / consequential actions;",
        "- irreversible actions bound to a secret or an account (logging in, credentials, "
        "paying, accounts at another service);",
        "- sovereignty and project-direction calls.",
        "",
        "Everything else goes to you. For each criterion return exactly one verdict:",
        "- **green:** verified it is met. Say how, with evidence.",
        "- **amber:** mostly met. Say exactly what is needed.",
        "- **red:** not met. Say what is needed.",
        "- **escalate:<class>:** ONLY when the criterion itself needs the human for one of the "
        "three risks above. Name which one: "
        + ", ".join(f"`{f}`" for f in verdict_format.ESCALATE_FORMS)
        + ", in that order, and say why. An escalate that names none of them is recorded as "
        "`not-evaluated`.",
        "- **not-evaluated:** you could NOT evaluate it (your sandbox could not run what it needs, "
        "you did not see the page, you have no access to the system, a tool failed). Say exactly "
        "why. This is not a verdict: it "
        "neither passes nor fails the criterion, which goes to a reviewer that can evaluate it.",
        "",
        "Not being able to observe, run or reach something is never a reason to escalate: a human "
        "is not needed because YOU cannot see it (T-5883). Output recorded in the task (a runme log "
        "quoted verbatim, a Measured block) is evidence for you to judge: check that it is "
        "what the criterion asks for and that it is consistent with the rest of the task. That you "
        "could not run it yourself is not a reason to escalate.",
        "",
        "Never vote on what you did not see. A seat that could not evaluate and returns amber or "
        "red gives the operator a false judgement of work that may be perfectly good; return "
        "`not-evaluated` with the reason instead (operator ruling, T-3986).",
        "",
        "Judge the criterion AS WRITTEN. When its literal is out of date (a count from months "
        "ago, a page that no longer exists, a path or command that has moved, such as `bin/fw` "
        "where only `.agentic-framework/bin/fw` exists) do NOT return green on what it probably "
        "meant: that would rewrite an operator-written criterion without the operator seeing it. "
        "Return **amber**, say which part is out of date, and give a proposed restatement as "
        "a line `PROPOSED RESTATEMENT: <the criterion as it should read now>`. That line holds "
        "the criterion text ONLY: it is written into the operator's criterion as it stands, "
        "so put whether the evidence meets the restatement on the NEXT line, never after it "
        "on the same line (T-4939). It replaces the criterion's title only and may be at most "
        f"{restatement_cli.MAX_LEN} characters, any `[REVIEW]` prefix included: a longer one "
        "cannot be accepted as written, so shorten it before you record (T-5910). Put the line in "
        "your verdict's guidance (`--guidance`, or the GUIDANCE you print), not only in your evidence report (T-4942). "
        "The operator accepts or rejects the "
        "restatement once (operator ruling 2026-10-30, T-4916, decision i). A criterion with a "
        "`**Restated:**` line is one the operator already restated (`fw reviewer restatement "
        "accept`, T-4930): judge it by its title, which supersedes an older literal left in its "
        "Expected clause. Evidence blocks "
        "already written under a criterion are input: check them, do not take them on trust.",
        "",
        f"## Independence: {_rung_label(rung, seat)}",
        "",
        f"Rung {rung} was chosen by the IW-7 impact-risk model ({rung_reason or 'default'}).",
    ]
    if seat:
        lines.append(f"You hold panel seat `{seat}`.")
    if degraded:
        lines.append(f"**{degraded}.** Fewer vendors can be dispatched than the panel requires, so "
                     "this run cannot satisfy a multi-vendor requirement: your verdict is recorded "
                     "and reported, and the criterion stays open. Say so in your evidence report.")
    if ceiling_note:
        lines += ["", f"**RUNG DROPPED: {ceiling_note}.** State this in your evidence report."]
    lines += ["", "## The criteria", "", f"Task: {task_id}", ""]
    for c in criteria:
        lines += [f"### Criterion {c['index']} (Human AC#{c['ac_index']})", "", c["body"], ""]
        if c.get("class") == OUTCOME_CLASS:
            lines += [OUTCOME_EVIDENCE_INSTRUCTION, ""]
        if c.get("widened", {}).get("kind") == "ruling":
            lines += [
                f"**Recorded operator ruling** — {c['widened']['id']} (given: "
                f"{c['widened'].get('ref', '')}). The operator has already ruled on this "
                "criterion; the ruling, verbatim:",
                "",
                "> " + c["widened"]["ruling"].replace("\n", "\n> "),
                "",
                "You do NOT make this ruling and you do not judge whether it is right. Check that "
                "the box records it: that the criterion's question is the one this ruling answers, "
                "and that what the task records under the criterion matches the ruling. Return "
                "green only if it does; if the ruling answers a different question, or the task "
                "records something else, return red; if the task does not show what was recorded, "
                "return amber or not-evaluated.",
                ""]
        elif c.get("widened", {}).get("kind") == "mention":   # T-5480
            lines += [
                f"**Mention mark** — {c['widened']['id']}. The operator recorded that the word "
                f"{c['widened'].get('keyword', '')!r} in this criterion is only mentioned "
                f"({c['widened'].get('note', '')}); it does not ask anyone to perform or approve "
                "that act. Judge the criterion as the check it describes. If you find it does ask "
                "for that act after all, escalate, naming its risk class.",
                ""]
        elif c.get("widened"):
            lines += [
                f"**Widened act-in-the-world criterion** — {c['widened']['id']} (project ruling "
                f"{c['widened']['ruling']}). This criterion is an act outside the repository that "
                "the operator's ruling lets an independent reviewer close on measured evidence. "
                "The `**Measured:**` line above names the command that was run and the fenced "
                "block under it is its recorded output. Judge whether that recorded output proves "
                "the act happened as the criterion states. Return green only if it does; if the "
                "output is missing, ambiguous, or does not show the act, return amber, red or not-evaluated, "
                "naming what is missing.",
                ""]

    imaged = [c for c in criteria if is_image_evidence(c)]
    if imaged:
        lines += image_evidence_lines(imaged)

    if ev["needed"]:
        lines += ["## Rendered pages", ""]
        checklist_only = not ev.get("pages") and not ev.get("error")
        if checklist_only:
            # T-5687: dispatched with no page only when the checklist is complete (`_unseeable`).
            lines.append("No page of this project's app was derived for this task (its web/ "
                         "changes render no page on their own, e.g. /api/ routes). Nothing failed "
                         "to capture: the views to judge are the task's own Visual Verification "
                         "shots listed below.")
        elif ev["shots"]:
            lines.append("Screenshots of the pages the task touched (open each with Read):")
            lines += shot_lines(ev)
            if ev["partial"]:
                lines.append("**Capture was PARTIAL. You did NOT see: " +
                             ", ".join(f"`{p}`" for p in ev["partial"]) +
                             ".** You MUST NOT return green for a criterion that depends on a "
                             "page you did not see; the ledger refuses such a green. Return "
                             "`not-evaluated` for it, naming the pages you did not see.")
            lines.append("Cite EVERY screenshot above as `--evidence` (the copy in your report "
                         "directory); the ledger checks each required page's screenshot hash.")
            notes = _note_lines(ev.get("notes") or {})
            if notes:
                lines += ["", "What the capturing browser recorded (T-4960):"] + notes
        else:
            lines += [
                f"**SCREENSHOT CAPTURE FAILED: {ev['error'] or 'no screenshot captured'}.**",
                "You have NOT seen the rendered page. You MUST NOT return green on a page you "
                "did not see. Return `not-evaluated` (naming the capture failure) for every "
                "criterion that asks about rendering — not amber, not red.",
            ]
        if ev["pages"]:
            lines.append("Pages: " + ", ".join(f"`{p}`" for p in ev["pages"]))
        lines += plan_lines(ev)
        if ev.get("not_pages"):
            # T-5151: say what was left out and why, so a missing screenshot is not a surprise.
            lines.append("Not captured, not a page on its own (a changed blueprint's GET route that "
                         "answers a bare request with an error; the criterion does not name it): "
                         + ", ".join(f"`{p}` ({why})" for p, why in sorted(ev["not_pages"].items())))
        vis = ev.get("visual") or {}
        # T-5493: the checklist is a render-criterion requirement (the ledger's `_visual_fault`
        # applies only to `_is_render_review`). Telling a seat judging a page criterion that the
        # checklist "does NOT pass … MUST NOT return green" made every T-2026 seat return
        # not-evaluated on a green the ledger would have accepted from the page screenshots. A
        # page criterion still gets the task's own checklist shots that exist, as extra evidence.
        # T-5687: with no page derived, the checklist shots are the only views, for any criterion.
        render_any = any(c.get("render") for c in criteria) or checklist_only
        if vis and not render_any:
            extra = [s for s in vis.get("shots") or [] if s.get("sha256")]
            if extra:
                lines += ["", "### The task's own Visual Verification shots (extra evidence)", ""]
                lines += [f"- `{s['path']}`" for s in extra]
                lines.append("The checklist is not a requirement for these criteria (none is a "
                             "render-surface criterion); judge them on the page screenshots, and use "
                             "these where they show what the criterion asks about.")
        if vis and render_any:
            # T-4214: the T-4202 evidence — every checklist state at every width, and the checklist.
            lines += ["", "### Visual evidence (every checklist state at every configured width)", ""]
            shots = vis.get("shots") or []
            lines += [ln for s in shots for ln in _visual_shot_lines(s)]
            # T-4391: an interaction state names the steps that produced its shots.
            stepped = {s["state"]: s["steps_sha256"] for s in shots if s.get("steps_sha256")}
            lines += [f"State `{st}` was captured by `fw ux shots` from a steps file, sha256 `{h}` "
                      f"(the steps are in `{VISUAL_DIR}/{task_id}/{st}.capture.json`)."
                      for st, h in stepped.items()]
            if vis.get("problems") or any(not s["sha256"] for s in shots):
                why = "; ".join(vis.get("problems") or ["a screenshot is missing"])
                lines.append(f"**The Visual Verification evidence does NOT pass: {why}.** You MUST NOT "
                             "return green for a render criterion; return `not-evaluated` naming these.")
            else:
                lines.append("Read EVERY screenshot above and judge it against the task's Visual "
                             "Verification checklist, control by control, at every width (visible, "
                             "reachable, unclipped, no overlap). Cite EVERY screenshot as --evidence.")
        lines += context_lines(ev, "\n".join(lines))
        lines.append("")

    if kind in vl.HARNESS_KINDS:
        # T-3582: a harness reviewer (codex / opencode / antigravity) runs read-only in an export
        # of the reviewed revision. It prints; the dispatch runtime records what it printed.
        lines += [
            "## How your verdict is recorded",
            "",
            f"You review revision `{revision or 'the registered revision'}`. Your working directory is "
            "an export of exactly that revision (without `.context/`). Do NOT modify any file in "
            "it: it is fingerprinted, and a seat that changed it has none of its greens counted. "
            "Do not try to run `fw` or `git commit`: you need not. The evidence files cited "
            "above (`.context/working/judge-evidence/…`, `.context/visual/…`) are copied into "
            "the export at those same relative paths (T-4933); nothing else from `.context/` is.",
            "",
            f"Time limit: this run is stopped after {HARNESS_SEAT_TIMEOUT // 60} minutes, and a "
            "stopped run records nothing. Print your verdict lines before then: by about two "
            "thirds of that time, stop investigating and print what you have, using "
            "`not-evaluated` (with the reason) for anything you could not finish checking.",
            "",
        ]
        if kind in vl.NO_SHELL_KINDS:
            # T-5442 (150 T-515): agy 1.5.x headless auto-denies run_command (permission class
            # "command"); a seat told to run project code reached for it first, was denied and
            # ended its one turn with no verdict. The seat stays read-only (no allow-rule): its
            # brief says so instead of telling it to run code.
            lines += ANTIGRAVITY_READ_ONLY_LINES
        else:
            lines += [
                "Scratch space: `$TMPDIR` is a writable directory of your own for this run (a test "
                "harness's temp files, a build cache). If what a criterion needs still cannot run, "
                "return `not-evaluated` with the reason — never a verdict on what you could not check.",
                "",
                # T-4978 (ring20): a seat booted the app under TestClient; the app created its sqlite
                # state file under its own code root, i.e. inside the export, and the seat was voided.
                "Running project code: an app or test may write files next to its own code (a SQLite "
                "database, a cache, a log). Never run it in place. Copy the export first and run the "
                "copy: `cp -a . \"$TMPDIR/run\" && cd \"$TMPDIR/run\"`. "
                # T-5008 (ring20-dashboard): a seat stopped its own test server with
                # `pkill -f 'uvicorn main:app'` and took down the live service with the same line.
                "Never stop or signal a process you did not start: no `pkill`, no `killall`, no "
                "`kill $(pgrep …)`. Stop a server you started by the PID you started it with "
                "(`server & pid=$!` … `kill \"$pid\"`).",
                "",
            ]
        lines += [
            "When you finish, the dispatch runtime records the verdicts you PRINT, under your own "
            "reviewer identity, with your full output as the evidence report, and signs your "
            "completion. Only the vote format below is read (T-5292): print exactly ONE vote "
            "block; a criterion whose section is missing or malformed gets no verdict at all.",
            "",
            "## Output format (printed — this IS your record)",
            "",
            *verdict_format.brief_lines(task_id, [c["ac_index"] for c in criteria], printed=True),
            f"Each vote is one of: {' | '.join(verdict_format.VOTE_FORMS)} (the same five "
            "outcomes as above). After `===END===` you may end with: 'Summary: N green, M amber, "
            "K red, J escalate, I not-evaluated'. A green from a run that fails or times out "
            "does not count.",
        ]
        if operator_only:
            lines += ["", "Not yours (operator-only, never judge): " +
                      ", ".join(f"AC#{c['ac_index']}" for c in operator_only)]
        return "\n".join(lines)
    # T-5854: every command below starts with the absolute path the seat's settings allow. No `cd`
    # and no relative path: neither matches an allow rule.
    fw = f"{vl.seat_launcher(root)} reviewer verdict"
    lines += [
        "## How you record your verdict (you write it; nobody writes it for you)",
        "",
        f"You review revision `{revision or 'the registered revision'}` (registered with your dispatch; "
        "your verdict is bound to it, not to whatever HEAD is when you record). The commands below "
        "know your dispatch id: you never need to look it up. Run each command on its own, exactly "
        "in the form shown, with no shell variable, pipe or redirect (step 2's quoted `<<` block is "
        "the one exception): anything else may be refused. For EACH criterion above, in this order:",
        "",
        # T-3949 (832 7616ce48): <N> is the task's REAL Human AC number. With --criterion 3 the
        # only criterion is listed as "Criterion 1 (Human AC#3)"; a worker that used the local
        # position recorded its verdict on AC#1 — a green would have ticked the wrong criterion.
        "In every command below, `<N>` is the **Human AC number** (`Human AC#N` in the criterion "
        "heading), NOT the criterion's position in this brief:",
        "",
        *[f"- Criterion {c['index']} → `--ac {c['ac_index']}`" for c in criteria],
        "",
        f"1. Compute the digest you read: `{fw} digest {task_id} --ac <N>`. "
        "It prints the digest on the first line and `report: <path>` on the second.",
        "2. Write your evidence report with this command, which writes it to exactly that `report:` "
        "path. You have no permission to write files any other way. Keep the quotes around the "
        "end word, put nothing after it on the first line, and put the end word alone on the last "
        "line:",
        "",
        f"{fw} write-report {task_id} --ac <N> <<'END_OF_REPORT'",
        "<your report>",
        "END_OF_REPORT",
        "",
        "   You may run it again to correct the report until you have recorded it. The report is "
        "your vote in the verdict/1 format below (section `## AC<N>`, whose Vote is the outcome "
        "you record), then any free notes after `===END===`. `record` reads it strictly and "
        "refuses a report that is not a valid vote, writing the reason into it. A screenshot under "
        f"`{evidence_store.STORE_REL}/` is already recorded evidence (its name is its sha256, "
        "nothing overwrites it): cite it by that path, never copy it (T-5662). Any OTHER "
        f"screenshot you cite goes into the store too: run `{fw} store-evidence <file>` "
        "and cite the blob path(s) it prints. Never copy an image into "
        f"`{REPORT_DIR}/` yourself: the commit refuses any image there that is not a store blob, "
        "and `record` refuses to cite one (T-5744). Files already in that directory "
        "are other runs' recorded evidence: never move, rename, overwrite or delete them (T-4514).",
        "3. Record it (replace <N>, <OUTCOME>, <DIGEST> and <REPORT>, the `report:` path; change "
        "nothing else):",
        "",
        "   " + record_command(task_id, seat, rung, run_id, root),
        "",
        "   Add `--evidence <png>` once per screenshot you cite, and `--guidance \"...\"` "
        "(mandatory unless green; for `not-evaluated` it is the reason you could not evaluate). "
        "Write the guidance as plain text, without a dollar sign or a backtick.",
        "",
        "   `record` does NOT sign anything. When you exit, the dispatch runtime signs your "
        "completion (your session, exit state, result stream and the exact rows you left). A row "
        "you did not leave by then never counts, and neither does a green if you exit non-zero.",
        "",
        "4. Do NOT run `git add` or `git commit` yourself: `record --commit` already committed "
        "exactly your row and its evidence, under your own identity, while holding the ledger "
        "lock. A separate commit would take other reviewers' rows and void them.",
        "",
        "Do not edit the task file, do not tick anything, do not touch any file outside "
        f"`{REPORT_DIR}/{task_id}/` and the ledger. Never use a bypass flag.",
        "",
        *verdict_format.brief_lines(task_id, [c["ac_index"] for c in criteria], printed=False),
        "## Output format (printed)",
        "",
        "After recording, print your vote once more, as ONE block in the same format covering "
        "every criterion above, and end with: 'Summary: N green, M amber, K red, J escalate, "
        "I not-evaluated'. The printed text is for the operator's reading only; the ledger row "
        "is the record.",
    ]
    if operator_only:
        lines += ["", "Not yours (operator-only, never judge): " +
                  ", ".join(f"AC#{c['ac_index']}" for c in operator_only)]
    return "\n".join(lines)


# ── dispatch ─────────────────────────────────────────────────────────────────

Dispatcher = Callable[..., str]


def _dispatch_argv(fw: Path, *, task_id: str, name: str, prompt_file: Path, root: Path,
                   vendor: str, timeout: int, revision: str = "", run_id: str = "",
                   seat: str = "") -> list[str]:
    """The exact `fw termlink dispatch` argv: the wrapper takes --project (not --project-dir) and
    --worker-kind for the vendor. A vendor with no worker kind yet (codex/opencode, T-3582) makes
    the wrapper refuse loudly rather than silently run another vendor's worker."""
    argv = [str(fw), "termlink", "dispatch", "--name", name, "--task", task_id,
            "--task-type", "review", "--worker-kind", vendor, "--prompt-file", str(prompt_file),
            "--timeout", str(timeout), "--project", str(root)]
    if revision:
        argv += ["--review-revision", revision]
    if run_id:
        argv += ["--review-run", run_id, "--review-seat", seat]
    return argv


def _await_worker(fw: Path, did: str, root: Path, timeout: int) -> int:
    """Wait through `fw termlink wait`, which for a review dispatch returns only once the runtime
    has FINALISED it (completion signed or refused), not merely exited (round 4)."""
    r = subprocess.run([str(fw), "termlink", "wait", "--name", did, "--timeout", str(timeout)],
                       cwd=root, capture_output=True, text=True, timeout=timeout + 60)
    return r.returncode


class WorkerCapFull(RuntimeError):
    """T-5549: `fw termlink dispatch` refused the seat because TERMLINK_MAX_WORKERS workers are
    already running. A full queue is temporary: the seat waits (bounded) and is then DEFERRED —
    never treated as a backend that cannot be dispatched, never offered to a paid backend."""


#: The refusal `_enforce_worker_cap` (agents/termlink/termlink.sh) prints.
WORKER_CAP_REFUSAL = "concurrent TermLink workers already running"
#: Seconds the judge waits for a free TermLink worker slot before deferring a seat (T-5549).
#: A constant, not a config key: the judge holds the operator's session while it waits, and the
#: deferral (judge again later) is the answer for a longer queue.
WORKER_CAP_WAIT = 300
WORKER_CAP_POLL = 20
SEAT_DEFERRED_CAP = "seat deferred: worker cap"
#: T-5549: a seat left empty only because every internal kind that could sit it already said
#: not-evaluated (or not-checkable) for this criterion. The ladder's next rung is the operator,
#: not a paid backend that would be judging the same evidence.
SEAT_DEFERRED_EVALUATED = ("seat deferred: every internal kind that could sit it already said "
                           "not-evaluated for this criterion; no paid seat — the operator decides")
_sleep = time.sleep
_monotonic = time.monotonic


def _dispatch_waiting_for_slot(root: Path, **kw) -> str | None:
    """`_dispatch_reviewer`, retried while the worker cap is full, for at most WORKER_CAP_WAIT
    seconds; then WorkerCapFull propagates (the seat is deferred)."""
    deadline = _monotonic() + WORKER_CAP_WAIT
    while True:
        try:
            return _dispatch_reviewer(root=root, **kw)
        except WorkerCapFull:
            left = deadline - _monotonic()
            if left <= 0:
                raise
            _sleep(min(WORKER_CAP_POLL, left))


DISPATCH_TIMEOUT_KEY = "REVIEWER_JUDGE_DISPATCH_TIMEOUT"
DISPATCH_TIMEOUT_DEFAULT = 120
_DISPATCH_TIMEOUT_RANGE = (30, 3600)


def _dispatch_spawn_timeout(root: Path) -> int:
    """T-5121: seconds to wait for `fw termlink dispatch` to report 'Worker spawned'.
    env FW_<KEY> > .framework.yaml > the registry default (120, lib/config.sh). Read without a
    subprocess: it runs right before the dispatch, whose subprocess.run the judge tests intercept.
    Anything that is not an integer in range means the default: a wrong value must not turn
    into a 0 s or 1 h wait."""
    raw = os.environ.get("FW_" + DISPATCH_TIMEOUT_KEY, "")
    if not raw:
        try:
            text = (Path(root) / ".framework.yaml").read_text(encoding="utf-8")
        except OSError:
            text = ""
        m = re.search(rf"^\s*{DISPATCH_TIMEOUT_KEY}:\s*['\"]?([^'\"#\n]+?)['\"]?\s*(#.*)?$", text, re.M)
        raw = m.group(1) if m else ""
    try:
        v = int(str(raw).strip())
    except ValueError:
        return DISPATCH_TIMEOUT_DEFAULT
    lo, hi = _DISPATCH_TIMEOUT_RANGE
    return v if lo <= v <= hi else DISPATCH_TIMEOUT_DEFAULT


def _dispatch_real(*, task_id: str, brief: str, root: Path, name: str, vendor: str,
                   timeout: int = HARNESS_SEAT_TIMEOUT, revision: str = "", run_id: str = "",
                   seat: str = "") -> str:
    """Spawn the review worker via `fw termlink dispatch --task-type review`, wait for it, and
    return its dispatch id (the wrapper appends a random suffix and registers it)."""
    fw = Path(os.environ.get("FRAMEWORK_ROOT") or root) / "bin" / "fw"
    pf = root / ".context/working" / f"judge-brief-{name}.md"
    pf.parent.mkdir(parents=True, exist_ok=True)
    pf.write_text(brief)
    spawn_s = _dispatch_spawn_timeout(root)
    try:
        r = subprocess.run(_dispatch_argv(fw, task_id=task_id, name=name, prompt_file=pf, root=root,
                                          vendor=vendor, timeout=timeout, revision=revision,
                                          run_id=run_id, seat=seat),
                           cwd=root, capture_output=True, text=True, timeout=spawn_s)
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"dispatch did not report 'Worker spawned' within {spawn_s} s — raise "
                           f"{DISPATCH_TIMEOUT_KEY} (fw config set {DISPATCH_TIMEOUT_KEY} <s>) if "
                           f"dispatching is slow on this host") from e
    m = re.search(r"Worker spawned:\s*(\S+)", r.stdout)
    if r.returncode != 0 and WORKER_CAP_REFUSAL in (r.stderr or "") + (r.stdout or ""):
        raise WorkerCapFull(re.sub(r"\x1b\[[0-9;]*m", "", (r.stderr or r.stdout).strip()
                                   .splitlines()[0])[-300:])
    if r.returncode != 0 or not m:
        raise RuntimeError(f"dispatch failed (exit {r.returncode}): {(r.stderr or r.stdout)[-300:]}")
    did = m.group(1)
    _await_worker(fw, did, root, timeout)
    return did


def _dispatch_reviewer(task_id: str, brief: str, rung: int, dry_run: bool, root: Path,
                       dispatcher: Dispatcher | None = None, name: str | None = None,
                       vendor: str = "", revision: str = "", run_id: str = "",
                       seat: str = "") -> str | None:
    if dry_run:
        return None
    if not vendor:
        raise ValueError("no worker kind: the registry's seat backend names none")
    dispatcher = dispatcher or _dispatch_real
    return dispatcher(task_id=task_id, brief=brief, root=root, vendor=vendor, revision=revision,
                      name=name or f"judge-{task_id.lower()}-r{rung}", run_id=run_id, seat=seat)


# ── reading the result: the ledger is authoritative ──────────────────────────

_VERDICT_LINE = re.compile(r"^\s*(\d+)\.\s*\[[^\]]*\].*?\n\s*VERDICT:\s*([\w-]+)", re.M)


def _parse_printed(output: str, criteria: list[dict]) -> dict[int, str]:
    """Printed verdict per criterion `index`, for REPORTING only. Anything not exactly one
    of the outcomes (vl.OUTCOMES) is `unknown`. Output holding a verdict/1 block is read with the
    strict reader (T-5292): a refused criterion is `unknown`."""
    if verdict_format.BEGIN in (output or ""):
        parsed, problems = verdict_format.parse_vote(
            output, expected_acs=[c.get("ac_index", c["index"]) for c in criteria])
        ok = verdict_format.accepted(parsed, problems)
        return {c["index"]: (ok[c.get("ac_index", c["index"])]["criterion"]["vote"]
                             if c.get("ac_index", c["index"]) in ok else UNKNOWN)
                for c in criteria}
    found = {int(n): v.lower() for n, v in _VERDICT_LINE.findall(output or "")}
    return {c["index"]: (found.get(c["index"]) if found.get(c["index"]) in vl.OUTCOMES else UNKNOWN)
            for c in criteria}


# T-5818: what counts as a rate limit in a worker's lower-cased output. A bare "429" does not:
# UUIDs and hashes in the stream contain it. Nor do the telemetry keys a healthy stream carries
# (claude's rate_limit_event / rate_limit_info with status "allowed", codex's rate_limits).
_RATE_LIMIT = re.compile(
    r'rate limit|too many requests'
    r'|rate_limit(?!_event|_info|s\b)'
    r'|rate_limit_info\\*"\s*:\s*\{\s*\\*"status\\*"\s*:\s*\\*"rejected'
    # a JSON status/code field (also escaped, as a nested provider body is) equal to 429
    r'|"(?:http_?)?(?:status|status_?code|code)\\*"\s*:\s*\\*"?429(?![\w.-])'
    # a standalone 429 next to an HTTP/status/error/code word: "HTTP/1.1 429", "status code: 429"
    r'|(?<![a-z])(?:http(?:/\d(?:\.\d)?)?|status|status_?code|error|code)\W{0,4}(?<![\w-])429(?![\w-]|\.\d)'
    r'|(?<![\w.:-])429\s+(?:client\s+|http\s+)?(?:error|status)\b')


def _unavailable_reason(dispatch_id: str) -> str:
    """Why a dispatched seat left no ledger row, read from its worker dir (T-3852): the exit
    status and, when the worker's own stream or stderr names one, a usage or rate limit. Short by
    design — a reason for the operator's message, never a raw log. '' is never returned."""
    # T-5119: worker_dir, not dispatch_dir — a harness seat (codex, opencode, antigravity) keeps
    # the /tmp root (T-4675 exception), so looking only in the project root found nothing and
    # every such seat read "no completion" whatever had happened to it.
    w = dispatch_tokens.worker_dir(dispatch_id)
    try:
        code = (w / "exit_code").read_text().strip()
    except OSError:
        code = ""
    raw = ""
    # result.md: antigravity prints its whole output (and its refusal) to stdout.
    for name in ("result.jsonl", "stderr.log", "result.md"):
        try:
            raw += (w / name).read_text(errors="replace")
        except OSError:
            pass
    text = raw.lower()
    # T-5119 (055 T-645): a provider that refuses the account (balance, quota, auth) is not a
    # rate limit — the fix is a top-up or a key, not a retry. Checked before "429".
    refused = _provider_refusal(text, raw)
    # T-4456: a headless harness that needed a tool permission it cannot prompt for exits 0 with
    # no verdict; say that, not a bare "exit 0".
    limit = (refused if refused else
             "usage limit" if "usage limit" in text else
             "rate limit" if _RATE_LIMIT.search(text) else
             "tool permission auto-denied (headless)" if "auto-denied" in text else "")
    # T-4844: the runtime names a seat that exited 0 and left no verdict (completion seat_state,
    # close_state); say `no-verdict`, keeping any known cause beside it.
    if code == "0" and _no_verdict(w):
        return f"no-verdict: {limit} (exit 0)" if limit else "no-verdict (exit 0)"
    if limit and code:
        return f"{limit} (exit {code})"
    if limit:
        return limit
    if code:
        # T-4457: a harness that fails with a provider error prints it as {"type":"error",
        # "error":{"name":..,"data":{"message":..}}}; name it rather than a bare "exit 1".
        err = _stream_error(w / "result.jsonl")
        return f"exit {code}: {err}" if err else f"exit {code}"
    return "no completion"


# Specific provider phrases only: result.md can hold a reviewer's whole printed review, so a
# generic word ("billing", "unauthorized") would mislabel a seat that reviewed such a feature.
_REFUSAL_BALANCE = ("insufficient balance", "insufficient_quota", "insufficient quota",
                    "exceeded your current quota", "credit balance is too low",
                    "no resource package", "please recharge")
_REFUSAL_AUTH = ("invalid api key", "invalid_api_key", "incorrect api key provided",
                 "authentication_error", "invalid x-api-key")
# Also matches the escaped form a harness nests the provider body in: \"code\":\"1113\".
_PROVIDER_CODE = re.compile(r'\\?"code\\?"\s*:\s*\\?"?(\d{3,6})')


def _provider_refusal(text: str, raw: str) -> str:
    """T-5119: 'provider refused: <kind>[ (code N)]' when the seat's own output says the
    provider refused the account; '' otherwise. `text` is `raw` lower-cased. The code is taken
    only from the line that carries the refusal, never from elsewhere in the stream."""
    kind = ("balance or quota" if any(m in text for m in _REFUSAL_BALANCE) else
            "authentication" if any(m in text for m in _REFUSAL_AUTH) else "")
    if not kind:
        return ""
    markers = _REFUSAL_BALANCE if kind == "balance or quota" else _REFUSAL_AUTH
    for line in raw.splitlines():
        low = line.lower()
        if any(m in low for m in markers):
            m = _PROVIDER_CODE.search(line)
            if m:
                return f"provider refused: {kind} (code {m.group(1)})"
    return f"provider refused: {kind}"


def _no_verdict(w: Path) -> bool:
    """True when the runtime recorded this seat as no-verdict (T-4844)."""
    try:
        if json.loads((w / "completion.json").read_text()).get("seat_state") == "no-verdict":
            return True
    except (OSError, ValueError, AttributeError):
        pass
    try:
        return (w / "close_state").read_text().strip() == "no-verdict"
    except OSError:
        return False


def _stream_error(path: Path) -> str:
    """The provider error a worker's JSON event stream carries (opencode shape), capped at 100
    characters; '' when there is none."""
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return ""
    for line in reversed(lines):
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        err = ev.get("error") if isinstance(ev, dict) and ev.get("type") == "error" else None
        if isinstance(err, dict):
            msg = str(((err.get("data") or {}).get("message")) or err.get("name") or "")
            return " ".join(msg.split())[:100]
    return ""


def _collect(root: Path, task_id: str, dispatch_id: str, criteria: list[dict],
             printed: dict[int, str] | None = None) -> list[dict]:
    """One result per criterion, read from the ledger and validated by the ledger's own
    validator (`vl._fault`) for EVERY outcome: a row that is not a valid, attributable record
    for this criterion is `unknown` whatever it says, so a malformed amber cannot be reported as
    amber and a green the ledger would refuse cannot be reported as green.

    T-3852: a seat with a dispatch id and NO ledger row at all for it is UNAVAILABLE — it could
    not reach a verdict — and carries `unavailable: <reason>`. A seat that left any row is not."""
    printed = printed or {}
    path, _sub = vl._find_task(root, task_id)
    if path is None:
        return [{"ac": c["ac_index"], "outcome": UNKNOWN, "source": "no-task"} for c in criteria]
    ctx = vl._Ctx(root, task_id, path, path.read_text(encoding="utf-8", errors="replace"))
    crits = {c.index: c for c in human_criteria(ctx.text)}
    led = ctx.ledger
    rows = [(r, i) for r, i in led.entries()
            if r.get("task") == task_id and r.get("dispatch_id") == dispatch_id]
    # T-4456: a harness seat whose printed verdict `record-for-worker` refused also leaves no row,
    # but it judged: name the ledger's refusal, never `unavailable: exit 0`.
    refused = {} if rows else {
        r.get("ac"): str(r.get("reason") or "") for r in vl._read(vl.REFUSALS, root)
        if r.get("task") == task_id and r.get("dispatch_id") == dispatch_id}
    unavailable = "" if (rows or refused or led.faults) else (_unavailable_reason(dispatch_id) or "no completion")
    out = []
    for c in criteria:
        mine = [(r, i) for r, i in rows if r.get("ac") == c["ac_index"]]
        res = {"ac": c["ac_index"], "outcome": UNKNOWN, "source": "no-ledger-row",
               "printed": printed.get(c["index"], UNKNOWN), "verdict_id": ""}
        if unavailable:
            res["unavailable"] = unavailable
        if led.faults:
            res.update(source="ledger-integrity", why=led.faults[0])
        elif mine:
            row, intro = mine[-1]
            res.update(source="ledger", verdict_id=str(row.get("id", "")), rung=row.get("rung", ""))
            crit = crits.get(c["ac_index"])
            if crit is None:
                res.update(source="ledger-row-invalid", why="criterion gone")
            else:
                f = vl._fault(ctx, row, crit, intro)
                nc = vl.not_checkable_reasons(row, ctx, crit) if f is None else []
                if f is None and nc:
                    # T-5294: the seat's verdict/1 vote fails its own check: it counts neither
                    # green nor red. Report what it voted and why it does not count.
                    res.update(outcome=vl.NOT_CHECKABLE, vote=row["outcome"], not_checkable=nc,
                               why=f"{vl.NOT_CHECKABLE}: {'; '.join(nc)}")
                elif f is None:
                    res["outcome"] = row["outcome"]
                else:
                    res.update(source="ledger-row-invalid", why=f"{f[0]}: {f[1]}", fault=f[0])
                    if f[0] == "unseen-page":
                        res["flag"] = f"green-on-unseen-page: {f[1]}"
        elif c["ac_index"] in refused:
            res.update(source="verdict-refused",
                       why=f"verdict refused by the ledger: {refused[c['ac_index']] or 'no reason given'}")
        out.append(res)
    return out


def _final(root: Path, task_id: str, judged: list[dict], dispatches: list[dict],
           degradable: bool = False) -> tuple[dict, dict]:
    """(outcomes, why) per criterion AFTER the whole run: green only if `satisfying_verdict` - the
    check `apply` uses, which requires every required seat and vendor - accepts it.
    `degradable` (T-4490): an UNAVAILABLE seat neither decides nor stops; the ledger decides
    whether the panel closes green-degraded."""
    path, _ = vl._find_task(root, task_id)
    ctx = vl._Ctx(root, task_id, path, path.read_text(encoding="utf-8", errors="replace")) if path else None
    crits = {c.index: c for c in human_criteria(ctx.text)} if ctx else {}
    outcomes, whys = {}, {}
    for c in judged:
        # T-5448: a seat's format-refused dispatch is superseded by its correction round, whose
        # entry carries the merged results.
        seat_res = [r for d in dispatches if (d.get("dispatch_id") or d.get("reused_from"))
                    and not d.get("corrected_by")
                    for r in d["results"] if r["ac"] == c["ac_index"]]
        # T-3986: the last seat that EVALUATED decides; not-evaluated seats only report.
        evaluated = [r for r in seat_res if r["outcome"] not in (vl.NOT_EVALUATED, vl.NOT_CHECKABLE)
                     and not (degradable and r.get("unavailable"))]
        last = (evaluated or seat_res or [{"outcome": UNKNOWN, "why": "no seat was dispatched"}])[-1]
        if last["outcome"] in _CLEARS:
            good, why = (vl.satisfying_verdict(ctx, crits[c["ac_index"]])
                         if ctx and c["ac_index"] in crits else (None, "criterion gone"))
            outcomes[c["ac_index"]] = (vl.GREEN if good else
                                       vl.NOT_EVALUATED if why.startswith(("not-evaluated",
                                                                           vl.NOT_CHECKABLE))
                                       else UNKNOWN)
            if not good:
                whys[c["ac_index"]] = why
            elif degradable:
                deg = vl.green_degraded_of(ctx, crits[c["ac_index"]], good)
                if deg:
                    whys[c["ac_index"]] = f"{vl.GREEN_DEGRADED}: {deg}"
        elif last["outcome"] == vl.NOT_CHECKABLE:
            # T-5294: no seat gave a checkable vote: like not-evaluated, the reassignment's case.
            outcomes[c["ac_index"]] = vl.NOT_EVALUATED
            whys[c["ac_index"]] = last.get("why") or vl.NOT_CHECKABLE
        else:
            outcomes[c["ac_index"]] = last["outcome"]
            if last.get("why"):
                whys[c["ac_index"]] = last["why"]
            elif last.get("unavailable"):
                whys[c["ac_index"]] = f"unavailable: {last['unavailable']}"
    return outcomes, whys


# ── orchestration ────────────────────────────────────────────────────────────

def _correction_round(res: dict, entry: dict, *, task_id: str, root: Path, judged: list[dict],
                      brief: str, reasons: dict[int, str], rung: int,
                      dispatcher: "Dispatcher | None", revision: str, run_id: str, seat: dict,
                      per_seat: float) -> list[dict]:
    """T-5448: dispatch seat `seat`'s ONE format correction round and return the seat's merged
    results (the correction's for the refused criteria, the original's for the rest). The
    correction brief is `vl.correction_brief` — the ledger refuses to register any other — and goes
    through the normal signed dispatch path (registration, start, completion checks unchanged)."""
    did = entry["dispatch_id"]
    cbrief = vl.correction_brief(brief, did, reasons)
    name = (f"judge-{task_id.lower()}-r{rung}" + (f"-{seat['seat']}" if rung >= 5 else "") + "-fix")
    corr = {"seat": seat["seat"], "backend": seat["backend"], "kind": seat["kind"],
            "correction_of": did, "correction_reasons": sorted(reasons)}
    try:
        cdid = _dispatch_reviewer(task_id, cbrief, rung, False, root, dispatcher, name=name,
                                  vendor=seat["kind"], revision=revision, run_id=run_id,
                                  seat=seat["seat"])
    except Exception as e:  # noqa: BLE001 - the original refusal stands
        corr.update(error=f"format correction round not dispatched: {e}")
        entry["correction_error"] = corr["error"]
        res.setdefault("corrections", []).append(corr)
        return entry["results"]
    err = _log_seat_cost(root, task_id, seat["backend"],
                         f"{COST_PURPOSE} {run_id} seat {seat['seat']} dispatch {cdid}", cdid, per_seat)
    if err:
        res["cost_log_errors"].append({"seat": seat["seat"], "error": err})
    fixed = {r["ac"]: r for r in _collect(root, task_id, cdid, judged)}
    merged = [fixed[r["ac"]] if r["ac"] in reasons and r["ac"] in fixed else r
              for r in entry["results"]]
    corr.update(dispatch_id=cdid, results=merged)
    entry["corrected_by"] = cdid
    res["dispatches"].append(corr)
    res.setdefault("corrections", []).append(
        {"seat": seat["seat"], "correction_of": did, "dispatch_id": cdid,
         "criteria": sorted(reasons)})
    return merged


def vision_shortfall_message(vision_kinds: list[str], vendors: int) -> str:
    """T-5209: why an image-evidence panel cannot reach two vision vendors, and how to add one."""
    n = len(vision_kinds)
    return (f"only {n} vision kind{'' if n == 1 else 's'} on this host "
            f"({', '.join(vision_kinds) or 'none'}; {vendors} vendor{'' if vendors == 1 else 's'} "
            f"dispatchable): an image-evidence criterion at rung 5 needs "
            f"{vl.MIN_EVALUATING_SEATS} vendors that can see images. To add one, run "
            f"`fw reviewer probe-vision <kind>` (codex, opencode, antigravity or vibe) and, if it "
            f"answers from the image, the operator sets `vision: true` for that kind in "
            f"policy/review-backends.yaml. The criterion stays open until then.")


def _plan_seats(root: Path, rung: int, kinds: set[str], kind_vendors: dict | None = None,
                exclude_kinds: set[str] | frozenset = frozenset(), revision: str = "") -> dict:
    """Which registry backends sit this run. {'seats': [...], 'required': N, 'dispatch': [...],
    'unfilled': [...], 'paid': [...], 'unavailable': {kind: reason}} — seats are {'seat',
    'vendor', 'backend', 'kind'}. `exclude_kinds` (T-3986): worker kinds that could not evaluate
    this criterion in an earlier run; the reassigned run seats other kinds.

    T-5449: a rung-5 panel is `review_seat_health.expected_panel` — the same function the ledger
    recomputes at run registration — so a kind with REVIEW_SEAT_UNAVAILABLE_AFTER consecutive
    non-verdict outcomes gives its seat to the next registry kind of a vendor not on the panel."""
    seat_backends, paid = _backends(root)
    seat_backends = [b for b in seat_backends if b["kind"] not in exclude_kinds]
    want = PANEL_SIZE if rung >= 5 else 1
    runnable = [b for b in seat_backends if b["kind"] in kinds]
    unavailable: dict[str, str] = {}
    if rung >= 5:
        exp = review_seat_health.expected_panel(root, revision, want, set(exclude_kinds),
                                                backends=seat_backends)
        chosen, unavailable = exp["backends"], exp["unavailable"]
    else:
        chosen = (runnable or seat_backends)[:1]
    kv = kind_vendors or {}
    seats = [{"seat": b["id"], "vendor": b["id"], "backend": b["id"], "kind": b["kind"],
              "worker_vendor": kv.get(b["kind"], "")} for b in chosen]
    dispatch = [s for s in seats if s["kind"] in kinds]
    unfilled = [s for s in seats if s["kind"] not in kinds]
    for i in range(len(seats), want):     # the registry has fewer seat backends than the rung needs
        unfilled.append({"seat": f"seat-{i + 1}", "vendor": f"seat-{i + 1}", "backend": "", "kind": ""})
        seats.append(unfilled[-1])
    # Round 4: distinct VENDORS the dispatchable seats run, from the dispatcher's table — three
    # registry aliases for one worker kind are one vendor, whatever their backend ids.
    vendors = {s["worker_vendor"] for s in dispatch if s["worker_vendor"]}
    return {"seats": seats, "required": want, "dispatch": dispatch, "unfilled": unfilled,
            "paid": [b["id"] for b in paid], "vendors": sorted(vendors), "unavailable": unavailable}


def judge(task_id: str, root: Path, *, criterion_n: int | None = None, dry_run: bool = False,
          dispatcher: Dispatcher | None = None, capture: Capturer | None = None,
          crop: CropCapturer | None = None,
          now: datetime | None = None, worker_kinds: set[str] | None = None,
          kind_vendors: dict | None = None,
          exclude_kinds: set[str] | frozenset = frozenset(),
          model_preflight: Callable[[list[dict]], list[dict]] | None = None,
          round_of: str = "", evaluated_out: set[str] | frozenset = frozenset()) -> dict:
    """Run one judgement. Returns a result dict; never writes a verdict.

    `model_preflight` (T-4506): checks each seat's pinned model against what its harness lists
    (`lib/review_model_preflight.check`). It runs by default only when the dispatchable kinds come
    from the real dispatcher (`worker_kinds` is None); a caller injecting kinds injects this too.

    `round_of` (T-5502): the run id of the round this run continues (a reassigned run, T-3852). Such
    a run belongs to a round already under way, so the round cap is not re-checked for it.

    `evaluated_out` (T-5549): the subset of `exclude_kinds` excluded only because they already said
    not-evaluated for this criterion. A seat left empty by them gets no paid proposal."""
    task_data = _load_task(task_id, root)
    if not task_data:
        return {"error": f"Task {task_id} not found", "code": 1}
    judged, operator = _partition(task_data, root, task_id, criterion_n)
    res: dict = {"task_id": task_id, "dry_run": dry_run, "operator_only": [
        {"ac": c["ac_index"], "class": c["class"], "reason": c["reason"]} for c in operator],
        "criteria": [{"ac": c["ac_index"], "text": c["text"][:80], "class": c["class"],
                      "page": bool(c.get("page")), "image": is_image_evidence(c)} for c in judged]}
    if not judged:
        res.update(error=f"No REVIEWER_JUDGES criteria found for {task_id}", code=1)
        return res

    # T-5502 (T-3932 GO): a criterion whose CURRENT text has had REVIEW_ROUND_CAP review rounds end
    # without a green is not dispatched again; it is the operator's (fw operator pending lists it
    # with the history). A restatement (new digest) restarts the count, a green ends it. This stops
    # dispatches only: what counts as a vote is unchanged.
    capped: dict[int, dict] = {}
    if not round_of:
        crit_objs = [c for c in human_criteria(task_data.get("text") or "")
                     if c.index in {j["ac_index"] for j in judged}]
        capped = vl.round_capped(root, task_id, crit_objs)
        # T-5546: rounds in which no seat evaluated the criterion do not count toward the cap;
        # say so, so an operator reading a long history sees why it is still being dispatched.
        unc = vl.uncounted_rounds(root, task_id, [c for c in crit_objs if c.index not in capped])
        if unc:
            res["uncounted_rounds"] = [{"ac": ac, **info, "reason": vl.uncounted_reason(info)}
                                       for ac, info in sorted(unc.items())]
    if capped:
        res["round_capped"] = [{"ac": ac, "rounds": info["rounds"], "cap": info["cap"],
                                "reason": vl.round_cap_reason(info["rounds"]),
                                "history": info["history"]} for ac, info in sorted(capped.items())]
        judged = [c for c in judged if c["ac_index"] not in capped]
        res["not_dispatched"] = [{"ac": x["ac"], "reason": x["reason"]} for x in res["round_capped"]]
        res["criteria"] = [c for c in res["criteria"] if c["ac"] not in capped]
        if not judged:
            res.update(code=1, error="nothing dispatched — " + "; ".join(
                f"AC#{x['ac']}: {x['reason']}; the operator decides it (fw operator pending)"
                for x in res["round_capped"]))
            return res

    # T-5493: a criterion judged on screenshots goes out only with screenshots a seat can judge it
    # on. A render criterion with no Visual Verification checklist (the ledger refuses its green),
    # or a screenshot criterion with no page derived or none captured, is NOT dispatched: 5 seats
    # on T-2026 each returned not-evaluated for want of evidence the judge could have checked for.
    # Evidence is gathered here, before seats are planned, so the plan sees the final set.
    skipped = _no_checklist_render(task_data, judged)
    judged = [c for c in judged if c["ac_index"] not in skipped]
    # T-5541: element crops come with the real capturer; a stub capturer (tests) brings its own.
    try:
        evidence = _gather_evidence(root, task_id, task_data, judged, capture or _capture_playwright,
                                    dry_run=dry_run,
                                    crop=crop or (_capture_crops_playwright if capture is None else None))
    except commit_records.HistoryRecordError as e:
        res.update(error=f"nothing dispatched: {e}", code=1)
        return res
    unseen = _unseeable(evidence, judged, dry_run=dry_run)
    if unseen:
        skipped.update(unseen)
        judged = [c for c in judged if c["ac_index"] not in unseen]
        evidence = _gather_evidence(root, task_id, task_data, judged, _never_capture, dry_run=True)
    if skipped:
        res["not_dispatched"] = (res.get("not_dispatched") or []) + [
            {"ac": ac, "reason": f"{NOT_DISPATCHED} ({why})"} for ac, why in sorted(skipped.items())]
        res["criteria"] = [c for c in res["criteria"] if c["ac"] not in skipped]
    if not judged:
        res.update(evidence=evidence, code=1, error="nothing dispatched — " + "; ".join(
            f"AC#{x['ac']}: {x['reason']}" for x in res["not_dispatched"]))
        return res

    # The SAME policy the ledger enforces at record and apply (round 6): the due rung, and — when
    # the weekly ceiling steps it down — the decision. This is a PREVIEW: the ledger computes the
    # binding decision itself when it registers the run (round 7) and refuses a mismatch.
    imp = _impact(task_data, judged)
    # Round 8 (codex 2): THE requirement the ledger enforces at registration, record and apply —
    # history-aware (every committed version of the task file, and HEAD, the revision this run
    # will review) — not the current frontmatter alone.
    try:
        revision = vl._head_sha(root)
        due, reason = vl.task_required_strength(root, task_id, [c.get("raw_body", c.get("body", "")) for c in judged],
                                                task_data.get("text") or "", revision)
    except vl.HistoryUnreadable as e:
        res.update(error=str(e), code=1)
        return res
    except vl.RUN_ERRORS as e:      # T-5854
        res.update(error=f"nothing dispatched: git cannot read the reviewed revision "
                         f"({type(e).__name__}: {vl.why_failed(e)})", code=1)
        return res
    decision = review_policy.ceiling_decision(root, due, reason, now)
    # T-5587 (R-21): plan the rung the ledger will grant — never a step-down for outside work.
    decision = review_policy.hold_for_outside(
        decision, vl.outside_work_reason(root, task_id, task_data.get("text") or "", revision))
    rung, note = decision["granted"], decision["note"]
    spent, ceiling = decision["spent"], decision["ceiling"]
    res.update(rung_due=due, rung=rung, rung_reason=reason, ceiling_note=note,
               impact=imp, weekly_spend=spent, ceiling=ceiling)

    kinds = _dispatchable_kinds(root) if worker_kinds is None else set(worker_kinds)
    # T-4506: a seat whose pinned model its harness no longer lists can only fail with an opaque
    # provider error ('Unexpected server error' for a retired glm-5.2). Name it and do not
    # dispatch that kind this run; a listing that fails is not a retirement.
    preflight = model_preflight or (review_model_preflight.check if worker_kinds is None else None)
    if preflight:
        try:
            pf = preflight(_backends(root)[0])
        except Exception:  # noqa: BLE001 - the registry error is reported by _plan_seats below
            pf = []
        retired = review_model_preflight.retired_kinds(pf)
        if retired:
            res["model_retired"] = retired
            kinds -= set(retired)
    # T-4944 (operator 2026-11-01, "vision-gated"): a page check goes only to seats that can see
    # the screenshots. A kind the committed registry declares `vision: false` (opencode: its model
    # takes no images) can only return not-evaluated there, so it does not sit a render run.
    # T-5209: and image-evidence criteria too, and only kinds whose committed vision is TRUE sit
    # them: `false` and undeclared kinds are both left off (an undeclared kind's green on images
    # is a green from a seat nobody has shown can see them).
    blind = set()
    image_run = any(is_image_evidence(c) for c in judged)   # T-4978: page; T-5209: image files
    if image_run:
        vision = vl.kind_vision(root, revision)
        try:
            registry_kinds = {b["kind"] for b in _backends(root)[0]}
        except Exception:  # noqa: BLE001 - an unreadable registry is refused by _plan_seats below
            registry_kinds = set()
        candidates = registry_kinds | set(kinds) | set(kind_vendors or {})
        blind = {k for k in candidates if vision.get(k) is not True}
        res["blind_kinds"] = sorted(blind)
        res["vision_kinds"] = sorted(k for k in candidates if vision.get(k) is True and k in kinds)
    # T-5485: an act-outcome-observable criterion goes green only on read-only COMMAND evidence
    # (T-5482), so a kind whose launch cannot run commands (vl.NO_SHELL_KINDS) can only return
    # not-evaluated there. It does not sit that run; the next registry kind of a vendor not on the
    # panel takes the seat. Render and plain criteria keep it.
    shellless = set()
    if any(c.get("class") == OUTCOME_CLASS for c in judged):
        shellless = {k for k in vl.NO_SHELL_KINDS}
        res["no_shell_kinds"] = sorted(shellless)
    try:
        plan = _plan_seats(root, rung, kinds,
                           _kind_vendors(root) if kind_vendors is None else dict(kind_vendors),
                           exclude_kinds=set(exclude_kinds) | blind | shellless, revision=revision)
    except Exception as e:  # noqa: BLE001 - an unreadable registry is a refusal, not a default
        res.update(error=f"review backend registry unavailable: {e}", code=1)
        return res
    # T-4996: an estate-only project (REVIEW_PAID_BACKENDS=never) gets no paid seats and no
    # proposals its operator will never approve; each unfilled seat says why instead.
    paid_never = review_policy.config_value(root, "REVIEW_PAID_BACKENDS", "allowed").strip().lower() == "never"
    if paid_never:
        plan["paid"] = []
        res["paid_backends"] = "never"
    seats, required = plan["seats"], plan["required"]
    degraded = (DEGRADED_SINGLE_VENDOR if rung >= 5 and (len(plan["dispatch"]) < required
                                                         or len(plan["vendors"]) < required) else "")
    res.update(seats=[s["seat"] for s in seats], dispatchable=[s["seat"] for s in plan["dispatch"]],
               unfilled=[s["seat"] for s in plan["unfilled"]], required_vendors=required,
               dispatch_vendors=plan["vendors"], degraded=degraded,
               seat_health=plan.get("unavailable") or {})
    if image_run and rung >= 5 and len(plan["vendors"]) < vl.MIN_EVALUATING_SEATS:
        # T-5209 (IW-3 a): the bar stays; say exactly how to reach it.
        res["vision_shortfall"] = vision_shortfall_message(res["vision_kinds"], len(plan["vendors"]))

    # The revision under review is captured above, before any worker exists, and handed to the
    # dispatcher, which registers it with the dispatch (round 3).
    res["revision"] = revision
    res["evidence"] = evidence
    too_big = _oversized_evidence(root, evidence)
    if too_big:
        # T-5173: the review runtime commits every file the verdict cites. One over the T-1845
        # large-file limit makes that commit fail AFTER the reviewer has worked: the verdict
        # stays uncommitted, fw audit FAILs, and only the operator can discard it (T-5167).
        res.update(code=1, error=(
            "evidence over the commit limit — nothing dispatched: "
            + "; ".join(f"{p} is {large_file_limit.human(n)}" for p, n in too_big)
            + f" (limit {large_file_limit.human(large_file_limit.block_bytes())}, "
            "FW_LARGE_FILE_BLOCK_BYTES). Re-shoot the state with a steps file ending in a crop "
            "step (fw ux shots, T-4958), then judge again."))
        return res
    overflow = _seat_image_overflow(
        evidence, judged,
        _last_page_segments(root, task_id) if not evidence.get("captures") else None)
    if overflow:
        res.update(code=1, error=overflow)
        return res
    # T-5854: what registration would refuse, before anything is spent.
    for kind in dict.fromkeys(s["kind"] for s in plan["dispatch"]):
        if not revision and not vl.runs_verbs(kind):
            continue                # a harness seat: refused below, where nothing can be bound
        try:
            vl.seat_launch(root, revision, kind)
        except ValueError as e:
            res.update(code=1, error=f"nothing dispatched: {kind}: {e}")
            return res
    run_id = f"run-{task_id.lower()}-{uuid.uuid4().hex[:10]}"

    def _brief(s: dict, kind: str) -> str:
        return _build_brief(task_id, judged, rung=rung, rung_reason=reason, ceiling_note=note,
                            evidence=evidence, seat=s["seat"] if rung >= 5 else "",
                            operator_only=operator, run_id=run_id, degraded=degraded,
                            revision=revision, kind=kind, root=root)
    briefs, dispatched = {}, {s["seat"] for s in plan["dispatch"]}
    for s in seats:
        try:
            briefs[s["seat"]] = _brief(s, s.get("kind", ""))
        except vl.LauncherPathError as e:      # T-5854: this project's path cannot go into a command
            if s["seat"] in dispatched:
                res.update(code=1, error=f"nothing dispatched: {e}")
                return res
            # Nothing launches this seat here: it gets the brief that prints no command.
            briefs[s["seat"]] = _brief(s, vl.HARNESS_KINDS[0])
    res["brief"] = briefs[(plan["dispatch"] or seats)[0]["seat"]]
    if dry_run:
        # T-5640: name every cited image a seat will not be given (codex sees only attachments).
        warns: dict[str, str] = {}
        for b in dict.fromkeys(briefs.values()) or [res["brief"]]:
            for rel, why in review_seat_evidence.unreceived(b, root):
                warns.setdefault(rel, why)
        res["image_warnings"] = [[rel, why] for rel, why in warns.items()]
        if rung >= 5 and revision:
            # T-5486: preview what the ledger would let an earlier run's votes fill.
            _note_reuse(res, root, task_id, {
                "run_id": "(planned)", "task": task_id, "acs": [c["ac_index"] for c in judged],
                "rung": _rung_label(rung), "revision": revision,
                "registry": vl.registry_pin(root, revision),
                "seat_kinds": {s["seat"]: s["kind"] for s in seats if s.get("kind")}}, judged)
        res["code"] = 0
        return res
    if not revision:
        res.update(error="the repository has no commit: nothing to bind a review to", code=1)
        return res
    if not plan["dispatch"] and not plan["paid"]:
        res.update(error="no registered review backend can be dispatched here", code=1)
        return res

    # Register the run BEFORE any dispatch: what it requires (every seat, its vendors, the pages
    # each render criterion needs and how each capture went) is what the ledger later enforces.
    try:
        run_row = vl.register_run(
            run_id, task_id, acs=[c["ac_index"] for c in judged], rung=_rung_label(rung),
            seats=[{"seat": s["seat"], "vendor": s["vendor"],
                    "brief_sha256": vl.brief_digest(briefs[s["seat"]])} for s in seats],
            required_vendors=required,
            pages={str(c["ac_index"]): evidence["pages"] for c in judged if needs_screenshots(c)},
            # T-5709: context pages are recorded apart; the ledger never requires them.
            context_pages={str(c["ac_index"]): evidence.get("context_pages") or []
                           for c in judged if needs_screenshots(c)},
            captures=evidence["captures"] + (evidence.get("context_captures") or []),
            visual=evidence.get("visual"),
            inputs=imp["inputs"], reason=reason + (f"; {note}" if note else ""),
            degraded=degraded, rung_due=due, revision=revision,
            excluded_kinds=sorted(set(exclude_kinds) | blind | shellless) if rung >= 5 else None,
            round_of=round_of, root=root)
    except Exception as e:  # noqa: BLE001
        res.update(error=f"could not register the review run: {e}", code=1)
        return res
    res["run_id"] = run_id

    res["dispatches"], res["cost_log_errors"], res["proposals"] = [], [], []
    # T-5486: seats an earlier run's counted vote fills (the ledger's choice, re-derived at apply)
    # are not dispatched; a reusable vote that is not green stands, so nothing is dispatched.
    reuse = _note_reuse(res, root, task_id, run_row, judged) if rung >= 5 else {}
    if res.get("reuse_blocked"):
        for seat in sorted({x["seat"] for x in res["reused"]}):
            res["dispatches"].append(_reused_entry(seat, reuse, judged, plan))
        res["outcomes"], res["why"] = _final(root, task_id, judged, res["dispatches"], False)
        for c in judged:
            if res["outcomes"].get(c["ac_index"]) != vl.GREEN:
                res["why"].setdefault(c["ac_index"], res["reuse_blocked"])
        res["code"] = 0
        return res
    filled = {seat for seat in {s["seat"] for s in seats}
              if judged and all(seat in reuse.get(c["ac_index"], {}) for c in judged)}
    for seat in sorted(filled):
        res["dispatches"].append(_reused_entry(seat, reuse, judged, plan))
    # T-4490: with green-degraded on, an UNAVAILABLE seat (no ledger row at all) does not stop a
    # panel — it never dissents — so the remaining seats still sit and the ledger can judge whether
    # the panel closes green-degraded. Amber, red, escalate and unknown rows still stop it.
    degradable = rung >= 5 and vl.green_degraded_enabled(root)

    def _stops(r: dict) -> bool:
        # T-5294: a vote that fails its own check is no verdict, so it does not stop the panel
        # either (T-5262: one unchecked red stopped a panel the other seats were passing).
        return (r["outcome"] not in (*_CLEARS, vl.NOT_CHECKABLE)
                and not (degradable and r.get("unavailable")))

    per_seat = RUNG_COST.get(rung, 2.0) / (PANEL_SIZE if rung >= 5 else 1)
    for s in plan["dispatch"]:
        seat = s["seat"]
        if seat in filled:
            continue
        try:
            # Round 6: the dispatch is bound to its run and seat AT REGISTRATION, before the
            # worker launches — the dispatcher registers run + seat with the signed dispatch.
            did = _dispatch_waiting_for_slot(
                root, task_id=task_id, brief=briefs[seat], rung=rung, dry_run=False,
                dispatcher=dispatcher,
                name=f"judge-{task_id.lower()}-r{rung}" + (f"-{seat}" if rung >= 5 else ""),
                vendor=s["kind"], revision=revision, run_id=run_id, seat=seat)
        except WorkerCapFull as e:
            # T-5549: no slot, not no backend. The seat and the rest of the panel wait for a
            # later judge run; the criterion stays pending and nothing is offered to paid.
            res["dispatches"].append({"seat": seat, "kind": s["kind"], "backend": s["backend"],
                                      "status": SEAT_DEFERRED_CAP, "deferred": str(e), "results": [
                {"ac": c["ac_index"], "outcome": UNKNOWN, "source": SEAT_DEFERRED_CAP}
                for c in judged]})
            res["deferred"] = (f"{SEAT_DEFERRED_CAP}: seat {seat} got no TermLink worker slot "
                               f"within {WORKER_CAP_WAIT} s ({e}); the criterion stays "
                               f"pending — judge again when a worker finishes")
            break
        except Exception as e:  # noqa: BLE001
            res["dispatches"].append({"seat": seat, "error": str(e), "results": [
                {"ac": c["ac_index"], "outcome": UNKNOWN, "source": "dispatch-failed"} for c in judged]})
            break
        err = _log_seat_cost(root, task_id, s["backend"],
                             f"{COST_PURPOSE} {run_id} seat {seat} dispatch {did}", did, per_seat)
        if err:
            res["cost_log_errors"].append({"seat": seat, "error": err})
        results = _collect(root, task_id, did, judged)
        entry = {"seat": seat, "backend": s["backend"], "kind": s["kind"],
                 "dispatch_id": did, "results": results}
        res["dispatches"].append(entry)
        # T-5448 (T-5444 GO option C): a vote refused ONLY on format gets ONE correction round —
        # same seat, kind, revision and run (so the same registry blob and rung), its own refusal
        # reasons appended to its brief by the ledger. Never when the seat also gave a vote that
        # stops the panel (red/amber/escalate/unknown elsewhere) or one that failed the evidence check.
        reasons, _nwhy = vl.format_refusal_reasons(root, did)
        if reasons and not any(_stops(r) for r in results if r["ac"] not in reasons):
            results = _correction_round(res, entry, task_id=task_id, root=root, judged=judged,
                                        brief=briefs[seat], reasons=reasons, rung=rung,
                                        dispatcher=dispatcher, revision=revision, run_id=run_id,
                                        seat=s, per_seat=per_seat)
        # A panel is sequential and stops at the first seat that does not clear every criterion.
        # T-3986: a seat that could not evaluate does not stop it — the next seat may evaluate.
        if any(_stops(r) for r in results):
            break

    # Seats no internal backend can fill: offer them to a paid backend, and WAIT. Never dispatched.
    stopped = any(d.get("error") or d.get("deferred") or any(_stops(r) for r in d["results"])
                  for d in res["dispatches"] if not d.get("corrected_by"))
    paid_left = _paid_seats(root, plan, rung, kinds, kind_vendors, exclude_kinds, evaluated_out,
                            blind | shellless, revision)
    for s in plan["unfilled"]:
        if stopped:
            break
        if s["seat"] in filled:
            continue
        entry = {"seat": s["seat"], "results": [
            {"ac": c["ac_index"], "outcome": UNKNOWN, "source": "not-dispatched"} for c in judged]}
        if plan["paid"] and paid_left <= 0:
            entry["status"] = SEAT_DEFERRED_EVALUATED
        elif plan["paid"]:
            paid_left -= 1
            backend = plan["paid"][0]
            # No run id in `why`: a re-run for the same seat reuses the open proposal.
            why = (f"{task_id} AC#{','.join(str(c['ac_index']) for c in judged)}: rung {rung} "
                   f"({reason}) needs panel seat {s['seat']}; no internal backend can be "
                   f"dispatched for it")
            try:
                p = _propose_paid(root, task_id, backend, why, per_seat)
                status = ("awaiting-approval" if p.get("status", "pending") == "pending" else
                          "approved, not dispatched: the judge never dispatches a paid backend")
                entry.update(backend=backend, status=status, proposal_id=p["id"])
                res["proposals"].append({"seat": s["seat"], "backend": backend, "id": p["id"],
                                         "status": p.get("status", "pending")})
            except Exception as e:  # noqa: BLE001
                entry.update(backend=backend, status=f"proposal refused: {e}")
        elif paid_never:
            entry["status"] = ("paid backends are not allowed in this project "
                               "(REVIEW_PAID_BACKENDS=never); no internal backend can fill this seat")
        else:
            entry["status"] = "no backend (internal or paid) can fill this seat"
        for r in entry["results"]:
            r["source"] = entry["status"]
        res["dispatches"].append(entry)
    res["outcomes"], res["why"] = _final(root, task_id, judged, res["dispatches"], degradable)
    res["code"] = 0
    # T-4010 (dimitri-mint-dev G-010): seats were dispatched but none left a ledger row — in a
    # consumer this is every run when the dispatch could not register (no launchable kind).
    # Printing "unknown (no-ledger-row)" and exiting 0 read as a finished review. Say so, fail.
    dispatched = [d for d in res["dispatches"] if d.get("dispatch_id") or d.get("error")]
    if dispatched and not any(r.get("source") == "ledger" or str(r.get("source", "")).startswith("ledger-")
                              for d in dispatched for r in d.get("results") or []):
        res["no_seat_recorded"] = (
            f"no review seat recorded a verdict: {len(dispatched)} seat(s) dispatched, 0 ledger rows "
            f"— the dispatch likely could not register (check `fw termlink worker-kinds` and that "
            f"agents/termlink/termlink.sh and policy/review-backends.yaml are committed, T-4010)")
        res["code"] = 3
    _flag_uncommitted(res)
    return res


def _note_reuse(res: dict, root: Path, task_id: str, run: dict, judged: list[dict]) -> dict:
    """T-5486: ask the LEDGER which seats of `run` earlier counted votes fill (vl.reuse_plan) and
    record it in `res`: `reused` (one line per seat and criterion, "reused vote V-… from run …")
    and `reuse_blocked` when a reusable vote is not green (it stands, so the panel cannot close)."""
    try:
        plan = vl.reuse_plan(root, task_id, run)
    except Exception as e:  # noqa: BLE001 - no reuse is the safe answer; say why
        res["reuse_error"] = vl.why_failed(e)
        return {}
    res["reused"] = []
    blocked = []
    for c in judged:
        per = plan.get(c["ac_index"]) or {}
        for seat, v in sorted((k, v) for k, v in per.items() if k != "*"):
            res["reused"].append({"ac": c["ac_index"], "seat": seat, **v})
        for kind, v in sorted((per.get("*") or {}).items()):
            blocked.append(f"AC#{c['ac_index']}: kind {kind}'s vote {v['verdict_id']} from run "
                           f"{v['run_id']} is {v['outcome']}")
    if blocked:
        res["reuse_blocked"] = ("an earlier counted vote that is not green stands for this "
                                "revision (T-5486): " + "; ".join(blocked)
                                + " — change the work or the criterion, then judge again")
    return plan


def _reused_entry(seat: str, reuse: dict, judged: list[dict], plan: dict) -> dict:
    kind = next((s["kind"] for s in plan["seats"] if s["seat"] == seat), "")
    first = next((reuse[c["ac_index"]][seat] for c in judged if seat in reuse.get(c["ac_index"], {})), {})
    entry = {"seat": seat, "kind": kind, "reused_from": first.get("run_id", ""), "results": []}
    for c in judged:
        v = reuse.get(c["ac_index"], {}).get(seat)
        entry["results"].append(
            {"ac": c["ac_index"], "outcome": v["outcome"], "source": "ledger-reused",
             "verdict_id": v["verdict_id"], "from_run": v["run_id"]} if v else
            {"ac": c["ac_index"], "outcome": UNKNOWN, "source": "not-dispatched"})
    return entry


def _flag_uncommitted(res: dict) -> None:
    """T-4033 (832 T-1114): a seat's verdict row that was appended but never committed never
    counts, and the pre-push audit FAILs on it. The judge printed `unknown` and exited 0 — a
    finished-looking run. Name every such row, with its commit error and the discard verb, and
    exit 4 (unless an earlier error already set a code)."""
    rows = [f"AC#{r['ac']} row {r.get('verdict_id') or '?'} — {r.get('why', '')}"
            for d in res.get("dispatches") or [] for r in d.get("results") or []
            if r.get("fault") == "uncommitted"]
    if not rows:
        res.pop("uncommitted", None)
        return
    res["uncommitted"] = rows
    if not res.get("code"):
        res["code"] = 4


def _not_evaluated_kinds(res: dict, ac: int) -> set[str]:
    """Worker kinds whose seat in `res` returned not-evaluated for Human AC#`ac`, or a vote that
    fails its own check (T-5294: not-checkable is treated like not-evaluated)."""
    return {d.get("kind", "") for d in res.get("dispatches") or [] for r in d.get("results") or []
            if r["ac"] == ac and r["outcome"] in (vl.NOT_EVALUATED, vl.NOT_CHECKABLE) and d.get("kind")}


def _not_checkable(res: dict, ac: int) -> dict[str, str]:
    """{worker kind: reasons} for the seats in `res` whose verdict/1 vote for Human AC#`ac` fails
    its own check (T-5294) — treated like not-evaluated by the reassignment."""
    return {d["kind"]: "; ".join(r.get("not_checkable") or []) for d in res.get("dispatches") or []
            for r in d.get("results") or []
            if r["ac"] == ac and r["outcome"] == vl.NOT_CHECKABLE and d.get("kind")}


def _unavailable(res: dict, ac: int) -> dict[str, str]:
    """{worker kind: reason} for the seats in `res` that were unavailable for Human AC#`ac` (T-3852):
    dispatched, and left no ledger row at all."""
    return {d["kind"]: r["unavailable"] for d in res.get("dispatches") or []
            for r in d.get("results") or [] if r["ac"] == ac and r.get("unavailable") and d.get("kind")}


def _recorded(res: dict) -> bool:
    """Did any seat in `res` leave a ledger row for a criterion (a verdict, of any outcome)?"""
    return any(r.get("source") == "ledger" or str(r.get("source", "")).startswith("ledger-")
               for d in res.get("dispatches") or [] for r in d.get("results") or [])


def judge_with_reassign(task_id: str, root: Path, **kw) -> dict:
    """One whole judge run (`_judge_with_reassign`), then the commit of what it left uncommitted:
    the review registers, the cost and probe logs (T-5879). An escalation's note in the task file is
    named, not committed. A refused commit is reported in `run_end` and on stderr; it never changes the run's result."""
    res = _judge_with_reassign(task_id, root, **kw)
    if kw.get("dry_run") or "criteria" not in res:      # nothing written, or no such task
        return res
    try:
        res["run_end"] = vl.commit_run_end(task_id, root)
    except Exception as e:  # noqa: BLE001 - the verdicts stand whether or not this commit does
        res["run_end"] = {"commits": [], "left": [], "errors": [f"{vl.RUN_UNKNOWN}: {type(e).__name__}: {e}"]}
    return res


def _print_run_end(res: dict) -> None:
    end = res.get("run_end") or {}
    for e in end.get("errors") or []:
        print(e if e.startswith((vl.COMMITTED_OTHER, vl.RUN_UNKNOWN)) else f"NOT COMMITTED: {e}", file=sys.stderr)
    for x in end.get("left") or []:
        print(f"NOT COMMITTED: {x['path']} was left for you to commit — {x['why']}", file=sys.stderr)


def _judge_with_reassign(task_id: str, root: Path, **kw) -> dict:
    """`judge`, then the operator's ladder for a criterion no seat could evaluate (T-3986, T-3852):
    reassign it — a new run, per criterion, that seats no worker kind which could not evaluate it
    (not-evaluated) or could not reach a verdict at all (unavailable: a usage limit, a crash, no
    ledger row) — up to MAX_REASSIGN times. Whatever is still not evaluated after that is the
    operator's, with the reasons. A not-evaluated or unavailable seat never becomes amber or red
    on the way; a seat that left a ledger row is a verdict and is never reassigned here."""
    # T-5549: before anything new is proposed, withdraw the paid proposals whose criteria have
    # closed since they were filed (any task: the queue is the operator's, not this task's).
    withdrawn: list[dict] = []
    if not kw.get("dry_run"):
        try:
            withdrawn = withdraw_settled_proposals(root)
        except Exception:  # noqa: BLE001 - the sweep must never stop a judgement
            withdrawn = []
    res = judge(task_id, root, **kw)
    if withdrawn:
        res["withdrawn_proposals"] = withdrawn
    if kw.get("dry_run") or res.get("error") or not res.get("outcomes"):
        return res
    res["reassigned"] = []
    for ac, outcome in list(res["outcomes"].items()):
        # T-4490: a panel the ledger closed green-degraded is closed; it is not re-run.
        if outcome == vl.GREEN or (outcome != vl.NOT_EVALUATED and not _unavailable(res, ac)):
            continue
        excluded = _not_evaluated_kinds(res, ac) | set(_unavailable(res, ac))
        unavailable = _unavailable(res, ac)
        not_checkable = _not_checkable(res, ac)
        # No kind of THIS run said not-evaluated or unavailable (the ledger's not-evaluated came
        # from an older run): an identical re-run would learn nothing, so it is not reassigned blind.
        for _ in range((MAX_UNAVAILABLE_REASSIGN if unavailable else MAX_REASSIGN) if excluded else 0):
            # T-5502: a reassigned run belongs to the round that started it (one round, not two).
            # T-5549: kinds excluded only for saying not-evaluated are healthy — their empty
            # seats are not offered to a paid backend; kinds that were unavailable may be.
            sub = judge(task_id, root, **{**kw, "criterion_n": ac, "exclude_kinds": set(excluded),
                                          "round_of": res.get("run_id", ""),
                                          "evaluated_out": set(excluded) - set(unavailable)})
            step = {"ac": ac, "excluded": sorted(excluded), "run_id": sub.get("run_id", ""),
                    "outcome": (sub.get("outcomes") or {}).get(ac, UNKNOWN),
                    "why": sub.get("error") or (sub.get("why") or {}).get(ac, ""),
                    # the kinds that made this run necessary, and any this run lost too
                    "unavailable": {**unavailable, **_unavailable(sub, ac)}}
            step["not_checkable"] = _not_checkable(sub, ac)
            res["reassigned"].append(step)
            unavailable.update(step["unavailable"])
            not_checkable.update(step["not_checkable"])
            res.setdefault("dispatches", []).extend(sub.get("dispatches") or [])
            if sub.get("error"):
                break
            res["outcomes"][ac] = step["outcome"]
            if step["why"]:
                res.setdefault("why", {})[ac] = step["why"]
            else:
                (res.get("why") or {}).pop(ac, None)
            if step["outcome"] not in (vl.NOT_EVALUATED, UNKNOWN):
                break
            new = (_not_evaluated_kinds(sub, ac) | set(step["unavailable"])) - excluded
            if not new:
                break
            excluded |= new
        # Still not evaluated, or the reassigned run could not seat a panel at all: the last rung
        # of the ladder. An evaluating amber/red from a reassigned seat is a real verdict and
        # takes the normal path instead.
        if res["outcomes"][ac] in (vl.NOT_EVALUATED, UNKNOWN):
            names = ", ".join(f"{k} ({v})" for k, v in sorted(unavailable.items()))
            ncs = ", ".join(f"{k} ({v})" for k, v in sorted(not_checkable.items()))
            prior = res.get("why", {}).get(ac, "")
            if prior.startswith(("unavailable:", vl.NOT_CHECKABLE)):   # already named below
                prior = ""
            res.setdefault("why", {})[ac] = (
                f"OPERATOR: no seat kind could evaluate this criterion (reassigned excluding "
                f"{', '.join(sorted(excluded)) or 'nothing'})"
                + (f"; unavailable: {names}" if names else "")
                + (f"; {vl.NOT_CHECKABLE}: {ncs}" if ncs else "")
                + f" — {prior or 'no evaluating verdict'}")
    # T-4010 holds when nothing was recorded at all; a reassigned seat that recorded a verdict
    # means the panel did reach one, so the refusal no longer applies.
    if res.get("no_seat_recorded") and _recorded(res):
        res.pop("no_seat_recorded")
        res["code"] = 0
    elif res.get("no_seat_recorded") and res["reassigned"]:
        names = {k: v for st in res["reassigned"] for k, v in st["unavailable"].items()}
        if names:
            res["no_seat_recorded"] += "; unavailable: " + ", ".join(
                f"{k} ({v})" for k, v in sorted(names.items()))
    _flag_uncommitted(res)
    return res


# T-5502: one formatter, shared with fw operator pending (lib/operator_pending.py).
round_history_lines = vl.round_history_lines


def _print_result(res: dict) -> None:
    print(f"Task: {res['task_id']}")
    print(f"Criteria: {len(res['criteria'])} REVIEWER_JUDGES")
    for o in res["operator_only"]:
        print(f"  operator-only (never dispatched): AC#{o['ac']} [{o['class']}]")
    for x in res.get("not_dispatched") or []:   # T-5493, T-5502
        print(f"  AC#{x['ac']}: {x['reason']}")
    for x in res.get("uncounted_rounds") or []:  # T-5546
        print(f"  AC#{x['ac']}: {x['reason']}")
    for x in res.get("round_capped") or []:     # T-5502
        print(f"    listed for the operator (fw operator pending); last rounds:")
        for line in round_history_lines(x["history"][-x["cap"]:]):
            print(f"      {line}")
    print(f"Rung: {res['rung']} ({res['rung_reason']})")
    if res.get("vision_shortfall"):
        print(f"  {res['vision_shortfall']}")
    for k, why in sorted((res.get("seat_health") or {}).items()):
        print(f"  seat kind {k} unavailable for rung-5 seating (T-5449): {why}")
    if res.get("degraded"):
        print(f"  {res['degraded']}: {', '.join(res.get('dispatchable') or []) or 'none'} of "
              f"{res['required_vendors']} vendors can be dispatched (T-3582); its verdict cannot "
              f"satisfy the criterion")
    for p in res.get("proposals") or []:
        print(f"  paid seat {p['seat']}: proposed {p['id']} on {p['backend']} ({p['status']}) - "
              f"waiting for the operator; not dispatched")
    for e in res.get("cost_log_errors") or []:
        print(f"  COST NOT LOGGED for seat {e['seat']}: {e['error']}")
    if res.get("ceiling_note"):
        print(f"  {res['ceiling_note']}")
    for kind, why in sorted((res.get("model_retired") or {}).items()):
        print(f"  seat kind {kind} not dispatched - pinned model retired: {why} (T-4506)")
    ev = res.get("evidence", {})
    if ev.get("needed"):
        print(f"Screenshots: {len(ev['shots'])} (pages: {', '.join(ev['pages']) or 'none'})"
              + (f"; capture: {ev['error']}" if ev["error"] else ""))
        for line in cut_short_lines(ev):   # T-5728: a page cut short is said, never silent
            print(f"  {line}")
        if ev.get("context_pages"):      # T-5709
            print(f"  Pages for context (not required): {', '.join(ev['context_pages'])}")
        for line in plan_lines(ev):      # T-5513: the capture plan and its cap
            print(f"  {line}")
    for u in res.get("reused") or []:
        print(f"  AC#{u['ac']} seat {u['seat']}: reused vote {u['verdict_id']} from run {u['run_id']} "
              f"({u['outcome']}) - not dispatched (T-5486)")
    if res.get("reuse_blocked"):
        print(f"  {res['reuse_blocked']}")
    for rel, why in res.get("image_warnings") or []:   # T-5640
        print(f"  WARN cited image {rel} will not reach a review seat: {why}")
    if res["dry_run"]:
        print("\n--- brief ---\n" + res["brief"])
        return
    for d in res.get("dispatches", []):
        print((f"Reused seat {d['seat']} (votes from run {d['reused_from']}, not dispatched)"
               if d.get("reused_from") else
               f"Dispatch {d.get('dispatch_id', '-')}{' seat ' + d['seat'] if d.get('seat') else ''}")
              + (f" (format correction of {d['correction_of']}, T-5448)" if d.get("correction_of") else "")
              + (f" [refused on format; corrected by {d['corrected_by']}]" if d.get("corrected_by") else "")
              + (f" FAILED: {d['error']}" if d.get("error") else "")
              + (f" [{d['status']}]" if d.get("status") else ""))
        if d.get("correction_error"):
            print(f"  {d['correction_error']}")
        for r in d["results"]:
            out = (f"{vl.NOT_CHECKABLE} ({'; '.join(r['not_checkable'])}), voted {r.get('vote')}"
                   if r.get("not_checkable") else r["outcome"])
            print(f"  AC#{r['ac']}: {out} ({r['source']}){' ' + r['flag'] if r.get('flag') else ''}"
                  + (f" unavailable: {r['unavailable']}" if r.get("unavailable") else ""))
    for st in res.get("reassigned") or []:
        unav = ", ".join(f"{k} ({v})" for k, v in sorted((st.get("unavailable") or {}).items()))
        print(f"  reassigned AC#{st['ac']} (excluding {', '.join(st['excluded']) or 'none'}): "
              f"{st['outcome']}{' - ' + st['why'] if st['why'] else ''}"
              + (f" [unavailable: {unav}]" if unav else "")
              + "".join(f" [{vl.NOT_CHECKABLE} {k}: {v}]"
                        for k, v in sorted((st.get("not_checkable") or {}).items())))
    for ac, why in sorted((res.get("why") or {}).items()):
        print(f"  final AC#{ac}: {res['outcomes'][ac]} - {why}")
    if res.get("deferred"):
        print(f"  {res['deferred']}")
    for w in res.get("withdrawn_proposals") or []:
        print(f"  withdrew paid proposal {w['id']}: {w['reason']}")
    if res.get("no_seat_recorded"):
        print(f"ERROR: {res['no_seat_recorded']}", file=sys.stderr)
    for u in res.get("uncommitted") or []:
        print(f"ERROR: verdict row left uncommitted (it does not count, and fw audit FAILs on it): "
              f"{u}", file=sys.stderr)


def main(argv: list[str] | None = None, *, dispatcher: Dispatcher | None = None,
         capture: Capturer | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Dispatch an independent reviewer on REVIEWER_JUDGES criteria")
    parser.add_argument("task_id", help="Task ID (T-XXXX)")
    parser.add_argument("--criterion", type=int, default=None, help="Human criterion number")
    parser.add_argument("--dry-run", action="store_true", help="print criteria, rung and brief; dispatch nothing")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)

    res = judge_with_reassign(args.task_id, _root(), criterion_n=args.criterion,
                              dry_run=args.dry_run, dispatcher=dispatcher, capture=capture)
    _print_run_end(res)
    if res.get("error") and "criteria" not in res:
        print(f"Error: {res['error']}", file=sys.stderr)
        return res["code"]
    if res.get("error"):
        print(res["error"], file=sys.stderr)
        for o in res["operator_only"]:
            print(f"operator-only (never dispatched): AC#{o['ac']} [{o['class']}]", file=sys.stderr)
        for x in res.get("round_capped") or []:   # T-5502: the history the operator decides on
            print(f"AC#{x['ac']} {x['reason']}; last rounds:", file=sys.stderr)
            for line in round_history_lines(x["history"][-x["cap"]:]):
                print(f"  {line}", file=sys.stderr)
        if args.json:
            print(json.dumps(res, indent=2, default=str))
        return res["code"]
    if args.json:
        print(json.dumps(res, indent=2, default=str))
    else:
        _print_result(res)
    return res["code"]


if __name__ == "__main__":
    sys.exit(main())
