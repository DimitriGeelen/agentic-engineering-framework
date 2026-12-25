"""T-5915: the status changes a map's steps declare are compared with the code's, both ways.

Fixture maps against a copy of the real status-transitions.yaml; one test reads the live map.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import corpus_conformance as cc  # noqa: E402
import corpus_lint  # noqa: E402

REGISTRY = "test-map:\n  primitive: transition-table\n  source: status-transitions.yaml\n"

# (step, required, resulting): together exactly what status-transitions.yaml allows.
COMPLETE = [
    ("create", None, ["captured"]),
    ("start", ["captured"], ["started-work"]),
    ("park", ["captured", "started-work"], ["captured"]),
    ("fix", ["started-work"], ["issues"]),
    ("work", ["started-work", "issues"], ["started-work"]),
    ("finish", ["started-work", "issues"], ["work-completed"]),
    ("archive", ["work-completed"], None),
]


def expect(values):
    ref = 'fieldRef="aef.task.status"'
    if len(values) == 1:
        return f'<aef:expect {ref} const="{values[0]}"/>'
    return f'<aef:expect {ref}>' + "".join(f"<aef:value>{v}</aef:value>" for v in values) + "</aef:expect>"


def bpmn(steps):
    out = []
    for sid, before, after in steps:
        ios = ""
        if before:
            ios += f'<aef:input typeRef="Task" operation="read">{expect(before)}</aef:input>'
        if after:
            op = "create" if sid == "create" else "update"
            ios += f'<aef:output typeRef="Task" operation="{op}">{expect(after)}</aef:output>'
        ext = f"<bpmn:extensionElements><aef:io>{ios}</aef:io></bpmn:extensionElements>" if ios else ""
        out.append(f'<bpmn:serviceTask id="{sid}" name="{sid}">{ext}</bpmn:serviceTask>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<bpmn:definitions '
            'xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
            'xmlns:aef="http://anchorpoint.framework/aef/extensions" id="D" targetNamespace="https://example.org/t">'
            f'<bpmn:process id="P">{"".join(out)}</bpmn:process></bpmn:definitions>')


@pytest.fixture
def check(tmp_path):
    """check(steps or xml) -> (exit code, records, stderr) of --state-changes on a fixture project."""
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/conformance-registry.yaml").write_text(REGISTRY)
    shutil.copy(REPO / "status-transitions.yaml", tmp_path)
    d = tmp_path / ".context/designer/projects/test-map"
    d.mkdir(parents=True)
    (d / "meta.json").write_text(json.dumps({"id": "test-map", "latest": 1}))

    def run(steps):
        (d / "v1.bpmn").write_text(steps if isinstance(steps, str) else bpmn(steps))
        r = subprocess.run([sys.executable, str(REPO / "tools/corpus_conformance.py"),
                            "--state-changes", "--root", str(tmp_path)],
                           capture_output=True, text=True, timeout=60)
        return r.returncode, [line.split("\t") for line in r.stdout.splitlines()], r.stderr
    run.root = tmp_path
    return run


def replaced(step, before, after):
    return [(step, before, after) if s[0] == step else s for s in COMPLETE]


def test_exactly_the_enforced_transitions_match(check):
    assert check(COMPLETE) == (0, [["MATCH", "test-map", "6"]], "")


def test_forbidden_transition_is_named_with_its_step(check):
    rc, records, _ = check(replaced("archive", ["work-completed"], ["started-work"]))
    assert rc == 3
    assert records == [["FORBIDDEN", "test-map", "archive", "work-completed", "started-work"]]


def test_one_forbidden_pair_among_allowed_values_is_found(check):
    """captured is one of three required statuses; only captured to work-completed is refused."""
    rc, records, _ = check(replaced("finish", ["captured", "started-work", "issues"], ["work-completed"]))
    assert rc == 3 and records == [["FORBIDDEN", "test-map", "finish", "captured", "work-completed"]]


def test_legacy_transition_is_not_allowed_on_a_map(check):
    rc, records, _ = check(COMPLETE + [("old", ["blocked"], ["started-work"])])
    assert rc == 3 and records == [["FORBIDDEN", "test-map", "old", "blocked", "started-work"]]


def test_omitted_transition_warns(check):
    rc, records, _ = check([s for s in COMPLETE if s[0] != "fix"])
    assert rc == 1 and records == [["OMITTED", "test-map", "started-work", "issues"]]


def test_result_without_a_required_status_is_not_a_silent_pass(check):
    rc, records, _ = check(replaced("start", None, ["started-work"]))
    kinds = [r[0] for r in records]
    assert rc == 1 and kinds == ["OMITTED", "UNCLEAR"], records
    assert records[1][2] == "start"


def test_expect_without_a_value_is_unclear(check):
    xml = bpmn(COMPLETE + [("odd", ["started-work"], None)]).replace(
        '<bpmn:serviceTask id="odd" name="odd"><bpmn:extensionElements><aef:io><aef:input typeRef="Task" '
        'operation="read"><aef:expect fieldRef="aef.task.status" const="started-work"/>',
        '<bpmn:serviceTask id="odd" name="odd"><bpmn:extensionElements><aef:io><aef:input typeRef="Task" '
        'operation="read"><aef:expect fieldRef="aef.task.status" pattern="^s"/>')
    rc, records, _ = check(xml)
    assert rc == 1 and [r[:3] for r in records] == [["UNCLEAR", "test-map", "odd"]], records


# --- a result that depends on a branch is stated on the step after it (T-5926) ---

WRITES = ('<aef:output typeRef="Task" operation="update"><aef:field fieldRef="aef.task.status" role="write"/>'
          '</aef:output>')


def branching(archive=("work-completed",), wired=True):
    """COMPLETE, but "finish" only writes the status; a gateway leads on to archive or back to work."""
    steps = [("finish", ["started-work", "issues"], None) if s[0] == "finish"
             else ("archive", list(archive), None) if s[0] == "archive" else s for s in COMPLETE]
    xml = bpmn(steps)
    head, tail = xml.split('<bpmn:serviceTask id="finish"')
    xml = head + '<bpmn:serviceTask id="finish"' + tail.replace("</aef:io>", WRITES + "</aef:io>", 1)
    flows = [("finish", "gw"), ("gw", "gw2"), ("gw2", "archive"), ("gw", "work")] if wired else []
    return xml.replace("</bpmn:process>", '<bpmn:exclusiveGateway id="gw"/><bpmn:exclusiveGateway id="gw2"/>'
                       + "".join(f'<bpmn:sequenceFlow id="f{i}" sourceRef="{a}" targetRef="{b}"/>'
                                 for i, (a, b) in enumerate(flows)) + "</bpmn:process>")


def test_result_stated_on_the_step_after_the_branch_is_compared(check):
    """The way back to work accepts the status as it was, so it adds no change of its own."""
    assert check(branching()) == (0, [["MATCH", "test-map", "6"]], "")


def test_the_way_back_does_not_stand_in_for_a_step_that_is_missing(check):
    xml = branching().replace(expect(["issues"]), expect(["started-work"]))   # "fix" no longer sets issues
    rc, records, _ = check(xml)
    assert rc == 1 and records == [["OMITTED", "test-map", "started-work", "issues"]]


def test_forbidden_result_after_a_branch_is_named_on_the_step_that_makes_it(check):
    xml = branching().replace('<bpmn:serviceTask id="finish" name="finish"><bpmn:extensionElements><aef:io><aef:input '
                              'typeRef="Task" operation="read">' + expect(["started-work", "issues"]),
                              '<bpmn:serviceTask id="finish" name="finish"><bpmn:extensionElements><aef:io><aef:input '
                              'typeRef="Task" operation="read">' + expect(["captured", "started-work", "issues"]))
    rc, records, _ = check(xml)
    assert rc == 3 and ["FORBIDDEN", "test-map", "finish", "captured", "work-completed"] in records


def test_status_written_but_stated_nowhere_is_unclear(check):
    rc, records, _ = check(branching(wired=False))
    assert rc == 1 and ["UNCLEAR", "test-map", "finish"] in [r[:3] for r in records]


def test_map_that_declares_no_status_says_so(check):
    assert check([("a", None, None)]) == (0, [["NONE", "test-map"]], "")


def test_unreadable_map_or_empty_source_is_an_error_not_a_verdict(check):
    (check.root / "status-transitions.yaml").write_text("transitions: []\n")
    rc, records, err = check(COMPLETE)
    assert rc == 2 and records == [] and "lists no transitions" in err


# --- the audit section ---

def audit(root):
    for d in ("working", "locks", "audits"):
        (root / ".context" / d).mkdir(exist_ok=True)
    (root / ".framework.yaml").write_text("")
    for f in ("corpus_conformance.py", "corpus_spec.py"):
        shutil.copy(REPO / "tools" / f, root / "tools" / f)
    env = {k: v for k, v in os.environ.items() if not k.startswith("FW_") and k != "FRAMEWORK_ROOT"}
    env.update(PROJECT_ROOT=str(root), CONTEXT_DIR=str(root / ".context"))
    r = subprocess.run(["bash", str(REPO / "agents/audit/audit.sh"), "--section", "workflow-maps"],
                       env=env, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def _line(out, text):
    return next((line for line in out.splitlines() if text in line), "")


def test_audit_fails_on_forbidden_and_passes_a_match(check):
    check(COMPLETE)
    _, out = audit(check.root)
    assert "PASS" in _line(out, "declared status changes are exactly the 6"), out
    check(replaced("archive", ["work-completed"], ["captured"]))
    rc, out = audit(check.root)
    assert rc == 2
    assert "FAIL" in _line(out, "step archive declares a status change the code forbids: work-completed to captured"), out


def test_audit_warns_on_omitted(check):
    check([s for s in COMPLETE if s[0] != "fix"])
    _, out = audit(check.root)
    assert "WARN" in _line(out, "no step declares a status change the code allows: started-work to issues"), out


def test_audit_fails_when_the_check_cannot_run(check):
    check(COMPLETE)
    (check.root / "status-transitions.yaml").write_text("transitions: []\n")
    rc, out = audit(check.root)
    assert rc == 2 and "state changes NOT CHECKED" in out, out


# --- the live map ---

def test_live_task_lifecycle_declares_exactly_the_enforced_transitions():
    entry = cc.load_registry(REPO)["aef-task-lifecycle"]
    changes, unclear, declared = cc.declared_changes(cc.load_latest_spec(REPO, "aef-task-lifecycle"))
    assert declared and not unclear
    # T-5926: stated by the steps after "pass", so found only through the gateways
    assert {c for c in changes if c[0] == "agt_6_completion"} == {
        ("agt_6_completion", "started-work", "work-completed"), ("agt_6_completion", "issues", "work-completed")}
    assert {c[1:] for c in changes} == cc.canonical_transitions(REPO, entry["source"])


# --- corpus_lint: allowed values are not unread prose ---

@pytest.mark.parametrize("inner,fires", [
    ('<aef:expect fieldRef="x"><aef:value>a</aef:value></aef:expect>', False),
    ("<aef:note>why this step matters</aef:note>", True),
])
def test_unread_prose_reads_values_but_not_other_text_in_io(inner, fires):
    xml = bpmn([]).replace("</bpmn:process>", '<bpmn:serviceTask id="n"><bpmn:extensionElements><aef:io><aef:input>'
                           f"{inner}</aef:input></aef:io></bpmn:extensionElements></bpmn:serviceTask></bpmn:process>")
    findings, _ = corpus_lint.lint_map("m", xml, {"by_id": {}, "by_uuid": {}}, set())
    assert ("unread-node-prose" in [f["rule"] for f in findings]) is fires, findings
