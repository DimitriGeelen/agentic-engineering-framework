"""T-5780 step b — enrich extracts template renders and variable-rooted data files.

The ontology agent's T-148 measure on our map (T-5758) named links the map
lacked: web/blueprints/approvals.py renders "_approvals_content.html" (a name
Flask resolves against its template folder) and agents/audit/audit.sh reads
"$CONTEXT_DIR/project/learnings.yaml" (a data file behind a variable). Both
resolve against carded locations and need exactly one match.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "agents" / "fabric" / "lib"))

import enrich  # noqa: E402

FILES = {
    "web/templates/_approvals_content.html": "<div></div>\n",
    "web/templates/base.html": "<html></html>\n",
    "web/blueprints/approvals.py": "",
    "agents/audit/audit.sh": "",
    ".context/project/learnings.yaml": "learnings: []\n",
    "docs/a/settings.yaml": "",
    "lib/b/settings.yaml": "",
    "tests/unit/test_page.py": "",
    "tools/list_surfaces.py": "",
}


def _forward(tmp_path, overrides):
    files = dict(FILES)
    files.update(overrides)
    cards, loc_to_id = {}, {}
    for i, (loc, text) in enumerate(sorted(files.items())):
        p = tmp_path / loc
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        cid = f"C-{i:03d}"
        cards[f"card-{cid}.yaml"] = {"id": cid, "location": loc}
        loc_to_id[loc] = cid
    id_to_loc = {v: k for k, v in loc_to_id.items()}
    fwd = enrich.compute_forward_edges(cards, loc_to_id, str(tmp_path))
    out = {}
    for card_path, edges in fwd.items():
        src = cards[card_path]["location"]
        out[src] = {(id_to_loc[e["target"]], e["type"]) for e in edges}
    return out


def test_render_template_name_resolves_to_template(tmp_path):
    out = _forward(tmp_path, {"web/blueprints/approvals.py":
        'from flask import render_template\n'
        'def page():\n'
        '    return render_template("_approvals_content.html", x=1)\n'})
    assert ("web/templates/_approvals_content.html", "renders") in out["web/blueprints/approvals.py"]


def test_render_helper_on_next_line_and_template_keyword(tmp_path):
    out = _forward(tmp_path, {"web/blueprints/approvals.py":
        'def page():\n'
        '    return render_page(\n'
        '        "base.html", x=1)\n'
        'CFG = dict(template_name="_approvals_content.html")\n'})
    edges = out["web/blueprints/approvals.py"]
    assert ("web/templates/base.html", "renders") in edges
    assert ("web/templates/_approvals_content.html", "renders") in edges


def test_template_name_in_a_list_or_a_test_is_not_a_render(tmp_path):
    out = _forward(tmp_path, {
        "tools/list_surfaces.py": 'SURFACES = ["base.html", "_approvals_content.html"]\n',
        "tests/unit/test_page.py": 'def test_x():\n    render_template("base.html")\n',
    })
    for src in ("tools/list_surfaces.py", "tests/unit/test_page.py"):
        assert not any(t == "renders" for _, t in out.get(src, set())), src


def test_variable_rooted_data_file_is_read(tmp_path):
    out = _forward(tmp_path, {"agents/audit/audit.sh":
        '#!/bin/bash\nLEARNINGS_FILE="$CONTEXT_DIR/project/learnings.yaml"\n'})
    assert (".context/project/learnings.yaml", "reads") in out["agents/audit/audit.sh"]


def test_ambiguous_or_dirless_tail_gives_no_edge(tmp_path):
    out = _forward(tmp_path, {"agents/audit/audit.sh":
        '#!/bin/bash\n'
        'A="$X/settings.yaml"\n'          # no directory part
        'B="${Y}/b/settings.yaml"\n'      # matches lib/b/settings.yaml only -> edge
        'C="$Z/x/settings.yaml"\n'        # matches nothing
        '# D="$W/project/learnings.yaml"  (a comment, not a read)\n'})
    edges = out.get("agents/audit/audit.sh", set())
    assert edges == {("lib/b/settings.yaml", "reads")}


# ── step a: `dispatches` (router -> handler) ─────────────────────────────────

import vocabulary  # noqa: E402


def test_dispatches_is_declared_and_carries_no_impact():
    assert vocabulary.REVERSE_EDGE_TYPE["dispatches"] == "dispatched_by"
    assert "dispatches" in vocabulary.NO_IMPACT_KINDS
    assert "dispatches" not in vocabulary.IMPACT_KINDS
    assert vocabulary.IMPACT_KINDS <= vocabulary.EDGE_KINDS
    assert set(vocabulary.IMPACT_DEPENDENT_KINDS) == {"calls", "renders", "triggers"}


def test_authored_dispatch_edge_supersedes_a_detected_call(tmp_path):
    """A router card that dispatches to a handler must not get a `calls` edge
    to the same handler back from the shell detector on the next enrich."""
    files = {"bin/router": "#!/bin/bash\ncase \"$1\" in\n  x) exec \"$(dirname \"$0\")/../agents/h.sh\" ;;\nesac\n",
             "agents/h.sh": "#!/bin/bash\necho h\n"}
    cards, loc_to_id = {}, {}
    for i, (loc, text) in enumerate(sorted(files.items())):
        p = tmp_path / loc
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        p.chmod(0o755)
        cards[f"c{i}.yaml"] = {"id": loc, "location": loc}
        loc_to_id[loc] = loc
    base = enrich.compute_forward_edges(cards, loc_to_id, str(tmp_path))
    assert any(e == {"target": "agents/h.sh", "type": "calls"} for es in base.values() for e in es), base
    router = next(c for c in cards.values() if c["location"] == "bin/router")
    router["depends_on"] = [{"target": "agents/h.sh", "type": "dispatches"}]
    after = enrich.compute_forward_edges(cards, loc_to_id, str(tmp_path))
    assert not any(e["target"] == "agents/h.sh" for es in after.values() for e in es), after
