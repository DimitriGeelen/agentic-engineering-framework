"""T-5908: one rule for where a Human criterion's block ends, so the note of a reviewer-derived tick
is always where the tick audit looks (010-termlink T-2837)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import human_ac_ticks as hat  # noqa: E402
from lib import verdict_ledger as vl  # noqa: E402
from lib.criterion_block import block_end  # noqa: E402
from lib.delegation import human_criteria  # noqa: E402
from test_t3579_verdict_ledger import (  # noqa: E402,F401
    TASK, TASTE, _git, _rec, _task, _worker_attributed_reviewer, hermetic_review_env, root)

TEMPLATE = ("\n# Shell commands that MUST pass before work-completed. One per line.\n"
            "# Lines starting with # are comments.\n")
SECOND = "\n- [ ] [REVIEW] The closing note reads clearly\n  **Expected:** plain words\n"


def _tick(root, criteria):
    """The reviewer path: task, green verdict, apply, commit. -> (apply result, task file)."""
    f = _task(root, criteria)
    _rec(root)
    res = vl.apply(TASK, root)
    assert [t["ac"] for t in res["ticked"]] == [1], res
    return res, f


def _commit(root):
    """The tick committed by an agent: only the reviewer verdict can license it."""
    who = {"GIT_AUTHOR_NAME": "w", "GIT_AUTHOR_EMAIL": "w@aef.local",
           "GIT_COMMITTER_NAME": "w", "GIT_COMMITTER_EMAIL": "w@aef.local"}
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", f"{TASK}: tick", env=who)


def _note_line(text):
    hits = [i for i, ln in enumerate(text.split("\n")) if "**Reviewer verdict:**" in ln]
    assert len(hits) == 1, text
    return hits[0]


def _move_note_behind_template(f):
    """The layout before T-5908: the note after the last `#` template line."""
    lines = f.read_text().split("\n")
    note = lines.pop(_note_line("\n".join(lines)))
    last = max(i for i, ln in enumerate(lines) if ln.startswith("# "))
    lines.insert(last + 1, note)
    f.write_text("\n".join(lines))


@pytest.mark.parametrize("tail", [TEMPLATE, "\n<!-- guidance\n  - [ ] sample\n-->\n" + TEMPLATE,
                                  TEMPLATE + SECOND, "", SECOND],
                         ids=["template", "comment+template", "template+second", "plain", "second"])
def test_reviewer_tick_passes_the_tick_audit(root, tail):
    _res, f = _tick(root, TASTE + tail)
    lines = f.read_text().split("\n")
    at = _note_line(f.read_text())
    assert lines[at - 1] == "  **If not:** note it"     # directly under the criterion's own lines
    _commit(root)
    rc, out = hat.audit(root, "2000-01-01")
    assert rc == 0, out


def test_note_behind_template_lines_is_what_the_audit_cannot_see(root):
    """Control: the reported shape fails, so the test above passes because of the placement."""
    _res, f = _tick(root, TASTE + TEMPLATE)
    _move_note_behind_template(f)
    _commit(root)
    rc, out = hat.audit(root, "2000-01-01")
    assert rc == 2 and any(TASK in ln for ln in out if ln.startswith("FAIL")), out


def test_a_note_written_before_the_fix_is_still_read_and_released(root):
    """An active task may carry the old layout: its close must not start failing."""
    res, f = _tick(root, TASTE + TEMPLATE)
    _move_note_behind_template(f)
    assert vl.provenance_mismatches(root, TASK, f.read_text()) == []
    again = vl.apply(TASK, root)
    assert not again["refused"] and not again["withdrawn"], again
    assert vl.release(TASK, 1, "operator approves", root)["verdict_id"] == res["ticked"][0]["verdict_id"]
    assert "Reviewer verdict:" not in f.read_text()


def test_escalation_note_uses_the_same_place(root):
    f = _task(root, TASTE + TEMPLATE)
    crit = human_criteria(f.read_text())[0]
    vl._route_to_operator(root, f, f.read_text(), crit,
                          {"id": "V-esc", "reviewer": "r", "rung": 1, "guidance": "g", "task": TASK,
                           "ac": 1, "escalate_class": "sovereignty"})
    lines = f.read_text().split("\n")
    at = next(i for i, ln in enumerate(lines) if "Reviewer escalation (V-esc" in ln)
    assert lines[at - 1] == "  **If not:** note it"
    assert vl.criterion_digest(human_criteria(f.read_text())[0]) == vl.criterion_digest(crit)


def test_the_note_changes_neither_digest_nor_tick_key(root):
    f = _task(root, TASTE + TEMPLATE)
    before = f.read_text()
    _rec(root)
    vl.apply(TASK, root)
    after = f.read_text()
    assert [vl.criterion_digest(c) for c in human_criteria(before)] \
        == [vl.criterion_digest(c) for c in human_criteria(after)]
    keys = [[k for k, _t, _a in hat.boxes(hat._human_section(t))] for t in (before, after)]
    assert keys[0] == keys[1]


@pytest.mark.parametrize("body,own", [
    ("- [ ] a\n  s\n\n# t\n  x", 2),
    ("- [ ] a\n  s\n- [ ] b", 2),
    ("- [ ] a\n<!-- c\n# in comment\n- [ ] in comment\n-->\n  s\n\n", 6),
    ("- [ ] a\n  s\n<!-- one line -->\n\n", 2),
    ("- [ ] a\n  # indented is the criterion's own\n  s\n### Next", 3),
    ("- [ ] a\n\n\n", 1),
    ("- [ ] a\n<!-- never closed\n  s", 1),
])
def test_block_end(body, own):
    assert block_end(body.split("\n"), 0) == own


def test_block_end_stops_at_the_limit():
    assert block_end(["- [ ] a", "  s", "  t"], 0, 2) == 2


def test_both_modules_use_the_shared_rule(monkeypatch):
    calls = []

    def spy(lines, start, limit=None):
        calls.append(start)
        return block_end(lines, start, limit)
    text = "## Acceptance Criteria\n\n### Human\n" + TASTE
    monkeypatch.setattr(hat, "block_end", spy)
    hat.boxes(hat._human_section(text))
    assert len(calls) == 1
    hat.delegation_cites(text)
    assert len(calls) == 3      # its own walk, and `boxes` for the keys
    monkeypatch.setattr(vl.criterion_block, "block_end", spy)
    crit = human_criteria(text)[0]
    vl._annotation(text.split("\n"), crit)
    assert len(calls) == 4
