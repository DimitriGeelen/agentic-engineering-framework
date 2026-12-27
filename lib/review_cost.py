#!/usr/bin/env python3
"""Review and dispatch cost: backend registry, cost ledger, paid-approval proposals.

T-3583 (operator ruling 2026-09-30) — every review or dispatch records its cost, internal
included; paid backends need an approved proposal first. Rebuilt in T-3586: the T-3583
version kept multi-line JSON in a `.jsonl` file, never enforced approval on logging,
let an agent approve its own proposal, and had no audit surface.

Files:
  policy/review-backends.yaml          the registry — operator-owned, extensible by DATA edit
  .context/costs/reviews.jsonl         one cost record per review/dispatch (JSON Lines)
  .context/costs/proposals.jsonl       paid-backend proposals: `proposed` / `approved` events
  .context/costs/registry-changes.jsonl  every registry mutation made through this module

The registry is the only vendor list: nothing here names a backend except PINNED_PAID,
which is a rule about one backend, not a list of backends to choose from. A backend
added to the YAML is picked up by every verb below with no code change.

Authority (operator, 2026-09-30: "OpenRouter is always paid, but those internal
subscriptions we can get extra"):
  - PINNED_PAID backends are `paid` + `approval_required: true`, always. A registry that
    says otherwise does not load, so nothing can be logged or dispatched against it.
  - Changing a backend's class or approval_required is an operator action: refused under
    CLAUDECODE=1 unless --i-am-human, and logged either way.
  - Adding an INTERNAL backend is allowed for an agent, and logged for the operator.
    Adding a paid one is an operator action (it is a class decision).
  - Approving a proposal is an operator action (refused under CLAUDECODE=1 unless
    --i-am-human).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import secrets
import sys
from pathlib import Path

import yaml


def _fwc(args, root=None):
    """Printed fw command, `cd <root> && <fw path> <args>` (T-5304, lib/fw_command.py)."""
    try:
        from lib.fw_command import user_command
    except ImportError:
        import os as _os
        import sys as _sys
        _base = _os.path.abspath(__file__)
        for _ in range(2):
            _base = _os.path.dirname(_base)
        _sys.path.insert(0, _base)
        from lib.fw_command import user_command
    return user_command(args, root)

PINNED_PAID = ("openrouter",)
CLASSES = ("internal", "paid")
REQUIRED = ("id", "name", "harness_class", "cost_class", "approval_required", "cost_estimate_method")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
#: T-3580 round 8: a pinned worker model name (an alias or full id: letters, digits, . _ : / -).
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$")
#: T-3582: a committed worker binary is an absolute path with no shell metacharacters.
BINARY_RE = re.compile(r"^/[A-Za-z0-9._/+-]+$")
UNMETERED_SUB = "unmetered (subscription)"


class CostError(Exception):
    """A refusal. The message is shown to the caller as-is."""


# ── paths ────────────────────────────────────────────────────────────────────

def _roots() -> tuple[Path, Path]:
    fw = Path(os.environ.get("FRAMEWORK_ROOT") or Path(__file__).resolve().parent.parent)
    proj = Path(os.environ.get("PROJECT_ROOT") or Path.cwd())
    return proj, fw


def policy_path() -> Path:
    proj, fw = _roots()
    local = proj / "policy" / "review-backends.yaml"
    return local if local.is_file() else fw / "policy" / "review-backends.yaml"


# ── estate overlay (T-3773) ──────────────────────────────────────────────────
#: An estate's own review backends (its subscriptions) live in the PROJECT, committed, in a file
#: `fw vendor` / `fw upgrade` never copy (.context/ is outside every vendored path). The shipped
#: policy/review-backends.yaml keeps only generic entries and the openrouter pin. Every entry
#: here carries `estate: <id>`; a backend bound to another estate is refused at use
#: (`estate_refusal`). Operator ruling 2026-12-11, Option 1.
ESTATE_REL = Path(".context") / "estate" / "review-backends.yaml"
ESTATE_KEY = "ESTATE"


def estate_path() -> Path:
    return _roots()[0] / ESTATE_REL


def estate_id() -> str:
    """This project's estate: env FW_ESTATE, else ESTATE in .framework.yaml; '' when unset."""
    raw = (os.environ.get(f"FW_{ESTATE_KEY}") or "").strip()
    if raw:
        return raw
    try:
        data = yaml.safe_load((_roots()[0] / ".framework.yaml").read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return ""
    for scope in (data, data.get("config") if isinstance(data, dict) else None):
        if isinstance(scope, dict) and scope.get(ESTATE_KEY) not in (None, ""):
            return str(scope[ESTATE_KEY]).strip()
    return ""


def _estate_doc(text: str, where: object) -> tuple[str, list]:
    """(estate id, backends) of an estate file's text; CostError when it is malformed."""
    try:
        doc = yaml.safe_load(text) or {}
    except yaml.YAMLError as e:  # never echo source text
        mark = getattr(e, "problem_mark", None)
        raise CostError(f"estate backend file is not valid YAML{f' (line {mark.line + 1})' if mark else ''}: {where}")
    if not isinstance(doc, dict):
        raise CostError(f"estate backend file is not a mapping: {where}")
    est = doc.get("estate")
    if not isinstance(est, str) or not ID_RE.match(est):
        raise CostError(f"estate backend file needs a top-level `estate:` matching {ID_RE.pattern}: {where}")
    backends = doc.get("backends") or []
    if not isinstance(backends, list):
        raise CostError(f"estate backend file `backends:` is not a list: {where}")
    for b in backends:
        if isinstance(b, dict) and b.get("estate") != est:
            raise CostError(f"{b.get('id')}: an estate entry must carry `estate: {est}` "
                            f"(the file's estate): {where}")
    return est, backends


def estate_declaration(path: Path | None = None) -> dict:
    """What this project declares locally: {path, exists, estate, count, error}."""
    path = path or estate_path()
    out = {"path": str(path), "exists": path.is_file(), "estate": "", "count": 0, "ids": [], "error": ""}
    if out["exists"]:
        try:
            out["estate"], bs = _estate_doc(path.read_text(encoding="utf-8"), path)
            out["ids"] = [b.get("id") for b in bs if isinstance(b, dict)]
            out["count"] = len(out["ids"])
        except (CostError, OSError) as e:
            out["error"] = str(e)
    return out


def estate_refusal(b: dict) -> str:
    """'' when backend `b` may be used here; else the refusal naming its binding and this
    project's estate (T-3773: an estate's subscriptions are usable only inside it)."""
    bound = b.get("estate")
    if not bound:
        return ""
    mine = estate_id()
    if bound == mine:
        return ""
    return (f"backend {b.get('id')!r} is bound to estate {bound!r}; this project's estate is "
            f"{repr(mine) if mine else 'unset'} (FW_{ESTATE_KEY} / .framework.yaml {ESTATE_KEY}). "
            f"An estate's review subscriptions are usable only inside it — declare this estate's own "
            f"in {ESTATE_REL} ({_fwc('review backend add --estate ...')}) (T-3773)")


def check_estate(b: dict) -> dict:
    why = estate_refusal(b)
    if why:
        raise CostError(why)
    return b


def backend_file(bid: str) -> Path:
    """The registry file that declares backend `bid` (estate overlay or shipped registry)."""
    ep = estate_path()
    if ep.is_file():
        try:
            if any(isinstance(b, dict) and b.get("id") == bid
                   for b in _estate_doc(ep.read_text(encoding="utf-8"), ep)[1]):
                return ep
        except CostError:
            pass
    return policy_path()


def registry_files() -> list[Path]:
    """Every registry file the default load reads: the shipped registry, then the estate overlay."""
    ep = estate_path()
    return [policy_path()] + ([ep] if ep.is_file() else [])


def registry_shadow() -> dict | None:
    """T-4913: a project-level registry REPLACES the framework's as a whole file, so later
    framework changes (new backends, T-4437 isolation blocks, model re-pins) never reach the
    project and nothing says so (dimitri-mint-dev: a 1.8.3 copy ran review seats without
    isolation). None when no project copy shadows the framework file; else the paths and
    what the copy lacks. Missing `isolation` blocks are listed first: they are a security gap.
    """
    proj, fw = _roots()
    local = proj / "policy" / "review-backends.yaml"
    framework = fw / "policy" / "review-backends.yaml"
    if not local.is_file():
        return None
    try:
        if local.resolve() == framework.resolve():
            return None
    except OSError:
        pass
    out = {"loaded": str(local.resolve()), "framework": str(framework.resolve()),
           "missing_backends": [], "missing_isolation": [], "missing_keys": {}, "error": ""}
    try:
        theirs = (yaml.safe_load(local.read_text(encoding="utf-8")) or {}).get("backends") or []
        ours = (yaml.safe_load(framework.read_text(encoding="utf-8")) or {}).get("backends") or []
    except (OSError, yaml.YAMLError, AttributeError) as e:
        out["error"] = f"cannot compare: {type(e).__name__}"
        return out
    mine = {b.get("id"): b for b in theirs if isinstance(b, dict)}
    for b in ours:
        if not isinstance(b, dict) or not b.get("id"):
            continue
        t = mine.get(b["id"])
        if t is None:
            out["missing_backends"].append(b["id"])
            continue
        lacks = sorted(k for k in b if k not in t)
        if "isolation" in lacks:
            out["missing_isolation"].append(b["id"])
            lacks.remove("isolation")
        if lacks:
            out["missing_keys"][b["id"]] = lacks
    return out


def ledger(name: str) -> Path:
    return _roots()[0] / ".context" / "costs" / name


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _is_agent() -> bool:
    return os.environ.get("CLAUDECODE") == "1"


def _append(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")


def split_lines(body: bytes) -> list[bytes]:
    """The lines of a review log, and what follows its last newline (b"" when the file is whole). Every
    reader here and in lib/verdict_ledger.py splits with this (T-5879 round 7): a line ends at a newline
    byte and nowhere else. Split elsewhere, a line one reader takes for one row would be others."""
    return body.split(b"\n")


def read_jsonl(path: Path) -> tuple[list[dict], list[int]]:
    """Records plus the 1-based line numbers that did not parse as a JSON object. A line ends at a
    newline byte only, as the checks on a commit of this ledger read it (T-5879 round 5)."""
    recs, bad = [], []
    if not path.is_file():
        return recs, bad
    for n, line in enumerate(split_lines(path.read_bytes()), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line.decode("utf-8"))
        except ValueError:
            bad.append(n)
            continue
        (recs.append(obj) if isinstance(obj, dict) else bad.append(n))
    return recs, bad


# ── registry ─────────────────────────────────────────────────────────────────

def validate(backends: object) -> list[str]:
    errs: list[str] = []
    if not isinstance(backends, list) or not backends:
        return ["registry has no `backends:` list"]
    seen = set()
    for i, b in enumerate(backends):
        if not isinstance(b, dict):
            errs.append(f"entry {i} is not a mapping")
            continue
        bid = b.get("id")
        for f in REQUIRED:
            if f not in b or b[f] in (None, ""):
                errs.append(f"{bid or f'entry {i}'}: missing `{f}`")
        if bid is not None and not ID_RE.match(str(bid)):
            errs.append(f"{bid}: id must match {ID_RE.pattern}")
        if bid in seen:
            errs.append(f"{bid}: duplicate id")
        seen.add(bid)
        cls = b.get("cost_class")
        if cls not in CLASSES:
            errs.append(f"{bid}: cost_class must be one of {CLASSES}, got {cls!r}")
        if not isinstance(b.get("approval_required"), bool):
            errs.append(f"{bid}: approval_required must be true/false")
        if cls == "paid" and b.get("approval_required") is not True:
            errs.append(f"{bid}: a paid backend must have approval_required: true")
        for pat in b.get("match") or []:
            try:
                re.compile(pat)
            except re.error as e:
                errs.append(f"{bid}: bad match regex {pat!r}: {e}")
        # T-3580 round 5: `worker_kind` + `vendor` are the ONE kind→vendor mapping the dispatcher
        # and the verdict ledger use. A kind needs a vendor; one kind never maps to two vendors.
        kind, vend = b.get("worker_kind"), b.get("vendor")
        if kind is not None and (not isinstance(kind, str) or not ID_RE.match(kind)):
            errs.append(f"{bid}: worker_kind must match {ID_RE.pattern}")
        if vend is not None and (not isinstance(vend, str) or not ID_RE.match(vend)):
            errs.append(f"{bid}: vendor must match {ID_RE.pattern}")
        if kind and not vend:
            errs.append(f"{bid}: worker_kind {kind!r} has no vendor")
        # T-3580 round 8 (N2): the ONE model a review worker of this kind is launched with. Absent
        # means the worker's own default; a review dispatch cannot choose another.
        mdl = b.get("model")
        if mdl is not None and (not isinstance(mdl, str) or not MODEL_RE.match(mdl)):
            errs.append(f"{bid}: model must match {MODEL_RE.pattern}")
        # T-3773: the estate a backend is bound to (usable only inside it; estate_refusal).
        est = b.get("estate")
        if est is not None and (not isinstance(est, str) or not ID_RE.match(est)):
            errs.append(f"{bid}: estate must match {ID_RE.pattern}")
        # T-4944: whether this kind's model can see an image it is handed (probed, not assumed:
        # docs/reports/T-4944-harness-seat-vision.md). Absent means unknown, which is never "yes".
        if "vision" in b and not isinstance(b.get("vision"), bool):
            errs.append(f"{bid}: vision must be true/false")
        # T-3582: the ONE binary a review worker of this kind is launched with, committed here
        # (absolute). Absent means the dispatcher resolves it (claude: PATH; ollama-loop: tools/).
        bn = b.get("binary")
        if bn is not None and (not isinstance(bn, str) or not BINARY_RE.match(bn) or "/../" in bn):
            errs.append(f"{bid}: binary must be an absolute path matching {BINARY_RE.pattern}")
        # T-3766: where the backend's credential lives (env var + files, or the CLI's own
        # login) — a location, never a value. review_credential owns the rules.
        if "credential" in b:
            errs += _credential_mod().validate_credential(str(bid), b["credential"],
                                                          b.get("approval_required") is True)
        # T-4437: the tools-off profile `fw review isolated-run` launches this backend with.
        if "isolation" in b:
            errs += _isolation_mod().validate_isolation(str(bid), b["isolation"])
    kv: dict = {}
    for b in backends:
        if isinstance(b, dict) and b.get("worker_kind") and b.get("vendor"):
            if kv.setdefault(b["worker_kind"], b["vendor"]) != b["vendor"]:
                errs.append(f"{b.get('id')}: worker_kind {b['worker_kind']!r} maps to two vendors "
                            f"({kv[b['worker_kind']]!r} and {b['vendor']!r})")
    for pid in PINNED_PAID:
        b = next((x for x in backends if isinstance(x, dict) and x.get("id") == pid), None)
        if b is None:
            errs.append(f"{pid}: pinned-paid backend is missing from the registry")
        elif b.get("cost_class") != "paid" or b.get("approval_required") is not True:
            errs.append(f"{pid}: is pinned paid + approval_required (operator ruling "
                        f"2026-09-30) and cannot be reclassified")
    return errs


def _credential_mod():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import review_credential
    return review_credential


def _isolation_mod():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import review_isolation
    return review_isolation


def load_registry(path: Path | None = None, estate: Path | None = None) -> list[dict]:
    """The merged registry: the shipped file's backends, then the estate overlay's (T-3773).

    With no arguments: policy_path() plus this project's estate file when it exists. With an
    explicit `path`, only that file unless `estate` is passed too (the committed-provenance
    readers pass both blobs as committed at one revision)."""
    if path is None:
        path = policy_path()
        if estate is None and estate_path().is_file():
            estate = estate_path()
    if not path.is_file():
        raise CostError(f"backend registry not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:  # T-3766: never echo source text (it may hold a pasted credential)
        mark = getattr(e, "problem_mark", None)
        raise CostError(f"backend registry is not valid YAML{f' (line {mark.line + 1})' if mark else ''}: {path}")
    backends = data.get("backends") if isinstance(data, dict) else None
    where = str(path)
    if estate is not None and isinstance(backends, list):
        try:
            text = estate.read_text(encoding="utf-8")
        except OSError as e:
            raise CostError(f"estate backend file unreadable ({type(e).__name__}): {estate}")
        backends = backends + list(_estate_doc(text, estate)[1])
        where += f" + {estate}"
    errs = validate(backends)
    if errs:
        raise CostError("backend registry is invalid — refusing:\n  " + "\n  ".join(errs)
                        + f"\n  ({where})")
    return backends  # type: ignore[return-value]


def worker_vendors(path: Path | None = None, estate: Path | None = None) -> dict[str, str]:
    """{worker kind: vendor} — the ONE mapping (T-3580 round 5). The dispatcher prints it
    (`fw termlink worker-kinds --vendors`) and the verdict ledger derives every review
    dispatch's vendor from it; free text never names a vendor."""
    return {b["worker_kind"]: b["vendor"] for b in load_registry(path, estate)
            if b.get("worker_kind") and b.get("vendor")}


def worker_models(path: Path | None = None, estate: Path | None = None) -> dict[str, str]:
    """{worker kind: model} for the kinds whose registry entry pins one (T-3580 round 8). A review
    dispatch of that kind is launched with exactly that model; a kind with none uses its default."""
    return {b["worker_kind"]: b["model"] for b in load_registry(path, estate)
            if b.get("worker_kind") and b.get("model")}


def worker_vision(path: Path | None = None, estate: Path | None = None) -> dict[str, bool]:
    """{worker kind: vision} for the kinds whose registry entry declares it (T-4944). A kind that
    is absent is unknown: it is neither cited as having seen a screenshot nor excluded."""
    return {b["worker_kind"]: b["vision"] for b in load_registry(path, estate)
            if b.get("worker_kind") and isinstance(b.get("vision"), bool)}


def worker_binaries(path: Path | None = None, estate: Path | None = None) -> dict[str, str]:
    """{worker kind: absolute binary} for the kinds whose registry entry commits one (T-3582). A
    review dispatch of that kind is launched with exactly that binary (resolved through symlinks
    at dispatch); a kind with none is resolved by the dispatcher."""
    return {b["worker_kind"]: b["binary"] for b in load_registry(path, estate)
            if b.get("worker_kind") and b.get("binary")}


def get_backend(bid: str) -> dict:
    """The backend `bid` from the merged registry (no estate check: see check_estate)."""
    for b in load_registry():
        if b["id"] == bid:
            return b
    raise CostError(f"unknown backend id: {bid!r} — see `fw review list-backends`")


def _log_registry_change(action: str, backend: dict, *, before: dict | None, override: bool) -> None:
    _append(ledger("registry-changes.jsonl"), {
        "ts": _now(), "action": action, "id": backend["id"],
        "cost_class": backend["cost_class"], "approval_required": backend["approval_required"],
        "before": before,
        "by": ("human-override" if override else "agent") if _is_agent() else "human",
    })


def _yaml_scalar(v: object) -> str:
    return json.dumps(v) if isinstance(v, str) else ("true" if v is True else "false" if v is False else str(v))


def add_backend(*, bid: str, name: str, cost_class: str, harness_class: str,
                approval_required: bool | None, method: str, description: str,
                match: list[str], i_am_human: bool, estate_local: bool = False) -> dict:
    """Append a backend block to the registry. Text append, not a YAML re-dump, so the
    operator's comments survive. `estate_local` (T-3773): append to this estate's own, non-vendored
    declaration (.context/estate/review-backends.yaml), bound to estate_id(); the file is created
    on first use."""
    backends = load_registry()
    est = estate_id() if estate_local else ""
    if estate_local and not est:
        raise CostError(f"--estate needs this project's estate id: {_fwc('config set ' + ESTATE_KEY + ' <id>')} "
                        f"(or FW_{ESTATE_KEY}) (T-3773)")
    if estate_local:
        decl = estate_declaration()
        if decl["error"]:
            raise CostError(decl["error"])
        if decl["exists"] and decl["estate"] != est:
            raise CostError(f"{ESTATE_REL} declares estate {decl['estate']!r}, this project is {est!r} "
                            f"— fix one of them before adding (T-3773)")
    if any(b["id"] == bid for b in backends):
        raise CostError(f"backend {bid!r} already exists — use `fw review backend set`")
    if cost_class == "paid" and _is_agent() and not i_am_human:
        raise CostError("adding a PAID backend is an operator action (a class decision) — "
                        "refused under CLAUDECODE=1. An agent may add an internal backend; "
                        "the operator passes --i-am-human.")
    if approval_required is None:
        approval_required = cost_class == "paid"
    new = {"id": bid, "name": name, "harness_class": harness_class, "cost_class": cost_class,
           "approval_required": approval_required, "cost_estimate_method": method,
           "description": description}
    if est:
        new["estate"] = est
    if match:
        new["match"] = match
    errs = validate(backends + [new])
    if errs:
        raise CostError("refusing — the registry would be invalid:\n  " + "\n  ".join(errs))
    path = estate_path() if estate_local else policy_path()
    if estate_local and not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_ESTATE_HEADER + f"estate: {est}\nbackends:\n", encoding="utf-8")
    lines = [f"\n  - id: {bid}"]
    for k in ("name", "harness_class", "cost_class", "approval_required", "cost_estimate_method",
              "description") + (("estate",) if est else ()):
        lines.append(f"    {k}: {_yaml_scalar(new[k])}")
    if match:
        lines.append("    match:")
        lines += [f"      - {_yaml_scalar(p)}" for p in match]
    text = path.read_text(encoding="utf-8").rstrip("\n") + "\n" + "\n".join(lines) + "\n"
    path.write_text(text, encoding="utf-8")
    load_registry()  # re-validate what is on disk (shipped + estate)
    _log_registry_change("add", new, before=None, override=i_am_human)
    return new


_ESTATE_HEADER = """# This estate's own review backends (T-3773, operator ruling 2026-12-11, Option 1).
# Committed in THIS project and never vendored: `fw vendor` / `fw upgrade` copy nothing under
# .context/, so a framework installed in another estate does not receive these entries.
# Merged after policy/review-backends.yaml by lib/review_cost.py load_registry (the shipped
# file keeps the generic entries and the openrouter pin). Every entry carries `estate:`; a
# backend bound to another estate is refused at use. Field rules: the shipped file's header.
# To add one, use the `review backend add` verb with its --estate flag (see its --help).
"""


def set_backend(*, bid: str, cost_class: str | None, approval_required: bool | None,
                i_am_human: bool) -> dict:
    backends = load_registry()
    cur = next((b for b in backends if b["id"] == bid), None)
    if cur is None:
        raise CostError(f"unknown backend id: {bid!r}")
    if cost_class is None and approval_required is None:
        raise CostError("nothing to change: pass --class and/or --approval-required")
    if bid in PINNED_PAID and (cost_class not in (None, "paid") or approval_required is False):
        raise CostError(f"{bid} is pinned paid + approval_required (operator ruling "
                        f"2026-09-30) and cannot be reclassified — not even with --i-am-human")
    if _is_agent() and not i_am_human:
        raise CostError("changing a backend's class or approval_required is an operator action "
                        "— refused under CLAUDECODE=1. The operator passes --i-am-human.")
    after = dict(cur)
    if cost_class is not None:
        after["cost_class"] = cost_class
    if approval_required is not None:
        after["approval_required"] = approval_required
    errs = validate([after if b["id"] == bid else b for b in backends])
    if errs:
        raise CostError("refusing — the registry would be invalid:\n  " + "\n  ".join(errs))
    path = backend_file(bid)
    out, inside = [], False
    for line in path.read_text(encoding="utf-8").splitlines(keepends=True):
        m = re.match(r"^  - id:\s*(\S+)", line)
        if m:
            inside = m.group(1).strip("\"'") == bid
        elif inside and re.match(r"^    cost_class:", line):
            line = f"    cost_class: {after['cost_class']}\n"
        elif inside and re.match(r"^    approval_required:", line):
            line = f"    approval_required: {_yaml_scalar(after['approval_required'])}\n"
        out.append(line)
    path.write_text("".join(out), encoding="utf-8")
    reread = next(b for b in load_registry() if b["id"] == bid)
    if (reread["cost_class"], reread["approval_required"]) != (after["cost_class"], after["approval_required"]):
        raise CostError(f"registry edit for {bid} did not take — check the block's layout in {path}")
    _log_registry_change("set", after, override=i_am_human,
                         before={"cost_class": cur["cost_class"], "approval_required": cur["approval_required"]})
    return after


# ── proposals ────────────────────────────────────────────────────────────────

def proposals() -> dict[str, dict]:
    """id -> merged proposal ({... , status: pending|approved})."""
    out: dict[str, dict] = {}
    for r in read_jsonl(ledger("proposals.jsonl"))[0]:
        pid, ev = r.get("id"), r.get("event")
        if ev == "proposed" and pid:
            out[pid] = {**r, "status": "pending"}
        elif ev == "approved" and pid in out and out[pid]["status"] == "pending":
            out[pid].update(status="approved", approved_ts=r.get("ts"), approved_by=r.get("by"),
                            approval_reason=r.get("reason"))
        elif ev == "withdrawn" and pid in out and out[pid]["status"] == "pending":
            # T-5549: the need went away (its criterion closed) before anyone approved it.
            out[pid].update(status="withdrawn", withdrawn_ts=r.get("ts"),
                            withdrawn_reason=r.get("reason"))
    return out


def _consumed() -> set[str]:
    return {r["proposal_id"] for r in read_jsonl(ledger("reviews.jsonl"))[0] if r.get("proposal_id")}


def open_approval(task: str, backend: str) -> dict | None:
    """An approved, not-yet-used proposal for this task and backend. Approval is per request:
    logging a cost record against a proposal consumes it."""
    used = _consumed()
    for p in proposals().values():
        if (p["status"] == "approved" and p.get("task") == task and p.get("backend") == backend
                and p["id"] not in used):
            return p
    return None


def propose(*, task: str, backend: str, why: str, est_cost: float | None, est_tokens: int | None) -> dict:
    b = get_backend(backend)
    if not b["approval_required"]:
        raise CostError(f"{backend} is {b['cost_class']} with no approval requirement — "
                        f"just log it: fw review cost log --task {task} --backend {backend} ...")
    if not why.strip():
        raise CostError("--why is required: state the value or risk that justifies the spend")
    rec = {"event": "proposed", "id": f"RP-{secrets.token_hex(4)}", "ts": _now(), "task": task,
           "backend": backend, "class": b["cost_class"], "why": why,
           "estimate_cost": est_cost, "estimate_tokens": est_tokens}
    _append(ledger("proposals.jsonl"), rec)
    return rec


def withdraw(*, pid: str, reason: str) -> dict:
    """T-5549: withdraw a PENDING proposal whose need has gone (its criterion closed). Not an
    approval decision, so not operator-only: it removes a request, it never grants spend. An
    approved proposal is the operator's and is never withdrawn here."""
    p = proposals().get(pid)
    if p is None:
        raise CostError(f"no proposal {pid!r}")
    if p["status"] != "pending":
        raise CostError(f"{pid} is {p['status']}, not pending — only a pending proposal is withdrawn")
    if not reason.strip():
        raise CostError("a withdrawal needs a reason")
    rec = {"event": "withdrawn", "id": pid, "ts": _now(), "reason": reason}
    _append(ledger("proposals.jsonl"), rec)
    return rec


def approve(*, pid: str, i_am_human: bool, reason: str) -> dict:
    if _is_agent() and not i_am_human:
        raise CostError("approving a paid proposal is an operator action — refused under "
                        "CLAUDECODE=1. Hand it to the operator (Watchtower /approvals or "
                        "their own terminal with --i-am-human).")
    p = proposals().get(pid)
    if p is None:
        raise CostError(f"no proposal {pid!r}")
    if p["status"] == "approved":
        raise CostError(f"{pid} is already approved")
    if p["status"] == "withdrawn":
        raise CostError(f"{pid} was withdrawn ({p.get('withdrawn_reason', '')}); nothing to approve")
    rec = {"event": "approved", "id": pid, "ts": _now(), "reason": reason,
           "by": ("human-override" if i_am_human else "agent") if _is_agent() else "human"}
    _append(ledger("proposals.jsonl"), rec)
    try:  # T-5222: one notice to the project's agent; never changes the approval
        from lib import agent_notice
        agent_notice.notify_paid_review_approved(pid, p.get("task", ""), root=_roots()[0])
    except Exception:  # noqa: BLE001
        pass
    return rec


# ── cost records ─────────────────────────────────────────────────────────────

def log_cost(*, task: str, backend: str, purpose: str, tokens: int | None, cost: float | None,
             proposal_id: str | None, evidence: str | None) -> dict:
    if not re.match(r"^T-\d+$", task):
        raise CostError(f"--task must be a task id (T-NNN), got {task!r}")
    if not purpose.strip():
        raise CostError("--purpose is required")
    b = get_backend(backend)
    with _ledger_lock():  # T-3766: check-then-append is atomic, so one approval is one use
        return _log_cost_locked(b, task=task, backend=backend, purpose=purpose, tokens=tokens,
                                cost=cost, proposal_id=proposal_id, evidence=evidence)


class _ledger_lock:
    """The lock on a cost ledger, named by the file it resolves to, so every path to one ledger
    takes one lock. T-5879: in the gitignored locks directory; beside the ledger it stayed untracked
    forever. A checkout that still has that older lock file gets both, in this order, so a process
    running the older code is excluded too; it is never created here."""

    def __init__(self, path: Path | None = None):
        self.path = path

    def __enter__(self):
        import fcntl
        led = Path(self.path or ledger("reviews.jsonl")).resolve()
        lock, old = led.parent.parent / "locks" / "review-costs.lock", led.parent / ".reviews.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        self.held = []
        try:
            for p in [lock] + ([old] if old.is_file() else []):
                self.held.append(p.open("a"))
                fcntl.flock(self.held[-1], fcntl.LOCK_EX)
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *exc):
        for fh in reversed(self.held):
            fh.close()  # releases the flock


def append_lock(path: Path):
    """T-5879: the lock `log_cost` appends to the cost ledger `path` under, for the judge's
    end-of-run commit, so that commit never reads a row half-written."""
    return _ledger_lock(path)


def _log_cost_locked(b: dict, *, task: str, backend: str, purpose: str, tokens: int | None,
                     cost: float | None, proposal_id: str | None, evidence: str | None) -> dict:
    if b["approval_required"]:
        p = proposals().get(proposal_id or "")
        if not proposal_id or p is None:
            raise CostError(f"{backend} needs an approved proposal: "
                            f"fw review propose --task {task} --backend {backend} --why '...'"
                            f", then log with --proposal-id")
        if p["status"] != "approved" or p.get("task") != task or p.get("backend") != backend:
            raise CostError(f"{proposal_id} is not an approved proposal for {task} on {backend}")
        if proposal_id in _consumed():
            raise CostError(f"{proposal_id} was already used — approval is per request")
    metered = tokens is not None or cost is not None
    rec = {"ts": _now(), "task": task, "backend": backend, "class": b["cost_class"],
           "purpose": purpose, "tokens": tokens, "cost_amount": cost,
           "metering": "metered" if metered else (UNMETERED_SUB if b["harness_class"] == "subscription" else "unmetered"),
           "proposal_id": proposal_id, "evidence": evidence,
           "subscription": _subscription_for(b)}
    _append(ledger("reviews.jsonl"), rec)
    _quota_append(rec, b)
    return rec


def _quota_append(rec: dict, b: dict) -> None:
    """T-5202 (T-5190 S3): one row in the machine-wide quota ledger for this cost row — ids and
    the reported token count only. Never raises; a failure warns once and the row stands."""
    try:
        here = str(Path(__file__).resolve().parent)
        if here not in sys.path:
            sys.path.insert(0, here)
        import quota_ledger  # noqa: E402  (sibling module)
        tokens = rec.get("tokens")
        quota_ledger.append(quota_ledger.make_row(
            event="review", project=_roots()[0], task=rec.get("task"),
            review_id=quota_ledger.review_id_for(rec), worker_kind=b.get("worker_kind"),
            subscription=rec.get("subscription"),
            tokens={"total": tokens} if isinstance(tokens, int) else None, ts=rec.get("ts")))
    except Exception as e:  # noqa: BLE001 - e.g. an old vendored copy without the module
        print(f"WARNING: quota ledger not written ({type(e).__name__})", file=sys.stderr)


def _subscription_for(b: dict) -> str:
    """T-5201 (T-5190 S2): the subscription a review row's load ran on — resolved from the
    backend's worker kind on this host, as `fw termlink dispatch` resolves a dispatch's. A
    backend with no worker kind is "unassigned"; an unreadable registry is "unknown" with one
    stderr warning and never blocks the row. Rows written before T-5201 carry no field."""
    kind = b.get("worker_kind")
    if not kind:
        return "unassigned"
    try:
        here = str(Path(__file__).resolve().parent)
        if here not in sys.path:
            sys.path.insert(0, here)
        import subscriptions  # noqa: E402  (sibling module)
    except Exception:  # noqa: BLE001 - e.g. the module is absent in an old vendored copy
        print('WARNING: subscription registry unreadable — recorded as "unknown"', file=sys.stderr)
        return "unknown"
    sid, warn = subscriptions.record_id(kind)
    if warn:
        print(warn, file=sys.stderr)
    return sid


def _week(ts: str) -> str:
    try:
        d = _dt.datetime.strptime(ts[:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return "unknown"
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def weekly(recs: list[dict], weeks: int | None = None) -> list[tuple[str, str, str, int, int, float]]:
    """(week, backend, class, records, metered, cost_sum), newest week first."""
    agg: dict[tuple[str, str, str], list] = {}
    for r in recs:
        k = (_week(r.get("ts", "")), str(r.get("backend")), str(r.get("class")))
        a = agg.setdefault(k, [0, 0, 0.0])
        a[0] += 1
        if r.get("metering") == "metered" or r.get("cost_amount") is not None or r.get("tokens") is not None:
            a[1] += 1
        try:
            a[2] += float(r.get("cost_amount") or 0)
        except (TypeError, ValueError):
            pass
    keep = sorted({k[0] for k in agg}, reverse=True)[:weeks] if weeks else None
    rows = [(k[0], k[1], k[2], v[0], v[1], v[2]) for k, v in agg.items() if keep is None or k[0] in keep]
    return sorted(rows, key=lambda r: (-int(r[0].replace("-W", "")) if r[0] != "unknown" else 0, r[1]))


def unapproved_paid(recs: list[dict]) -> list[dict]:
    """Paid-class cost records with no approved proposal for the same task and backend."""
    props = proposals()
    bad = []
    for r in recs:
        if r.get("class") != "paid":
            continue
        p = props.get(r.get("proposal_id") or "")
        if not p or p["status"] != "approved" or p.get("task") != r.get("task") or p.get("backend") != r.get("backend"):
            bad.append(r)
    return bad


#: T-5981: the committed review ledgers that name backends, and how a row names them.
_BACKEND_LEDGERS = (
    (Path(".context") / "costs" / "reviews.jsonl", lambda r: [r.get("backend")]),
    (Path(".context") / "reviews" / "review-runs.jsonl",
     lambda r: list(r["seat_kinds"]) if isinstance(r.get("seat_kinds"), dict) else []),
    (Path(".context") / "reviews" / "review-dispatches.jsonl", lambda r: [r.get("seat")]),
)


def dropped_backends() -> list[str]:
    """Backend ids this project's review ledgers name that are in neither the shipped registry
    nor the estate file (T-5981: T-3773 moved an estate's own out of the shipped file, so a
    consumer that used them lost them on upgrade). Unparseable rows and values that are not a
    backend id are skipped. [] when the registry cannot be read: that is reported elsewhere."""
    try:
        known = {b["id"] for b in load_registry()}
    except (CostError, OSError):
        return []
    used: set[str] = set()
    for rel, ids in _BACKEND_LEDGERS:
        try:
            recs, _ = read_jsonl(_roots()[0] / rel)
        except OSError:
            continue
        for r in recs:
            used.update(i for i in ids(r) if isinstance(i, str) and ID_RE.match(i))
    return sorted(used - known)


def dropped_warning() -> str:
    """'' or the one-line warning naming the dropped backends and how to declare them (T-5981).
    Advice only: nothing here writes ESTATE or the estate file."""
    gone = dropped_backends()
    if not gone:
        return ""
    first = "" if estate_id() else f"set this project's estate ({_fwc('config set ' + ESTATE_KEY + ' <id>')}), then "
    return (f"Review backends: this project's review ledgers name backend(s) its registry no longer has: "
            f"{', '.join(gone)} — reviews cannot use them and may fall back to paid seats. An estate's own "
            f"backends are not shipped (T-3773). To declare them, {first}either commit their entries to "
            f"{ESTATE_REL}, or run {_fwc('review backend add --estate --id X --name ... --class internal')} "
            f"for each; to serve as a judge seat an entry also needs `worker_kind` and `vendor`, "
            f"which `add` does not write")


def estate_status() -> tuple[str, str]:
    """(level, line) for fw doctor / fw audit: the local estate declaration (T-3773), and any
    backend the project's ledgers name that its registry no longer has (T-5981)."""
    lvl, msg = _declaration_status()
    gone = dropped_warning()
    if not gone:
        return lvl, msg
    return "WARN", gone if lvl == "PASS" else f"{msg}. {gone}"


def _declaration_status() -> tuple[str, str]:
    """(level, line) for fw doctor / fw audit (T-3773): whether this estate's review backends are
    declared locally — file path, entry count, estate id."""
    est, d = estate_id(), estate_declaration()
    rel = str(ESTATE_REL)
    if d["error"]:
        return "WARN", f"Estate review backends: {rel} is invalid — {d['error'].splitlines()[0]}"
    if not est:
        if d["exists"]:
            return "WARN", (f"Estate review backends: {rel} declares {d['count']} for estate {d['estate']!r} "
                            f"but this project's estate is unset — they are refused at use until "
                            f"{_fwc('config set ' + ESTATE_KEY + ' ' + d['estate'])}")
        return "PASS", ("Estate review backends: none declared (ESTATE unset) — only the shipped generic "
                      "backends are available here")
    if not d["exists"] or d["count"] == 0:
        return "WARN", (f"Estate review backends: estate {est!r} is set but {rel} "
                        f"{'is missing' if not d['exists'] else 'declares no backend'} — add them with "
                        f"{_fwc('review backend add --estate --id X --name ... --class internal')}")
    if d["estate"] != est:
        return "WARN", (f"Estate review backends: {rel} is bound to estate {d['estate']!r} but this "
                        f"project's estate is {est!r} — its {d['count']} backend(s) are refused at use")
    return "PASS", (f"Estate review backends declared locally: {rel}, {d['count']} entr"
                  f"{'y' if d['count'] == 1 else 'ies'} ({', '.join(map(str, d['ids']))}), estate {est}")


def audit_lines(weeks: int = 4) -> list[tuple[str, str]]:
    """(level, message) for `fw audit`. Levels: PASS WARN FAIL INFO."""
    out: list[tuple[str, str]] = []
    try:
        regs = load_registry()
        out.append(("PASS", f"Review-backend registry valid ({', '.join(p.name if p == policy_path() else str(ESTATE_REL) for p in registry_files())})"))
        nocred = [b["id"] for b in regs if not b.get("credential")]
        if nocred:  # T-3766: a backend with no credential location sends agents to ask the operator
            out.append(("WARN", f"Review backend(s) with no `credential:` block: {', '.join(nocred)} "
                                f"— record where the credential lives (fw review credential)"))
    except CostError as e:
        out.append(("FAIL", str(e).splitlines()[0] + " — " + "; ".join(l.strip() for l in str(e).splitlines()[1:3])))
    out.append(estate_status())
    recs, bad = read_jsonl(ledger("reviews.jsonl"))
    if bad:
        out.append(("WARN", f"Review cost ledger: {len(bad)} unparseable line(s) (first at line {bad[0]}) in .context/costs/reviews.jsonl"))
    if not recs:
        out.append(("INFO", "Review cost ledger: no records yet (.context/costs/reviews.jsonl)"))
    for wk, be, cls, n, metered, total in weekly(recs, weeks):
        cost = f", cost {total:.2f}" if metered else ", unmetered"
        out.append(("INFO", f"Review cost {wk}: {be} ({cls}) — {n} record(s){cost}"))
    for r in unapproved_paid(recs):
        out.append(("WARN", f"Paid review with no approved proposal: {r.get('task')} on {r.get('backend')} at {r.get('ts')} (proposal_id={r.get('proposal_id')})"))
    if recs and not unapproved_paid(recs):
        n_paid = sum(1 for r in recs if r.get("class") == "paid")
        out.append(("PASS", f"Review cost ledger: {len(recs)} record(s), {n_paid} paid — each with an approved proposal"))
    return out


# ── hook support ─────────────────────────────────────────────────────────────

# T-5446: the DEFAULT (no `match:`) detects an INVOCATION, not a mention. It used to be the
# id as a whole word anywhere in the text, so once a backend was approval-required every
# `ls` of its dispatch dir and every sidecar message naming it was refused. Now a command
# word — first word of a pipeline segment, after env assignments and wrappers — must be the
# backend's id, its binary's basename or its binary path, or a `--worker-kind <kind>` launch
# argument must name it. Quoted words are one token, so a message body is never a command.
# Unparseable text (unbalanced quotes) falls back to the old whole-word match: fail closed.
_SEG_BREAK = {";", "&&", "||", "|", "|&", "&", "(", ")", "$(", "\n", "{", "}", "!"}
_WRAPPERS = {  # wrapper -> options that consume the next word
    "sudo": {"-u", "-g", "-h", "-p", "-C", "-D", "-r", "-t", "-U", "-T", "--user", "--group",
             "--host", "--prompt", "--chdir", "--role", "--type", "--other-user", "--command-timeout"},
    "doas": {"-u", "-C"}, "runuser": {"-u", "-g", "-G", "--user", "--group"},
    "env": {"-u", "-C", "-S", "--unset", "--chdir", "--split-string"},
    "nohup": set(), "exec": {"-a"}, "command": set(), "builtin": set(), "time": {"-f", "-o"},
    "nice": {"-n", "--adjustment"}, "ionice": {"-c", "-n", "-p"}, "setsid": set(),
    "stdbuf": {"-i", "-o", "-e"}, "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "chrt": set(), "taskset": set(), "xargs": {"-I", "-n", "-P", "-d", "-L", "-s", "-a", "-E", "-i"},
    "flock": {"-w", "-E", "--timeout", "--conflict-exit-code"}, "unbuffer": set(), "script": {"-c"},
}
_STRING_RUNNERS = {"bash", "sh", "zsh", "dash", "ksh", "su", "eval"}
_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def _takes_arg(opt: str, takes: set) -> bool:
    """Does this option word consume the next word? (`-u`, or a cluster ending in it: `-nu`)."""
    if opt in takes:
        return True
    return (not opt.startswith("--") and "=" not in opt and len(opt) > 2
            and ("-" + opt[-1]) in takes)


def _tokens(command: str) -> list[str] | None:
    import shlex
    try:
        lx = shlex.shlex(command.replace("`", " ; ").replace("$(", " $( ").replace("\n", " ; "), posix=True,
                         punctuation_chars=";&|()<>")
        lx.whitespace_split = True
        lx.commenters = ""
        return list(lx)
    except ValueError:
        return None


def _command_words(command: str, depth: int = 0) -> tuple[list[str], list[str]] | None:
    """(command words, words following a --worker-kind flag) for a shell command string."""
    toks = _tokens(command)
    if toks is None:
        return None
    words, kinds = [], []
    for i, t in enumerate(toks):
        if t.startswith("--worker-kind="):
            kinds.append(t.split("=", 1)[1])
        elif t == "--worker-kind" and i + 1 < len(toks):
            kinds.append(toks[i + 1])
    start = True
    i = 0
    while i < len(toks):
        t = toks[i]
        if t in _SEG_BREAK or set(t) <= set(";&|()"):
            start = True
            i += 1
            continue
        if not start:
            i += 1
            continue
        if _ASSIGN_RE.match(t):
            i += 1
            continue
        base = t.rsplit("/", 1)[-1]
        if base in _WRAPPERS:
            takes = _WRAPPERS[base]
            i += 1
            if base == "timeout":  # options, then DURATION, then the command
                while i < len(toks) and toks[i].startswith("-"):
                    i += 2 if _takes_arg(toks[i], takes) else 1
                i += 1
                continue
            while i < len(toks) and (toks[i].startswith("-") or (base == "env" and _ASSIGN_RE.match(toks[i]))):
                if toks[i] == "--":
                    i += 1
                    break
                if base == "script" and toks[i] == "-c" and i + 1 < len(toks) and depth < 4:
                    sub = _command_words(toks[i + 1], depth + 1)
                    if sub is None:
                        return None
                    words += sub[0]; kinds += sub[1]
                i += 2 if _takes_arg(toks[i], takes) else 1
            continue
        words.append(t)
        start = False
        if base in _STRING_RUNNERS and depth < 4:
            j = i + 1
            if base == "eval":
                sub = _command_words(" ".join(toks[j:]), depth + 1)
                if sub is None:
                    return None
                words += sub[0]; kinds += sub[1]
            else:
                while j < len(toks) and toks[j] not in _SEG_BREAK:
                    if toks[j] == "-c" or (toks[j].startswith("-") and "c" in toks[j][1:] and not toks[j].startswith("--")):
                        if j + 1 < len(toks):
                            sub = _command_words(toks[j + 1], depth + 1)
                            if sub is None:
                                return None
                            words += sub[0]; kinds += sub[1]
                        break
                    j += 1
        i += 1
    return words, kinds


def default_invokes(b: dict, command: str, parsed=None) -> bool:
    """T-5446 default detector: does `command` INVOKE backend b (not merely mention it)?"""
    parsed = _command_words(command) if parsed is None else parsed
    if parsed is None:  # unparseable: fail closed to the pre-T-5446 whole-word match
        names = [b["id"]] + ([b["binary"].rsplit("/", 1)[-1]] if b.get("binary") else [])
        return any(re.search(rf"\b{re.escape(n)}\b", command) for n in names)
    words, kinds = parsed
    names = {b["id"]}
    binary = b.get("binary")
    if binary:
        names.add(binary.rsplit("/", 1)[-1])
    if any(w == binary or w.rsplit("/", 1)[-1] in names for w in words):
        return True
    wk = {b["id"]} | ({b["worker_kind"]} if b.get("worker_kind") else set())
    return any(k in wk for k in kinds)


def match_backends(command: str) -> list[dict]:
    """Backends whose `match:` patterns hit a Bash command. With no `match:`, the default is
    an invocation of the backend (default_invokes, T-5446), not any mention of its id."""
    hits = []
    parsed = _command_words(command)
    for b in load_registry():
        pats = b.get("match")
        if pats:
            if any(re.search(p, command) for p in pats):  # case-sensitive; a pattern may opt in with (?i)
                hits.append(b)
        elif default_invokes(b, command, parsed):
            hits.append(b)
    return hits


def check_command(command: str, task: str | None) -> tuple[int, str]:
    """PreToolUse verdict: (0, reminder-or-'') to allow, (2, reason) to block."""
    try:
        hits = match_backends(command)
    except CostError as e:
        # A broken registry must not silently wave paid calls through; but it also must
        # not block every Bash call. Block only if the pinned names appear.
        if any(re.search(rf"\b{p}\b", command, re.I) for p in PINNED_PAID):
            return 2, f"Paid-backend guard: registry invalid, refusing a {PINNED_PAID} call.\n{e}"
        return 0, ""
    msgs = []
    for b in hits:
        if b["approval_required"]:
            if not task:
                return 2, (f"Paid backend {b['id']} ({b['cost_class']}) needs an approved proposal, "
                           f"and no task is focused. {_fwc('work-on T-XXX')}, then "
                           f"bin/fw review propose --task T-XXX --backend {b['id']} --why '...' --estimate-cost N")
            if not open_approval(task, b["id"]):
                return 2, (f"Paid backend {b['id']} needs an approved, unused proposal for {task}.\n"
                           "  " + _fwc("review propose --task " + str(task) + " --backend " + b['id'] + " --why 'value/risk' --estimate-cost N") + "\n"
                           f"  The operator approves it: {_fwc('review approve RP-XXXX')} (their terminal, or --i-am-human).\n"
                           f"  Propose when value or risk is high: cost is not a reason not to ask.")
            msgs.append(f"Paid backend {b['id']}: approved proposal on file — log it afterwards with "
                        f"bin/fw review cost log --task {task} --backend {b['id']} --purpose ... --proposal-id <id>")
        else:
            msgs.append(f"Internal backend {b['id']}: log the cost when done — "
                        f"bin/fw review cost log --task {task or 'T-XXX'} --backend {b['id']} --purpose ...")
    return 0, "\n".join(msgs)


# ── CLI ──────────────────────────────────────────────────────────────────────

def _bool(s: str) -> bool:
    if s.lower() in ("true", "yes", "1"):
        return True
    if s.lower() in ("false", "no", "0"):
        return False
    raise argparse.ArgumentTypeError("expected true or false")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["credential"]:  # T-3766: own parser (--exec takes a raw command tail)
        return _credential_mod().main(argv[1:])
    if argv[:1] == ["isolated-run"]:  # T-4437: external review seats, isolated by default
        return _isolation_mod().main(argv[1:])
    ap = argparse.ArgumentParser(prog="fw review", description="Review/dispatch cost (T-3583, T-3586)")
    sub = ap.add_subparsers(dest="cmd")

    c = sub.add_parser("cost", help="cost ledger").add_subparsers(dest="sub")
    lg = c.add_parser("log")
    lg.add_argument("--task", required=True); lg.add_argument("--backend", required=True)
    lg.add_argument("--purpose", required=True); lg.add_argument("--tokens", type=int)
    lg.add_argument("--cost", type=float); lg.add_argument("--proposal-id"); lg.add_argument("--evidence")
    rp = c.add_parser("report"); rp.add_argument("--weeks", type=int, default=4); rp.add_argument("--json", action="store_true")

    pr = sub.add_parser("propose")
    pr.add_argument("--task", required=True); pr.add_argument("--backend", required=True)
    pr.add_argument("--why", required=True); pr.add_argument("--estimate-cost", type=float)
    pr.add_argument("--estimate-tokens", type=int)

    apv = sub.add_parser("approve")
    apv.add_argument("proposal", nargs="?"); apv.add_argument("--proposal-id")
    apv.add_argument("--i-am-human", action="store_true"); apv.add_argument("--reason", default="")

    sub.add_parser("list-backends")
    sub.add_parser("list-proposals")

    bk = sub.add_parser("backend", help="registry edits").add_subparsers(dest="sub")
    ad = bk.add_parser("add")
    ad.add_argument("--id", required=True); ad.add_argument("--name", required=True)
    ad.add_argument("--class", dest="cls", choices=CLASSES, required=True)
    ad.add_argument("--harness-class", default="subscription")
    ad.add_argument("--approval-required", type=_bool)
    ad.add_argument("--cost-estimate-method", default="unmetered")
    ad.add_argument("--description", default="")
    ad.add_argument("--match", action="append", default=[])
    ad.add_argument("--i-am-human", action="store_true")
    ad.add_argument("--estate", action="store_true",
                    help=f"add to this estate's own non-vendored declaration ({ESTATE_REL}), bound to ESTATE (T-3773)")
    st = bk.add_parser("set")
    st.add_argument("--id", required=True); st.add_argument("--class", dest="cls", choices=CLASSES)
    st.add_argument("--approval-required", type=_bool); st.add_argument("--i-am-human", action="store_true")

    sub.add_parser("credential", help="resolve a backend's credential (T-3766): <backend> [--check] [--exec -- cmd...]")
    sub.add_parser("isolated-run", help="run external review seats outside the repo, tools off, one at a time (T-4437)")
    sub.add_parser("audit")
    sub.add_parser("estate-status", help="T-3773: are this estate's backends declared locally? (fw doctor)")
    sub.add_parser("estate-dropped", help="T-5981: warn when the review ledgers name backends the registry no longer has (fw upgrade)")
    ec = sub.add_parser("estate-check", help="T-3773: refuse a backend (or worker kind) bound to another estate")
    ec.add_argument("--id", default=""); ec.add_argument("--kind", default="")
    sub.add_parser("registry-shadow", help="T-4913: does a project registry shadow the framework's? (fw doctor)")
    hk = sub.add_parser("check-command"); hk.add_argument("--task", default="")

    a = ap.parse_args(argv)
    try:
        if a.cmd == "cost" and a.sub == "log":
            r = log_cost(task=a.task, backend=a.backend, purpose=a.purpose, tokens=a.tokens,
                         cost=a.cost, proposal_id=a.proposal_id, evidence=a.evidence)
            print(f"Logged: {r['task']} {r['backend']} ({r['class']}, {r['metering']}) — {r['purpose']}")
        elif a.cmd == "cost" and a.sub == "report":
            recs, _ = read_jsonl(ledger("reviews.jsonl"))
            rows = weekly(recs, a.weeks)
            if a.json:
                print(json.dumps([dict(zip(("week", "backend", "class", "records", "metered", "cost"), r)) for r in rows]))
            else:
                print(f"{'WEEK':<10} {'BACKEND':<14} {'CLASS':<9} {'RECORDS':>7} {'METERED':>7} {'COST':>9}")
                for r in rows:
                    print(f"{r[0]:<10} {r[1]:<14} {r[2]:<9} {r[3]:>7} {r[4]:>7} {r[5]:>9.2f}")
        elif a.cmd == "propose":
            r = propose(task=a.task, backend=a.backend, why=a.why, est_cost=a.estimate_cost, est_tokens=a.estimate_tokens)
            print(f"Proposal {r['id']} ({r['backend']}, {r['task']}) is pending operator approval.")
        elif a.cmd == "approve":
            pid = a.proposal_id or a.proposal
            if not pid:
                raise CostError("usage: fw review approve RP-XXXX [--i-am-human] [--reason ...]")
            approve(pid=pid, i_am_human=a.i_am_human, reason=a.reason)
            print(f"Approved {pid}.")
        elif a.cmd == "list-backends":
            print(f"{'ID':<14} {'CLASS':<9} {'APPROVAL':<9} {'HARNESS':<13} NAME")
            for b in load_registry():
                print(f"{b['id']:<14} {b['cost_class']:<9} {str(b['approval_required']).lower():<9} {b['harness_class']:<13} {b['name']}")
        elif a.cmd == "list-proposals":
            used = _consumed()
            for p in proposals().values():
                st_ = "used" if p["id"] in used else p["status"]
                print(f"{p['id']}  {st_:<8} {p['backend']:<12} {p['task']:<8} {p.get('why', '')}")
        elif a.cmd == "backend" and a.sub == "add":
            b = add_backend(bid=a.id, name=a.name, cost_class=a.cls, harness_class=a.harness_class,
                            approval_required=a.approval_required, method=a.cost_estimate_method,
                            description=a.description, match=a.match, i_am_human=a.i_am_human,
                            estate_local=a.estate)
            print(f"Added {b['id']} ({b['cost_class']}"
                  f"{', estate ' + b['estate'] + ' in ' + str(ESTATE_REL) if b.get('estate') else ''})"
                  f" — logged to .context/costs/registry-changes.jsonl")
        elif a.cmd == "backend" and a.sub == "set":
            b = set_backend(bid=a.id, cost_class=a.cls, approval_required=a.approval_required, i_am_human=a.i_am_human)
            print(f"Set {b['id']}: class={b['cost_class']} approval_required={str(b['approval_required']).lower()} — logged")
        elif a.cmd == "registry-shadow":
            r = registry_shadow()
            if r is None:
                print("OK\tno project registry shadows the framework's review registry")
                return 0
            print(f"SHADOW\tproject registry {r['loaded']} replaces the framework's {r['framework']}")
            if r["error"]:
                print(f"MISSING\t{r['error']}")
            if r["missing_isolation"]:
                print("MISSING\tisolation block (T-4437, review seats run unisolated): "
                      + ", ".join(r["missing_isolation"]))
            if r["missing_backends"]:
                print("MISSING\tbackends: " + ", ".join(r["missing_backends"]))
            for bid, keys in sorted(r["missing_keys"].items()):
                print(f"MISSING\t{bid}: {', '.join(keys)}")
            return 1
        elif a.cmd == "estate-status":
            lvl, msg = estate_status()
            print(f"{lvl}\t{msg}")
        elif a.cmd == "estate-dropped":
            msg = dropped_warning()
            if msg:
                print(msg)
        elif a.cmd == "estate-check":
            regs = load_registry()
            hits = [b for b in regs if (a.id and b["id"] == a.id) or (a.kind and b.get("worker_kind") == a.kind)]
            if a.id and not hits:
                raise CostError(f"unknown backend id: {a.id!r} — see `fw review list-backends`")
            for b in hits:
                check_estate(b)
        elif a.cmd == "audit":
            for lvl, msg in audit_lines():
                print(f"{lvl}\t{msg}")
        elif a.cmd == "check-command":
            rc, msg = check_command(sys.stdin.read(), a.task or None)
            if msg:
                print(msg, file=sys.stderr)
            return rc
        else:
            ap.print_help()
            return 1
    except CostError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
