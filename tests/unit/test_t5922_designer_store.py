"""T-5922: one definition of a designer map's current version, kept by every save path.

Fixture stores only; the live corpus is checked by `fw audit --section workflow-maps`.
"""

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "lib"))
import designer_scope  # noqa: E402
import designer_store as ds  # noqa: E402

BPMN = ('<d xmlns:aef="http://anchorpoint.framework/aef/extensions">'
        '<aef:workflowMeta id="m" n="{n}"/></d>')


def make(store, name="m", files=1, latest=None, ledger=None, **extra):
    d = store / name
    d.mkdir(parents=True)
    for n in range(1, files + 1):
        (d / f"v{n}.bpmn").write_text(BPMN.format(n=n))
    ledger = files if ledger is None else ledger
    ds.write_meta(d, {"id": name, "latest": files if latest is None else latest, "updated": 1,
                      "versions": [{"v": n, "note": "", "ts": n * 10} for n in range(1, ledger + 1)], **extra})
    return d


def cli(*args):
    return subprocess.run([sys.executable, str(REPO / "lib/designer_store.py"), *map(str, args)],
                          capture_output=True, text=True, timeout=30)


def test_mark_makes_the_version_it_writes_current(tmp_path):
    """The origin: mark wrote v2 and its ledger entry and left latest at 1."""
    d = make(tmp_path)
    assert designer_scope.mark(d, "framework", "why") == 2
    meta = ds.read_meta(d)
    assert meta["latest"] == 2
    assert meta["versions"][-1]["note"] == "why" and meta["updated"] == meta["versions"][-1]["ts"]
    assert ds.disagreements(tmp_path) == []
    assert designer_scope.scope_of(d) == "framework"


def test_sync_moves_latest_only_and_is_idempotent(tmp_path):
    d = make(tmp_path, files=3, latest=2)
    before = {p.name: p.read_bytes() for p in d.glob("*.bpmn")}
    ledger = ds.read_meta(d)["versions"]
    assert ds.disagreements(tmp_path) == ["m: latest 2, newest version on disk 3"]
    assert ds.sync_latest(d) == (2, 3)
    meta = ds.read_meta(d)
    assert (meta["latest"], meta["updated"], meta["versions"]) == (3, 30, ledger)
    assert {p.name: p.read_bytes() for p in d.glob("*.bpmn")} == before
    assert ds.sync_latest(d) is None and ds.disagreements(tmp_path) == []


def test_sync_refuses_a_file_the_ledger_does_not_know(tmp_path):
    d = make(tmp_path, files=2, latest=1, ledger=1)
    with pytest.raises(ValueError, match="no entry in meta.json versions"):
        ds.sync_latest(d)
    assert ds.read_meta(d)["latest"] == 1


def test_hold_excuses_the_version_it_names_and_no_later_one(tmp_path):
    d = make(tmp_path, files=2)
    ds.hold(d, 1, "v2 not reviewed")
    assert ds.disagreements(tmp_path) == [] and ds.sync_latest(d) is None
    (d / "v3.bpmn").write_text(BPMN.format(n=3))
    assert ds.disagreements(tmp_path) == ["m: latest 1, newest version on disk 3"]


@pytest.mark.parametrize("v,reason", [(1, "  "), (2, "is newest"), (9, "no such file")])
def test_hold_refusals(tmp_path, v, reason):
    d = make(tmp_path, files=2)
    with pytest.raises(ValueError):
        ds.hold(d, v, reason)
    assert "latest_held" not in ds.read_meta(d)


def test_unreadable_meta_is_a_disagreement_not_a_pass(tmp_path):
    (make(tmp_path) / "meta.json").write_text("{")
    assert ds.disagreements(tmp_path)[0].startswith("m: meta.json unreadable")


def test_cli_check_sync_hold(tmp_path):
    make(tmp_path, files=2, latest=1)
    r = cli("check", tmp_path)
    assert r.returncode == 1 and "m: latest 1, newest version on disk 2" in r.stdout
    r = cli("sync", tmp_path)
    assert r.returncode == 0 and r.stdout.strip() == "m: latest 1 -> 2"
    assert cli("check", tmp_path).returncode == 0
    assert cli("hold", tmp_path, "m", 1, "--reason", "why").returncode == 0
    assert cli("check", tmp_path).returncode == 0
    assert cli("hold", tmp_path, "m", 1).returncode == 2


@pytest.fixture()
def client(monkeypatch, tmp_path):
    import web.blueprints.designer_api as api
    from web.app import app
    monkeypatch.setattr(api, "_STORE", tmp_path)
    app.config["TESTING"] = True
    return app.test_client()


@pytest.mark.parametrize("held", [False, True])
def test_api_save_never_overwrites_a_newer_version(client, tmp_path, held):
    """With latest behind, save numbered latest + 1 and replaced the newest file."""
    d = make(tmp_path, files=2, latest=1)
    if held:
        ds.hold(d, 1, "why")
    r = client.post("/api/save", json={"id": "m", "bpmn": BPMN.format(n="new")}).get_json()
    assert r["v"] == 3
    assert (d / "v2.bpmn").read_text() == BPMN.format(n=2)
    meta = ds.read_meta(d)
    assert meta["latest"] == 3 and "latest_held" not in meta
    assert [e["v"] for e in meta["versions"]] == [1, 2, 3]


def test_api_delete_keeps_a_hold_on_other_versions(client, tmp_path):
    d = make(tmp_path, files=3)
    ds.hold(d, 2, "why")

    def delete(v):
        assert client.post("/api/delete", json={"id": "m", "v": v}).get_json()["ok"]
        return ds.read_meta(d)
    assert delete(1)["latest"] == 2 and ds.disagreements(tmp_path) == []
    meta = delete(3)  # the version the hold named
    assert meta["latest"] == 2 and "latest_held" not in meta
    assert delete(2)["latest"] == 0 and ds.disagreements(tmp_path) == []
