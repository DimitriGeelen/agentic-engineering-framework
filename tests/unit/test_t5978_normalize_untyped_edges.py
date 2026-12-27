"""T-5978 — `fw fabric normalize` and edges without a usable `type:`.

Origin: 010-termlink be.122 report (msgs 9e95c4a2, 7deb6d3c, 592193db): cards
with `relationship: <kind>` and no `type:` looked duplicated after fw upgrade.
The generated entries came from typed `calls` edges on the other cards; the
untyped entries were kept beside them, and nothing said so.

Fixture cards only; nothing here reads the live .fabric/components.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
LIB = REPO_ROOT / "agents" / "fabric" / "lib"
sys.path.insert(0, str(LIB))

import normalize  # noqa: E402

HEAD = "id: {0}\nname: {0}\ntype: source\nlocation: {0}\n"

# 010's crates-termlink-hub-src-bypass.yaml, with formatting a YAML dump would change
UNTYPED_LIB = '- target: "lib.rs"   # hand-written\n  relationship: declared_by\n'
UNTYPED_ROUTER = "- {target: router.rs, relationship: 'used_by'}\n"
UNTYPED_TRUST = "- target: trust.rs\n  relationship: called_by\n  since: 0x10\n"
BYPASS = (HEAD.format("bypass.rs") + "depends_on: []\ndepended_by:\n"
          + UNTYPED_LIB + UNTYPED_ROUTER + UNTYPED_TRUST
          + "- target: router.rs\n  type: called_by\n- target: trust.rs\n  type: _by\n")
CALLS = "- target: bypass.rs\n  type: calls\n"


def write_010(tmp_path, typed_forward=True):
    comp = tmp_path / ".fabric" / "components"
    comp.mkdir(parents=True)
    bypass = BYPASS if typed_forward else BYPASS.split("- target: router.rs\n  type:")[0]
    (comp / "bypass.yaml").write_text(bypass)
    (comp / "lib.yaml").write_text(
        HEAD.format("lib.rs") + ("depends_on:\n" + CALLS + "- bypass.rs\n" if typed_forward else "depends_on: []\n"))
    (comp / "router.yaml").write_text(
        HEAD.format("router.rs") + ("depends_on:\n" + CALLS if typed_forward else "depends_on: []\n"))
    # an untyped forward edge beside an old-vocabulary typed one
    (comp / "trust.yaml").write_text(
        HEAD.format("trust.rs") + "depends_on:\n- target: lib.rs\n  relationship: \"calls\"\n"
        + ("- target: router.rs\n  type: uses\n" if typed_forward else ""))
    return comp


def run(comp, *args):
    return subprocess.run([sys.executable, str(LIB / "normalize.py"), str(comp), *args],
                          capture_output=True, text=True)


def load(comp, name):
    return yaml.safe_load((comp / f"{name}.yaml").read_text())


def typed(edges):
    return sorted((e["target"], e["type"]) for e in edges if isinstance(e, dict) and "type" in e)


def test_untyped_edges_alone_generate_nothing(tmp_path):
    """Case (a) ruled out: without a typed forward edge no entry appears."""
    comp = write_010(tmp_path, typed_forward=False)
    before = {p.name: p.read_bytes() for p in comp.iterdir()}
    r = run(comp, "--apply")
    assert "##UNMAPPED=4## ##CHANGED=0##" in r.stdout, r.stdout + r.stderr
    assert {p.name: p.read_bytes() for p in comp.iterdir()} == before


def test_typed_edges_normalized_untyped_kept_byte_for_byte(tmp_path):
    comp = write_010(tmp_path)
    r = run(comp, "--apply")
    assert r.returncode == 1 and r.stderr == "", r.stdout + r.stderr
    # 3 on bypass, 1 on trust, the pre-existing `_by`, and lib.rs's plain string
    assert "##UNMAPPED=6##" in r.stdout
    text = (comp / "bypass.yaml").read_text()
    for entry in (UNTYPED_LIB, UNTYPED_ROUTER, UNTYPED_TRUST):
        assert text.count(entry) == 1, text
    assert '- target: lib.rs\n  relationship: "calls"\n' in (comp / "trust.yaml").read_text()
    # generated once each from the typed forward edges; the consumer's `_by` is not ours
    assert typed(load(comp, "bypass")["depended_by"]) == [
        ("lib.rs", "called_by"), ("router.rs", "called_by"), ("trust.rs", "_by")]
    assert typed(load(comp, "trust")["depends_on"]) == [("router.rs", "imports")]
    assert typed(load(comp, "router")["depended_by"]) == [("trust.rs", "imported_by")]
    assert not load(comp, "lib").get("depended_by")     # trust's untyped edge feeds nothing
    # a second run changes nothing
    again = {p.name: p.read_bytes() for p in comp.iterdir()}
    assert "##CHANGED=0##" in run(comp, "--apply").stdout
    assert {p.name: p.read_bytes() for p in comp.iterdir()} == again


def test_report_names_each_untyped_entry_beside_a_typed_one(tmp_path):
    out = run(write_010(tmp_path)).stdout
    lines = [ln for ln in out.splitlines() if ln.startswith("  ? unmapped")]
    beside = [ln for ln in lines if "beside" in ln]
    assert len(beside) == 3, out
    assert any("bypass.yaml" in ln and "<- lib.rs" in ln and "called_by" in ln for ln in beside)
    assert any("bypass.yaml" in ln and "<- router.rs" in ln and "called_by" in ln for ln in beside)
    # lib.rs's plain string to a card it already calls
    assert any("lib.yaml" in ln and "bypass.rs" in ln and "calls" in ln for ln in beside)
    # untyped with no typed counterpart: reported, not "beside"
    assert any("<- trust.rs" in ln and "no type:" in ln for ln in set(lines) - set(beside))
    assert "None" not in out


def test_lint_names_them_too(tmp_path):
    comp = write_010(tmp_path)
    run(comp, "--apply")
    out = run(comp, "--lint").stdout
    beside = [ln for ln in out.splitlines() if "beside" in ln]
    assert len(beside) == 2 and "lib.rs" in beside[0] and "router.rs" in beside[1], out


def test_plain_string_beside_a_typed_edge_is_one_relation(tmp_path):
    cards = normalize.load_cards(str(write_010(tmp_path)))
    path = next(p for p in cards if p.endswith("lib.yaml"))
    without = {p: dict(d) for p, d in cards.items()}
    without[path]["depends_on"] = [e for e in cards[path]["depends_on"] if isinstance(e, dict)]
    (out, a), (_o, b) = normalize.normalize(cards), normalize.normalize(without)
    for k in ("before", "after", "raw_pairs_before", "raw_pairs_after", "triples_before", "triples_after"):
        assert a[k] == b[k], k
    bypass = next(d for p, d in out.items() if p.endswith("bypass.yaml"))
    assert typed(bypass["depended_by"]).count(("lib.rs", "called_by")) == 1


@pytest.mark.parametrize("side", ["depends_on", "depended_by"])
@pytest.mark.parametrize("value", ["", "''", "5", "true", "[calls]", "{calls: 1}", "2026-01-01"])
def test_a_type_that_is_not_a_kind_is_left_as_written(tmp_path, side, value):
    comp = tmp_path / ".fabric" / "components"
    comp.mkdir(parents=True)
    entry = f"- target: b\n  type: {value}\n".replace(": \n", ":\n")
    other = "- target: b\n  type: uses\n"
    (comp / "a.yaml").write_text(
        HEAD.format("a") + (f"depends_on:\n{entry}{other}" if side == "depends_on"
                            else f"depends_on:\n{other}depended_by:\n{entry}"))
    (comp / "b.yaml").write_text(HEAD.format("b"))
    r = run(comp, "--apply")
    assert r.stderr == "" and "##UNMAPPED=1## ##CHANGED=2##" in r.stdout, r.stdout + r.stderr
    assert entry in (comp / "a.yaml").read_text()
    assert load(comp, "b")["depended_by"] == [{"target": "a", "type": "imported_by"}]
    assert "renamed: uses x1\n" in r.stdout


def test_indented_list_and_unusual_yaml_keep_their_data(tmp_path):
    """Indented items are re-aligned to the card's list, otherwise verbatim; an
    edge whose text cannot stand alone (an alias) keeps its data."""
    comp = tmp_path / ".fabric" / "components"
    comp.mkdir(parents=True)
    (comp / "a.yaml").write_text(
        HEAD.format("a") + "purpose: &p shared words\ndepends_on:\n"
        "  - target: b\n    relationship: \"calls\"\n    why: |\n      two\n        lines\n"
        "  - target: b\n    type: uses\n"
        "# about the next key\ndepended_by: []\n")
    (comp / "b.yaml").write_text(
        HEAD.format("b") + "purpose: &p shared words\ndepends_on:\n"
        "- {target: a, relationship: *p}\n- {target: a, type: uses}\n")
    before = normalize.load_cards(str(comp))
    r = run(comp, "--apply")
    assert r.stderr == "" and "##UNMAPPED=2## ##CHANGED=2##" in r.stdout, r.stdout + r.stderr
    assert ('- target: b\n  relationship: "calls"\n  why: |\n    two\n      lines\n'
            in (comp / "a.yaml").read_text())
    for p, d in normalize.load_cards(str(comp)).items():
        assert before[p]["depends_on"][0] in d["depends_on"]
