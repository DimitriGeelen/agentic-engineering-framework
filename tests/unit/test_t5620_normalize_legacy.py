"""T-5620 — `fw fabric normalize`: legacy node-type aliases and opt-in plain-edge fix-up.

Origin: 150-skills-manager be.103 report (msg 0184fdfd): 27 unmapped items on
legacy cards, 18 plain-string edges and node types docs, runtime, module.

Fixture cards only; nothing here reads the live .fabric/components.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
LIB = REPO_ROOT / "agents" / "fabric" / "lib"
sys.path.insert(0, str(LIB))

import normalize  # noqa: E402
from vocabulary import NODE_TYPES  # noqa: E402


def card(cid, type_="script", depends_on=None, depended_by=None):
    d = {"id": cid, "name": cid, "type": type_, "location": cid}
    if depends_on is not None:
        d["depends_on"] = depends_on
    if depended_by is not None:
        d["depended_by"] = depended_by
    return d


def write_cards(tmp_path, cards):
    comp = tmp_path / ".fabric" / "components"
    comp.mkdir(parents=True)
    for d in cards:
        (comp / f"{d['id'].replace('/', '_')}.yaml").write_text(yaml.safe_dump(d, sort_keys=False))
    return comp


def run(comp, *args):
    return subprocess.run([sys.executable, str(LIB / "normalize.py"), str(comp), *args],
                          capture_output=True, text=True)


def load(comp, cid):
    return yaml.safe_load((comp / f"{cid.replace('/', '_')}.yaml").read_text())


# ── node types ───────────────────────────────────────────────────────────────

def test_legacy_node_types_are_mapped():
    cards = {f"/c/{t}.yaml": card(f"x-{t}", type_=t) for t in ("docs", "runtime", "module")}
    out, rep = normalize.normalize(cards)
    got = {out[p]["type"] for p in out}
    assert got == {"document", "source"}
    assert {(old, new) for _p, old, new in rep["node_types"]} == {
        ("docs", "document"), ("runtime", "source"), ("module", "source")}
    assert not [u for u in rep["unmapped"] if u[0] == "type"]
    assert got <= NODE_TYPES


# ── plain-string edges ───────────────────────────────────────────────────────

def _plain_corpus():
    return [
        card("a.py", depends_on=["b.py", {"target": "c.py", "type": "calls"}]),
        card("b.py", depended_by=["c.py"]),
        card("c.py", depends_on=["ext-thing"]),
    ]


def test_plain_edges_untouched_without_flag(tmp_path):
    comp = write_cards(tmp_path, _plain_corpus())
    before = {p.name: p.read_text() for p in comp.iterdir()}
    r = run(comp, "--apply")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "not a {target, type} edge" in r.stdout
    assert "--convert-plain-edges" in r.stdout          # names the fix-up path
    assert "REFUSED" not in r.stderr
    after = {p.name: p.read_text() for p in comp.iterdir()}
    # only the calls edge's inverse is generated; plain strings stay plain
    assert "b.py" in load(comp, "a.py")["depends_on"]   # kept, after the mapped edges (T-5608 order)
    assert load(comp, "b.py")["depended_by"] == ["c.py"]
    assert load(comp, "c.py")["depends_on"] == ["ext-thing"]
    assert before.keys() == after.keys()


def test_convert_plain_edges_function_lists_every_edge():
    cards = {f"/c/{d['id']}.yaml": d for d in _plain_corpus()}
    conv, converted = normalize.convert_plain_edges(cards)
    assert len(converted) == 3
    assert conv["/c/a.py.yaml"]["depends_on"][0] == {"target": "b.py", "type": "references"}
    assert conv["/c/b.py.yaml"]["depended_by"][0] == {"target": "c.py", "type": "referenced_by"}
    assert conv["/c/c.py.yaml"]["depends_on"][0] == {"target": "ext-thing", "type": "references"}
    # the input is not modified
    assert cards["/c/a.py.yaml"]["depends_on"][0] == "b.py"


def test_convert_plain_edges_flag(tmp_path):
    comp = write_cards(tmp_path, _plain_corpus())
    r = run(comp, "--convert-plain-edges", "--apply")
    assert "REFUSED" not in r.stderr, r.stderr
    assert r.returncode == 0, r.stdout + r.stderr
    assert "plain-string edges converted: 3" in r.stdout
    for line in ("a.py references b.py", "c.py references b.py", "c.py references ext-thing"):
        assert line in r.stdout
    a = load(comp, "a.py")
    assert {"target": "b.py", "type": "references"} in a["depends_on"]
    assert {"target": "c.py", "type": "calls"} in a["depends_on"]
    # depended_by "c.py" on b.py = "c.py references b.py", moved onto c.py
    c = load(comp, "c.py")
    assert {"target": "b.py", "type": "references"} in c["depends_on"]
    assert {"target": "ext-thing", "type": "references"} in c["depends_on"]
    assert {"target": "c.py", "type": "referenced_by"} in load(comp, "b.py")["depended_by"]
    # second run changes nothing and lint is clean
    r2 = run(comp, "--convert-plain-edges")
    assert "##CHANGED=0##" in r2.stdout and r2.returncode == 0
    assert run(comp, "--lint").returncode == 0


def test_invariant_holds_after_conversion():
    cards = {f"/c/{d['id']}.yaml": d for d in _plain_corpus()}
    conv, _ = normalize.convert_plain_edges(cards)
    out, rep = normalize.normalize(conv)
    assert rep["lost"] == []
    assert rep["triples_before"] == rep["triples_after"] == 4
    assert rep["before"] == rep["after"]


def test_plain_edge_duplicating_a_typed_edge_is_kept_as_its_own_kind():
    # "a.py" -> "b.py" exists as calls AND as a plain string: two kinds, two relations
    cards = {"/c/a.yaml": card("a.py", depends_on=["b.py", {"target": "b.py", "type": "calls"}]),
             "/c/b.yaml": card("b.py")}
    conv, converted = normalize.convert_plain_edges(cards)
    out, rep = normalize.normalize(conv)
    assert rep["lost"] == []
    kinds = sorted(e["type"] for e in out["/c/a.yaml"]["depends_on"])
    assert kinds == ["calls", "references"]
