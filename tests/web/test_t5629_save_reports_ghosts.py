"""T-5629: /api/save must say when it creates a ghost documentation task.

Origin: aef-greenfield-test be.105 — saving a map whose off-page link names a
workflow that does not exist minted a human-owned task (T-2577, deliberate) and
the save response was just {ok, v}. They found the task only via fw doctor.
The response now names the dangling links and every task the save created.
Fixture store only: the mint runner is stubbed, no real task is created.
"""

import pytest

import web.blueprints.designer_api as designer_api
from web import designer_registry

from tests.web.test_designer_registry_ghosts import bpmn_with_links

GHOST_UUID = "66666666-6666-4666-8666-666666666666"


@pytest.fixture()
def client(monkeypatch, tmp_path):
    store = tmp_path / "projects"
    monkeypatch.setattr(designer_api, "_STORE", store)
    calls = []

    def fake_mint(s):
        # the real minter, with a recording runner instead of fw task create
        def runner(args):
            calls.append(args)
            return 0, f"ID: T-90{len(calls):02d}\nFile: /tmp/x.md\n"
        return designer_registry.mint_ghost_tasks(s, runner=runner)

    monkeypatch.setattr(designer_api, "mint_ghost_tasks", fake_mint)
    from web.app import app

    app.config["TESTING"] = True
    return app.test_client(), store, calls


def _dangling_map():
    return bpmn_with_links(
        ("n1", "go next", f'<aef:link workflowRef="{GHOST_UUID}" name="gone-flow"/>')
    )


def test_save_names_created_task_and_dangling_link(client):
    c, store, calls = client
    r = c.post("/api/save", json={"id": "referrer", "bpmn": _dangling_map()})
    assert r.status_code == 200
    j = r.get_json()
    assert j["ok"] is True and j["v"] == 1
    assert len(calls) == 1
    assert j["created_tasks"] == [{
        "task": "T-9001", "uuid": GHOST_UUID, "workflow": "gone-flow",
        "referenced_by": [{"id": "referrer", "node": "n1", "nodeName": "go next"}],
    }]
    assert j["dangling_links"] == [{
        "node": "n1", "nodeName": "go next", "workflow": "gone-flow",
        "uuid": GHOST_UUID, "task": "T-9001",
    }]
    assert "T-9001" in j["message"] and "gone-flow" in j["message"]


def test_resave_reports_link_but_creates_nothing(client):
    c, store, calls = client
    c.post("/api/save", json={"id": "referrer", "bpmn": _dangling_map()})
    j = c.post("/api/save", json={"id": "referrer", "bpmn": _dangling_map()}).get_json()
    assert len(calls) == 1  # idempotent per ghost
    assert j["created_tasks"] == []
    assert [d["task"] for d in j["dangling_links"]] == ["T-9001"]
    assert "T-9001" in j["message"]


def test_clean_map_reports_nothing(client):
    c, store, calls = client
    j = c.post("/api/save", json={"id": "plain", "bpmn": bpmn_with_links()}).get_json()
    assert j["ok"] is True
    assert j == {"ok": True, "v": 1}  # clean save keeps its old shape
    assert calls == []


def test_mint_failure_still_names_dangling_link(client, monkeypatch):
    c, store, _ = client

    def boom(s):
        raise RuntimeError("gate exploded")

    monkeypatch.setattr(designer_api, "mint_ghost_tasks", boom)
    j = c.post("/api/save", json={"id": "referrer", "bpmn": _dangling_map()}).get_json()
    assert j["ok"] is True
    assert j["created_tasks"] == []
    assert j["dangling_links"][0]["workflow"] == "gone-flow"
    assert j["dangling_links"][0]["task"] is None
    assert "no task" in j["message"]
