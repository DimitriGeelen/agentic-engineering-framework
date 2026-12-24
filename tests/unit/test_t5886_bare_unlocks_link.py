"""T-5886: a bare `T-XXX` in unlocks_inception_decision:.

A build can name a GO inception that lists no inception_decisions: (they predate
the field, and a closed task cannot gain it). One rule, bare_link_error, is read
by the validator, the write-time hook, `--unlocks` and the audit's GO-scope scan.
The audit scan runs as SHIPPED: extracted from audit.sh, not reimplemented (T-3099).
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.inception_decisions import (  # noqa: E402
    parse_unlocks_field,
    validate_unlocks_references,
)

GO, NOGO, DEFER = "GO", "NO-GO", "DEFER"

# id -> (dir, workflow_type, decision, extra frontmatter)
CORPUS = {
    "T-9001": ("completed", "inception", GO, ""),
    "T-9002": ("completed", "inception", GO,
               "inception_decisions:\n"
               "  - {id: slice-a, text: a, ships_in: lib/a.py}\n"
               "  - {id: slice-b, text: b, ships_in: lib/b.py}\n"),
    "T-9003": ("completed", "inception", NOGO, ""),
    "T-9004": ("completed", "inception", DEFER, ""),
    "T-9005": ("active", "inception", None, ""),
    "T-9006": ("completed", "build", GO, ""),
    "T-9007": ("completed", "inception", GO, "inception_decisions: oops\n"),
    "T-9008": ("completed", "inception", GO, "inception_decisions: []\n"),
}


def _task(root, tid, where, wf, decision=None, extra=""):
    d = root / ".tasks" / where
    d.mkdir(parents=True, exist_ok=True)
    body = f"\n## Decision\n\n**Decision**: {decision}\n" if decision else ""
    p = d / f"{tid}-fixture.md"
    p.write_text(f"---\nid: {tid}\nname: fixture\nworkflow_type: {wf}\n"
                 f"related_tasks: []\ncreated: 2026-01-01T00:00:00Z\n{extra}---\n{body}")
    return p


@pytest.fixture
def project(tmp_path):
    for tid, (where, wf, dec, extra) in CORPUS.items():
        _task(tmp_path, tid, where, wf, dec, extra)
    (tmp_path / ".tasks" / "active").mkdir(exist_ok=True)
    (tmp_path / ".context" / "working").mkdir(parents=True)
    (tmp_path / ".context" / "audits").mkdir(parents=True)
    return tmp_path


# ── parse ────────────────────────────────────────────────────────────────────


def _parse(value):
    return parse_unlocks_field(f"---\nid: T-1\nunlocks_inception_decision: {value}\n---\n")


def test_parse_accepts_bare_and_id_forms():
    assert _parse("[T-153, T-1983:my-decision]") == (["T-153", "T-1983:my-decision"], [])


@pytest.mark.parametrize("bad", ["T-", "T-12x", "153", "'T-12:'", "'T-12:Bad_Id'", "t-12"])
def test_parse_still_refuses_malformed(bad):
    entries, errors = _parse(f"[{bad}]")
    assert entries == [] and len(errors) == 1
    assert "T-XXX:decision-id" in errors[0]


# ── validate ─────────────────────────────────────────────────────────────────

REFUSED = [
    ("T-9002", ["T-9002:slice-a", "T-9002:slice-b"]),   # lists decisions: names them
    ("T-9003", ["no recorded GO"]),
    ("T-9004", ["no recorded GO"]),
    ("T-9005", ["no recorded GO"]),
    ("T-9006", ["not an inception", "build"]),
    ("T-9007", ["malformed inception_decisions"]),
    ("T-9999", ["not found"]),
]


@pytest.mark.parametrize("ref", ["T-9001", "T-9008"])
def test_bare_link_to_decisionless_go_inception_is_valid(project, ref):
    assert validate_unlocks_references([ref], project) == []


@pytest.mark.parametrize("ref,needles", REFUSED)
def test_bare_link_refused(project, ref, needles):
    errors = validate_unlocks_references([ref], project)
    assert len(errors) == 1
    for n in needles:
        assert n in errors[0]


def test_unparsable_frontmatter_refused(project):
    (project / ".tasks/completed/T-9010-x.md").write_text(
        "---\nname: a: b: [\nworkflow_type: inception\n---\n**Decision**: GO\n")
    assert "frontmatter" in validate_unlocks_references(["T-9010"], project)[0]


def test_id_form_unchanged(project):
    assert validate_unlocks_references(["T-9002:slice-a"], project) == []
    assert "slice-a, slice-b" in validate_unlocks_references(["T-9002:nope"], project)[0]
    assert "(none)" in validate_unlocks_references(["T-9001:nope"], project)[0]
    assert "not found" in validate_unlocks_references(["T-9999:x"], project)[0]
    assert "malformed" in validate_unlocks_references(["junk"], project)[0]


# ── write-time hook ──────────────────────────────────────────────────────────


def _hook(project, ref):
    content = f"---\nid: T-9100\nworkflow_type: build\nunlocks_inception_decision: [{ref}]\n---\n"
    payload = {"tool_name": "Write", "tool_input": {
        "file_path": str(project / ".tasks/active/T-9100-build.md"), "content": content}}
    env = {**os.environ, "PROJECT_ROOT": str(project), "CLAUDECODE": "1"}
    env.pop("FW_ALLOW_INCEPTION_DECISIONS_DRIFT", None)
    return subprocess.run(["bash", str(ROOT / "agents/context/check-inception-decisions.sh")],
                          input=json.dumps(payload), capture_output=True, text=True, env=env)


def test_hook_allows_valid_bare_link(project):
    r = _hook(project, "T-9001")
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("ref,needles", REFUSED)
def test_hook_blocks_invalid_bare_link(project, ref, needles):
    r = _hook(project, ref)
    assert r.returncode == 2
    for n in needles:
        assert n in r.stderr


def test_hook_message_points_at_a_guide_section_that_exists(project):
    r = _hook(project, "T-9002")
    assert '050-Inceptions.md, "Linking a build to its inception"' in r.stderr
    assert "### Linking a build to its inception" in (ROOT / "050-Inceptions.md").read_text()


# ── `fw task update --unlocks` (lib/task_link_fields.py) ─────────────────────


def _link(project, ref):
    p = _task(project, "T-9100", "active", "build")
    r = subprocess.run([sys.executable, str(ROOT / "lib/task_link_fields.py"), "apply",
                        str(p), str(project), "", ref], capture_output=True, text=True)
    return r, p.read_text()


def test_unlocks_flag_writes_a_valid_bare_link(project):
    r, text = _link(project, "T-9001")
    assert r.returncode == 0, r.stderr
    assert "unlocks_inception_decision: [T-9001]" in text


def test_unlocks_flag_refuses_bare_link_to_inception_with_decisions(project):
    r, text = _link(project, "T-9002")
    assert r.returncode == 1 and "T-9002:slice-a" in r.stderr
    assert "unlocks_inception_decision" not in text


# ── audit GO-scope scan ──────────────────────────────────────────────────────

RUNNER = r"""
REPO_ROOT="$1"; PROJECT_ROOT="$2"; FRAMEWORK_ROOT="$1"; AUDITS_DIR="$2/.context/audits"
pass() { echo "PASS|$1"; }; info() { echo "INFO|$1"; }; fail() { echo "FAIL|$1"; }
warn() { echo "WARN|$1"; }
A="$REPO_ROOT/agents/audit/audit.sh"
eval "$(sed -n '/^pass_over() {$/,/^}$/p; /^warn_unenumerable() {$/,/^}$/p' "$A")"
eval "$(sed -n '/^# T-2096 (OBS-036, sibling to L-417\/T-1975): GO-scope-not-propagated scan\.$/,/^# end GO-scope-not-propagated scan (T-3099)$/p' "$A")"
"""


def _audit(project):
    """(output, set of flagged inception ids) from the shipped scan."""
    r = subprocess.run(["bash", "-c", RUNNER, "_", str(ROOT), str(project)],
                       capture_output=True, text=True)
    report = project / ".context/audits/go-scope-unpropagated/LATEST.md"
    assert report.is_file(), r.stdout + r.stderr
    flagged = {ln.split()[1] for ln in report.read_text().splitlines()
               if ln.startswith("- T-")}
    return r.stdout, flagged


ALL_GO = {"T-9001", "T-9002", "T-9007", "T-9008"}


def test_audit_baseline_flags_every_unlinked_go_inception(project):
    out, flagged = _audit(project)
    assert flagged == ALL_GO
    assert "WARN|4 GO'd inception(s)" in out


@pytest.mark.parametrize("field", ["[T-9001]", "\n  - T-9001"])
def test_audit_counts_a_valid_bare_link(project, field):
    _task(project, "T-9100", "completed", "build",
          extra=f"unlocks_inception_decision: {field}\n")
    out, flagged = _audit(project)
    assert flagged == ALL_GO - {"T-9001"}
    assert "WARN|3 GO'd inception(s)" in out


@pytest.mark.parametrize("ref", ["T-9002", "T-9007"])
def test_audit_does_not_count_a_bare_link_the_validator_refuses(project, ref):
    _task(project, "T-9100", "active", "build",
          extra=f"unlocks_inception_decision: [{ref}]\n")
    assert _audit(project)[1] == ALL_GO


def test_audit_still_counts_the_id_form(project):
    _task(project, "T-9100", "active", "build",
          extra="unlocks_inception_decision: [T-9002:slice-a]\n")
    assert _audit(project)[1] == ALL_GO - {"T-9002"}


def test_audit_ignores_a_bare_self_reference(project):
    _task(project, "T-9001", "completed", "inception", GO,
          "unlocks_inception_decision: [T-9001]\n")
    assert _audit(project)[1] == ALL_GO


# ── inception lifecycle map ──────────────────────────────────────────────────


def test_lifecycle_reads_a_bare_link_as_an_open_build(project):
    from lib.inception_lifecycle import _open_build_refs
    _task(project, "T-9100", "active", "build",
          extra="unlocks_inception_decision: [T-9001]\n")
    assert _open_build_refs(project) == {"T-9001": ["T-9100"]}
