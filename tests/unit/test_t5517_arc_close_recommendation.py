"""T-5517 (G-141): one decision point for "does this arc have a close recommendation?"
and every operator surface / agent handoff honours it.

Fixture store per test (tmp_path): arcs + task files, never the live corpus.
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


def _task(root, tid, rec="", wf="build", sub="active"):
    d = root / ".tasks" / sub
    d.mkdir(parents=True, exist_ok=True)
    body = f"---\nid: {tid}\nname: fixture {tid}\nstatus: started-work\nworkflow_type: {wf}\n---\n\n# {tid}\n"
    if rec is not None:
        body += f"\n## Recommendation\n\n{rec}\n"
    (d / f"{tid}-fixture.md").write_text(body)


def _arc(root, slug, anchor="", close_task="", status="in-progress"):
    d = root / ".context" / "arcs"
    d.mkdir(parents=True, exist_ok=True)
    lines = [f"id: arc-{slug}", f"slug: {slug}", f"status: {status}"]
    if anchor:
        lines.append(f"anchor_task: {anchor}")
    if close_task:
        lines.append(f"close_task: {close_task}")
    (d / f"{slug}.yaml").write_text("\n".join(lines) + "\n")
    return {"slug": slug, "anchor_task": anchor, "close_task": close_task, "status": status}


# ── decision point: none / GO-only / CLOSE / KEEP-OPEN ──────────────────────

def test_none(tmp_path):
    _task(tmp_path, "T-1", rec=None)
    arc = _arc(tmp_path, "a", anchor="T-1")
    d = acr.close_recommendation(arc, tmp_path)
    assert d["present"] is False and d["expected_task"] == "T-1"
    assert "T-1 has no close recommendation" in acr.missing_reason(arc, d)


def test_go_only_is_not_a_close_verdict(tmp_path):
    _task(tmp_path, "T-1", rec="**Recommendation:** GO\n\n**Rationale:** start it.")
    arc = _arc(tmp_path, "a", anchor="T-1")
    d = acr.close_recommendation(arc, tmp_path)
    assert d["present"] is False
    assert (d["ignored_task"], d["ignored_verdict"]) == ("T-1", "GO")
    assert "close_task" in acr.missing_reason(arc, d)


@pytest.mark.parametrize("verdict", ["CLOSE", "KEEP-OPEN"])
def test_close_verdicts_count(tmp_path, verdict):
    _task(tmp_path, "T-1", rec="**Recommendation:** GO")
    _task(tmp_path, "T-2", rec=f"**Recommendation:** {verdict}\n\n**Rationale:** done.")
    arc = _arc(tmp_path, "a", anchor="T-1", close_task="T-2")
    d = acr.close_recommendation(arc, tmp_path)
    assert d["present"] is True and d["verdict"] == verdict
    assert (d["anchor_id"], d["source"]) == ("T-2", "close_task")
    assert acr.missing_reason(arc, d) == ""


def test_template_comment_only_is_none(tmp_path):
    _task(tmp_path, "T-1", rec="<!-- **Recommendation:** CLOSE -->")
    arc = _arc(tmp_path, "a", anchor="T-1")
    assert acr.close_recommendation(arc, tmp_path)["present"] is False


# ── which task owes it (handoff gate input) ─────────────────────────────────

def test_close_tasks_owing(tmp_path):
    _task(tmp_path, "T-1", rec=None)                                   # anchor, build: owes
    _task(tmp_path, "T-2", rec=None, wf="inception")                   # inception anchor: skipped
    _task(tmp_path, "T-3", rec=None)                                   # close_task: owes
    _task(tmp_path, "T-4", rec="**Recommendation:** CLOSE")            # has one
    _arc(tmp_path, "a", anchor="T-1")
    _arc(tmp_path, "b", anchor="T-2")
    _arc(tmp_path, "c", anchor="T-2", close_task="T-3")
    _arc(tmp_path, "d", anchor="T-4")
    _arc(tmp_path, "e", anchor="T-1", status="closed")                 # closed: ignored
    owing = acr.close_tasks_owing(tmp_path)
    assert sorted(owing) == ["T-1", "T-3"]
    assert [r["slug"] for r in owing["T-1"]] == ["a"]
    assert acr.arcs_owing_for_task("T-4", tmp_path) == []


def _cli(tmp_path, *args):
    env = dict(os.environ, PROJECT_ROOT=str(tmp_path))
    return subprocess.run([sys.executable, str(FW / "lib" / "arc_close_recommendation.py"), *args],
                          capture_output=True, text=True, env=env, timeout=60)


def test_check_task_cli_refuses_and_names_what_to_write(tmp_path):
    _task(tmp_path, "T-1", rec=None)
    _arc(tmp_path, "a", anchor="T-1")
    r = _cli(tmp_path, "check-task", "T-1")
    assert r.returncode == 1
    assert "BLOCKED" in r.stderr and "arc 'a'" in r.stderr
    assert "**Recommendation:** CLOSE | KEEP-OPEN" in r.stderr
    assert _cli(tmp_path, "check-task", "T-9").returncode == 0


def test_emit_review_refuses_arc_close_task_without_recommendation(tmp_path):
    """fw task review on the close-out task refuses (lib/review.sh _arc_close_rec_gate)."""
    _task(tmp_path, "T-1", rec=None)
    _arc(tmp_path, "a", anchor="T-1")
    script = (f'set -euo pipefail; PROJECT_ROOT="{tmp_path}"; FRAMEWORK_ROOT="{FW}"; '
              f'source "{FW}/lib/fw-command.sh" 2>/dev/null || true; source "{FW}/lib/review.sh"; '
              f'_arc_close_rec_gate T-1 emit_review')
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60,
                       env={k: v for k, v in os.environ.items() if k != "FW_ALLOW_EMPTY_RECOMMENDATION"})
    assert r.returncode == 1, r.stderr
    assert "no close recommendation" in r.stderr and "FW_ALLOW_EMPTY_RECOMMENDATION=1" in r.stderr
    _task(tmp_path, "T-1", rec="**Recommendation:** CLOSE\n\n**Rationale:** done.")
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr


# ── fw operator pending ─────────────────────────────────────────────────────

def test_operator_pending_does_not_list_a_close_task_that_owes_a_recommendation(tmp_path, monkeypatch):
    import lib.operator_pending as op
    import web.shared as ws

    _task(tmp_path, "T-1", rec=None)
    _task(tmp_path, "T-2", rec=None)
    _arc(tmp_path, "a", anchor="T-1")
    monkeypatch.setattr(op, "PROJECT", tmp_path)
    monkeypatch.setattr(op, "_active_tasks", lambda: sorted((tmp_path / ".tasks" / "active").glob("*.md")))
    monkeypatch.setattr(ws, "task_review_state", lambda p: (ws.READY, [], 1))
    ready, waiting = op.partial_complete()
    assert [r["id"] for r in ready] == ["T-2"]
    assert [r["id"] for r in waiting] == ["T-1"]
    assert any("close recommendation" in x for x in waiting[0]["reasons"])
