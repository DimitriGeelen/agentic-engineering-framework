"""T-3773 — review backends are estate-scoped (operator ruling 2026-12-11, Option 1).

The shipped policy/review-backends.yaml (vendored to every consumer) keeps the generic entries
and the openrouter pin; an estate's own subscriptions live in the project's committed,
NON-vendored .context/estate/review-backends.yaml, each bound with `estate: <id>`.

Pinned here:
  (b) the shipped registry alone loads, pins openrouter paid, and carries no estate-bound entry;
  (c) a backend bound to another estate is refused at use, with a message naming the binding
      and this project's estate (credential, isolated-run, the dispatcher's estate-check);
  (d) committed provenance: a revision before the split (one file holding every backend) still
      resolves every kind, and its registry pin is the single file's sha256; after the split the
      overlay is read only from the project's OWN commit, never from the framework's tree;
  (e) the doctor/audit line, for each state;
  and `fw review backend add --estate` writes the local declaration.
The consumer vendor sync is pinned by tests/unit/t3773_estate_vendor.bats.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from lib import review_cost as rc  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402

SHIPPED = ROOT / "policy" / "review-backends.yaml"
OVERLAY = ROOT / ".context" / "estate" / "review-backends.yaml"
RC = ROOT / "lib" / "review_cost.py"
GENERIC = {"claude-code", "local-gpu", "openrouter"}


def _estate_of_overlay() -> str:
    return yaml.safe_load(OVERLAY.read_text())["estate"]


def _run(proj: Path, *args: str, estate: str | None = None, extra: dict | None = None):
    env = {k: v for k, v in os.environ.items() if k not in ("FW_ESTATE", "CLAUDECODE")}
    env.update(PROJECT_ROOT=str(proj), FRAMEWORK_ROOT=str(ROOT))
    if estate is not None:
        env["FW_ESTATE"] = estate
    env.update(extra or {})
    return subprocess.run([sys.executable, str(RC), *args], capture_output=True, text=True,
                          env=env, cwd=proj, timeout=120)


@pytest.fixture
def proj(tmp_path):
    """A project with the shipped registry (as a consumer gets it) and this estate's overlay."""
    p = tmp_path / "proj"
    (p / "policy").mkdir(parents=True)
    (p / ".context" / "estate").mkdir(parents=True)
    (p / "policy" / "review-backends.yaml").write_text(SHIPPED.read_text())
    (p / ".context" / "estate" / "review-backends.yaml").write_text(OVERLAY.read_text())
    return p


def _git(repo: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], cwd=repo, check=True,
                          capture_output=True, text=True, env=env).stdout.strip()


# ── (b) the shipped registry alone ───────────────────────────────────────────

def test_shipped_registry_alone_loads_pins_openrouter_and_carries_no_estate_entry():
    regs = rc.load_registry(SHIPPED)
    assert {b["id"] for b in regs} == GENERIC
    assert not [b["id"] for b in regs if "estate" in b]
    o = next(b for b in regs if b["id"] == "openrouter")
    assert o["cost_class"] == "paid" and o["approval_required"] is True


def test_shipped_registry_that_reclassifies_openrouter_still_does_not_load(tmp_path):
    bad = tmp_path / "r.yaml"
    text = SHIPPED.read_text()
    i = text.index("  - id: openrouter")
    bad.write_text(text[:i] + text[i:].replace("cost_class: paid", "cost_class: internal", 1)
                   .replace("approval_required: true", "approval_required: false", 1))
    with pytest.raises(rc.CostError, match="pinned paid"):
        rc.load_registry(bad)


def test_every_overlay_entry_is_bound_to_the_overlay_estate():
    est, bs = rc._estate_doc(OVERLAY.read_text(), OVERLAY)
    assert bs and all(b["estate"] == est for b in bs)
    assert not GENERIC & {b["id"] for b in bs}


def test_overlay_entry_without_the_binding_is_refused(tmp_path):
    bad = tmp_path / "e.yaml"
    bad.write_text(OVERLAY.read_text().replace(f"estate: {_estate_of_overlay()}   #", "#", 1))
    with pytest.raises(rc.CostError, match="must carry `estate:"):
        rc.load_registry(SHIPPED, bad)


# ── (c) refused at use outside the estate ────────────────────────────────────

def test_credential_refuses_a_backend_bound_to_another_estate(proj):
    est = _estate_of_overlay()
    r = _run(proj, "credential", "codex", "--check", estate="elsewhere")
    assert r.returncode == 1
    assert f"bound to estate {est!r}" in r.stderr and "'elsewhere'" in r.stderr
    r = _run(proj, "credential", "codex", "--check", estate=None)       # unset is refused too
    assert r.returncode == 1 and "estate is unset" in r.stderr
    r = _run(proj, "credential", "codex", "--check", estate=est)        # control: inside it
    assert r.returncode == 0 and "cli-login" in r.stdout


def test_isolated_run_refuses_a_backend_bound_to_another_estate(proj, tmp_path):
    (tmp_path / "p.md").write_text("p")
    (tmp_path / "b.md").write_text("b")
    args = ("isolated-run", "--task", "T-1", "--backends", "codex", "--prompt-file",
            str(tmp_path / "p.md"), "--bundle", str(tmp_path / "b.md"), "--dry-run",
            "--run-dir", str(tmp_path / "run"))
    r = _run(proj, *args, estate="elsewhere")
    assert r.returncode != 0 and f"bound to estate {_estate_of_overlay()!r}" in r.stderr
    r = _run(proj, *args, estate=_estate_of_overlay())                   # control
    assert "bound to estate" not in r.stderr


def test_dispatch_estate_check_by_kind_and_its_wiring(proj):
    r = _run(proj, "estate-check", "--kind", "codex", estate="elsewhere")
    assert r.returncode == 1 and "bound to estate" in r.stderr
    assert _run(proj, "estate-check", "--kind", "codex", estate=_estate_of_overlay()).returncode == 0
    assert _run(proj, "estate-check", "--kind", "claude", estate="elsewhere").returncode == 0  # generic
    sh = (ROOT / "agents" / "termlink" / "termlink.sh").read_text()
    i = sh.index("estate-check --kind")
    assert 'review dispatch refused' in sh[i:i + 300]
    assert sh.index("estate-check --kind") < sh.index("kind-model --kind")  # before anything is pinned


def test_the_judge_plans_no_seat_bound_to_another_estate(proj, monkeypatch):
    from lib.reviewer import judge_cli
    monkeypatch.setenv("FW_ESTATE", "elsewhere")
    seats = [b["id"] for b in judge_cli._backends(proj)[0]]
    assert seats == ["claude-code"]
    monkeypatch.setenv("FW_ESTATE", _estate_of_overlay())
    assert set(judge_cli._backends(proj)[0][i]["id"] for i in range(3)) >= {"claude-code", "codex"}


# ── (d) committed provenance across the split ────────────────────────────────

def _single_file_text() -> str:
    """The pre-split shape: one registry holding every backend, no estate bindings."""
    doc = yaml.safe_load(SHIPPED.read_text())
    for b in yaml.safe_load(OVERLAY.read_text())["backends"]:
        b.pop("estate", None)
        doc["backends"].append(b)
    return yaml.safe_dump(doc, sort_keys=False)


def test_a_pre_split_revision_still_resolves_every_kind_and_keeps_its_pin(tmp_path):
    repo = tmp_path / "repo"
    (repo / "policy").mkdir(parents=True)
    _git(repo.parent, "init", "-q", str(repo))
    single = _single_file_text()
    (repo / "policy" / "review-backends.yaml").write_text(single)
    _git(repo, "add", "-A"); _git(repo, "commit", "-qm", "single registry")
    pre = _git(repo, "rev-parse", "HEAD")
    (repo / "policy" / "review-backends.yaml").write_text(SHIPPED.read_text())
    (repo / ".context" / "estate").mkdir(parents=True)
    (repo / ".context" / "estate" / "review-backends.yaml").write_text(OVERLAY.read_text())
    _git(repo, "add", "-A"); _git(repo, "commit", "-qm", "split")
    post = _git(repo, "rev-parse", "HEAD")

    kinds_pre, kinds_post = vl.kind_vendors(repo, pre), vl.kind_vendors(repo, post)
    assert {"claude", "codex", "opencode", "antigravity", "vibe"} <= set(kinds_pre)
    assert kinds_pre == kinds_post
    assert vl.kind_binaries(repo, pre) == vl.kind_binaries(repo, post)
    assert vl.kind_models(repo, pre) == vl.kind_models(repo, post)
    # a pin recorded before the split keeps its sha256: the blob is the single file, byte for byte
    assert vl.registry_pin(repo, pre)["sha256"] == hashlib.sha256(single.encode()).hexdigest()
    assert ".context/estate/review-backends.yaml" in vl.registry_pin(repo, post)["where"]
    assert vl.registry_pin(repo, pre)["sha256"] != vl.registry_pin(repo, post)["sha256"]


def test_an_uncommitted_overlay_declares_nothing_to_the_ledger(tmp_path):
    repo = tmp_path / "repo"
    (repo / "policy").mkdir(parents=True)
    _git(repo.parent, "init", "-q", str(repo))
    (repo / "policy" / "review-backends.yaml").write_text(SHIPPED.read_text())
    _git(repo, "add", "-A"); _git(repo, "commit", "-qm", "shipped only")
    (repo / ".context" / "estate").mkdir(parents=True)
    (repo / ".context" / "estate" / "review-backends.yaml").write_text(OVERLAY.read_text())
    # working tree has the overlay, the commit does not: the ledger sees the generic kinds only,
    # and never the framework repo's own overlay (that would hand one estate's seats to another)
    assert set(vl.kind_vendors(repo)) == {"claude", "ollama-loop"}


# ── (e) doctor / audit line ──────────────────────────────────────────────────

def test_estate_status_line_for_each_state(proj, tmp_path):
    est = _estate_of_overlay()
    r = _run(proj, "estate-status", estate=est)
    assert r.returncode == 0 and r.stdout.startswith("PASS\t")
    n = len(yaml.safe_load(OVERLAY.read_text())["backends"])
    assert ".context/estate/review-backends.yaml" in r.stdout and f"{n} entries" in r.stdout
    assert f"estate {est}" in r.stdout
    assert _run(proj, "estate-status", estate="elsewhere").stdout.startswith("WARN\t")
    assert _run(proj, "estate-status", estate=None).stdout.startswith("WARN\t")   # file, ESTATE unset
    bare = tmp_path / "bare"
    (bare / "policy").mkdir(parents=True)
    (bare / "policy" / "review-backends.yaml").write_text(SHIPPED.read_text())
    r = _run(bare, "estate-status", estate="mine")                                 # set, no file
    assert r.stdout.startswith("WARN\t") and "is missing" in r.stdout
    r = _run(bare, "estate-status", estate=None)                                   # nothing at all
    assert r.stdout.startswith("PASS\t") and "none declared" in r.stdout
    # the audit section carries the same line
    a = _run(proj, "audit", estate=est)
    assert "Estate review backends declared locally" in a.stdout


def test_doctor_runs_the_estate_status_line():
    fw = (ROOT / "bin" / "fw").read_text()
    assert 'review_cost.py" estate-status' in fw and "T-3773" in fw


# ── one command adds a backend to the local declaration ─────────────────────

def test_backend_add_estate_creates_and_extends_the_local_declaration(tmp_path):
    p = tmp_path / "p"
    (p / "policy").mkdir(parents=True)
    (p / "policy" / "review-backends.yaml").write_text(SHIPPED.read_text())
    add = ("backend", "add", "--estate", "--id", "fourth-sub", "--name", "Fourth", "--class", "internal")
    r = _run(p, *add, estate=None)
    assert r.returncode == 1 and "needs this project's estate id" in r.stderr
    r = _run(p, *add, estate="e1", extra={"CLAUDECODE": "1"})            # internal: agent may add
    assert r.returncode == 0, r.stderr
    doc = yaml.safe_load((p / ".context/estate/review-backends.yaml").read_text())
    assert doc["estate"] == "e1" and doc["backends"][0]["estate"] == "e1"
    assert "fourth-sub" in _run(p, "list-backends", estate="e1").stdout
    assert "fourth-sub" not in (p / "policy" / "review-backends.yaml").read_text()   # shipped untouched
    r = _run(p, "backend", "add", "--estate", "--id", "paid-one", "--name", "P", "--class", "paid",
             estate="e1", extra={"CLAUDECODE": "1"})
    assert r.returncode == 1 and "operator action" in r.stderr          # paid stays operator-only
    r = _run(p, "backend", "add", "--estate", "--id", "second", "--name", "S", "--class", "internal",
             estate="e2")                                               # file is e1, project is e2
    assert r.returncode == 1 and "declares estate 'e1'" in r.stderr
