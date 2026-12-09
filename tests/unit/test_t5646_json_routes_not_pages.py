"""T-5646: `fw reviewer judge` required screenshots of every GET route of a changed
blueprint. For T-5629 (web/blueprints/designer_api.py) that meant /api/health,
/api/list, ... : JSON endpoints with no HTML document, so no seat could capture them
and the ledger refused every green. A route whose view only answers JSON is not a page;
a route a criterion names stays required, and no rendering route is dropped."""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent.parent
sys.path.insert(0, str(_ROOT))

from lib.reviewer import judge_cli  # noqa: E402

MIXED = '''
import json
from flask import Blueprint, Response, jsonify, redirect
from web.shared import render_page
bp = Blueprint("m", __name__)

def _ok(**kw):
    return jsonify(kw)

def _page(name):
    return render_page("x.html", name=name)

@bp.route("/page")
def page(): return render_page("p.html")

@bp.route("/helper-page")
def helper_page():
    if False:
        return jsonify({})
    return _page("h")

@bp.route("/api/direct")
def direct(): return jsonify({"ok": True})

@bp.route("/api/helper")
def helper(): return _ok(a=1)

@bp.route("/api/dumps")
def dumps(): return json.dumps({"a": 1}), 200

@bp.route("/api/mimetype")
def mimetype(): return Response("{}", mimetype="application/json")

@bp.route("/feed")
def feed(): return jsonify([])

@bp.route("/go")
def go(): return redirect("/page")

@bp.route("/fragment")
def fragment(): return Response("<option>x</option>")
'''


def _root(tmp_path: Path, name: str, src: str) -> Path:
    (tmp_path / ".context/working").mkdir(parents=True)
    (tmp_path / ".context/working/watchtower.url").write_text("http://127.0.0.1:3000\n")
    (tmp_path / "web/blueprints").mkdir(parents=True)
    (tmp_path / f"web/blueprints/{name}").write_text(src)
    return tmp_path


def test_json_only_views_are_not_pages(tmp_path):
    root = _root(tmp_path, "m.py", MIXED)
    pages = judge_cli._pages_for(root, "T-9999", "changed web/blueprints/m.py", [])
    assert pages == ["/page", "/helper-page", "/go", "/fragment"]


def test_designer_api_gives_no_required_pages(tmp_path):
    src = (_ROOT / "web/blueprints/designer_api.py").read_text()
    root = _root(tmp_path, "designer_api.py", src)
    pages = judge_cli._pages_for(root, "T-9999", "changed web/blueprints/designer_api.py", [])
    assert pages == [], pages


def test_template_rendering_blueprint_keeps_its_routes(tmp_path):
    src = (_ROOT / "web/blueprints/tasks.py").read_text()
    root = _root(tmp_path, "tasks.py", src)
    pages = judge_cli._pages_for(root, "T-9999", "changed web/blueprints/tasks.py", [])
    assert pages, "a rendering blueprint must still give pages"
    assert set(judge_cli._get_routes(src)) - {r for r in judge_cli._get_routes(src) if "<" in r} \
        <= set(pages) | judge_cli._json_only_routes(src)
    assert "/tasks" in pages


def test_route_named_by_criterion_stays_required(tmp_path):
    # /feed answers JSON, so the blueprint scan leaves it out; a criterion naming it keeps it.
    root = _root(tmp_path, "m.py", MIXED)
    crit = [{"text": "Feed renders", "body": "`/feed` and /go look as before"}]
    pages = judge_cli._pages_for(root, "T-9999", "changed web/blueprints/m.py", crit)
    assert pages[:2] == ["/feed", "/go"]


def test_api_endpoint_quoted_in_criterion_is_not_a_page(tmp_path):
    # names_page (lib/evidence_need.py) never counts /api/; the backticked and URL branches agree.
    root = _root(tmp_path, "m.py", "")
    body = ("`/api/save` replied 200; `/api/instances?template=x` 404s; "
            "http://127.0.0.1:3000/api/list too; `/designer/app` renders")
    pages = judge_cli._pages_for(root, "T-9999", "", [{"text": "t", "body": body}])
    assert pages == ["/designer/app"], pages


def test_unparsable_blueprint_drops_nothing():
    assert judge_cli._json_only_routes("def broken(:\n") == set()
