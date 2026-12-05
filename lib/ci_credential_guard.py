#!/usr/bin/env python3
"""T-5583: no CI job defined in this repository may hold a GitHub write credential.

A CI definition that lives in the repository is changed by merging a change. If such a
definition can reach a credential with write rights to the GitHub repository, a merged
change can put that credential to work. This module checks the two CI surfaces in the
repository and reports every place where that could happen:

  .onedev-buildspec.yml       no step that pushes to another repository, no secret reference
  .github/workflows/*.y(a)ml  top-level `permissions:` present and read-only, no write grant
                              in any job, no secret other than GITHUB_TOKEN, no privileged
                              trigger (pull_request_target, workflow_run)

It fails closed: a file it cannot read or parse is a refusal (exit 2), never a pass.
There is no bypass. A job that genuinely needs a write credential is a change to this
rule, made in review, not a flag.

Usage:  python3 lib/ci_credential_guard.py [PROJECT_ROOT]
Exit:   0 nothing found; 1 violations; 2 a file could not be read (refused).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

BUILDSPEC = ".onedev-buildspec.yml"
WORKFLOW_DIR = ".github/workflows"

# OneDev step types that send this repository's content to another repository.
PUSH_STEP_TAGS = {"!PushRepository", "!PullRepository"}
# OneDev interpolation that reads a job secret or the job token.
ONEDEV_SECRET_RE = re.compile(r"@(secret:|job_token@)", re.IGNORECASE)
# A GitHub expression that reads a secret. GITHUB_TOKEN is bounded by `permissions:`,
# which this module checks separately, so it is the one secret allowed.
GH_SECRET_RE = re.compile(r"\bsecrets\s*(\.\s*([A-Za-z0-9_]+)|\[)", re.IGNORECASE)
PRIVILEGED_TRIGGERS = {"pull_request_target", "workflow_run"}
READ_ONLY_SCALARS = {"read-all", "{}"}

FIX_HINT = ("Fix the file so it parses (python3 -c \"import yaml; yaml.safe_load(open('<file>'))\"), "
            "then re-run: python3 lib/ci_credential_guard.py")


class Refusal(Exception):
    """The guard cannot decide about a file; it refuses rather than passing it."""


class _Tagged:
    def __init__(self, tag, value):
        self.tag = tag
        self.value = value


def _load(path: Path):
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover - environment
        raise Refusal(f"{path}: PyYAML is not installed, so the file cannot be checked "
                      f"(pip install pyyaml)") from exc

    class _Loader(yaml.SafeLoader):
        pass

    def _any_tag(loader, tag_suffix, node):
        if isinstance(node, yaml.MappingNode):
            value = loader.construct_mapping(node, deep=True)
        elif isinstance(node, yaml.SequenceNode):
            value = loader.construct_sequence(node, deep=True)
        else:
            value = loader.construct_scalar(node)
        return _Tagged("!" + tag_suffix, value)

    _Loader.add_multi_constructor("!", _any_tag)
    try:
        text = path.read_text(encoding="utf-8")
        return yaml.load(text, Loader=_Loader)  # noqa: S506 - SafeLoader subclass
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise Refusal(f"{path}: cannot be read or parsed ({type(exc).__name__}). {FIX_HINT}") from exc


def _walk(node, where="$"):
    """Yield (location, key, value) for every scalar and every tagged node."""
    if isinstance(node, _Tagged):
        yield where, None, node
        yield from _walk(node.value, where)
    elif isinstance(node, dict):
        for key, value in node.items():
            loc = f"{where}.{key}"
            yield loc, key, value
            yield from _walk(value, loc)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _walk(value, f"{where}[{i}]")


def check_buildspec(path: Path) -> list[str]:
    data = _load(path)
    if data is None:
        return []
    if not isinstance(data, dict):
        raise Refusal(f"{path}: top level is not a mapping, so it cannot be checked. {FIX_HINT}")
    found = []
    for loc, key, value in _walk(data):
        if isinstance(value, _Tagged) and value.tag in PUSH_STEP_TAGS:
            found.append(f"{path}:{loc}: step {value.tag} sends this repository to another one")
        if isinstance(key, str) and "secret" in key.lower() and value not in (None, "", [], {}):
            found.append(f"{path}:{loc}: references a job secret ({key})")
        if isinstance(value, str) and ONEDEV_SECRET_RE.search(value):
            found.append(f"{path}:{loc}: reads a job secret or the job token")
    return found


def _permission_writes(perms) -> list[str]:
    """Return why a permissions value grants write, or [] when it is read-only."""
    if perms is None:
        return []
    if isinstance(perms, str):
        return [] if perms.strip() in READ_ONLY_SCALARS else [f"permissions: {perms}"]
    if isinstance(perms, dict):
        bad = []
        for scope, level in perms.items():
            if str(level).strip().lower() not in ("read", "none"):
                bad.append(f"{scope}: {level}")
        return bad
    return [f"permissions has an unexpected form ({type(perms).__name__})"]


def check_workflow(path: Path) -> list[str]:
    data = _load(path)
    if not isinstance(data, dict):
        raise Refusal(f"{path}: top level is not a mapping, so it cannot be checked. {FIX_HINT}")
    found = []
    # PyYAML reads the bare key `on` as boolean True.
    triggers = data.get("on", data.get(True))
    if isinstance(triggers, str):
        names = {triggers}
    elif isinstance(triggers, list):
        names = {str(t) for t in triggers}
    elif isinstance(triggers, dict):
        names = {str(t) for t in triggers}
    else:
        raise Refusal(f"{path}: has no readable `on:` triggers, so it cannot be checked. {FIX_HINT}")
    for trig in sorted(names & PRIVILEGED_TRIGGERS):
        found.append(f"{path}: trigger `{trig}` runs with the base repository's write token")

    if "permissions" not in data:
        found.append(f"{path}: no top-level `permissions:`; the token then gets the repository "
                     f"default, which may be write (add `permissions: {{contents: read}}`)")
    for why in _permission_writes(data.get("permissions")):
        found.append(f"{path}: top-level {why} grants write")
    jobs = data.get("jobs") or {}
    if not isinstance(jobs, dict):
        raise Refusal(f"{path}: `jobs:` is not a mapping, so it cannot be checked. {FIX_HINT}")
    for name, job in jobs.items():
        if isinstance(job, dict):
            for why in _permission_writes(job.get("permissions")):
                found.append(f"{path}: job `{name}` {why} grants write")
            if job.get("secrets") is not None:
                found.append(f"{path}: job `{name}` passes secrets to a called workflow")

    text = path.read_text(encoding="utf-8")
    for lineno, line in enumerate(text.splitlines(), 1):
        for m in GH_SECRET_RE.finditer(line):
            if m.group(2) and m.group(2).upper() == "GITHUB_TOKEN":
                continue
            found.append(f"{path}:{lineno}: reads a secret ({line.strip()[:80]})")
    return found


def check(root: Path) -> list[str]:
    root = Path(root)
    found = []
    spec = root / BUILDSPEC
    if spec.exists():
        found += check_buildspec(spec)
    wdir = root / WORKFLOW_DIR
    if wdir.is_dir():
        for wf in sorted(list(wdir.glob("*.yml")) + list(wdir.glob("*.yaml"))):
            found += check_workflow(wf)
    return found


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path.cwd()
    try:
        found = check(root)
    except Refusal as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    if found:
        print("CI holds or can reach a GitHub write credential (T-5583):", file=sys.stderr)
        for line in found:
            print(f"  - {line}", file=sys.stderr)
        print("A merged change can edit these files, so none of them may hold a write "
              "credential. Remove the step, secret or write grant; a job that genuinely "
              "needs one is a change to lib/ci_credential_guard.py, made in review.",
              file=sys.stderr)
        return 1
    print("OK: no CI definition holds a GitHub write credential")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
