"""T-5665 (T-5016 slice 1): the operator-owned focus anchor, lib/anchor.py."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib import anchor as an  # noqa: E402
from lib import shell_write_scan as sws  # noqa: E402

HOOK = ROOT / "agents" / "context" / "check-human-ac-tick.py"


@pytest.fixture
def root(tmp_path, monkeypatch):
    (tmp_path / ".context" / "working").mkdir(parents=True)
    (tmp_path / ".tasks" / "active").mkdir(parents=True)
    for k in ("FW_SESSION_SCOPED_FOCUS", "FW_FOCUS_SESSION_KEY", "TERMLINK_SESSION"):
        monkeypatch.delenv(k, raising=False)
    return tmp_path


@pytest.fixture
def operator(monkeypatch):
    monkeypatch.delenv("CLAUDECODE", raising=False)
    monkeypatch.delenv("AI_AGENT", raising=False)


@pytest.fixture
def agent(monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")


def _history(root):
    p = root / an.HISTORY
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def _anchor(root):
    return yaml.safe_load((root / an.ANCHOR).read_text())


def _goal(**kw):
    g = {"rank": 1, "text": "Ship the anchor", "words": "do it", "date": "2026-12-10"}
    g.update(kw)
    return g


# ── schema ───────────────────────────────────────────────────────────────────

def test_empty_anchor_is_valid():
    assert an.validate(an.empty()) == ([], [])


@pytest.mark.parametrize("mutate,needle", [
    (lambda a: a.update(goals=[_goal(rank=i) for i in (1, 2, 3, 4)]), "at most 3 goals"),
    (lambda a: a.update(goals=[_goal(rank=2)]), "rank must be 1"),
    (lambda a: a.update(goals=[_goal(words="")]), "words is required"),
    (lambda a: a.update(goals=[_goal(date="yesterday")]), "not a date"),
    (lambda a: a.update(goals=[_goal(measure={"ref": "x"})]), "measure must be"),
    (lambda a: a.update(goals=[_goal(arcs=["bad slug!"])]), "arcs must be"),
    (lambda a: a.update(asks=[{"id": "A-001", "date": "2026-12-10", "words": "w",
                               "source": "chat", "status": "pending"}]), "status must be"),
    (lambda a: a.update(asks=[{"id": "A-001", "date": "2026-12-10", "words": "w",
                               "source": "chat", "status": "done"}]), "needs closed"),
    (lambda a: a.update(asks=[{"id": "A-001", "date": "2026-12-10", "words": "w",
                               "source": "chat", "status": "open", "kind": "wish"}]), "kind must be"),
    (lambda a: a.update(parked=[{"item": "x", "date": "2026-12-10"}]), "reason is required"),
    (lambda a: a.update(surprise=1), "unknown field"),
    (lambda a: a.update(schema=2), "schema must be"),
])
def test_invalid_anchor_is_reported(mutate, needle):
    a = an.empty()
    mutate(a)
    errs, _ = an.validate(a)
    assert any(needle in e for e in errs), errs


def test_count_as_text_is_a_warning_not_an_error():
    a = an.empty()
    a["goals"] = [_goal(text="Scan the 64 unscanned units")]
    errs, warns = an.validate(a)
    assert errs == [] and any("dated measurement" in w for w in warns)
    a["goals"][0]["measure"] = {"ref": "docs/reports/x.md", "date": "2026-12-10"}
    assert an.validate(a) == ([], [])


def test_delegated_ask_with_answer_to_is_valid():
    a = an.empty()
    a["asks"] = [{"id": "A-001", "date": "2026-12-10", "words": "proceed as you see fit",
                  "source": "chat", "kind": "delegation", "answer_to": "Q: 1a or 1b?",
                  "status": "delegated", "closed": {"date": "2026-12-10", "words": "ok"}}]
    assert an.validate(a)[0] == []


def test_hand_edited_anchor_without_history_is_invalid(root, operator):
    an.set_goal(root, 1, "Ship the anchor", "do it")
    a = _anchor(root)
    a["revision"] = 5
    (root / an.ANCHOR).write_text(yaml.safe_dump(a))
    _a, errs, _w = an.load(root)
    assert any("outside `fw anchor`" in e for e in errs)


# ── history ──────────────────────────────────────────────────────────────────

def test_every_change_keeps_the_previous_version(root, operator):
    an.set_goal(root, 1, "Ship the anchor", "goal one please", arcs=["focus"])
    an.set_goal(root, 2, "Keep asks", "and asks")
    an.park(root, "Watchtower redesign", "after the release", "park it")
    an.never(root, "auto-merge to master", "never that")
    an.confirm(root, "still right")
    a = _anchor(root)
    h = _history(root)
    assert a["revision"] == 5 and len(h) == 5
    assert [r["revision"] for r in h] == [1, 2, 3, 4, 5]
    assert h[0]["previous"] is None
    assert h[1]["previous"]["goals"][0]["text"] == "Ship the anchor"
    assert h[4]["previous"]["confirmed"] == "" and a["confirmed"]
    assert a["operator"]["words"] == "still right"
    assert [r["words"] for r in h] == ["goal one please", "and asks", "park it", "never that",
                                      "still right"]


def test_history_is_append_only_on_disk(root, operator):
    an.set_goal(root, 1, "Ship the anchor", "w1")
    before = (root / an.HISTORY).read_text()
    an.drop_goal(root, 1, "w2")
    assert (root / an.HISTORY).read_text().startswith(before)


def test_history_lives_in_its_own_file(root, operator):
    an.set_goal(root, 1, "Ship the anchor", "w1")
    an.set_goal(root, 1, "Ship it now", "w2")
    assert "previous" not in (root / an.ANCHOR).read_text()


def test_close_ask_records_operator_words(root, operator, tmp_path):
    f = tmp_path / "new.yaml"
    f.write_text(yaml.safe_dump({"goals": [_goal()], "asks": [
        {"id": "A-001", "date": "2026-12-01", "words": "add a show verb", "source": "chat",
         "status": "open", "serving_task": "T-5665"}]}))
    an.set_from_file(root, str(f), "here is the anchor")
    an.close_ask(root, "A-001", "done", "that is done")
    k = _anchor(root)["asks"][0]
    assert k["status"] == "done" and k["closed"]["words"] == "that is done"
    with pytest.raises(an.Refused, match="already done"):
        an.close_ask(root, "A-001", "dropped", "x")


def test_goal_rank_has_no_gaps(root, operator):
    with pytest.raises(an.Refused, match="--rank must be 1..1"):
        an.set_goal(root, 2, "x", "y")


def test_words_are_required(root, operator):
    with pytest.raises(an.Refused, match="--words is required"):
        an.set_goal(root, 1, "x", "  ")


# ── operator-only ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("call", [
    lambda r: an.set_goal(r, 1, "x", "y"),
    lambda r: an.park(r, "x", "y", "z"),
    lambda r: an.never(r, "x", "y"),
    lambda r: an.confirm(r, "y"),
    lambda r: an.set_question(r, "q?", "y"),
])
def test_agent_writes_are_refused(root, agent, call):
    with pytest.raises(an.Refused, match="operator's act"):
        call(root)
    assert not (root / an.ANCHOR).exists() and not (root / an.HISTORY).exists()


def test_ai_agent_env_is_refused_too(root, monkeypatch):
    monkeypatch.delenv("CLAUDECODE", raising=False)
    monkeypatch.setenv("AI_AGENT", "codex")
    with pytest.raises(an.Refused, match="operator's act"):
        an.set_goal(root, 1, "x", "y")


def test_agent_dry_run_writes_nothing(root, agent):
    res = an.set_goal(root, 1, "Ship the anchor", "y", dry_run=True)
    assert res["dry_run"] and res["anchor"]["revision"] == 1
    assert not (root / an.ANCHOR).exists() and not (root / an.HISTORY).exists()


def test_cli_refuses_agent_even_with_i_am_human(root, agent, monkeypatch, capsys):
    monkeypatch.setenv("PROJECT_ROOT", str(root))
    rc = an.main(["goal", "--rank", "1", "--text", "x", "--words", "y", "--i-am-human"])
    assert rc == 2 and "operator's act" in capsys.readouterr().err
    assert not (root / an.ANCHOR).exists()


@pytest.mark.parametrize("cmd", [
    "bin/fw anchor goal --rank 1 --text x --words y",
    "bin/fw anchor goal --rank 1 --text x --words y --i-am-human",
    "env -u CLAUDECODE bin/fw anchor park thing --reason r --words w",
    "bin/fw anchor close-ask A-001 --status done --words w",
    "bin/fw anchor set --file /tmp/a.yaml --words w",
    "python3 lib/anchor.py confirm --words w",
    "python3 -m lib.anchor never x --words w",
    "echo x >> .context/project/anchor-history.jsonl",
    "sed -i 's/a/b/' .context/project/anchor.yaml",
    "cp /tmp/x .context/project/anchor.yaml",
])
def test_bash_text_gate_refuses_agent_writes(cmd):
    assert sws.scan(cmd, cwd=str(ROOT), project_root=str(ROOT)), cmd


@pytest.mark.parametrize("cmd", [
    "bin/fw anchor show",
    "bin/fw anchor check",
    "bin/fw anchor history",
    "bin/fw anchor goal --help",
    "bin/fw anchor goal --rank 1 --text x --words y --dry-run",
    "cat .context/project/anchor.yaml",
])
def test_bash_text_gate_passes_reads_help_and_dry_run(cmd):
    assert not sws.scan(cmd, cwd=str(ROOT), project_root=str(ROOT)), cmd


@pytest.mark.parametrize("path", ["/tmp/proj/.context/project/anchor.yaml",
                                  "/tmp/proj/.context/project/anchor-history.jsonl"])
@pytest.mark.parametrize("tool", ["Write", "Edit"])
def test_write_edit_guard_refuses_the_anchor(tool, path):
    env = {k: v for k, v in os.environ.items()
           if k not in ("CLAUDECODE", "AI_AGENT", "FW_ALLOW_HUMAN_AC_TICK")}
    env["CLAUDECODE"] = "1"
    ti = {"file_path": path, "content": "x\n"} if tool == "Write" else \
        {"file_path": path, "old_string": "a", "new_string": "b"}
    p = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(
        {"tool_name": tool, "tool_input": ti}), capture_output=True, text=True, env=env)
    assert p.returncode == 2 and os.path.basename(path) in p.stderr


# ── show / check ─────────────────────────────────────────────────────────────

def _task(root, tid, arc=""):
    (root / ".tasks" / "active" / f"{tid}-x.md").write_text(
        f"---\nid: {tid}\nname: x\narc_id: {arc}\n---\n# {tid}\n")


def _focus(root, task="", arc=""):
    (root / ".context" / "working" / "focus.yaml").write_text(f"current_task: {task or 'null'}\n")
    (root / ".context" / "working" / "arc-focus.yaml").write_text(f"current_arc: {arc or 'null'}\n")


def test_show_prints_goals_first(root, operator):
    an.set_goal(root, 1, "Ship the anchor", "first")
    an.park(root, "Redesign", "later", "park")
    a, _e, w = an.load(root)
    out = an.render(a, an.load_history(root)[0], w)
    assert out.index("Goals (ranked):") < out.index("Check question") < out.index("Parked")
    assert '"first"' in out and "Recent changes:" in out


def test_check_nothing_to_check_without_anchor(root):
    assert an.check(root)[0] == 0


def test_check_task_serves_goal_via_its_arc(root, operator):
    an.set_goal(root, 1, "Ship the anchor", "w", arcs=["focus-anchor"])
    _task(root, "T-10", arc="focus-anchor")
    _focus(root, task="T-10", arc="focus-anchor")
    rc, lines = an.check(root)
    assert rc == 0 and any("serves goal 1 (via its arc focus-anchor)" in x for x in lines)
    assert any("Arc focus focus-anchor: serves goal 1" in x for x in lines)


def test_check_task_listed_on_goal_serves(root, operator):
    an.set_goal(root, 1, "Ship the anchor", "w", tasks=["T-11"])
    _focus(root, task="T-11")
    rc, lines = an.check(root)
    assert rc == 0 and any("serves goal 1 (listed on the goal)" in x for x in lines)


def test_check_mismatch_informs_with_exit_1(root, operator):
    an.set_goal(root, 1, "Ship the anchor", "w", arcs=["focus-anchor"])
    _task(root, "T-12", arc="other")
    _focus(root, task="T-12", arc="other")
    rc, lines = an.check(root)
    assert rc == 1
    assert any("serves no anchor goal" in x for x in lines)
    assert any("continue, park it, or change the anchor" in x for x in lines)


def test_check_names_the_session_focus_file(root, operator, monkeypatch):
    an.set_goal(root, 1, "Ship the anchor", "w", tasks=["T-13"])
    _focus(root, task="T-99")
    (root / ".context" / "working" / "focus.worker-a.yaml").write_text("current_task: T-13\n")
    monkeypatch.setenv("FW_SESSION_SCOPED_FOCUS", "1")
    monkeypatch.setenv("FW_FOCUS_SESSION_KEY", "worker-a")
    rc, lines = an.check(root)
    assert rc == 0 and any("session worker-a, focus.worker-a.yaml" in x for x in lines)


def test_check_invalid_anchor_exit_2(root):
    (root / ".context" / "project").mkdir(parents=True)
    (root / an.ANCHOR).write_text("goals: nope\n")
    assert an.check(root)[0] == 2


def test_cli_show_and_check_via_fw(root, operator):
    an.set_goal(root, 1, "Ship the anchor", "w", tasks=["T-14"])
    _focus(root, task="T-14")
    env = {**os.environ, "PROJECT_ROOT": str(root)}
    p = subprocess.run([str(ROOT / "bin" / "fw"), "anchor", "show"], capture_output=True,
                       text=True, env=env, cwd=str(root))
    assert p.returncode == 0 and "1. Ship the anchor" in p.stdout, p.stderr
    p = subprocess.run([str(ROOT / "bin" / "fw"), "anchor", "check"], capture_output=True,
                       text=True, env=env, cwd=str(root))
    assert p.returncode == 0 and "serves goal 1" in p.stdout, p.stdout + p.stderr
