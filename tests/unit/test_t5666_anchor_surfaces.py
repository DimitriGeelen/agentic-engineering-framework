"""T-5666 (T-5016 slice 2): the focus anchor is shown first at session start and in the
handover, Suggested First Action is derived from its goals, and `fw operator pending` lists
open asks. Every test builds a fixture project in a temp dir; this repo's own anchor is never
read or written (the run of handover.sh / the SessionStart hook gets PROJECT_ROOT=<tmp>)."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib import anchor as an  # noqa: E402

HOOK = ROOT / "agents" / "context" / "post-compact-resume.sh"
HANDOVER = ROOT / "agents" / "handover" / "handover.sh"
PENDING = ROOT / "lib" / "operator_pending.py"
REAL_ANCHOR = ROOT / an.ANCHOR


def _day(days_ago: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y-%m-%d")


def _anchor(goals=(), asks=(), confirmed=None, parked=()):
    a = an.empty()
    a["goals"] = [dict(g, rank=i) for i, g in enumerate(goals, 1)]
    a["asks"] = list(asks)
    a["parked"] = list(parked)
    a["confirmed"] = _day(0) if confirmed is None else confirmed
    return a


def _goal(text, **kw):
    return {"text": text, "words": f"operator said: {text}", "date": _day(0), **kw}


def _ask(aid, days_ago, words, **kw):
    return {"id": aid, "date": _day(days_ago), "words": words, "source": "chat",
            "kind": "ask", "status": "open", **kw}


def _task(root: Path, tid: str, name: str, *, status="started-work", horizon="now",
          arc="", last_update="2026-12-01T00:00:00Z"):
    fm = (f"---\nid: {tid}\nname: \"{name}\"\nstatus: {status}\nworkflow_type: build\n"
          f"owner: agent\nhorizon: {horizon}\n" + (f"arc_id: {arc}\n" if arc else "")
          + f"created: 2026-12-01T00:00:00Z\nlast_update: {last_update}\n---\n\n# {tid}\n")
    (root / ".tasks" / "active" / f"{tid}-x.md").write_text(fm)


@pytest.fixture
def proj(tmp_path, monkeypatch):
    for d in (".context/working", ".context/project", ".context/handovers",
              ".tasks/active", ".tasks/completed", ".tasks/templates", ".claude"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / ".framework.yaml").write_text(f"framework_root: {ROOT}\n")
    for k in ("FW_SESSION_SCOPED_FOCUS", "FW_FOCUS_SESSION_KEY", "TERMLINK_SESSION"):
        monkeypatch.delenv(k, raising=False)
    return tmp_path


def _write_anchor(root: Path, a: dict):
    # revision 0 needs no history rows; a fixture, never this project's anchor
    assert root != ROOT
    (root / an.ANCHOR).write_text(yaml.safe_dump(a, sort_keys=False))


@pytest.fixture(autouse=True)
def _real_anchor_untouched():
    before = REAL_ANCHOR.read_bytes() if REAL_ANCHOR.exists() else None
    yield
    after = REAL_ANCHOR.read_bytes() if REAL_ANCHOR.exists() else None
    assert before == after, "a test touched this project's real anchor"


# ── brief ─────────────────────────────────────────────────────────────────────

def test_brief_empty_is_one_line(proj):
    lines = an.brief(proj)
    assert len(lines) == 1
    assert "not set" in lines[0] and "anchor goal" in lines[0]


def test_brief_template_anchor_counts_as_empty(proj):
    _write_anchor(proj, an.empty())
    assert len(an.brief(proj)) == 1


def test_brief_invalid_is_one_line(proj):
    (proj / an.ANCHOR).write_text("schema: 9\n")
    lines = an.brief(proj)
    assert len(lines) == 1 and "invalid" in lines[0] and "anchor check" in lines[0]


def test_brief_goals_and_asks(proj):
    _write_anchor(proj, _anchor(goals=[_goal("Ship slice 2"), _goal("Fix the gate")],
                                asks=[_ask("A-001", 0, "please look at X")]))
    text = "\n".join(an.brief(proj))
    assert text.index("1. Ship slice 2") < text.index("2. Fix the gate")
    assert "A-001" in text and "please look at X" in text
    assert "Check question:" in text
    assert "not confirmed" not in text and "waiting" not in text


def test_brief_stale_notes_on_top(proj):
    _write_anchor(proj, _anchor(goals=[_goal("G")], confirmed=_day(30),
                                asks=[_ask("A-001", 5, "old ask"), _ask("A-002", 0, "new ask")]))
    lines = an.brief(proj)
    heading, notes = lines[0], lines[1:3]
    assert heading.startswith("## Focus Anchor")
    assert any("not confirmed" in n and "30 days" in n for n in notes)
    assert any("A-001" in n and "old ask" in n for n in notes)
    assert not any("A-002" in n for n in notes)  # fresh ask is not a stale note
    goal_at = next(i for i, x in enumerate(lines) if "1. G" in x)
    assert all(i < goal_at for i, x in enumerate(lines) if "not confirmed" in x)


def test_brief_never_confirmed_is_stale(proj):
    _write_anchor(proj, _anchor(goals=[_goal("G")], confirmed=""))
    assert any("never" in x and "not confirmed" in x for x in an.brief(proj)[:3])


def test_brief_ages_are_computed_not_stored(proj):
    a = _anchor(goals=[_goal("G")], asks=[_ask("A-001", 3, "w")])
    _write_anchor(proj, a)
    raw = (proj / an.ANCHOR).read_text()
    assert "h)" not in raw
    ages = [int(m.group(1)) for x in an.brief(proj) for m in [re.search(r"A-001 \((\d+)h\)", x)] if m]
    assert ages and ages[0] >= 72


# ── first action ──────────────────────────────────────────────────────────────

def test_first_action_none_without_anchor_or_goals(proj):
    assert an.first_action(proj) is None
    _write_anchor(proj, _anchor(asks=[_ask("A-001", 0, "w")]))
    assert an.first_action(proj) is None


def test_first_action_goal_order_beats_task_order(proj):
    _task(proj, "T-100", "serves goal 2", arc="arc-b")
    _task(proj, "T-200", "serves goal 1", arc="arc-a")
    _write_anchor(proj, _anchor(goals=[_goal("A", arcs=["arc-a"]), _goal("B", arcs=["arc-b"])]))
    fa = an.first_action(proj)
    assert fa["task"] == "T-200" and fa["goal"] == 1


def test_first_action_listed_task_first_then_arc(proj):
    _task(proj, "T-300", "via arc", arc="arc-a", last_update="2026-12-09T00:00:00Z")
    _task(proj, "T-301", "listed", horizon="later")
    _write_anchor(proj, _anchor(goals=[_goal("A", arcs=["arc-a"], tasks=["T-301"])]))
    fa = an.first_action(proj)
    assert fa["task"] == "T-301" and "listed" in fa["how"]


def test_first_action_falls_to_goal_2(proj):
    _task(proj, "T-400", "goal 2 task", arc="arc-b")
    _task(proj, "T-401", "done one", status="work-completed", arc="arc-a")
    _task(proj, "T-402", "parked", arc="arc-a", horizon="later")
    _write_anchor(proj, _anchor(goals=[_goal("A", arcs=["arc-a"]), _goal("B", arcs=["arc-b"])]))
    fa = an.first_action(proj)
    assert fa["task"] == "T-400" and fa["goal"] == 2


def test_first_action_none_serves_says_so(proj):
    _task(proj, "T-500", "unrelated")
    _write_anchor(proj, _anchor(goals=[_goal("A", arcs=["arc-a"])]))
    fa = an.first_action(proj)
    assert fa["task"] is None
    out = an.render_first_action(fa)
    assert "No active task serves" in out and "T-500" not in out


def _cli(root, *args):
    env = {**os.environ, "PROJECT_ROOT": str(root), "PYTHONPATH": str(ROOT)}
    return subprocess.run([sys.executable, str(ROOT / "lib" / "run_module.py"), "lib.anchor", *args],
                          capture_output=True, text=True, env=env, cwd=root)


def test_cli_brief_and_first_action_exit_codes(proj):
    r = _cli(proj, "first-action")
    assert r.returncode == 3, r.stderr
    _task(proj, "T-600", "serving", arc="arc-a")
    _write_anchor(proj, _anchor(goals=[_goal("A", arcs=["arc-a"])]))
    r = _cli(proj, "first-action")
    assert r.returncode == 0 and "Continue T-600" in r.stdout
    r = _cli(proj, "brief")
    assert r.returncode == 0 and r.stdout.startswith("## Focus Anchor")


# ── SessionStart hook ─────────────────────────────────────────────────────────

def _hook(root: Path, source="compact") -> str:
    (root / ".context" / "handovers" / "LATEST.md").write_text(
        "---\nsession_id: S-test\n---\n# Session Handover: S-test\n## Where We Are\nhere\n"
        "## Work in Progress\nnone\n## Suggested First Action\nContinue T-1\n## Gotchas\nnone\n")
    env = {**os.environ, "PROJECT_ROOT": str(root), "FW_WATCHTOWER_ENSURE": "0",
           "CLAUDE_FW_NO_SIDECAR": "1", "NO_COLOR": "1"}
    r = subprocess.run(["bash", str(HOOK)], input=json.dumps({"source": source, "session_id": "t"}),
                       capture_output=True, text=True, env=env, cwd=root, timeout=120)
    return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]


def test_hook_empty_anchor_one_line(proj):
    ctx = _hook(proj)
    hits = [x for x in ctx.splitlines() if "anchor" in x.lower()]
    assert len(hits) == 1 and "not set" in hits[0]
    assert ctx.index("not set") < ctx.index("## Where We Are")


def test_hook_anchor_first(proj):
    _write_anchor(proj, _anchor(goals=[_goal("Ship slice 2")], confirmed=_day(40),
                                asks=[_ask("A-007", 4, "answer me")]))
    ctx = _hook(proj)
    head = ctx[:2000]
    assert "1. Ship slice 2" in head and "A-007" in head and "not confirmed" in head
    assert ctx.index("## Focus Anchor") < ctx.index("## Where We Are")
    assert ctx.index("## Focus Anchor") < ctx.index("Budget (T-5348)")


# ── handover ──────────────────────────────────────────────────────────────────

def _git_init(root: Path):
    for a in (["init", "-q"], ["config", "user.email", "t@example.invalid"],
              ["config", "user.name", "t"], ["config", "core.hooksPath", "/dev/null"]):
        subprocess.run(["git", "-C", str(root), *a], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-qm", "T-1: base"], check=True)


def _handover(root: Path) -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE",)}
    env.update(PROJECT_ROOT=str(root), NO_COLOR="1")
    subprocess.run(["timeout", "180", str(HANDOVER)], env=env, cwd=root, capture_output=True,
                   text=True, stdin=subprocess.DEVNULL)
    return (root / ".context" / "handovers" / "LATEST.md").read_text()


def _section(text: str, title: str) -> str:
    body = text.split(f"## {title}", 1)[1]
    return body.split("\n## ", 1)[0]


def test_handover_empty_anchor_unchanged_first_action(proj):
    _task(proj, "T-012", "Handover fixture task")
    _git_init(proj)
    text = _handover(proj)
    hits = [x for x in text.splitlines() if "focus anchor" in x.lower()]
    assert len(hits) == 1 and "not set" in hits[0]
    assert "## Focus Anchor" not in text
    assert "Continue T-012" in _section(text, "Suggested First Action")
    assert "Mechanical fallback" in _section(text, "Suggested First Action")


def test_handover_anchor_on_top_and_first_action_derived(proj):
    _task(proj, "T-012", "Most recent but serves nothing", last_update="2026-12-09T00:00:00Z")
    _task(proj, "T-013", "Serves goal one", arc="arc-a")
    _write_anchor(proj, _anchor(goals=[_goal("Goal one", arcs=["arc-a"])],
                                asks=[_ask("A-003", 3, "old question")]))
    (proj / ".context" / "working" / "focus.yaml").write_text("current_task: T-012\n")
    _git_init(proj)
    text = _handover(proj)
    assert text.index("## Focus Anchor") < text.index("## Where We Are")
    assert "A-003" in _section(text, "Focus Anchor")
    sfa = _section(text, "Suggested First Action")
    assert "Continue T-013" in sfa and "goal 1" in sfa
    assert "Mechanical fallback" not in sfa


def test_handover_no_task_serves_says_so(proj):
    _task(proj, "T-012", "Unrelated")
    _write_anchor(proj, _anchor(goals=[_goal("Goal one", arcs=["arc-a"])]))
    _git_init(proj)
    sfa = _section(_handover(proj), "Suggested First Action")
    assert "No active task serves" in sfa and "Continue T-012" not in sfa


# ── fw operator pending ───────────────────────────────────────────────────────

def _pending(root, *args):
    env = {**os.environ, "PROJECT_ROOT": str(root), "FRAMEWORK_ROOT": str(ROOT)}
    return subprocess.run([sys.executable, "-I", str(PENDING), "pending", *args],
                          capture_output=True, text=True, env=env, cwd=root, timeout=120)


def test_pending_lists_open_asks(proj):
    _write_anchor(proj, _anchor(goals=[_goal("G")], asks=[
        _ask("A-001", 0, "new one"), _ask("A-002", 4, "old one"),
        {**_ask("A-003", 1, "closed one"), "status": "done",
         "closed": {"date": _day(0), "words": "done"}}]))
    r = _pending(proj, "--json")
    assert r.returncode == 0, r.stderr
    ids = [x["id"] for x in json.loads(r.stdout)["anchor_asks"]]
    assert ids == ["A-002", "A-001"]
    r = _pending(proj)
    assert "A-002" in r.stdout and "old one" in r.stdout and "A-003" not in r.stdout
    assert re.search(r"A-002 \((\d+)h", r.stdout) and int(re.search(r"A-002 \((\d+)h", r.stdout).group(1)) >= 96
    assert "Nothing is waiting" not in r.stdout


def test_pending_no_anchor_lists_nothing(proj):
    r = _pending(proj, "--json")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["anchor_asks"] == []
