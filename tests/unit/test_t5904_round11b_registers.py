"""T-5904 round 11b — the registers of the project are compared, but a later commit that changes nothing else is no new
work of the task (operator ruling 2026-12-26): N5 (task file)."""
from __future__ import annotations

import pytest

from test_t5892_commit_record_framing import TID, fresh_memos, repo  # noqa: F401
from test_t5904_round5_content import Z
from test_t5904_staleness import (BASE, F, FAR, MINE, WORK, commit, no_kept_merges, reviewed, stale,  # noqa: F401
                                  why)

from lib import verdict_ledger as vl

LEARNINGS, DECISIONS, CONCERNS = (f".context/project/{n}.yaml" for n in ("learnings", "decisions", "concerns"))
REGISTERS = [".context/concerns.yaml", *(f".context/project/{n}.yaml" for n in (
    "assumptions", "concerns", "decisions", "learnings", "patterns", "practices"))]
MESSAGES = pytest.mark.parametrize("message", [f"{TID}: note", f"T-2: note, see {TID}"], ids=["its own", "names it"])


def entries(*ids: int, **changed: str) -> str:
    return "learnings:\n" + "".join(
        f"- id: L-{i}\n  learning: {changed.get(f'L{i}', f'what {i} says')}\n  task: T-{i}\n" for i in ids)


def test_these_are_the_registers():
    assert vl._PROJECT_REGISTERS == {*REGISTERS}
    assert not any(vl._left_out(f, vl._NOT_WORK) for f in REGISTERS)      # compared


def delivered(repo) -> str:
    """The task delivers L-2, others record L-3 before the review."""
    commit(repo, "T-1: a", {F: BASE, LEARNINGS: entries(1)})
    commit(repo, f"{TID}: work", {F: WORK, LEARNINGS: entries(1, 2)}, who=MINE)
    return commit(repo, "T-9: note", {LEARNINGS: entries(1, 2, 3)})


# ── what stands ──────────────────────────────────────────────────────────────


@MESSAGES
@pytest.mark.parametrize("path", REGISTERS)
def test_a_commit_on_a_register_alone_stands(repo, path, message):
    commit(repo, "T-1: a", {path: entries(1)})
    rev = reviewed(repo)
    commit(repo, message, {path: entries(1, 2)}, who=MINE)
    assert stale(repo, rev) is None


@MESSAGES
def test_a_decision_and_a_concern_in_one_commit_stand(repo, message):
    commit(repo, "T-1: a", {DECISIONS: entries(1), CONCERNS: entries(1)})
    rev = reviewed(repo)
    commit(repo, message, {DECISIONS: entries(1, 2), CONCERNS: entries(1, 2)}, who=MINE)
    assert stale(repo, rev) is None


@MESSAGES
def test_a_register_with_state_and_a_release_artifact_stands(repo, message):
    rev = reviewed(repo)
    commit(repo, message, {LEARNINGS: entries(1), ".context/working/x": "1\n", "dist/x": "1\n"}, who=MINE)
    assert stale(repo, rev) is None


# ── what does not ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("message", [f"{TID}: reword", f"T-2: reword, see {TID}", "T-2: reword"])
@pytest.mark.parametrize("text", [entries(1, 2, 3, L2="something else"), entries(1, 3)], ids=["edited", "dropped"])
def test_an_entry_the_task_delivered_is_protected(repo, message, text):
    rev = delivered(repo)
    commit(repo, message, {LEARNINGS: text}, who=MINE)
    assert f"{LEARNINGS} no longer has" in why(repo, rev)       # by content, not by who touched it


@pytest.mark.parametrize("message", [f"{TID}: note", f"T-2: note, see {TID}", "T-2: note"])
def test_an_entry_added_at_the_end_after_the_task_delivered_one_is_refused(repo, message):
    """What the content check costs here. The lines next to the reviewed change are asked for too, and all that was
    added at the end of the file since before the task's work is one change, so its neighbour is the end of the file.
    Pinned so that it stays visible; a change of this answer is a change of the rule."""
    rev = delivered(repo)
    commit(repo, message, {LEARNINGS: entries(1, 2, 3, 4)}, who=MINE)
    assert f"{LEARNINGS} no longer has" in why(repo, rev)


@pytest.mark.parametrize("other", [F, Z, ".context/arcs/x.yaml", ".context/qa/x.md", ".context/project/controls.yaml",
                                   ".context/project/learnings.yaml.bak"])
def test_a_register_with_anything_else_counts(repo, other):
    rev = reviewed(repo)
    sha = commit(repo, f"{TID}: more", {LEARNINGS: entries(1), other: FAR}, who=MINE)
    assert f"{TID} work changed after reviewed revision {rev[:9]} (commit {sha[:9]} touches {other})" in why(repo, rev)


def test_a_commit_that_names_the_task_on_a_register_and_a_reviewed_file_counts(repo):
    rev = reviewed(repo)
    commit(repo, f"T-2: on, see {TID}", {LEARNINGS: entries(1), F: FAR})
    assert f"touches {F} and names {TID}" in why(repo, rev)
