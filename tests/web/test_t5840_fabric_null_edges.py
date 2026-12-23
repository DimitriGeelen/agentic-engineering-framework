"""T-5840: a card whose edge list is present but empty (`depends_on:` -> null) must not take the
fabric pages down, and the validator must name it.

Origin: 010-termlink (their T-4049): /fabric and /fabric/graph answered HTTP 500 for weeks
because `c.get("depends_on", [])` returns None when the key exists with no value.
"""
import importlib.util
from pathlib import Path

import pytest

import web.blueprints.fabric as fabric_bp

ROOT = Path(__file__).resolve().parents[2]

NULL_CARD = """id: C-T5840-NULL
name: t5840-null-edges
type: script
subsystem: test
location: lib/t5840_null.sh
purpose: fixture card with empty edge lists
depends_on:
depended_by:
"""

OK_CARD = """id: C-T5840-OK
name: t5840-ok-edges
type: script
subsystem: test
location: lib/t5840_ok.sh
purpose: control card with explicit empty lists
depends_on: []
depended_by: []
"""


@pytest.fixture()
def cards(tmp_path, monkeypatch):
    comp = tmp_path / "components"
    comp.mkdir()
    (comp / "t5840-null-edges.yaml").write_text(NULL_CARD)
    (comp / "t5840-ok-edges.yaml").write_text(OK_CARD)
    monkeypatch.setattr(fabric_bp, "FABRIC_DIR", str(tmp_path))
    monkeypatch.setattr(fabric_bp, "COMP_DIR", str(comp))
    monkeypatch.setattr(fabric_bp, "_comp_cache", {"mtime": 0, "data": []})
    return comp


@pytest.fixture()
def client():
    from web.app import app
    app.config["TESTING"] = True
    return app.test_client()


@pytest.mark.parametrize("url", ["/fabric", "/fabric/graph", "/fabric/component/t5840-null-edges"])
def test_pages_answer_200_with_a_null_edge_list(cards, client, url):
    r = client.get(url)
    assert r.status_code == 200, f"{url} -> {r.status_code}"


def test_null_card_detail_shows_no_edges(cards, client):
    r = client.get("/fabric/component/t5840-null-edges")
    assert r.status_code == 200
    assert b"Depends On (" not in r.data


def _validate_module():
    spec = importlib.util.spec_from_file_location(
        "fabric_validate", ROOT / "agents" / "fabric" / "lib" / "validate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_validator_names_a_null_edge_list():
    v = _validate_module()
    found = v.edge_findings("x.yaml", {"depends_on": None, "depended_by": []})
    assert any("depends_on: empty (null)" in msg for _, msg in found), found


def test_validator_control_missing_key_and_empty_list_are_not_findings():
    v = _validate_module()
    assert v.edge_findings("x.yaml", {"depended_by": []}) == []
    assert v.edge_findings("x.yaml", {}) == []
