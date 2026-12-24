#!/usr/bin/env python3
"""
T-1984: inception_decisions / unlocks_inception_decision frontmatter parser.

Two new optional frontmatter fields:

  inception_decisions: (list)           # on workflow_type: inception tasks
    Each entry: {id: <kebab-slug>, text: <one-liner>, ships_in: <referent>}
    ships_in accepts five shapes:
      1. path/to/file.ext              → file must exist at PROJECT_ROOT/<path>
      2. module.function               → symbol grepped in lib/ / agents/ / bin/
      3. tests/path/test.py::test_func → file exists + symbol in file
      4. T-XXX                         → task in .tasks/completed/
      5. deferred:T-YYYY               → task in .tasks/{active,completed}/

  unlocks_inception_decision: (list)    # on workflow_type: build tasks
    Each entry: "T-XXX:decision-id", or a bare "T-XXX" (T-5886)
    Validates: inception T-XXX exists AND has a decision with that id. A bare
    T-XXX is valid only when T-XXX is an inception with a recorded GO and no
    inception_decisions: entries (see bare_link_error).

Origin: T-1983 GO, T-1984 build — structural prevention for G-066.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml

# ── Regex helpers ─────────────────────────────────────────────────────────────

_FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---", re.DOTALL)
_TASK_ID_RE = re.compile(r"^T-\d+$")
_DEFERRED_RE = re.compile(r"^deferred:T-\d+$")
_UNLOCK_REF_RE = re.compile(r"^(T-\d+):([a-z0-9][a-z0-9-]*)$")
# The recorded-GO predicate: the field `fw inception decide` writes into
# ## Decision. Anchored on the field, so NO-GO / DEFER / SUPERSEDED cannot match
# and no prose is consulted (T-3099). agents/audit/audit.sh imports it (T-5886).
GO_DECISION_RE = re.compile(r"^\*\*Decision\*\*:[ \t]*GO\b", re.M)
_KEBAB_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


# ── Data types ─────────────────────────────────────────────────────────────────


@dataclass
class InceptionDecision:
    id: str
    text: str
    ships_in: str


@dataclass
class ParseResult:
    decisions: list[InceptionDecision] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return len(self.errors) == 0


# ── Shape detection ───────────────────────────────────────────────────────────


def detect_shape(ships_in: str) -> str:
    """
    Return the ships_in shape identifier:
      'test'     → path::test_func
      'task'     → T-XXX
      'deferred' → deferred:T-YYYY
      'file'     → path/to/file.ext
      'module'   → module.function
      'unknown'  → unrecognized
    """
    if "::" in ships_in:
        return "test"
    if _TASK_ID_RE.match(ships_in):
        return "task"
    if _DEFERRED_RE.match(ships_in):
        return "deferred"
    if "/" in ships_in:
        return "file"
    if "." in ships_in and ships_in[0].isalpha():
        return "module"
    return "unknown"


# ── Frontmatter extraction ────────────────────────────────────────────────────


def extract_frontmatter(content: str) -> Optional[dict]:
    """Parse YAML frontmatter from task file content. Returns dict or None."""
    m = _FRONTMATTER_RE.search(content)
    if not m:
        return None
    try:
        fm = yaml.safe_load(m.group(1))
        return fm if isinstance(fm, dict) else None
    except yaml.YAMLError:
        return None


# ── inception_decisions parser ────────────────────────────────────────────────


def parse_inception_decisions(content: str) -> ParseResult:
    """
    Parse and structurally validate inception_decisions: from task content
    (full file text including frontmatter).

    Validates:
      - Each entry has id (kebab-case), text, ships_in
      - id is unique within the task
      - ships_in matches one of the 5 accepted shapes

    Does NOT check reachability (that's check_ships_in_reachable).
    """
    fm = extract_frontmatter(content)
    if fm is None:
        return ParseResult()

    raw = fm.get("inception_decisions")
    if not raw:
        return ParseResult()

    if not isinstance(raw, list):
        return ParseResult(errors=["inception_decisions: must be a YAML list"])

    result = ParseResult()
    seen_ids: set[str] = set()

    for i, entry in enumerate(raw):
        if not isinstance(entry, dict):
            result.errors.append(f"inception_decisions[{i}]: must be a mapping (id/text/ships_in)")
            continue

        eid = str(entry.get("id") or "").strip()
        text = str(entry.get("text") or "").strip()
        ships_in = str(entry.get("ships_in") or "").strip()

        if not eid:
            result.errors.append(f"inception_decisions[{i}]: missing 'id' field")
            continue

        if not _KEBAB_RE.match(eid):
            result.errors.append(
                f"inception_decisions[{i}] id '{eid}': "
                "must be kebab-case (lowercase alphanumeric + hyphens, no leading hyphen)"
            )

        if eid in seen_ids:
            result.errors.append(f"inception_decisions: duplicate id '{eid}'")
        seen_ids.add(eid)

        if not text:
            result.errors.append(f"inception_decisions id '{eid}': missing 'text' field")

        if not ships_in:
            result.errors.append(f"inception_decisions id '{eid}': missing 'ships_in' field")
        else:
            shape = detect_shape(ships_in)
            if shape == "unknown":
                result.errors.append(
                    f"inception_decisions id '{eid}': ships_in '{ships_in}' does not match "
                    "any of the 5 accepted shapes: "
                    "file path, module.function, path::test_func, T-XXX, deferred:T-YYYY"
                )

        result.decisions.append(InceptionDecision(id=eid, text=text, ships_in=ships_in))

    return result


# ── unlocks_inception_decision parser ─────────────────────────────────────────


def parse_unlocks_field(content: str) -> tuple[list[str], list[str]]:
    """
    Parse unlocks_inception_decision: from task content.
    Returns (entries, errors).
    """
    fm = extract_frontmatter(content)
    if fm is None:
        return [], []

    raw = fm.get("unlocks_inception_decision")
    if not raw:
        return [], []

    if not isinstance(raw, list):
        return [], ["unlocks_inception_decision: must be a YAML list"]

    entries = []
    errors = []
    for item in raw:
        s = str(item).strip()
        if not (_UNLOCK_REF_RE.match(s) or _TASK_ID_RE.match(s)):
            errors.append(
                f"unlocks_inception_decision entry '{s}' must match T-XXX:decision-id "
                "(e.g. T-1983:my-decision), or be a bare T-XXX when that inception "
                "recorded GO and lists no inception_decisions:"
            )
        else:
            entries.append(s)

    return entries, errors


# ── Reachability checks ───────────────────────────────────────────────────────


def check_ships_in_reachable(
    ships_in: str, decision_id: str, project_root: Path
) -> Optional[str]:
    """
    Verify that the ships_in referent is reachable.
    Returns an error string, or None if the referent is reachable.
    """
    shape = detect_shape(ships_in)

    if shape == "file":
        path = project_root / ships_in
        if not path.exists():
            return (
                f"decision '{decision_id}': ships_in file path '{ships_in}' "
                f"does not exist at {path}"
            )
        return None

    if shape == "test":
        file_part, func_part = ships_in.split("::", 1)
        fpath = project_root / file_part
        if not fpath.exists():
            return (
                f"decision '{decision_id}': ships_in test file '{file_part}' "
                f"does not exist"
            )
        try:
            if func_part not in fpath.read_text():
                return (
                    f"decision '{decision_id}': ships_in test function '{func_part}' "
                    f"not found in {file_part}"
                )
        except OSError as e:
            return f"decision '{decision_id}': cannot read {file_part}: {e}"
        return None

    if shape == "module":
        # Grep for symbol in lib/, agents/, bin/ source files
        symbol = ships_in.rsplit(".", 1)[-1]
        search_dirs = [
            project_root / "lib",
            project_root / "agents",
            project_root / "bin",
        ]
        extensions = {".py", ".sh", ".rb", ".js", ".ts"}
        for search_dir in search_dirs:
            if not search_dir.is_dir():
                continue
            for fpath in sorted(search_dir.rglob("*")):
                if not fpath.is_file():
                    continue
                if fpath.suffix not in extensions and fpath.name not in {"fw"}:
                    continue
                try:
                    if symbol in fpath.read_text():
                        return None
                except (OSError, UnicodeDecodeError):
                    continue
        return (
            f"decision '{decision_id}': ships_in module.function '{ships_in}' — "
            f"symbol '{symbol}' not found in lib/, agents/, or bin/"
        )

    if shape == "task":
        task_id = ships_in
        completed_dir = project_root / ".tasks" / "completed"
        if not completed_dir.is_dir():
            return (
                f"decision '{decision_id}': ships_in task '{task_id}' — "
                f".tasks/completed/ not found"
            )
        if not list(completed_dir.glob(f"{task_id}-*.md")):
            return (
                f"decision '{decision_id}': ships_in task '{task_id}' is not in "
                f".tasks/completed/ (task must be work-completed before inception closes)"
            )
        return None

    if shape == "deferred":
        target_id = ships_in[len("deferred:"):]
        tasks_dir = project_root / ".tasks"
        for subdir in ("active", "completed"):
            sub = tasks_dir / subdir
            if sub.is_dir() and list(sub.glob(f"{target_id}-*.md")):
                return None
        return (
            f"decision '{decision_id}': deferred target '{target_id}' does not "
            f"exist in .tasks/{{active,completed}}/"
        )

    return f"decision '{decision_id}': ships_in '{ships_in}' has unrecognized shape"


def bare_link_error(task_id: str, content: str) -> Optional[str]:
    """
    T-5886: why a bare `T-XXX` unlocks entry may NOT point at this task, or None
    when it may. The one rule, shared by validate_unlocks_references (write-time
    hook, `fw task update --unlocks`) and the audit's GO-scope scan.
    """
    fm = extract_frontmatter(content)
    if fm is None:
        return f"{task_id} has no parsable YAML frontmatter, so it cannot be checked"
    wf = fm.get("workflow_type")
    if wf != "inception":
        return f"{task_id} is not an inception (workflow_type: {wf or 'unset'})"

    pr = parse_inception_decisions(content)
    if pr.decisions:
        refs = ", ".join(f"{task_id}:{d.id}" for d in pr.decisions)
        return (
            f"{task_id} lists inception_decisions:, so a bare link does not say "
            f"which one is built; use one of: {refs}"
        )
    if pr.errors:
        return f"{task_id} has a malformed inception_decisions: ({'; '.join(pr.errors)})"

    if not GO_DECISION_RE.search(content):
        return (
            f"{task_id} has no recorded GO (its ## Decision is NO-GO, DEFER or "
            f"undecided), so there is no approved scope to build"
        )
    return None


def validate_unlocks_references(
    entries: list[str], project_root: Path
) -> list[str]:
    """
    Validate each T-XXX:decision-id (or bare T-XXX, T-5886) reference in
    unlocks_inception_decision:.
    Returns a list of error strings (empty = all valid).
    """
    errors = []
    for ref in entries:
        m = _UNLOCK_REF_RE.match(ref)
        if m:
            task_id, decision_id = m.group(1), m.group(2)
        elif _TASK_ID_RE.match(ref):
            task_id, decision_id = ref, None
        else:
            errors.append(
                f"unlocks_inception_decision '{ref}': malformed (expected T-XXX:id, or a "
                "bare T-XXX for a GO inception without inception_decisions:)"
            )
            continue

        # Find inception task
        task_file = None
        for subdir in ("active", "completed"):
            sub = project_root / ".tasks" / subdir
            if sub.is_dir():
                matches = list(sub.glob(f"{task_id}-*.md"))
                if matches:
                    task_file = matches[0]
                    break
        if task_file is None:
            errors.append(
                f"unlocks_inception_decision '{ref}': inception task {task_id} not found "
                f"in .tasks/{{active,completed}}/"
            )
            continue

        try:
            content = task_file.read_text()
        except OSError as e:
            errors.append(f"unlocks_inception_decision '{ref}': cannot read {task_file}: {e}")
            continue

        if decision_id is None:
            why = bare_link_error(task_id, content)
            if why:
                errors.append(f"unlocks_inception_decision '{ref}': {why}")
            continue

        pr = parse_inception_decisions(content)
        known_ids = {d.id for d in pr.decisions}
        if decision_id not in known_ids:
            known_str = ", ".join(sorted(known_ids)) if known_ids else "(none)"
            errors.append(
                f"unlocks_inception_decision '{ref}': decision '{decision_id}' "
                f"not found in {task_id}'s inception_decisions: "
                f"(known: {known_str})"
            )

    return errors


# ── Block message formatter ───────────────────────────────────────────────────


def format_block_message(failures: list[str], task_id: str = "") -> str:
    """
    The one wording of the inception-scope-trace close-gate block message.

    update-task.sh check_inception_scope_trace prints exactly this (T-5512).
    Contract, pinned by tests (T-1984 Human AC#1): one paragraph -- no blank
    line -- and fewer than 8 lines however many decisions fail. Each failure
    string already names its decision id and the referent shape it tried
    (check_ships_in_reachable), so they all share one line.
    """
    items = [" ".join(str(f).split()) for f in failures if str(f).strip()]
    lines = [
        f"INCEPTION-SCOPE-TRACE gate (T-1984, G-066): inception {task_id or '(unknown)'} "
        f"cannot close; {len(items)} decision(s) have an unreachable ships_in: referent:",
        "; ".join(items) + ".",
        "Reachable means: a file path or path::test exists; a module.function symbol is "
        "defined in lib/, agents/ or bin/; a T-XXX task is in .tasks/completed/; a "
        "deferred:T-YYYY target is in .tasks/active/ or .tasks/completed/.",
        "To override (Tier-2 logged, both accepted): pass --skip-inception-scope-trace "
        "\"rationale\" when you call fw task update directly; set "
        "FW_SKIP_INCEPTION_SCOPE_TRACE=1 <command> when the close runs through git commit "
        "or another wrapper that would reject the flag.",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    # Quick smoke test
    sample = """---
id: T-9999
name: test
workflow_type: inception
inception_decisions:
  - id: my-decision
    text: "Do the thing"
    ships_in: lib/some_module.py
---
# body
"""
    result = parse_inception_decisions(sample)
    print("Decisions:", result.decisions)
    print("Errors:", result.errors)
    sys.exit(0 if result.ok else 1)
