"""T-5608 — `fw fabric normalize` and the vocabulary lint (T-5563 GO, slice 2).

Fixture cards only; nothing here reads the live .fabric/components.
Set T5608_FABRIC_LIB to another agents/fabric/lib (e.g. an export of HEAD~)
to run the suite against older code: there every test fails.
"""

from __future__ import annotations

import copy
import os
import subprocess
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
LIB = Path(os.environ.get("T5608_FABRIC_LIB", REPO_ROOT / "agents" / "fabric" / "lib"))
sys.path.insert(0, str(LIB))

import normalize  # noqa: E402
import vocabulary  # noqa: E402


def card(cid, ctype="script", depends_on=None, depended_by=None, location=None):
    d = {"id": cid, "name": cid, "type": ctype, "location": location or cid}
    if depends_on is not None:
        d["depends_on"] = depends_on
    if depended_by is not None:
        d["depended_by"] = depended_by
    return d


def run(cards):
    out, rep = normalize.normalize(cards)
    return out, rep


def edges(d, side="depends_on"):
    return sorted((e["target"], e["type"]) for e in d.get(side) or [])


# ── vocabulary module ────────────────────────────────────────────────────────

def test_one_declared_list_shared_with_enrich():
    import enrich
    assert enrich.REVERSE_EDGE_TYPE is vocabulary.REVERSE_EDGE_TYPE
    # 13 from T-5563, plus `dispatches` (T-5780, ratified in the shared ontology 2026-12-13)
    assert len(vocabulary.EDGE_KINDS) == 14 and len(vocabulary.NODE_TYPES) == 11
    for old, (new, _flip) in vocabulary.FORWARD_ALIASES.items():
        assert new in vocabulary.EDGE_KINDS, old
    for old, new in vocabulary.INVERSE_ALIASES.items():
        assert new in vocabulary.EDGE_KINDS, old
    for old, new in vocabulary.NODE_TYPE_ALIASES.items():
        assert new in vocabulary.NODE_TYPES, old


# ── renames and regeneration ─────────────────────────────────────────────────

def test_uses_becomes_imports_and_inverse_is_regenerated():
    cards = {
        "a.yaml": card("a.py", depends_on=[{"target": "b.py", "type": "uses"}]),
        "b.yaml": card("b.py", depended_by=[{"target": "a.py", "type": "uses_by"}]),
    }
    out, rep = run(cards)
    assert edges(out["a.yaml"]) == [("b.py", "imports")]
    assert edges(out["b.yaml"], "depended_by") == [("a.py", "imported_by")]
    assert rep["unmapped"] == []


def test_inverse_looking_forward_kind_is_flipped_onto_the_other_card():
    # "doc wrapped_by wrapper" -> wrapper wraps doc; the old writer then added
    # wrapper.depended_by {doc, wrapped_by_by}
    cards = {
        "doc.yaml": card("doc.html", "template",
                         depends_on=[{"target": "wrap.html", "type": "wrapped_by"}]),
        "wrap.yaml": card("wrap.html", "template",
                          depended_by=[{"target": "doc.html", "type": "wrapped_by_by"}]),
    }
    out, rep = run(cards)
    assert edges(out["wrap.yaml"]) == [("doc.html", "wraps")]
    assert edges(out["doc.yaml"]) == []
    assert edges(out["doc.yaml"], "depended_by") == [("wrap.html", "wrapped_by")]
    assert edges(out["wrap.yaml"], "depended_by") == []
    assert rep["before"] == rep["after"]


def test_inverse_only_relation_moves_onto_its_source_card():
    cards = {
        "lib.yaml": card("lib.sh", depended_by=[{"target": "bin.sh", "type": "called-by"},
                                               {"target": "cfg.sh", "type": "reads"}]),
        "bin.yaml": card("bin.sh"),
        "cfg.yaml": card("cfg.sh"),
    }
    out, rep = run(cards)
    assert edges(out["bin.yaml"]) == [("lib.sh", "calls")]
    assert edges(out["cfg.yaml"]) == [("lib.sh", "reads")]
    assert edges(out["lib.yaml"], "depended_by") == [("bin.sh", "called_by"), ("cfg.sh", "read_by")]
    assert len(rep["moved"]) == 2


def test_inverse_whose_source_has_no_card_is_kept_under_the_declared_name():
    cards = {"lib.yaml": card("lib.sh", depended_by=[
        {"target": "/etc/cron.d/x", "type": "scheduled_by", "note": "nightly"}])}
    out, rep = run(cards)
    assert out["lib.yaml"]["depended_by"] == [
        {"target": "/etc/cron.d/x", "type": "triggered_by", "note": "nightly"}]
    assert rep["external"]


def test_description_is_folded_into_note():
    cards = {
        "a.yaml": card("a.sh", depends_on=[
            {"target": "b.sh", "type": "calls", "description": "parses tags"},
            {"target": "c.sh", "type": "calls", "note": "n", "description": "d", "location": "a.sh:3"}]),
        "b.yaml": card("b.sh"), "c.yaml": card("c.sh"),
    }
    out, _ = run(cards)
    fwd = out["a.yaml"]["depends_on"]
    assert fwd[0] == {"target": "b.sh", "type": "calls", "note": "parses tags"}
    assert fwd[1] == {"target": "c.sh", "type": "calls", "note": "n; d", "location": "a.sh:3"}


def test_node_types_are_mapped():
    cards = {"a.yaml": card("README.md", "documentation"), "b.yaml": card("x.py", "blueprint")}
    out, rep = run(cards)
    assert out["a.yaml"]["type"] == "document" and out["b.yaml"]["type"] == "route"
    assert len(rep["node_types"]) == 2


# ── invariants ───────────────────────────────────────────────────────────────

def _messy():
    return {
        "a.yaml": card("a.py", depends_on=[{"target": "b.py", "type": "uses"},
                                           {"target": "ext/x", "type": "calls"},
                                           {"target": "c.html", "type": "rendered_by"}],
                       depended_by=[{"target": "d.sh", "type": "called_by"}]),
        "b.yaml": card("b.py", depended_by=[{"target": "a.py", "type": "uses_by"},
                                           {"target": "e.sh", "type": "tests_by"}]),
        "c.yaml": card("c.html", "template",
                       depended_by=[{"target": "a.py", "type": "rendered_by_by"}]),
        "d.yaml": card("d.sh", depends_on=[{"target": "a.py", "type": "calls"}]),
        "e.yaml": card("e.sh", "test"),
        "f.yaml": card("f.md", "agent", depended_by=[{"target": "CLAUDE.md", "type": "references"}]),
    }


def test_relation_count_is_unchanged():
    cards = _messy()
    out, rep = run(cards)
    assert rep["before"] == rep["after"]
    assert rep["raw_pairs_before"] == rep["raw_pairs_after"]
    # e tests b existed only as an inverse; it is now authored on e
    assert edges(out["e.yaml"]) == [("b.py", "tests")]
    assert edges(out["c.yaml"]) == [("a.py", "renders")]


def test_second_run_changes_nothing():
    out, _ = run(_messy())
    again, rep = run(copy.deepcopy(out))
    assert again == out
    assert rep["changed"] == []


def test_input_is_not_mutated():
    cards = _messy()
    snapshot = copy.deepcopy(cards)
    run(cards)
    assert cards == snapshot


def test_unmappable_kind_is_listed_and_left_untouched():
    cards = {
        "a.yaml": card("a.sh", depends_on=[{"target": "b.sh", "type": "frobnicates"},
                                           {"target": "b.sh", "type": "uses"}]),
        "b.yaml": card("b.sh", "gizmo"),
    }
    out, rep = run(cards)
    assert {"target": "b.sh", "type": "frobnicates"} in out["a.yaml"]["depends_on"]
    assert out["b.yaml"]["type"] == "gizmo"
    whys = " ".join(u[3] for u in rep["unmapped"])
    assert "frobnicates" in whys and "gizmo" in whys
    assert rep["before"] == rep["after"]


# ── CLI ──────────────────────────────────────────────────────────────────────

def _write(tmp_path, cards):
    comp = tmp_path / ".fabric" / "components"
    comp.mkdir(parents=True)
    for name, d in cards.items():
        (comp / name).write_text(yaml.safe_dump(d, sort_keys=False))
    return comp


def _cli(*args):
    return subprocess.run([sys.executable, str(LIB / "normalize.py"), *map(str, args)],
                          capture_output=True, text=True)


def test_cli_dry_run_writes_nothing_and_apply_is_idempotent(tmp_path):
    comp = _write(tmp_path, _messy())
    before = {p.name: p.read_text() for p in comp.iterdir()}
    r = _cli(comp)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "relations (unordered pairs): before" in r.stdout
    assert {p.name: p.read_text() for p in comp.iterdir()} == before
    r = _cli(comp, "--apply")
    assert r.returncode == 0 and "wrote" in r.stdout
    r = _cli(comp, "--apply")
    assert "##CHANGED=0##" in r.stdout
    assert _cli(comp, "--lint").returncode == 0


def test_cli_exits_nonzero_on_unmappable(tmp_path):
    comp = _write(tmp_path, {"a.yaml": card("a.sh", depends_on=[{"target": "x", "type": "frobnicates"}])})
    r = _cli(comp)
    assert r.returncode == 1
    assert "unmapped" in r.stdout and "frobnicates" in r.stdout


# ── lint ─────────────────────────────────────────────────────────────────────

def test_lint_is_clean_after_normalize():
    out, _ = run(_messy())
    assert normalize.lint(out) == []


def test_lint_flags_undeclared_kind_and_node_type():
    msgs = [m for _, m in normalize.lint(_messy())]
    assert any("edge kind 'uses'" in m for m in msgs)
    assert any("node type 'agent'" in m for m in msgs)


def test_lint_flags_hand_edited_depended_by():
    out, _ = run(_messy())
    edited = copy.deepcopy(out)
    edited["e.yaml"]["depended_by"] = [{"target": "a.py", "type": "called_by"}]   # not generated
    msgs = [m for _, m in normalize.lint(edited)]
    assert any("depended_by differs" in m and "not generated" in m for m in msgs)
    dropped = copy.deepcopy(out)
    dropped["b.yaml"]["depended_by"] = []                                        # inverse missing
    msgs = [m for _, m in normalize.lint(dropped)]
    assert any("depended_by differs" in m and "missing" in m for m in msgs)
