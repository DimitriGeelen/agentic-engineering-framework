"""T-5913: policy/aef-field-catalog.json, AEF's own field catalog, stays what the code says.

The drift tests copy the owning files to a scratch root and change one of them there: a check
only ever seen passing cannot be told from one that never looks.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import field_catalog as fc  # noqa: E402

CATALOG = json.loads((ROOT / fc.OUT).read_text())
ROWS = {r["ref"]: r for r in CATALOG["attributes"]}


@pytest.fixture()
def tree(tmp_path):
    """The real owning files, copied; returns edit(path, old, new)."""
    paths = {p for e in fc.ENTITIES.values() for p, _ in e["owners"]}
    for e in fc.ENTITIES.values():
        for spec in e["fields"].values():
            paths |= {where.split()[0] for where, _ in spec["values"]}
            paths |= {spec["via"][0]} if spec["via"] else set()
            paths |= {spec["pattern"][0].split()[0]} if spec["pattern"] else set()
    for p in paths:
        (tmp_path / p).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / p).write_text((ROOT / p).read_text())

    def edit(path, old, new):
        text = (tmp_path / path).read_text()
        assert old in text
        (tmp_path / path).write_text(text.replace(old, new, 1))
        return tmp_path
    edit.root = tmp_path
    return edit


def _values(cat, ref):
    return next(r for r in cat["attributes"] if r["ref"] == ref)["in"]


def test_committed_catalog_is_what_the_code_gives():
    r = subprocess.run([sys.executable, str(ROOT / "tools/field_catalog.py"), "check"],
                       capture_output=True, text=True, cwd="/")
    assert r.returncode == 0, r.stderr


def test_required_objects_and_sources():
    entities = {r["entity"] for r in ROWS.values()}
    assert {"Task", "InceptionDecision", "Session", "Handover", "Dispatch", "Verdict",
            "Tier0Approval", "Arc", "RestartSignal", "PushState", "DispatchWorkflow", "BusResult",
            "Tier0ActionRequest", "Tier0CommandApproval", "BypassEntry", "Learning", "Decision",
            "Observation", "Pattern", "Episodic", "ResearchReport"} <= entities
    for ref, r in ROWS.items():
        assert r["sources"] and all((ROOT / s).is_file() for s in r["sources"]), ref
        assert r["description"], ref
        assert ("in" not in r) or (r["in"] and r["valueSource"]), ref
    assert {f"aef.task.{k}" for k in ("status", "horizon", "owner", "workflow_type")} <= set(ROWS)


def test_task_values_equal_the_enum_source():
    enums = yaml.safe_load((ROOT / "status-transitions.yaml").read_text())
    assert ROWS["aef.task.status"]["in"] == enums["statuses"]["active"]
    assert ROWS["aef.task.workflow_type"]["in"] == enums["workflow_types"]
    assert ROWS["aef.task.horizon"]["in"] == enums["horizons"]
    assert ROWS["aef.task.owner"]["in"] == enums["owners"]


def test_scratch_tree_gives_the_same_catalog(tree):
    assert fc.build(tree.root) == CATALOG


@pytest.mark.parametrize("path,old,new,ref,value", [
    ("status-transitions.yaml", "    - issues\n", "    - issues\n    - on-hold\n", "aef.task.status", "on-hold"),
    ("lib/arc.sh", 'ARC_STATES=("draft"', 'ARC_STATES=("paused" "draft"', "aef.arc.status", "paused"),
    ("lib/verdict_ledger.py", "OUTCOMES = (GREEN,", 'OUTCOMES = ("blue", GREEN,', "aef.verdict.outcome", "blue"),
    ("lib/spawn.py", '{"success",', '{"success", "stopped",', "aef.dispatch.outcome", "stopped"),
    ("lib/tier0_action.py", '"state": "approved"', '"state": "granted"', "aef.tier0_approval.state", "granted"),
])
def test_a_new_value_in_the_code_reaches_the_catalog(tree, path, old, new, ref, value):
    assert value not in ROWS[ref]["in"]
    assert value in _values(fc.build(tree(path, old, new)), ref)


@pytest.mark.parametrize("path,old,new,says", [
    (fc.TASK_MD, "horizon: now", "horizon: now\nurgency: high", "Task.urgency"),              # new field
    (fc.TASK_MD, "date_finished:", "finished_on:", "Task.date_finished: no owner"),           # renamed
    (fc.EPISODIC, "duration_days: $", "review_days: 1\nduration_days: $", "Episodic.review_days"),    # new field
    (fc.PATTERN, "    date_learned: $", "    learned_on: $", "Pattern.date_learned"),               # renamed
    (fc.INC_WEB, '_extract_section(artifact_body, "Recom', '_extract_section(artifact_body, "Adv',
     "ResearchReport.recommendation"),                                                         # no longer read
    ("lib/arc.sh", "ARC_STATES=(", "STATES=(", "Arc.status: no allowed values"),              # reader finds nothing
    ("lib/resolver.py", '{"retry_of_dispatch_id":', '{"retry_of":', "Dispatch.retry_of_dispatch_id"),
])
def test_a_field_change_in_the_code_is_refused(tree, path, old, new, says):
    with pytest.raises(fc.CatalogError, match=re.escape(says)):
        fc.build(tree(path, old, new))


# ── the pinned validator reads it ─────────────────────────────────────────────────────────

FIXTURE = (ROOT / "tests/fixtures/832/s4-exemplar.bpmn").read_text()
AT = '<aef:position x="265.0" y="368.0"/>'




def _io_findings(tmp_path, const, field="aef.task.status", type_ref="Task"):
    """Findings of the validator's own CLI with --field-catalog on a map whose step updates a task."""
    io = (f'<aef:io><aef:output name="task" typeRef="{type_ref}" targetSystem="aef" operation="update">'
          f'<aef:field fieldRef="aef.task.id" role="match"/><aef:field fieldRef="{field}"/>'
          f'<aef:expect fieldRef="{field}" const="{const}" description="the status it leaves"/>'
          '</aef:output></aef:io>')
    bpmn = tmp_path / "m.bpmn"
    assert FIXTURE.count(AT) == 1
    bpmn.write_text(FIXTURE.replace(AT, AT + io))
    pin = yaml.safe_load((ROOT / "policy/designer-pin.yaml").read_text())
    r = subprocess.run([sys.executable, str(ROOT / pin["validator_path"]), "--json", "--field-catalog",
                        str(ROOT / fc.OUT), str(bpmn)], capture_output=True, text=True)
    # exit 2 is both "map has errors" and "could not load"; only the first prints the JSON report
    rules = {f["rule"] for f in json.loads(r.stdout)["findings"]}
    return {x for x in rules if re.match(r"[EW]-XML-IO-(FIELD|EXPECT|MATCH|UNWRAPPED|INCOMPLETE)", x)}


def test_validator_accepts_a_correct_state_change(tmp_path):
    assert _io_findings(tmp_path, "started-work") == set()


def test_validator_refuses_a_status_the_code_does_not_have(tmp_path):
    assert _io_findings(tmp_path, "finished") == {"E-XML-IO-EXPECT-CONTRADICTS"}


def test_validator_flags_unknown_field_and_wrong_object(tmp_path):
    assert "W-XML-IO-FIELD-UNKNOWN" in _io_findings(tmp_path, "x", field="aef.customer.name")
    assert "W-XML-IO-FIELD-ENTITY" in _io_findings(tmp_path, "started-work", type_ref="Arc")


@pytest.mark.parametrize("value,refused", [("0", False), ("3", False), ("4", True)])
def test_confidence_is_a_closed_range(tmp_path, value, refused):
    """T-5916: the template's "confidence: 0-3" is the rule, so an expect outside it is refused."""
    assert ROWS["aef.inception_question.confidence"]["in"] == ["0", "1", "2", "3"]
    found = _io_findings(tmp_path, value, field="aef.inception_question.confidence", type_ref="InceptionQuestion")
    assert ("E-XML-IO-EXPECT-CONTRADICTS" in found) is refused


def test_a_wider_confidence_range_reaches_the_catalog(tree):
    cat = fc.build(tree(fc.INC_MD, "confidence: 0-3 ", "confidence: 0-5 "))
    assert _values(cat, "aef.inception_question.confidence")[-1] == "5"


# ── this project serves it ────────────────────────────────────────────────────────────────


def test_config_points_at_it_and_the_endpoint_serves_it(monkeypatch):
    import web.blueprints.designer_api as api
    monkeypatch.delenv("FW_DESIGNER_FIELD_CATALOG", raising=False)
    monkeypatch.setattr(api, "PROJECT_ROOT", ROOT)
    assert yaml.safe_load((ROOT / ".framework.yaml").read_text())["DESIGNER_FIELD_CATALOG"] == fc.OUT
    from web.app import app
    r = app.test_client().get("/api/field-catalog", headers={"Accept-Encoding": "identity"})
    assert r.status_code == 200 and r.get_json() == {"ok": True, "catalog": CATALOG}
