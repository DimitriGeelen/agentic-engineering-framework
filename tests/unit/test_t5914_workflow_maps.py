"""T-5914: `fw audit --section workflow-maps` validates every map and reports what it declares.

Fixture maps only (complete, partial, empty, broken); the live corpus is never asserted on.
"""

import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "lib"))
import workflow_map_check as wmc  # noqa: E402

STEPS = {"task", "userTask", "serviceTask", "scriptTask"}
CATALOG = {"version": 1, "attributes": [
    {"ref": "aef.task.id", "notation": "Task.id", "entity": "Task", "keyRole": "primary"},
    {"ref": "aef.task.status", "notation": "Task.status", "entity": "Task", "in": ["captured", "started-work"]},
    {"ref": "x.f9", "notation": "Order.state", "entity": "Order"},
]}

IO = ('<aef:io><aef:output name="task" typeRef="aef:Task" targetSystem="aef" operation="update">'
      '<aef:field fieldRef="aef.task.id" role="match"/><aef:field fieldRef="aef.task.status"/>'
      '{expect}</aef:output></aef:io>')
EXPECT = '<aef:expect fieldRef="aef.task.status" const="started-work"/>'
COND = '<bpmn:conditionExpression>approved</bpmn:conditionExpression>'


def bpmn(io1="", io2="", cond="", default="", lane_ref="work"):
    """start -> work -> gw -> (more | end); more -> end. Two steps, one deciding gateway."""
    def node(tag, nid, x, ext="", attrs=""):
        return (f'<bpmn:{tag} id="{nid}" name="{nid}" {attrs}><bpmn:extensionElements><aef:uid value="u_{nid}"/>'
                f'<aef:position x="{x}" y="100"/>{ext}</bpmn:extensionElements></bpmn:{tag}>')

    def flow(fid, a, b, body=""):
        return (f'<bpmn:sequenceFlow id="{fid}" sourceRef="{a}" targetRef="{b}"><bpmn:extensionElements>'
                f'<aef:uid value="u_{fid}"/></bpmn:extensionElements>{body}</bpmn:sequenceFlow>')
    refs = "".join(f"<bpmn:flowNodeRef>{r}</bpmn:flowNodeRef>" for r in ("start", lane_ref, "gw", "more", "end"))
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"
 xmlns:aef="http://anchorpoint.framework/aef/extensions" id="D" targetNamespace="https://example.org/t">
<bpmn:process id="P" isExecutable="true"><bpmn:extensionElements>
<aef:workflowMeta id="fx" version="1" schemaVersion="2" title="fx" tier_default="1"/>
<aef:meta><aef:prefixes><aef:prefix name="aef" iri="https://example.org/aef#" kind="type"/></aef:prefixes></aef:meta></bpmn:extensionElements>
<bpmn:laneSet id="LS"><bpmn:lane id="agent" name="Agent"><bpmn:extensionElements>
<aef:laneMeta authority="initiative" height="300"/></bpmn:extensionElements>{refs}</bpmn:lane></bpmn:laneSet>
{node("startEvent", "start", 100)}{node("serviceTask", "work", 200, io1)}
{node("exclusiveGateway", "gw", 400, attrs=default)}{node("serviceTask", "more", 500, io2)}{node("endEvent", "end", 700)}
{flow("f1", "start", "work")}{flow("f2", "work", "gw")}{flow("f3", "gw", "more", cond)}
{flow("f4", "gw", "end")}{flow("f5", "more", "end")}
</bpmn:process></bpmn:definitions>'''


COMPLETE = bpmn(IO.format(expect=EXPECT), IO.format(expect=""), COND, 'default="f4"')
PARTIAL = bpmn(IO.format(expect=""), "", COND)
EMPTY = bpmn()


@pytest.fixture
def project(tmp_path):
    (tmp_path / ".context/designer/projects").mkdir(parents=True)
    for d in ("working", "locks", "audits"):
        (tmp_path / ".context" / d).mkdir()
    (tmp_path / "catalog.json").write_text(json.dumps(CATALOG))
    (tmp_path / ".framework.yaml").write_text("DESIGNER_FIELD_CATALOG: catalog.json\n")
    return tmp_path


def add(project, name, *versions, latest=None):
    d = project / ".context/designer/projects" / name
    d.mkdir()
    for n, text in enumerate(versions, 1):
        (d / f"v{n}.bpmn").write_text(text)
    (d / "meta.json").write_text(json.dumps({"id": name, "latest": latest or len(versions)}))


def audit(project):
    """(exit code, output without colour codes) of the section on the fixture project."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("FW_") and k != "FRAMEWORK_ROOT"}
    env["PROJECT_ROOT"] = str(project)
    env["CONTEXT_DIR"] = str(project / ".context")
    r = subprocess.run(["bash", str(REPO / "agents/audit/audit.sh"), "--section", "workflow-maps"],
                       env=env, capture_output=True, text=True, timeout=120)
    out = r.stdout + r.stderr
    for code in ("\x1b[0m", "\x1b[0;31m", "\x1b[0;32m", "\x1b[1;33m", "\x1b[0;33m", "\x1b[0;36m"):
        out = out.replace(code, "")
    return r.returncode, out


def cov(text, catalog=None):
    return wmc.coverage(ET.fromstring(text), STEPS, catalog)


# --- the audit section ---

def test_complete_map_passes_and_names_the_catalog(project):
    add(project, "whole", COMPLETE)
    rc, out = audit(project)
    assert ("[PASS] Workflow map coverage whole@v1: steps with data 2/2, "
            "gateways fully conditioned 1/1, steps with a declared state change 1") in out, out
    assert "0 error(s), 0 warning(s), 0 below full coverage" in out
    assert "field catalog catalog.json" in out and "validate-workflow-" in out
    assert rc == 0


@pytest.mark.parametrize("text,numbers", [
    (PARTIAL, "steps with data 1/2, gateways fully conditioned 0/1, steps with a declared state change 0"),
    (EMPTY, "steps with data 0/2, gateways fully conditioned 0/1, steps with a declared state change 0"),
])
def test_map_below_full_coverage_warns_with_the_numbers(project, text, numbers):
    add(project, "gap", text)
    rc, out = audit(project)
    assert f"[WARN] Workflow map coverage gap@v1: {numbers}" in out, out
    assert "[PASS]" not in out
    assert rc == 1


def test_validator_error_fails_and_warning_warns_naming_map_and_finding(project):
    add(project, "bad", bpmn(lane_ref="nowhere"))
    add(project, "loose", EMPTY)
    rc, out = audit(project)
    assert rc == 2
    assert "[FAIL] Workflow map bad@v1: [E-" in out, out
    assert "[WARN] Workflow map loose@v1: [W-XML-GW-AMBIGUOUS] exclusiveGateway 'gw'" in out


def test_catalog_is_applied_unknown_field_is_reported(project):
    add(project, "m", COMPLETE.replace('fieldRef="aef.task.status"/>', 'fieldRef="aef.task.nope"/>'))
    _, out = audit(project)
    assert "W-XML-IO-FIELD-UNKNOWN" in out, out


def test_unparseable_map_fails_and_does_not_hide_the_others(project):
    add(project, "a-torn", "<bpmn:definitions")
    add(project, "whole", COMPLETE)
    rc, out = audit(project)
    assert rc == 2 and "a-torn@v1: [E-XML-PARSE]" in out and "coverage whole@v1" in out


def test_newest_file_is_checked_when_meta_latest_lags(project):
    add(project, "m", EMPTY, COMPLETE, latest=1)
    rc, out = audit(project)
    assert "coverage m@v2: steps with data 2/2" in out and "m@v2 (meta.json latest: 1)" in out
    assert rc == 2 and "[FAIL] Workflow maps: meta.json 'latest' is not the newest version" in out, out


def test_latest_held_for_a_recorded_reason_is_named_not_failed(project):
    add(project, "m", COMPLETE, COMPLETE)
    wmc.designer_store.hold(project / ".context/designer/projects/m", 1, "v2 waits for the operator")
    rc, out = audit(project)
    assert "current version held at v1, newest is v2: v2 waits for the operator" in out, out
    assert rc == 0 and "is not the newest version" not in out, out


@pytest.mark.parametrize("setting,verdict,words", [
    ("", "WARN", "no field catalog configured"),
    ("missing.json", "FAIL", "field catalog cannot be used"),
    ("../outside.json", "FAIL", "field catalog cannot be used"),
])
def test_catalog_absent_or_unusable_is_said_and_maps_still_checked(project, setting, verdict, words):
    (project / ".framework.yaml").write_text(f"DESIGNER_FIELD_CATALOG: {setting}\n" if setting else "x: 1\n")
    add(project, "whole", COMPLETE)
    _, out = audit(project)
    line = next(ln for ln in out.splitlines() if words in ln)
    assert f"[{verdict}]" in line
    assert "coverage whole@v1" in out and "no field catalog: 0 error(s)" in out


def test_no_map_store_is_info_not_a_verdict(project):
    (project / ".context/designer/projects").rmdir()
    rc, out = audit(project)
    assert rc == 0 and "no map store" in out


def test_section_stays_outside_the_pre_push_section():
    """`structure` is what pre-push runs; a map error must not refuse unrelated pushes."""
    src = (REPO / "agents/audit/audit.sh").read_text()
    start = src.index('if should_run_section "workflow-maps"; then')
    assert src.index("fi # end tree") < start < src.index("check_workflow_maps() {")


# --- what counts as covered ---

def test_empty_io_wrapper_is_not_data():
    assert cov(bpmn("<aef:io/>"))["io"] == 0


def test_blank_condition_is_not_a_condition():
    blank = "<bpmn:conditionExpression> </bpmn:conditionExpression>"
    assert cov(bpmn(cond=blank, default='default="f4"'))["conditioned"] == 0


def test_default_naming_another_nodes_flow_does_not_count():
    assert cov(bpmn(cond=COND, default='default="f2"'))["conditioned"] == 0


def test_status_is_recognised_by_ref_by_catalog_notation_and_by_enclosing_field():
    cat = {"rows": {r["ref"]: r for r in CATALOG["attributes"]}}

    def io(body):
        return bpmn(f"<aef:io>{body}</aef:io>")
    assert cov(io(f"<aef:output>{EXPECT}</aef:output>"))["status"] == 1
    assert cov(io('<aef:output><aef:expect fieldRef="x.f9" const="a"/></aef:output>'), cat)["status"] == 1
    assert cov(io('<aef:input fieldRef="aef.task.status"><aef:expect const="a"/></aef:input>'))["status"] == 1
    assert cov(io('<aef:output><aef:expect fieldRef="aef.task.id" const="a"/></aef:output>'), cat)["status"] == 0


def test_map_without_steps_is_never_full():
    assert not wmc.is_full({"steps": 0, "io": 0, "gateways": 0, "conditioned": 0, "status": 0})


def test_mismatched_validator_is_refused(tmp_path):
    (tmp_path / "policy").mkdir()
    (tmp_path / "v.py").write_text("x = 1\n")
    (tmp_path / "policy/designer-pin.yaml").write_text("validator_path: v.py\nvalidator_sha256: beef\n")
    with pytest.raises(wmc.CannotRun, match="sha256 mismatch"):
        wmc.load_validator(tmp_path, tmp_path)
