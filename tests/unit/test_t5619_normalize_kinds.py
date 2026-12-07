"""T-5619 — `fw fabric normalize` keeps every (source, target, kind) relation.

Origin: 150-skills-manager be.103 report (msg 0184fdfd), and our own card
tests/unit/update_task_episodic_gen.bats lost `calls C-001` in commit 9d770d7e4.
normalize dropped an inverse-derived or flipped relation whenever the directed
pair was already carried by a forward edge of ANY kind, and its invariant counted
(source, target) pairs, so the loss was reported as "relations unchanged".

Fixture cards only; nothing here reads the live .fabric/components.
Set T5619_FABRIC_LIB to another agents/fabric/lib (e.g. an export of HEAD~)
to run the suite against older code.
"""

from __future__ import annotations

import copy
import os
import subprocess
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
LIB = Path(os.environ.get("T5619_FABRIC_LIB", REPO_ROOT / "agents" / "fabric" / "lib"))
sys.path.insert(0, str(LIB))

import normalize  # noqa: E402


def card(cid, depends_on=None, depended_by=None):
    d = {"id": cid, "name": cid, "type": "script", "location": cid}
    if depends_on is not None:
        d["depends_on"] = depends_on
    if depended_by is not None:
        d["depended_by"] = depended_by
    return d


def edges(d, side="depends_on"):
    return sorted((e["target"], e["type"]) for e in d.get(side) or [])


def triples(cards):
    """(source id, target id, kind) of every forward edge, read independently."""
    out = set()
    for d in cards.values():
        for e in d.get("depends_on") or []:
            out.add((d["id"], e["target"], e["type"]))
    return out


def test_calls_and_uses_to_one_target_become_calls_and_imports():
    cards = {
        "a.yaml": card("a.sh", depends_on=[{"target": "b.sh", "type": "calls"},
                                           {"target": "b.sh", "type": "uses"}]),
        "b.yaml": card("b.sh"),
    }
    out, rep = normalize.normalize(cards)
    assert edges(out["a.yaml"]) == [("b.sh", "calls"), ("b.sh", "imports")]
    assert edges(out["b.yaml"], "depended_by") == [("a.sh", "called_by"), ("a.sh", "imported_by")]
    assert rep["triples_before"] == rep["triples_after"]


def test_kind_carried_only_as_inverse_is_kept_beside_another_kind():
    # the shape our card had: a tests b on a, a calls b only in b.depended_by
    cards = {
        "a.yaml": card("a.bats", depends_on=[{"target": "b.sh", "type": "tests"}]),
        "b.yaml": card("b.sh", depended_by=[{"target": "a.bats", "type": "called_by"},
                                            {"target": "a.bats", "type": "tested_by"}]),
    }
    out, rep = normalize.normalize(cards)
    assert edges(out["a.yaml"]) == [("b.sh", "calls"), ("b.sh", "tests")]
    assert rep["triples_before"] == rep["triples_after"]


def test_calls_plus_flipped_called_by_keeps_both_kinds():
    # a imports b (forward on a); b "called_by" a (forward-written inverse on b
    # -> flipped: a calls b)
    cards = {
        "a.yaml": card("a.sh", depends_on=[{"target": "b.sh", "type": "imports"}]),
        "b.yaml": card("b.sh", depends_on=[{"target": "a.sh", "type": "called_by"}]),
    }
    out, rep = normalize.normalize(cards)
    assert edges(out["a.yaml"]) == [("b.sh", "calls"), ("b.sh", "imports")]
    assert edges(out["b.yaml"]) == []
    assert rep["triples_before"] == rep["triples_after"]


def test_identical_kind_twice_collapses_and_is_reported():
    cards = {
        "a.yaml": card("a.sh", depends_on=[
            {"target": "b.sh", "type": "calls", "note": "first"},
            {"target": "b.sh", "type": "invokes", "note": "second", "contract": "argv"}]),
        "b.yaml": card("b.sh"),
    }
    out, rep = normalize.normalize(cards)
    fwd = out["a.yaml"]["depends_on"]
    assert len(fwd) == 1 and fwd[0]["type"] == "calls"
    assert "first" in fwd[0]["note"] and "second" in fwd[0]["note"]
    assert fwd[0]["contract"] == "argv"
    merged = rep["merged"]
    assert len(merged) == 1 and merged[0][0] == "a.yaml" and merged[0][1] == "calls"
    assert rep["triples_before"] == rep["triples_after"]


def test_conflicting_extra_field_is_kept_in_note_and_reported():
    cards = {
        "a.yaml": card("a.sh", depends_on=[
            {"target": "b.sh", "type": "calls", "contract": "argv"},
            {"target": "b.sh", "type": "calls", "contract": "stdin"}]),
        "b.yaml": card("b.sh"),
    }
    out, rep = normalize.normalize(cards)
    fwd = out["a.yaml"]["depends_on"]
    assert len(fwd) == 1 and fwd[0]["contract"] == "argv"
    assert "stdin" in fwd[0]["note"]
    assert rep["merged"] and rep["merged"][0][3]  # conflict listed


def test_triple_counts_match_an_independent_reading():
    cards = {
        "a.yaml": card("a.sh", depends_on=[{"target": "b.sh", "type": "uses"}]),
        "b.yaml": card("b.sh", depended_by=[{"target": "a.sh", "type": "called_by"}]),
    }
    out, rep = normalize.normalize(cards)
    assert triples(out) == {("a.sh", "b.sh", "imports"), ("a.sh", "b.sh", "calls")}
    assert rep["triples_before"] == rep["triples_after"] == 2


def test_second_run_changes_nothing():
    cards = {
        "a.yaml": card("a.sh", depends_on=[{"target": "b.sh", "type": "calls"},
                                           {"target": "b.sh", "type": "calls"},
                                           {"target": "b.sh", "type": "uses"}]),
        "b.yaml": card("b.sh", depends_on=[{"target": "a.sh", "type": "tested_by"}],
                       depended_by=[{"target": "a.sh", "type": "called_by"}]),
    }
    out, _ = normalize.normalize(cards)
    again, rep = normalize.normalize(copy.deepcopy(out))
    assert again == out and rep["changed"] == [] and rep["merged"] == []


# ── CLI ──────────────────────────────────────────────────────────────────────

def _write(tmp_path, cards):
    comp = tmp_path / ".fabric" / "components"
    comp.mkdir(parents=True)
    for name, d in cards.items():
        (comp / name).write_text(yaml.safe_dump(d, sort_keys=False))
    return comp


def test_cli_prints_triples_and_merges(tmp_path):
    comp = _write(tmp_path, {
        "a.yaml": card("a.sh", depends_on=[{"target": "b.sh", "type": "calls"},
                                           {"target": "b.sh", "type": "calls"},
                                           {"target": "b.sh", "type": "uses"}]),
        "b.yaml": card("b.sh"),
    })
    r = subprocess.run([sys.executable, str(LIB / "normalize.py"), str(comp)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "relations (source, target, kind): before 2, after 2" in r.stdout
    assert "identical edges merged: 1" in r.stdout


def test_cli_refuses_when_a_triple_is_lost(tmp_path, monkeypatch, capsys):
    comp = _write(tmp_path, {
        "a.yaml": card("a.sh", depends_on=[{"target": "b.sh", "type": "calls"},
                                           {"target": "b.sh", "type": "uses"}]),
        "b.yaml": card("b.sh"),
    })
    real = normalize.normalize

    def lossy(cards):
        out, rep = real(cards)
        a = next(p for p in out if p.endswith("a.yaml"))
        out[a]["depends_on"] = [e for e in out[a]["depends_on"] if e["type"] != "calls"]
        b = next(p for p in out if p.endswith("b.yaml"))
        out[b]["depended_by"] = [e for e in out[b]["depended_by"] if e["type"] != "called_by"]
        rep.update(normalize.invariants(cards, out))
        rep["changed"] = sorted(out)
        return out, rep

    monkeypatch.setattr(normalize, "normalize", lossy)
    before = {p.name: p.read_text() for p in comp.iterdir()}
    rc = normalize.main([str(comp), "--apply"])
    err = capsys.readouterr().err
    assert rc == 2 and "REFUSED" in err and "calls" in err
    assert {p.name: p.read_text() for p in comp.iterdir()} == before
