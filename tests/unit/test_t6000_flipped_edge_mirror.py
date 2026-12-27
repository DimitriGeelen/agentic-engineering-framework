"""T-6000 — `fw fabric normalize` and an inverse kind written on both ends.

Origin: 010-termlink be.123 report (msg 41504f61): a card with `depends_on:
{check-*.sh, tested_by}` came out with `tested_by` in depended_by (right) and a
reversed `tests` still in depends_on. The copy came from the other card: its
depended_by mirrored the edge ({tl-verify, tested_by}), which was read literally
as "tl-verify tests check-*.sh".

Fixture cards only; nothing here reads the live .fabric/components.
Set T6000_FABRIC_LIB to another agents/fabric/lib to run against older code.
"""

from __future__ import annotations

import copy
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
LIB = Path(os.environ.get("T6000_FABRIC_LIB", REPO_ROOT / "agents" / "fabric" / "lib"))
sys.path.insert(0, str(LIB))

import normalize  # noqa: E402

CHECKS = ["check-unpaired-capture.sh", "check-vacuous-verification.sh", "check-verification-pipefail.sh"]
TL = "workflow-aef-task-lifecycle-tl-verify"


def card(cid, depends_on=None, depended_by=None):
    d = {"id": cid, "name": cid, "type": "script", "location": f"src/{cid}"}
    if depends_on is not None:
        d["depends_on"] = depends_on
    if depended_by is not None:
        d["depended_by"] = depended_by
    return d


def edge(target, kind, **extra):
    return {"target": target, "type": kind, **extra}


def edges(d, side="depends_on"):
    return sorted((e["target"], e["type"]) for e in d.get(side) or [])


def shape_010(kind, mirror=None, source_cards=True):
    """010's card: three inverse-kind edges in depends_on, no depended_by."""
    cards = {"tl.yaml": card(TL, depends_on=[edge(c, kind) for c in CHECKS])}
    if source_cards:
        for c in CHECKS:
            cards[f"{c}.yaml"] = card(c, depended_by=[edge(TL, mirror)] if mirror else None)
    return cards


def assert_stable(out):
    again, rep = normalize.normalize(copy.deepcopy(out))
    assert again == out and rep["changed"] == [] and rep["mirrors"] == []


def assert_counts_hold(rep):
    for k in ("", "raw_pairs_", "triples_"):
        before, after = (f"{k}before", f"{k}after")
        assert rep[before] == rep[after], k
    assert rep["lost"] == []


# (kind in depends_on, mirror on the source card, forward kind, inverse name)
MIRRORED = [
    ("tested_by", "tested_by", "tests", "tested_by"),
    ("tested_by", "tests", "tests", "tested_by"),
    ("tested-by", "verified_by", "tests", "tested_by"),
    ("called_by", "called_by", "calls", "called_by"),
    ("invoked-by", "called-by", "calls", "called_by"),
    ("used-by", "used-by", "imports", "imported_by"),
]


@pytest.mark.parametrize("kind,mirror,fwd,inv", MIRRORED)
def test_mirrored_edge_is_one_relation_in_the_right_direction(kind, mirror, fwd, inv):
    out, rep = normalize.normalize(shape_010(kind, mirror))
    assert edges(out["tl.yaml"]) == []
    assert edges(out["tl.yaml"], "depended_by") == [(c, inv) for c in CHECKS]
    for c in CHECKS:
        assert edges(out[f"{c}.yaml"]) == [(TL, fwd)]
        assert edges(out[f"{c}.yaml"], "depended_by") == []
    assert len(rep["mirrors"]) == 3 and rep["triples_before"] == 3 and rep["unmapped"] == []
    assert_counts_hold(rep)
    assert_stable(out)
    assert normalize.lint(out) == []


@pytest.mark.parametrize("kind,fwd,inv", [("tested_by", "tests", "tested_by"),
                                          ("called_by", "calls", "called_by")])
@pytest.mark.parametrize("source_cards", [False, True])
def test_unmirrored_edge_leaves_no_copy(kind, fwd, inv, source_cards):
    """Guard: these two shapes were already right before T-6000, bar the report."""
    out, rep = normalize.normalize(shape_010(kind, source_cards=source_cards))
    assert edges(out["tl.yaml"]) == []
    assert edges(out["tl.yaml"], "depended_by") == [(c, inv) for c in CHECKS]
    assert len(rep["external_flipped"]) == (0 if source_cards else 3)
    if source_cards:
        assert all(edges(out[f"{c}.yaml"]) == [(TL, fwd)] for c in CHECKS)
    assert_counts_hold(rep)
    assert_stable(out)


def test_mirror_is_matched_by_location_and_keeps_its_note():
    cards = {
        "tl.yaml": card(TL, depends_on=[edge("src/check.sh", "tested_by", note="gate")]),
        "s.yaml": card("check.sh", depended_by=[edge(f"src/{TL}", "tested_by", note="by hand", contract="exit 0")]),
    }
    out, rep = normalize.normalize(cards)
    assert edges(out["tl.yaml"]) == []
    (e,) = out["s.yaml"]["depends_on"]
    assert e["type"] == "tests" and "gate" in e["note"] and "by hand" in e["note"]
    assert e["contract"] == "exit 0"
    assert_counts_hold(rep)


# ── what is not a mirror stays (already so before T-6000) ────────────────────

def test_a_reverse_relation_the_card_authors_is_kept():
    """tl both `calls` and is `called_by` s: two relations, and s's entry is the first one's."""
    cards = {
        "tl.yaml": card("tl", depends_on=[edge("s", "calls"), edge("s", "called_by")]),
        "s.yaml": card("s", depended_by=[edge("tl", "called_by")]),
    }
    out, rep = normalize.normalize(cards)
    assert edges(out["tl.yaml"]) == [("s", "calls")] and edges(out["s.yaml"]) == [("tl", "calls")]
    assert rep["mirrors"] == []
    assert_counts_hold(rep)


def test_an_entry_of_another_kind_is_kept():
    cards = {
        "tl.yaml": card("tl", depends_on=[edge("s", "tested_by")]),
        "s.yaml": card("s", depended_by=[edge("tl", "called_by")]),
    }
    out, rep = normalize.normalize(cards)
    assert edges(out["tl.yaml"]) == [("s", "calls")] and edges(out["s.yaml"]) == [("tl", "tests")]
    assert rep["mirrors"] == []


# ── CLI ──────────────────────────────────────────────────────────────────────

def _apply(tmp_path, cards):
    comp = tmp_path / ".fabric" / "components"
    comp.mkdir(parents=True)
    for name, d in cards.items():
        (comp / name).write_text(yaml.safe_dump(d, sort_keys=False))
    cmd = [sys.executable, str(LIB / "normalize.py"), str(comp), "--apply"]
    first = subprocess.run(cmd, capture_output=True, text=True)
    text = {p.name: p.read_bytes() for p in comp.iterdir()}
    second = subprocess.run(cmd, capture_output=True, text=True)
    assert "##CHANGED=0##" in second.stdout
    assert {p.name: p.read_bytes() for p in comp.iterdir()} == text
    return comp, first


def test_cli_applies_and_names_each_mirror(tmp_path):
    comp, r = _apply(tmp_path, shape_010("tested_by", "tested_by"))
    assert r.returncode == 0 and r.stderr == "", r.stdout + r.stderr
    tl = yaml.safe_load((comp / "tl.yaml").read_text())
    assert not tl["depends_on"] and edges(tl, "depended_by") == [(c, "tested_by") for c in CHECKS]
    for c in CHECKS:
        assert f"components/{c}.yaml tests {TL}\n" in r.stdout


@pytest.mark.parametrize("kind", ["tested_by", "called_by"])
def test_cli_names_each_edge_whose_source_has_no_card(tmp_path, kind):
    comp, r = _apply(tmp_path, shape_010(kind, source_cards=False))
    assert r.returncode == 0 and r.stderr == "", r.stdout + r.stderr
    tl = yaml.safe_load((comp / "tl.yaml").read_text())
    assert not tl["depends_on"] and edges(tl, "depended_by") == [(c, kind) for c in CHECKS]
    for c in CHECKS:
        assert f"tl.yaml: {kind} <- {c}  (moved from its depends_on)" in r.stdout
