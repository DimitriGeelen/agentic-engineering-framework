"""T-5977 — `fw fabric vocab-check` reports an edge without a usable `type:`, never crashes.

Origin: 010-termlink be.122 report (msg 9e95c4a2). Their cards carried
`relationship: <kind>` and no `type:`; lint() compared None with a str while
sorting and raised TypeError, so no ##VOCAB_FINDINGS## line was printed and the
audit FAILed "did not run", which blocked their push.

Fixture cards only; nothing here reads the live .fabric/components.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
LIB = REPO_ROOT / "agents" / "fabric" / "lib"
AUDIT = REPO_ROOT / "agents" / "audit" / "audit.sh"
sys.path.insert(0, str(LIB))

import normalize  # noqa: E402

NOT_A_KIND = [None, "", "  ", 5, True, ["calls"], {"calls": 1}]


def card(cid, depends_on=(), depended_by=()):
    return {"id": cid, "name": cid, "type": "script", "location": cid,
            "depends_on": list(depends_on), "depended_by": list(depended_by)}


def cards_010():
    """`relationship:` and no `type:` on both sides, mixed with typed edges.

    b.yaml also carries the `_by` entry the pre-T-5608 enricher wrote for an
    untyped edge: same target as the untyped entry, which is what made the sort
    compare None with a str.
    """
    return {
        "a.yaml": card("a.sh", [{"target": "b.sh", "relationship": "calls"},
                                {"target": "c.sh", "type": "calls"}]),
        "b.yaml": card("b.sh", [], [{"target": "a.sh", "relationship": "called_by"},
                                    {"target": "a.sh", "type": "_by"},
                                    {"target": "c.sh", "type": "called_by"},
                                    {"target": "c.sh", "relationship": "read_by"}]),
        "c.yaml": card("c.sh", [{"target": "b.sh", "type": "calls"}],
                       [{"target": "a.sh", "type": "called_by"}]),
    }


def write(tmp_path, cards):
    comp = tmp_path / ".fabric" / "components"
    comp.mkdir(parents=True)
    for name, d in cards.items():
        (comp / name).write_text(yaml.safe_dump(d, sort_keys=False))
    return comp


def test_untyped_edges_are_findings_naming_card_and_target():
    findings = normalize.lint(cards_010())
    untyped = [(p, m) for p, m in findings if "no type:" in m]
    assert [p for p, _m in untyped] == ["a.yaml", "b.yaml", "b.yaml"], findings
    for (_p, m), target in zip(untyped, ("b.sh", "a.sh", "c.sh")):
        assert target in m
    # the `_by` entry is an undeclared kind and is not generated; the untyped
    # entries take no part in that comparison
    rest = [m for _p, m in findings if "no type:" not in m]
    assert len(rest) == 2 and "'_by'" in rest[0]
    assert rest[1] == "depended_by differs from the generated one (not generated: _by <- a.sh)"


@pytest.mark.parametrize("kind", NOT_A_KIND, ids=repr)
@pytest.mark.parametrize("side", ["depends_on", "depended_by"])
def test_a_type_that_is_not_a_kind_is_one_finding(side, kind):
    cards = {"a.yaml": card("a.sh"), "b.yaml": card("b.sh")}
    cards["a.yaml"][side].append({"target": "b.sh", "type": kind})
    findings = normalize.lint(cards)
    assert len(findings) == 1, findings
    assert findings[0][0] == "a.yaml" and "b.sh" in findings[0][1]


def test_a_real_mismatch_beside_an_untyped_entry_is_still_reported():
    cards = cards_010()
    cards["b.yaml"]["depended_by"].append({"target": "a.sh", "type": "read_by"})
    assert [m for p, m in normalize.lint(cards)
            if p == "b.yaml" and "not generated:" in m and "read_by <- a.sh" in m]


def test_cli_prints_the_findings_line_and_exits_1(tmp_path):
    comp = write(tmp_path, cards_010())
    r = subprocess.run([sys.executable, str(LIB / "normalize.py"), str(comp), "--lint"],
                       capture_output=True, text=True)
    assert r.returncode == 1
    assert "##VOCAB_FINDINGS=5##" in r.stdout
    assert r.stderr == ""


def test_consumer_audit_warns_instead_of_did_not_run(tmp_path):
    write(tmp_path, cards_010())
    fn = re.search(r"^check_fabric_vocabulary\(\) \{.*?^\}", AUDIT.read_text(), re.M | re.S)
    assert fn
    script = ('pass() { echo "PASS: $1"; }\nwarn() { echo "WARN: $1"; }\n'
              'fail() { echo "FAIL: $1"; }\n_emit_user_command() { echo "fw $*"; }\n'
              f'{fn.group(0)}\ncheck_fabric_vocabulary\n')
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True,
                       env={"PATH": "/usr/local/bin:/usr/bin:/bin",
                            "PROJECT_ROOT": str(tmp_path), "FRAMEWORK_ROOT": str(REPO_ROOT)})
    assert "WARN: Fabric:" in r.stdout, r.stdout + r.stderr
    assert "FAIL:" not in r.stdout and "did not run" not in r.stdout
