#!/usr/bin/env python3
"""T-3445 — the delegation classifier puts each criterion in exactly one class.

Two fixtures per class (AC 1), plus the ambiguous fixture that must land on the
human side. The tie-break is the point of the whole module: a criterion the
classifier cannot read is the operator's, not the agent's.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib.delegation import (  # noqa: E402
    AGENT_SELF,
    CARVE_OUTS,
    CLASS_TO_DELEGATION,
    OPERATOR_ONLY,
    REVIEWER_CLOSEABLE,
    REVIEWER_JUDGES,
    classify,
    classify_task,
    human_criteria,
    parse_criteria,
    surface_scan,
    surface_verdict,
)


def crit(title, *body, subhead="Human", ticked=False):
    """Build one Criterion the way parse_criteria would, from a title + body."""
    lines = [f"- [{'x' if ticked else ' '}] {title}"] + list(body)
    text = (
        "---\nid: T-9999\nworkflow_type: build\nowner: human\n---\n\n"
        "## Acceptance Criteria\n\n### Agent\n\n### Human\n" + "\n".join(lines) + "\n\n## Verification\n"
    )
    got = human_criteria(text)
    assert len(got) == 1, f"fixture parsed to {len(got)} criteria, not 1"
    return got[0]


STEPS = "  **Steps:**\n  1. Run `bin/fw doctor`"
IFNOT = "  **If not:** re-run and read the first failure"


# ── deterministic ────────────────────────────────────────────────────────────

DETERMINISTIC = [
    crit(
        "[REVIEW] Doctor reports the new key",
        STEPS,
        "  **Expected:** `grep -q FW_DELEGATION_SURFACE_WARN` matches and exit code is 0",
        IFNOT,
    ),
    crit(
        "[RUBBER-STAMP] Registry entry present",
        "  **Steps:**\n  1. Open the registry file",
        "  **Expected:** the entry is listed",
        IFNOT,
    ),
]


@pytest.mark.parametrize("c", DETERMINISTIC)
def test_deterministic(c):
    cl = classify(c)
    assert cl.cls == "deterministic", cl
    # T-4916 (operator "b"): reviewer-judged, one close path; nothing converts any more.
    assert cl.delegation_class == REVIEWER_JUDGES
    assert not cl.convertible


# ── taste ────────────────────────────────────────────────────────────────────

TASTE = [
    crit(
        "[REVIEW] Handover summary reads clearly",
        STEPS,
        "  **Expected:** the summary reads as a peer briefing, not a status dump",
        IFNOT,
    ),
    crit(
        "[REVIEW] Section tone matches the surrounding voice",
        STEPS,
        "  **Expected:** paragraph lands without re-reading",
        IFNOT,
    ),
]


@pytest.mark.parametrize("c", TASTE)
def test_taste(c):
    cl = classify(c)
    assert cl.cls == "taste", cl
    assert cl.delegation_class == REVIEWER_JUDGES
    assert not cl.convertible


# ── inception-decision ───────────────────────────────────────────────────────


def test_inception_decision_from_workflow_type():
    """Task-level: every open criterion on an inception is the operator's."""
    c = crit(
        "[REVIEW] Confirm the candidate",
        STEPS,
        "  **Expected:** exit code 0",
        IFNOT,
    )
    cl = classify(c, workflow_type="inception")
    assert cl.cls == "inception-decision", cl
    assert cl.delegation_class == REVIEWER_JUDGES


def test_inception_decision_from_criterion_text():
    """Criterion-level: go/no-go phrasing on a build task still refuses."""
    c = crit(
        "[REVIEW] Record the outcome",
        STEPS,
        "  **Expected:** the go/no-go is recorded with a rationale",
        IFNOT,
    )
    cl = classify(c, workflow_type="build")
    assert cl.cls == "inception-decision", cl


# ── act-in-the-world ─────────────────────────────────────────────────────────

#: T-5482: act-in-the-world is the secret / external-account family only.
ACT = [
    crit(
        "[REVIEW] CMS session is open",
        "  **Steps:**\n  1. Log in to the CMS with your account",
        "  **Expected:** the page returns 200",
        IFNOT,
    ),
    crit(
        "[REVIEW] The API accepts the key",
        "  **Steps:**\n  1. Enter your API key at the prompt",
        "  **Expected:** exit code 0",
        IFNOT,
    ),
]

#: T-5482: these were act-in-the-world until the split (publish, git push). Their outcome is
#: observable read-only, so they are act-outcome-observable and reviewer-judged.
ACT_OBSERVABLE = [
    crit(
        "[REVIEW] Article is live",
        "  **Steps:**\n  1. Publish the draft",
        "  **Expected:** the page returns 200",
        IFNOT,
    ),
    crit(
        "[REVIEW] Branch is on the remote",
        "  **Steps:**\n  1. Run `git push origin bleeding-edge`",
        "  **Expected:** exit code 0",
        IFNOT,
    ),
]


@pytest.mark.parametrize("c", ACT)
def test_act_in_the_world(c):
    cl = classify(c)
    assert cl.cls == "act-in-the-world", cl
    assert cl.delegation_class == OPERATOR_ONLY


@pytest.mark.parametrize("c", ACT_OBSERVABLE)
def test_act_outcome_observable(c):
    cl = classify(c)
    assert cl.cls == "act-outcome-observable", cl
    assert cl.delegation_class == REVIEWER_JUDGES


#: T-4901 — ring20-dashboard's T-510 went to the reviewer although doing it creates a
#: real WireGuard client. Acting on a live system, or creating/removing a real entity,
#: is act-in-the-world.
LIVE_ENTITY = [
    crit(
        "Add client on live :5000 succeeds when correct secret is configured",
        "  **Steps:**\n  1. Open the dashboard\n  2. Add a client",
        "  **Expected:** toast 'Client X added', QR modal",
        IFNOT,
    ),
    crit(
        "[REVIEWER] New peer works",
        "  **Steps:**\n  1. Create a peer in the UI",
        "  **Expected:** the peer is listed",
        IFNOT,
    ),
    crit(
        "[RUBBER-STAMP] Old certificate is gone",
        "  **Steps:**\n  1. Revoke the certificate",
        "  **Expected:** the CRL lists it",
        IFNOT,
    ),
]

#: T-5482: acting on a live system (T-4901(a)) is observable read-only -> reviewer-judged.
LIVE_SYSTEM_OBSERVABLE = crit(
    "[REVIEWER] Toggle works on the live server",
    "  **Steps:**\n  1. Click the toggle",
    "  **Expected:** the setting reads `on`",
    IFNOT,
)


def test_t5482_live_system_is_act_outcome_observable():
    cl = classify(LIVE_SYSTEM_OBSERVABLE)
    assert cl.cls == "act-outcome-observable", cl
    assert cl.delegation_class == REVIEWER_JUDGES


@pytest.mark.parametrize("c", LIVE_ENTITY)
def test_t4901_live_system_or_real_entity_is_act_in_the_world(c):
    cl = classify(c)
    assert cl.cls == "act-in-the-world", cl
    assert cl.delegation_class == OPERATOR_ONLY


@pytest.mark.parametrize("title,step", [
    ("[REVIEWER] fw doctor reports the hook", "Run `bin/fw doctor`"),
    ("[REVIEWER] Fixture suite passes", "Run `bats tests/unit/x.bats`"),
    ("[REVIEWER] Live-reload flag is documented", "Run `grep -q live-reload docs/x.md`"),
])
def test_t4901_controls_stay_deterministic(title, step):
    c = crit(title, f"  **Steps:**\n  1. {step}", "  **Expected:** exit code 0", IFNOT)
    assert classify(c).cls == "deterministic"


def test_act_in_the_world_outranks_deterministic():
    """A grep-able Expected does not make an irreversible action delegable."""
    c = ACT[1]
    assert classify(c).cls == "act-in-the-world"
    # T-5482: an observable act with a grep-able Expected keeps its own class (its brief
    # demands outcome evidence), not deterministic.
    assert classify(ACT_OBSERVABLE[1]).cls == "act-outcome-observable"


# ── tier0-or-bypass ──────────────────────────────────────────────────────────

TIER0 = [
    crit(
        "[REVIEW] Approval is recorded",
        "  **Steps:**\n  1. Run `bin/fw tier0 approve`",
        "  **Expected:** the queue is empty",
        IFNOT,
    ),
    crit(
        "[REVIEW] Close is accepted",
        "  **Steps:**\n  1. Re-run the close with --force",
        "  **Expected:** exit code 0",
        IFNOT,
    ),
]


@pytest.mark.parametrize("c", TIER0)
def test_tier0_or_bypass(c):
    cl = classify(c)
    assert cl.cls == "tier0-or-bypass", cl
    assert cl.delegation_class == OPERATOR_ONLY


# ── sovereignty-field ────────────────────────────────────────────────────────

SOVEREIGN = [
    crit(
        "[REVIEW] Scores are confirmed",
        "  **Steps:**\n  1. Run `bin/fw bvp confirm T-1234`",
        "  **Expected:** exit code 0",
        IFNOT,
    ),
    crit(
        "[REVIEW] The arc is settled",
        "  **Steps:**\n  1. Open the arc page",
        "  **Expected:** arc close is recorded with a demo artefact",
        IFNOT,
    ),
]


@pytest.mark.parametrize("c", SOVEREIGN)
def test_sovereignty_field(c):
    cl = classify(c)
    assert cl.cls == "sovereignty-field", cl
    assert cl.delegation_class == OPERATOR_ONLY


# ── render-surface ───────────────────────────────────────────────────────────

RENDER = [
    crit(
        "[REVIEW] Table columns line up",
        STEPS,
        "  **Expected:** exit code 0",
        IFNOT,
    ),
    crit(
        "[RUBBER-STAMP] Page is reachable",
        STEPS,
        "  **Expected:** the page returns 200",
        IFNOT,
    ),
]


@pytest.mark.parametrize("c", RENDER)
def test_render_surface_is_reviewer_judged_and_outranks_deterministic(c):
    """An author-declared mechanical criterion is reviewer-judged, not static-closed, on a render surface."""
    cl = classify(c, render_surface=True)
    assert cl.cls == "render-surface", cl
    assert cl.delegation_class == REVIEWER_JUDGES
    assert not cl.convertible
    # And the same criterion off a render surface is NOT render-surface — the
    # control leg, so this test measures the flag rather than the fixture text.
    assert classify(c, render_surface=False).cls != "render-surface"


# ── agent-self ───────────────────────────────────────────────────────────────

AGENT = [
    crit(
        "[REVIEW] Refusal is usable",
        STEPS,
        "  **Expected:** the agent reads the refusal and knows which flag to pass",
        IFNOT,
    ),
    crit(
        "[REVIEW] Message helps the tripping agent",
        STEPS,
        "  **Expected:** a tripping agent can recover without asking",
        IFNOT,
    ),
]


@pytest.mark.parametrize("c", AGENT)
def test_agent_self(c):
    cl = classify(c)
    assert cl.cls == "agent-self", cl
    assert cl.delegation_class == AGENT_SELF
    # AGENT-SELF is a routing defect, not a delegation: the verb never converts it.
    assert not cl.convertible


# ── the tie-break ────────────────────────────────────────────────────────────


def test_ambiguous_routes_to_the_reviewer_not_the_closer():
    """No Expected clause, no vocabulary hit — an independent reviewer judges it (T-3557).

    A criterion the classifier cannot read must not be STATICALLY closed; it goes
    to the judging bucket, which can escalate, and is never convertible.
    """
    c = crit("[REVIEW] The change is right", "  **Steps:**\n  1. Look at it")
    cl = classify(c)
    assert cl.cls == "unclassified", cl
    assert cl.delegation_class == REVIEWER_JUDGES
    assert not cl.convertible


def test_expected_with_no_mechanical_signal_is_not_deterministic():
    c = crit(
        "[REVIEW] The change is right",
        STEPS,
        "  **Expected:** it is right",
        IFNOT,
    )
    assert classify(c).delegation_class == REVIEWER_JUDGES


def test_strategic_marker_suppresses_deterministic():
    """`decide`/`approve` in the title is a human verb whatever Expected says."""
    c = crit(
        "[REVIEW] Approve the wording",
        STEPS,
        "  **Expected:** exit code 0",
        IFNOT,
    )
    assert classify(c).delegation_class != REVIEWER_CLOSEABLE


# ── taxonomy invariants ──────────────────────────────────────────────────────


def test_every_class_maps_to_exactly_one_delegation_class():
    # T-4916: no class routes to REVIEWER_CLOSEABLE any more (the counter stays, at 0).
    assert set(CLASS_TO_DELEGATION.values()) == {
        REVIEWER_JUDGES,
        AGENT_SELF,
        OPERATOR_ONLY,
    }
    for c in CARVE_OUTS:
        assert CLASS_TO_DELEGATION[c] == OPERATOR_ONLY, c
    assert set(CARVE_OUTS) == {"tier0-or-bypass", "act-in-the-world", "sovereignty-field"}
    for c in ("render-surface", "taste", "unclassified", "inception-decision"):
        assert CLASS_TO_DELEGATION[c] == REVIEWER_JUDGES, c
    assert CLASS_TO_DELEGATION["deterministic"] == REVIEWER_JUDGES


@pytest.mark.parametrize("risk", [ACT[1], TIER0[0], SOVEREIGN[0]])
@pytest.mark.parametrize("wt", ["build", "inception"])
def test_risk_classes_outrank_render_surface_and_inception(risk, wt):
    """A render-touching / inception criterion that is also risky stays human."""
    cl = classify(risk, workflow_type=wt, render_surface=True)
    assert cl.delegation_class == OPERATOR_ONLY, cl
    # Control leg: the same criterion without the risk text is judged, not human.
    calm = crit("[REVIEW] Table columns line up", STEPS, "  **Expected:** exit code 0", IFNOT)
    assert classify(calm, workflow_type=wt, render_surface=True).delegation_class == REVIEWER_JUDGES


def test_judged_bucket_is_never_convertible():
    for k, v in CLASS_TO_DELEGATION.items():
        if v == REVIEWER_JUDGES:
            assert not classify_convertible(k), k


def test_nothing_is_convertible():
    """T-4916: every delegable class closes on a verdict; none converts to an Agent criterion."""
    convertible = [k for k in CLASS_TO_DELEGATION if classify_convertible(k)]
    assert convertible == []


def classify_convertible(cls_name):
    from lib.delegation import CONVERTIBLE_CLASSES

    return cls_name in CONVERTIBLE_CLASSES


# ── parsing ──────────────────────────────────────────────────────────────────


def test_commented_template_examples_are_not_criteria():
    """OBS-047: the shipped template's Human block is one big HTML comment."""
    text = (
        "---\nid: T-1\n---\n\n## Acceptance Criteria\n\n### Agent\n"
        "- [ ] real agent criterion\n\n### Human\n"
        "<!--\n- [ ] [REVIEWER] example from the template\n- [ ] [REVIEW] another example\n-->\n"
        "\n## Verification\n"
    )
    assert human_criteria(text) == []
    assert [c.title for c in parse_criteria(text)] == ["real agent criterion"]


def test_indices_restart_per_subhead():
    text = (
        "---\nid: T-1\n---\n\n## Acceptance Criteria\n\n### Agent\n"
        "- [ ] a1\n- [ ] a2\n\n### Human\n- [ ] h1\n- [ ] h2\n\n## Verification\n"
    )
    got = {(c.subhead, c.index): c.title for c in parse_criteria(text)}
    assert got[("Agent", 1)] == "a1"
    assert got[("Human", 1)] == "h1"
    assert got[("Human", 2)] == "h2"


def test_ticked_criteria_are_excluded_from_the_report(tmp_path):
    f = tmp_path / "T-1-x.md"
    f.write_text(
        "---\nid: T-1\nworkflow_type: build\nowner: human\n---\n\n"
        "## Acceptance Criteria\n\n### Agent\n\n### Human\n"
        "- [x] [REVIEW] already answered\n- [ ] [REVIEW] still open\n\n## Verification\n"
    )
    tc = classify_task(f)
    assert [c.title for c, _ in tc.rows] == ["[REVIEW] still open"]


# ── surface report ───────────────────────────────────────────────────────────


def test_surface_verdict_warns_only_on_the_conjunction():
    warn = {
        "by_delegation": {REVIEWER_CLOSEABLE: 0, AGENT_SELF: 0, OPERATOR_ONLY: 51},
        "tasks_with_open_human_criteria": 40,
    }
    assert surface_verdict(warn, 50)[0] == "WARN"
    # Same operator-only count, one delegable criterion → not the signal.
    judged = {
        "by_delegation": {REVIEWER_CLOSEABLE: 0, REVIEWER_JUDGES: 1, AGENT_SELF: 0, OPERATOR_ONLY: 51},
        "tasks_with_open_human_criteria": 40,
    }
    assert surface_verdict(judged, 50)[0] == "OK"
    assert "reviewer-judges 1" in surface_verdict(judged, 50)[1]
    ok = {
        "by_delegation": {REVIEWER_CLOSEABLE: 1, AGENT_SELF: 0, OPERATOR_ONLY: 51},
        "tasks_with_open_human_criteria": 40,
    }
    assert surface_verdict(ok, 50)[0] == "OK"
    # Zero delegable but under the threshold → not the signal either.
    small = {
        "by_delegation": {REVIEWER_CLOSEABLE: 0, AGENT_SELF: 0, OPERATOR_ONLY: 50},
        "tasks_with_open_human_criteria": 3,
    }
    assert surface_verdict(small, 50)[0] == "OK"


def test_surface_scan_counts_sum(tmp_path):
    d = tmp_path / ".tasks" / "active"
    d.mkdir(parents=True)
    (d / "T-1-a.md").write_text(
        "---\nid: T-1\nworkflow_type: build\nowner: human\n---\n\n"
        "## Acceptance Criteria\n\n### Agent\n\n### Human\n"
        "- [ ] [REVIEW] Doctor reports it\n  **Expected:** exit code 0\n"
        "- [ ] [REVIEW] It reads clearly\n  **Expected:** the prose reads clearly\n"
        "\n## Verification\n"
    )
    rep = surface_scan(tmp_path, framework_root=ROOT)
    assert rep["tasks_scanned"] == 1
    assert rep["open_criteria"] == 2
    assert sum(rep["by_delegation"].values()) == rep["open_criteria"]
    assert sum(rep["by_class"].values()) == rep["open_criteria"]
    # T-4916: both are reviewer-judged, and a task with judged criteria is the one
    # `fw reviewer judge` can close, so it is listed.
    assert rep["by_delegation"][REVIEWER_CLOSEABLE] == 0
    assert rep["by_delegation"][REVIEWER_JUDGES] == 2
    assert rep["delegable_tasks"] == ["T-1"]


# ── T-4929: evidence written under a criterion is not the criterion ─────────
# ring20-dashboard (msg 4c89079d): 'POSTs to' in their own dated Evidence block made a
# browser check classify act-in-the-world. Only title + Steps/Expected/If-not count.

def test_evidence_block_does_not_change_the_class():
    c = crit(
        "[REVIEW] Doctor reports the new key",
        STEPS,
        "  **Expected:** output contains the key and exit code is 0",
        "  **Evidence (2026-10-31):** HOLDS — the button POSTs to /api/concerns/approve",
        "  and the operator's account is used to register a new user",
        IFNOT,
    )
    cl = classify(c)
    assert cl.cls == "deterministic", cl
    assert "Evidence" not in c.producer_text and "POSTs to" not in c.producer_text
    assert "**If not:**" in c.producer_text            # the criterion's own field after it survives


def test_the_same_words_in_the_criterion_itself_still_count():
    # Control: the act-in-the-world words the evidence carried, in the criterion's own
    # Steps, still route to the operator. (T-5482: a login, not a publish — publish is
    # act-outcome-observable, reviewer-judged, since the split.)
    c = crit(
        "[REVIEW] CMS session is open",
        "  **Steps:**\n  1. Log in to the CMS",
        "  **Expected:** the page returns 200",
        IFNOT,
    )
    assert classify(c).delegation_class == OPERATOR_ONLY
    with_evidence = crit(
        "[REVIEW] Doctor reports the new key",
        STEPS,
        "  **Expected:** exit code is 0",
        "  **Evidence:** checked after we log in to the CMS",
        IFNOT,
    )
    assert classify(with_evidence).delegation_class != OPERATOR_ONLY
