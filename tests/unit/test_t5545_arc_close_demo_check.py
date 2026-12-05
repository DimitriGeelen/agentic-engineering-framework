"""T-5545: an arc whose CLOSE recommendation suggests a demo the close gate would
refuse must not reach the operator (/approvals, fw operator pending, the close page
pre-fill). It stays on the agent's list with the gate's own message.

Origin: arc-016 (readme-first-run). Its demo file named only fix task ids, none on
the arc; the operator's submit was the first time the demo met the gate.

Fixture project per test (tmp_path), never the live corpus.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

FW = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(FW))
sys.path.insert(0, str(FW / "lib"))

import arc_close_recommendation as acr  # noqa: E402

PAD = "x" * 400


def _task(root, tid, rec=None):
    d = root / ".tasks" / "active"
    d.mkdir(parents=True, exist_ok=True)
    body = f"---\nid: {tid}\nname: fixture {tid}\nstatus: started-work\nworkflow_type: build\n---\n\n# {tid}\n"
    if rec is not None:
        body += f"\n## Recommendation\n\n{rec}\n"
    (d / f"{tid}-fixture.md").write_text(body)


def _arc(root, slug="demo-arc", anchor="T-9001", close_task="T-9002", members=("T-9001", "T-9002")):
    d = root / ".context" / "arcs"
    d.mkdir(parents=True, exist_ok=True)
    (root / ".context" / "working").mkdir(parents=True, exist_ok=True)
    (root / ".tasks" / "active").mkdir(parents=True, exist_ok=True)   # bin/fw's project marker
    text = (f"id: {slug}\nslug: {slug}\nname: Demo arc\nstatus: in-progress\n"
            f"anchor_task: {anchor}\nclose_task: {close_task}\n"
            f"tasks: [{', '.join(members)}]\n")
    (d / f"{slug}.yaml").write_text(text)
    return {"slug": slug, "id": slug, "status": "in-progress",
            "anchor_task": anchor, "close_task": close_task}


def _report(root, name, refs):
    d = root / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(f"# demo evidence\n\nshows {refs} firing\n\n{PAD}\n")
    return f"docs/reports/{name}"


def _close_rec(demo, verdict="CLOSE"):
    return (f"**Recommendation:** {verdict}\n\n**Rationale:** the mechanic fired.\n\n"
            f"**Evidence:**\n- demo: {demo}\n")


@pytest.fixture(autouse=True)
def _fresh_cache():
    acr._DEMO_CACHE.clear()
    yield
    acr._DEMO_CACHE.clear()


# ── the CLI the decision point uses ─────────────────────────────────────────

def _demo_check(root, *args):
    env = dict(os.environ, PROJECT_ROOT=str(root))
    return subprocess.run([str(FW / "bin" / "fw"), "arc", "demo-check", *args],
                          capture_output=True, text=True, cwd=str(root), env=env, timeout=60)


def test_cli_demo_given_refused_for_foreign_task_ids(tmp_path):
    _arc(tmp_path)
    demo = _report(tmp_path, "fixes.md", "T-1234 and T-5678")
    r = _demo_check(tmp_path, "demo-arc", "--demo", demo)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "none belong to arc 'demo-arc'" in r.stderr
    assert demo in r.stderr and str(tmp_path) not in r.stderr


def test_cli_demo_given_valid_control(tmp_path):
    _arc(tmp_path)
    demo = _report(tmp_path, "good.md", "T-9002")
    r = _demo_check(tmp_path, "demo-arc", "--demo", demo)
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith("valid:")


def test_cli_demo_given_foreign_url_is_indeterminate_without_network(tmp_path):
    _arc(tmp_path)
    r = _demo_check(tmp_path, "demo-arc", "--demo", "https://example.invalid/x")
    assert r.returncode == 2
    assert "indeterminate" in r.stderr


# ── decision point ──────────────────────────────────────────────────────────

def test_refused_demo_is_not_ready_and_says_why(tmp_path):
    arc = _arc(tmp_path)
    demo = _report(tmp_path, "fixes.md", "T-1234")
    _task(tmp_path, "T-9001")
    _task(tmp_path, "T-9002", rec=_close_rec(demo))
    d = acr.close_recommendation(arc, tmp_path)
    assert d["present"] is False
    assert d["demo_refused"] == demo and d["demo_state"] == "invalid"
    reason = acr.missing_reason(arc, d)
    assert "close gate would refuse" in reason and "none belong to arc 'demo-arc'" in reason
    assert "agent owes a valid demo" in reason
    # It is the agent's work: the close task is on the owing list.
    owing = acr.close_tasks_owing(tmp_path)
    assert [r["slug"] for r in owing["T-9002"]] == ["demo-arc"]


def test_valid_demo_stays_ready(tmp_path):
    arc = _arc(tmp_path)
    demo = _report(tmp_path, "good.md", "demo-arc")
    _task(tmp_path, "T-9001")
    _task(tmp_path, "T-9002", rec=_close_rec(demo))
    d = acr.close_recommendation(arc, tmp_path)
    assert d["present"] is True and d["demo_state"] == "valid" and d["demo_refused"] == ""
    assert acr.close_tasks_owing(tmp_path) == {}


def test_missing_demo_file_is_refused(tmp_path):
    arc = _arc(tmp_path)
    _task(tmp_path, "T-9001")
    _task(tmp_path, "T-9002", rec=_close_rec("docs/reports/never-written.md"))
    d = acr.close_recommendation(arc, tmp_path)
    assert d["present"] is False and "does not exist" in acr.missing_reason(arc, d)


def test_indeterminate_url_does_not_hold_the_arc_back(tmp_path):
    arc = _arc(tmp_path)
    _task(tmp_path, "T-9001")
    _task(tmp_path, "T-9002", rec=_close_rec("https://example.invalid/demo"))
    d = acr.close_recommendation(arc, tmp_path)
    assert d["present"] is True and d["demo_state"] == "indeterminate"


def test_keep_open_is_not_demo_checked(tmp_path):
    arc = _arc(tmp_path)
    _task(tmp_path, "T-9001")
    _task(tmp_path, "T-9002", rec=_close_rec("docs/reports/never-written.md", verdict="KEEP-OPEN"))
    d = acr.close_recommendation(arc, tmp_path)
    assert d["present"] is True and d["demo_state"] == ""


def test_close_without_a_demo_in_evidence_is_unchanged(tmp_path):
    arc = _arc(tmp_path)
    _task(tmp_path, "T-9001")
    _task(tmp_path, "T-9002", rec="**Recommendation:** CLOSE\n\n**Rationale:** done.")
    d = acr.close_recommendation(arc, tmp_path)
    assert d["present"] is True and d["suggested_demo"] == ""


def test_check_task_cli_refuses_with_the_gate_message(tmp_path):
    _arc(tmp_path)
    demo = _report(tmp_path, "fixes.md", "T-1234")
    _task(tmp_path, "T-9001")
    _task(tmp_path, "T-9002", rec=_close_rec(demo))
    env = dict(os.environ, PROJECT_ROOT=str(tmp_path))
    r = subprocess.run([sys.executable, str(FW / "lib" / "arc_close_recommendation.py"),
                        "check-task", "T-9002"], capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 1
    assert "BLOCKED" in r.stderr and "close gate would refuse" in r.stderr


# ── surfaces: /approvals rows and the close page pre-fill ───────────────────

def test_approvals_and_close_page_do_not_offer_a_refused_demo(tmp_path, monkeypatch):
    import web.blueprints.arcs as arcs_bp
    import web.blueprints.approvals as appr

    arc = _arc(tmp_path)
    demo = _report(tmp_path, "fixes.md", "T-1234")
    _task(tmp_path, "T-9001")
    _task(tmp_path, "T-9002", rec=_close_rec(demo))
    monkeypatch.setattr(arcs_bp, "PROJECT_ROOT", tmp_path)

    rec = arcs_bp._anchor_recommendation(arc)
    assert rec["present"] is False and rec["suggested_demo"] == ""   # no pre-fill
    assert "close gate would refuse" in rec["missing_reason"]

    # The row builder classifies by the same dict: blocked, i.e. agent's list.
    monkeypatch.setattr(appr, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(appr, "_arc_readiness_legs", lambda a, c: None)
    rows = appr._close_ready_arc_rows(threshold=0.0)
    assert [r["slug"] for r in appr._load_close_ready_arcs(threshold=0.0)] == []
    assert any(r["slug"] == "demo-arc" and "close gate would refuse" in r["blocked_reason"]
               for r in rows)


def test_suggest_demo_parity_with_close_page():
    import web.blueprints.arcs as arcs_bp
    for ev in ("", "see docs/reports/a.md.", "http://h:3000/x then docs/reports/b.md",
               "https://example.com/y)", "nothing here"):
        assert acr.suggest_demo(ev) == arcs_bp._suggest_demo(ev)
