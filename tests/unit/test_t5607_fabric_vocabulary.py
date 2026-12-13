"""T-5607 — fabric writers use the T-5563 edge vocabulary.

T-5563 GO (docs/reports/T-5563-fabric-edge-vocabulary.md) adopts 13 forward
edge kinds. Slice 1 is the writers only:

  1. the three import detectors in enrich.py write `imports`, not `uses`;
  2. REVERSE_EDGE_TYPE names an inverse for each of the 13 kinds, and a kind
     outside them gets NO inverse (a warning instead) — never `<kind>_by`,
     which is what produced `called_by_by` and `wrapped_by_by`;
  3. edge_shape.py repairs a string edge to `imports` / `imported_by`, and
     reports an edge key other than target, type, note, contract, location
     without rewriting the card.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LIB = REPO_ROOT / "agents" / "fabric" / "lib"
sys.path.insert(0, str(LIB))

import edge_shape  # noqa: E402
import enrich  # noqa: E402

KINDS = ("calls", "imports", "reads", "writes", "tests", "renders", "includes",
         "extends", "registers", "triggers", "wraps", "implements", "references",
         "dispatches")  # T-5780: ratified in the shared ontology 2026-12-13


# ── 1. import detectors write `imports` ──────────────────────────────────────

def test_generic_python_import_detector_emits_imports(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "helper.py").write_text("X = 1\n")
    edges = enrich.detect_generic_python_imports(
        "from helper import X\n", "pkg/main.py", str(tmp_path))
    assert edges == [("pkg/helper.py", "imports")]


def test_ts_js_import_detector_emits_imports(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "util.ts").write_text("export const a = 1;\n")
    edges = enrich.detect_ts_js_imports(
        "import { a } from './util';\n", "src/main.ts", str(tmp_path))
    assert edges == [("src/util.ts", "imports")]


def test_sys_path_import_detector_emits_imports(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "helper_mod.py").write_text("X = 1\n")
    src = ("import sys\n"
           'sys.path.insert(0, str(ROOT / "tests"))\n'
           "import helper_mod\n")
    edges = enrich.detect_sys_path_imports(src, "tools/run.py", str(tmp_path))
    assert ("tests/helper_mod.py", "imports") in edges
    assert all(t != "uses" for _, t in edges)


# ── 2. inverse table ─────────────────────────────────────────────────────────

def test_every_declared_kind_has_an_inverse():
    missing = [k for k in KINDS if k not in enrich.REVERSE_EDGE_TYPE]
    assert missing == []
    for k, inv in enrich.REVERSE_EDGE_TYPE.items():
        assert inv.endswith("_by") and not inv.endswith("_by_by"), (k, inv)
    assert len(set(enrich.REVERSE_EDGE_TYPE.values())) == len(enrich.REVERSE_EDGE_TYPE)


def _cards(forward_type):
    cards = {
        "a.yaml": {"id": "A", "location": "a.py",
                   "depends_on": [{"target": "B", "type": forward_type}]},
        "b.yaml": {"id": "B", "location": "b.py"},
    }
    return cards, {"A": "a.yaml", "B": "b.yaml"}


def test_unknown_kind_gets_no_inverse_and_one_warning(capsys):
    cards, id_to_card = _cards("called_by")  # an inverse used as a forward kind
    rev = enrich.compute_reverse_edges({}, cards, id_to_card)
    assert rev == {}
    err = capsys.readouterr().err
    assert err.count("\n") == 1, err
    assert "a.yaml" in err and "called_by" in err
    assert "_by_by" not in err


def test_unknown_kind_never_gets_by_suffix(capsys):
    for kind in ("uses", "wrapped_by", "complements"):
        cards, id_to_card = _cards(kind)
        rev = enrich.compute_reverse_edges({}, cards, id_to_card)
        types = [e["type"] for edges in rev.values() for e in edges]
        assert f"{kind}_by" not in types and types == []


def test_declared_kind_gets_named_inverse():
    cards, id_to_card = _cards("imports")
    rev = enrich.compute_reverse_edges({}, cards, id_to_card)
    assert rev == {"b.yaml": [{"target": "A", "type": "imported_by"}]}


# ── 3. edge_shape ────────────────────────────────────────────────────────────

def test_fix_default_is_imports():
    text = ("id: lib/a.py\nlocation: lib/a.py\n"
            "depends_on:\n- lib/b.py\n"
            "depended_by:\n- lib/c.py\n- tests/unit/t.py\n")
    new, n = edge_shape.fix_text(text, None)
    assert n == 3
    assert "type: imports\n" in new
    assert "type: imported_by\n" in new
    assert "type: tested_by" in new
    assert "uses" not in new


def _write_card(tmp_path, extra):
    cdir = tmp_path / "components"
    cdir.mkdir()
    body = ("id: lib/a.py\nlocation: lib/a.py\ndepends_on:\n"
            "- target: lib/b.py\n  type: calls\n  note: fine\n  contract: fine\n"
            "  location: fine\n" + extra)
    (cdir / "a.yaml").write_text(body)
    return cdir, body


def test_sixth_edge_key_is_reported_not_rewritten(tmp_path):
    cdir, body = _write_card(tmp_path, "- target: lib/c.py\n  type: calls\n  description: odd\n")
    rows, counts = edge_shape.scan_extra_keys(str(cdir))
    assert counts["extra_keys"] == 1
    assert rows[0][0] == "a.yaml" and "description" in rows[0][3]
    out = subprocess.run([sys.executable, str(LIB / "edge_shape.py"), str(cdir)],
                         capture_output=True, text=True)
    assert out.returncode == 0
    assert "##EXTRA_EDGE_KEYS=1##" in out.stdout
    assert "##MALFORMED_EDGES=0##" in out.stdout  # today's count is unchanged
    subprocess.run([sys.executable, str(LIB / "edge_shape.py"), str(cdir), "--fix"],
                   capture_output=True, text=True)
    assert (cdir / "a.yaml").read_text() == body


def test_allowed_keys_are_not_reported(tmp_path):
    cdir, _ = _write_card(tmp_path, "")
    _, counts = edge_shape.scan_extra_keys(str(cdir))
    assert counts["extra_keys"] == 0
