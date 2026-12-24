"""T-5732 — a risk keyword inside a path to a document or data file is a mention, not an act
(832, be.115: a review was routed to the operator because a map is named after the escalation
map). Keywords in prose, commands, flags, env names and script paths still fire."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import mention_mark as mm  # noqa: E402
from lib.delegation import (MENTION_PATH_EXTENSIONS, OPERATOR_ONLY, REVIEWER_JUDGES,  # noqa: E402
                            classify, human_criteria, mask_mention_paths, risk_hit)

from test_t3579_verdict_ledger import (  # noqa: E402,F401  (fixtures + autouse)
    TASK, _task, _text, _worker_attributed_reviewer, hermetic_review_env, root,
)

MAP = "docs/maps/tier0-escalation.bpmn"


def _md(title, steps="Look at it"):
    return (f"- [ ] [REVIEW] {title}\n  **Steps:**\n  1. {steps}\n"
            f"  **Expected:** the layout is tidy\n  **If not:** note it\n")


def _crit(title, steps="Look at it"):
    text = f"## Acceptance Criteria\n\n### Human\n{_md(title, steps)}\n## Verification\n"
    return human_criteria(text)[0]


@pytest.fixture()
def operator(monkeypatch):
    monkeypatch.delenv("CLAUDECODE", raising=False)
    monkeypatch.delenv("AI_AGENT", raising=False)


# ── 832's case ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("cite", [
    MAP, f"`{MAP}`", f"{MAP}.", f"({MAP}),", f"[the map]({MAP})", f"**{MAP}**", f"{MAP}:12",
    "tier0-escalation.bpmn", "`tier-0.xlsx`", "docs/maps/TIER0-MAP.BPMN",
    f"http://192.0.2.7:3000/file/{MAP}",
])
def test_map_path_with_the_tier0_keyword_is_reviewer_judged(cite):
    for c in (_crit(f"The map {cite} reads clearly"), _crit("The map reads clearly", f"Open {cite}")):
        assert risk_hit(c) == ("", "")
        cl = classify(c)
        assert cl.cls not in ("tier0-or-bypass", "act-in-the-world", "sovereignty-field")
        assert cl.delegation_class == REVIEWER_JUDGES


@pytest.mark.parametrize("ext", MENTION_PATH_EXTENSIONS)
def test_every_document_extension_is_masked(ext):
    assert risk_hit(_crit(f"Compare docs/tier0-map.{ext} with the page")) == ("", "")


# ── controls: a real request still goes to the operator ──────────────────────

@pytest.mark.parametrize("title,hit", [
    ("Now run `bin/fw tier0 approve`", "fw tier0"),
    ("Then push with --force", "--force"),
    ("Start it with FW_ALLOW_X=1", "FW_ALLOW_X"),
    ("Start it with FW_ALLOW_X=docs/tier0.md", "FW_ALLOW_X"),
    ("Close with --skip-rca=docs/reports/a.md", "--skip-rca"),
    ("Close with --skip-rca.md", "--skip-rca"),
    ("Please run scripts/force-push.sh", "force-push"),
    ("Please run scripts/tier0-ok.py", "tier0"),
    ("Please run ./scripts/tier0.bash", "tier0"),
    ("Please run tools/tier0.js", "tier0"),
    ("Please run tools/tier0.mjs", "tier0"),
    ("Please run bin/tier0", "tier0"),
    ("Grant tier0,docs/maps/a.bpmn", "tier0"),
    (f"Read {MAP} and give the Tier 0 approval it describes", "Tier 0"),
    # a space ends a token: only `escalation.xlsx` is a path here (documented limit)
    ("The sheet maps/Tier-0 escalation.xlsx reads clearly", "Tier-0"),
])
def test_real_requests_stay_operator_only(title, hit):
    c = _crit(title)
    assert risk_hit(c) == ("tier0-or-bypass", hit)
    assert classify(c).delegation_class == OPERATOR_ONLY


# ── the other risk classes ───────────────────────────────────────────────────

@pytest.mark.parametrize("masked,real,cls,hit,route", [
    ("The export data/bvp_scores.json matches the page", "Set bvp_scores on the page",
     "sovereignty-field", "bvp_scores", OPERATOR_ONLY),
    ("The picture shots/login.png matches the page", "Do the login on the page",
     "act-in-the-world", "login", OPERATOR_ONLY),
    ("The picture shots/production.png matches the page", "Check the production page",
     "act-outcome-observable", "production", REVIEWER_JUDGES),
])
def test_other_risk_classes_masked_and_unmasked(masked, real, cls, hit, route):
    assert risk_hit(_crit(masked)) == ("", "")
    c = _crit(real)
    assert risk_hit(c) == (cls, hit)
    assert (classify(c).cls, classify(c).delegation_class) == (cls, route)


# ── the mask itself ──────────────────────────────────────────────────────────

def test_mask_keeps_length_and_everything_outside_the_path():
    s = f"force {MAP} push\n  `a/b.md` --force scripts/x.sh"
    out = mask_mention_paths(s)
    assert len(out) == len(s)
    assert out == "force xxxx/xxxx/xxxxx-xxxxxxxxxx.xxxx push\n  `x/x.xx` --force scripts/x.sh"


def test_hit_that_reaches_into_a_path_is_reported_in_the_original_text():
    assert risk_hit(_crit("Then install docs/tool.md")) == ("act-outcome-observable", "install d")


# ── mention marks see the same hit ───────────────────────────────────────────

def test_mark_has_nothing_to_bind_to_on_a_masked_criterion(root, operator):
    _task(root, _md(f"The map {MAP} reads clearly"))
    with pytest.raises(mm.Refused, match="no risk keyword"):
        mm.record(root, TASK, 1, "tier0", "a file name")
    assert mm.candidates(root) == []


def test_old_mark_on_a_masked_criterion_is_inert(root, operator, monkeypatch):
    """Recorded before T-5732, when the path fired; now nothing fires and nothing changes."""
    _task(root, _md(f"The map {MAP} reads clearly"))
    c = human_criteria(_text(root))[0]
    with monkeypatch.context() as m:
        m.setattr("lib.delegation.mask_mention_paths", lambda t: t)
        mm.record(root, TASK, 1, "tier0", "a file name")
    row, why = mm.active_mark(root, TASK, c)
    assert row is None and "no risk keyword fires" in why
    assert classify(c).delegation_class == REVIEWER_JUDGES


def test_mark_still_binds_when_the_keyword_is_in_prose(root, operator):
    """The mark lifts the prose hit; the path that repeats the word (and carries another risk
    word) is not cut open into a new hit."""
    _task(root, _md("The Tier0 section and docs/login/Tier0-map.md read clearly"))
    c = human_criteria(_text(root))[0]
    assert classify(c).delegation_class == OPERATOR_ONLY
    assert ">>Tier0<< section" in mm.candidates(root)[0]["context"]
    row = mm.record(root, TASK, 1, "Tier0", "a section name")
    assert mm.active_mark(root, TASK, c) == (row, "")
