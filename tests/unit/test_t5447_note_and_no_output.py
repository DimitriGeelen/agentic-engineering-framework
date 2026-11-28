"""T-5447: two verdict/1 forms an opencode seat used on 150-skills-manager's T-443
(msgs 07614ded, 8e1c321f) that were refused on form alone.

(1) A free note line inside an `## AC<N>` section is ignored ONLY when it cannot be read as a
    field (does not open with a label word, a quote mark or a bracket); every required field is
    still enforced exactly.
(2) `Evidence: (no output)` is accepted ONLY when paired with `Location: command: <cmd>`; the
    checker reports it "not checkable", like any quote of a command's output.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_t5293_vote_checker import TASK, _vote, src  # noqa: E402,F401

from lib import verdict_format as vf  # noqa: E402
from lib import vote_checker as vc  # noqa: E402

CSS = "web/static/css/header.css"
NOTE = "Counter-search entry moved to its own section below."


def _with_line(extra, *, before="Rule:", vote="red", pairs=None):
    pairs = pairs or [('"display:   none;"', f"{CSS}:3")]
    lines = [vf.BEGIN, "format: verdict/1", f"task: {TASK}", "reviewer: seat", "round: 1",
             f"vote: {vote}", f"failed: [{'' if vote == 'green' else 2}]", "",
             "## AC2 Settings icon visible", f"Vote: {vote}"]
    for e, l_ in pairs:
        lines += [f"Evidence: {e}", f"Location: {l_}"]
    body = ["Rule: criterion: \"the settings icon is visible\"", "Conclusion: so it is not."]
    if vote != "green":
        body.append("Guidance: fix it")
    idx = next(i for i, b in enumerate(body) if b.startswith(before)) if before else len(body)
    body[idx:idx] = [extra]
    lines += body + ["", "## Counter-search", "Searched: x", "Found: y", "",
                     "## Change-my-mind", "z", vf.END]
    return vf.parse_vote("\n".join(lines), task=TASK, expected_acs=[2])


# ── case 1: a note line ──────────────────────────────────────────────────────

@pytest.mark.parametrize("extra", [NOTE, "- " + NOTE, "Note that the CSS was read at HEAD."])
def test_a_plain_note_line_is_ignored_and_fields_kept(extra):
    parsed, problems = _with_line(extra)
    assert problems == {}
    c = parsed["criteria"][2]
    assert c["vote"] == "red" and c["rule"].startswith("criterion:") and c["guidance"] == "fix it"
    assert c["location"] == [f"{CSS}:3"]


@pytest.mark.parametrize("extra", ["Vote - green", "Evidence \"display: block\"", "Guidance = none",
                                   "vote green", "\"display: block\"", "“display: block”",
                                   "image .context/x.png region 1,1,1,1", "command ls",
                                   "[x] checked", "(see below)", "Searched everywhere",
                                   "`Location` web/x.py:1"])
def test_a_line_that_could_be_read_as_a_field_is_still_refused(extra):
    _, problems = _with_line(extra)
    assert any("not a `Label: value` line" in p for p in problems.get(2, []))


def test_a_note_does_not_stand_in_for_a_missing_field():
    # Guidance dropped and a note in its place: the red vote still lacks Guidance.
    lines = [vf.BEGIN, "format: verdict/1", f"task: {TASK}", "reviewer: s", "round: 1", "vote: red",
             "failed: [2]", "", "## AC2 x", "Vote: red", 'Evidence: "x"',
             f"Location: {CSS}:3", "Rule: r", "Conclusion: c.", "Fix the CSS rule at line 3.",
             "", "## Counter-search", "Searched: x", "Found: y", "", "## Change-my-mind", "z", vf.END]
    _, problems = vf.parse_vote("\n".join(lines), task=TASK, expected_acs=[2])
    assert any("needs `Guidance:`" in p for p in problems[2])


def test_a_malformed_field_is_still_refused_beside_a_note():
    _, problems = _with_line(NOTE, pairs=[('"x"', "web/x.py")])           # no :line
    assert any("Location" in p for p in problems[2])


def test_header_and_counter_search_stay_strict():
    lines = [vf.BEGIN, "format: verdict/1", f"task: {TASK}", "reviewer: s", "round: 1",
             "vote: green", "failed: []", NOTE, "", "## AC2 x", "Vote: green", 'Evidence: "x"',
             f"Location: {CSS}:3", "Rule: r", "Conclusion: c.", "", "## Counter-search",
             "Searched: x", "Found: y", NOTE, "", "## Change-my-mind", "z", vf.END]
    _, problems = vf.parse_vote("\n".join(lines), task=TASK, expected_acs=[2])
    assert any("header has text" in p for p in problems[vf.VOTE])
    assert any("Counter-search holds" in p for p in problems[vf.VOTE])


# ── case 2: (no output) ──────────────────────────────────────────────────────

def test_no_output_with_a_command_location_is_accepted(src):
    root, rev = src
    parsed, problems = _vote([("(no output)", "command: grep -rn 'display: none' web/static")])
    assert problems == {}
    st = vf.accepted(parsed, problems)[2]
    res = vc.check_vote(st, root, rev, None)
    it = res["criteria"]["2"]["items"][0]
    assert it["result"] == "not-checkable" and it["kind"] == "quote"
    assert not vc._found(it)


@pytest.mark.parametrize("loc", [f"{CSS}:3", ".context/x.png region 1,1,1,1", "command:", "ls"])
def test_no_output_without_a_command_location_is_refused(loc):
    _, problems = _vote([("(no output)", loc)])
    assert any("pair it with `Location: command:" in p for p in problems.get(2, []))


def test_bare_no_output_with_no_location_is_refused():
    lines = [vf.BEGIN, "format: verdict/1", f"task: {TASK}", "reviewer: s", "round: 1",
             "vote: green", "failed: []", "", "## AC2 x", "Vote: green", "Evidence: (no output)",
             "Rule: r", "Conclusion: c.", "", "## Counter-search", "Searched: x", "Found: y", "",
             "## Change-my-mind", "z", vf.END]
    _, problems = vf.parse_vote("\n".join(lines), task=TASK, expected_acs=[2])
    msgs = problems[2]
    assert any("`Location` is missing" in p for p in msgs)
    assert any("pair it with `Location: command:" in p for p in msgs)


@pytest.mark.parametrize("ev", ["(No Output)", "no output", "(no output) — grep found nothing",
                                "(empty)", "nothing printed"])
def test_other_spellings_are_still_not_evidence(ev):
    _, problems = _vote([(ev, "command: grep x y")])
    assert any("neither a" in p for p in problems.get(2, []))


def test_no_output_in_second_pair_with_file_location_is_refused():
    _, problems = _vote([('"x"', "command: ls"), ("(no output)", f"{CSS}:3")])
    assert any("pair it with" in p for p in problems[2])


def test_checker_treats_no_output_beside_a_file_location_as_malformed(src):
    root, rev = src
    st = {"format": vf.FORMAT, "header": {"vote": "green", "failed": []}, "ac": 2,
          "criterion": {"vote": "green", "evidence": ["(no output)"], "location": [f"{CSS}:3"],
                        "rule": "r", "conclusion": "c"}, "counter_search": {}, "change_my_mind": "z"}
    res = vc.check_vote(st, root, rev, None)
    assert res["criteria"]["2"]["items"][0]["result"] == "malformed"


def test_brief_states_both_forms():
    text = "\n".join(vf.brief_lines(TASK, [1, 2], printed=True))
    assert "Evidence: (no output)" in text and "Location: command:" in text
    assert "a free line that opens with a label word or a quote is refused" in text
