"""T-5517 (G-141): an arc with no close recommendation is not offered to the operator
as a close decision — the close page says it is not ready (override folded away) and
the arc detail page shows no "Close this arc" button. Scratch store, never live arcs.
"""
import sys

import pytest

sys.path.insert(0, ".")

REC = "## Recommendation\n\n**Recommendation:** CLOSE\n\n**Rationale:** shipped.\n\n## Updates\n"


def _task(root, tid, body):
    d = root / ".tasks" / "completed"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{tid}-probe.md").write_text(f"---\nid: {tid}\nname: probe\nstatus: work-completed\n---\n\n{body}")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from web.blueprints import arcs
    from web.app import app

    _task(tmp_path, "T-951", REC)
    _task(tmp_path, "T-952", "## Recommendation\n\n**Recommendation:** GO\n\n## Updates\n")
    reg = {
        "ready": {"id": "arc-951", "slug": "ready", "name": "Ready", "status": "in-progress",
                  "anchor_task": "T-951", "headline_mechanic": "x"},
        "notready": {"id": "arc-952", "slug": "notready", "name": "Not ready", "status": "in-progress",
                     "anchor_task": "T-952", "headline_mechanic": "x"},
    }
    monkeypatch.setattr(arcs, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(arcs, "_read_arc", lambda i: dict(reg[i]) if i in reg else None)
    monkeypatch.setattr(arcs, "_resolve_constituents", lambda _a: [])
    app.config["TESTING"] = True
    return app.test_client()


def test_close_page_says_not_ready_and_folds_the_override(client):
    html = client.get("/arcs/notready/close").get_data(as_text=True)
    assert "Not ready for your decision" in html
    assert 'data-testid="arc-close-override"' in html
    assert "You can still close" not in html
    # the override form is inside the folded <details>, not the offered path
    i_details = html.index('data-testid="arc-close-override"')
    assert html.index('action="/arcs/notready/close"') > i_details


def test_close_page_with_recommendation_is_unchanged(client):
    html = client.get("/arcs/ready/close").get_data(as_text=True)
    assert "Not ready for your decision" not in html
    assert 'data-testid="arc-close-override"' not in html
    assert 'action="/arcs/ready/close"' in html


def test_detail_page_offers_no_close_button_without_recommendation(client):
    nr = client.get("/arcs/notready").get_data(as_text=True)
    assert 'data-testid="arc-close-not-ready"' in nr
    assert 'class="close-arc-button"' not in nr
    ok = client.get("/arcs/ready").get_data(as_text=True)
    assert 'class="close-arc-button"' in ok
    assert 'data-testid="arc-close-not-ready"' not in ok
