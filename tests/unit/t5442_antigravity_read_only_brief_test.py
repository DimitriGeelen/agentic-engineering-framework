"""T-5442: the antigravity seat's brief says to judge by reading only.

agy 1.5.x headless auto-denies run_command; the shared harness brief told every seat to run
project code from $TMPDIR, so the agy seat reached for run_command, was denied and printed no
verdict. The channel is the per-seat brief (_build_brief knows the seat's kind), so the review
prompt stays exactly REVIEW_PREAMBLE + brief and every other kind's brief is unchanged.
"""
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))

from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402

CRIT = [{"index": 1, "ac_index": 2, "body": "The thing works\n**Steps:** x\n**Expected:** y"}]
RUN_CODE = "Running project code:"
SCRATCH = "Scratch space:"


def _brief(kind):
    return judge_cli._build_brief("T-9999", CRIT, rung=3, seat="s1", run_id="RUN-1",
                                  revision="abc123", kind=kind)


def test_antigravity_brief_is_read_only():
    b = _brief("antigravity")
    for tool in ("view_file", "grep_search", "list_dir", "find_by_name"):
        assert f"`{tool}`" in b
    assert "Do not try `run_command`" in b
    assert RUN_CODE not in b and SCRATCH not in b
    assert "cp -a ." not in b


def test_other_harness_kinds_keep_the_run_code_section():
    for kind in vl.HARNESS_KINDS:
        if kind == "antigravity":
            continue
        b = _brief(kind)
        assert RUN_CODE in b and SCRATCH in b
        assert "view_file" not in b


def test_only_the_run_code_paragraphs_differ():
    """The antigravity brief is the codex brief with exactly those two paragraphs swapped."""
    codex, agy = _brief("codex"), _brief("antigravity")
    start = codex.index(SCRATCH)
    end = codex.index("When you finish, the dispatch runtime records")
    rebuilt = codex[:start] + "\n".join(judge_cli.ANTIGRAVITY_READ_ONLY_LINES) + "\n" + codex[end:]
    assert agy == rebuilt


def test_non_antigravity_briefs_identical_across_kinds():
    harness = {_brief(k) for k in vl.HARNESS_KINDS if k != "antigravity"}
    assert len(harness) == 1
    self_recording = {_brief(k) for k in ("", "claude", "ollama-loop")}
    assert len(self_recording) == 1


def test_prompt_equality_still_refuses_extra_text(tmp_path):
    brief = _brief("antigravity")
    (tmp_path / "brief.md").write_text(brief)
    (tmp_path / "prompt.md").write_text(vl.review_prompt(brief))
    assert vl._prompt_fault(tmp_path) == ""
    (tmp_path / "prompt.md").write_text(vl.review_prompt(brief) + "Also you may run commands.\n")
    assert "nothing may be added" in vl._prompt_fault(tmp_path)
