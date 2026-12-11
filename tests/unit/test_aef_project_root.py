"""T-3541: project id in slot 3 of the five-part address.

Pins the operator rulings of 2026-12-11:
  * migration option B — path-form and id-form both resolve during a window; a
    path-form read writes one WARN row that `fw audit` reports; after the
    window path-form is an AddressError naming the window key;
  * D2 amended — a session is bound to a project ID, resolved to a local root
    on each host, through ONE resolver (lib/aef_project_root.py) that every
    slot-3 consumer uses.

The clock is injected (``now=``) or the window end is moved through its config
key; no test depends on today's date.

About "a real pre-migration entry": `.context/circuits/` on the build host is
empty, so no real path-form registry entry exists to test against. The
legacy fixture below is NOT real: it is copied from the committed example in
docs/reports/T-3287-identity-taxonomy-circuit-model.md (the circuit address
under D3), with the host replaced by a placeholder, and it is labelled as a
fixture wherever it is used.
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from lib import aef_address  # noqa: E402
from lib.aef_address import (  # noqa: E402
    AddressError,
    AEFAddress,
    check_project_slot,
    is_project_id,
    parse,
    path_form_summary,
    project_id_address,
    serialize,
)
from lib.aef_circuit import (  # noqa: E402
    CircuitRecord,
    CircuitRegistry,
    ReactivationUnavailable,
    WriteClaim,
)
from lib.aef_project_root import (  # noqa: E402
    AmbiguousProjectId,
    ProjectRootError,
    UnknownProjectId,
    project_present,
    project_root,
    register,
    resolve_root,
)
from lib.aef_resolve import (  # noqa: E402
    HALTED,
    PROVISIONED,
    provision,
    termlink_probe,
)

PID = "pid-0123456789abcdef"
OTHER_PID = "pid-fedcba9876543210"
IN_WINDOW = datetime(2027, 1, 1, tzinfo=timezone.utc)
AFTER_WINDOW = datetime(2027, 2, 10, tzinfo=timezone.utc)  # default end 2027-02-09

# FIXTURE, not a real entry: copied from the committed T-3287 example circuit
# address (docs/reports/T-3287-identity-taxonomy-circuit-model.md, D3), host
# replaced by a placeholder. See the module docstring.
LEGACY_T3287_CIRCUIT = (
    "aef::host=h1.example::hub=H-1"
    "::project=/opt/999-Agentic-Engineering-Framework::session=S-8f3c::@reviewer::"
)


def make_project(path: Path, pid: str = PID) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    (path / ".framework.yaml").write_text(f"project_name: demo\nproject_id: {pid}\n")
    return path


@pytest.fixture
def clean_env(monkeypatch):
    """No current project unless a test sets one; default window."""
    monkeypatch.delenv("PROJECT_ROOT", raising=False)
    monkeypatch.delenv("FW_AEF_PATH_FORM_UNTIL", raising=False)
    aef_address._path_form_logged.clear()


def warn_rows() -> list[dict]:
    p = Path(aef_address.path_form_log_path())
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


# ── slot 3 carries the id ────────────────────────────────────────────────


def test_id_form_round_trips_and_logs_nothing(clean_env):
    wire = f"aef::host=h1.example::hub=H-1::project={PID}::@reviewer::"
    addr = parse(wire, now=AFTER_WINDOW)  # an id is never subject to the window
    assert addr.project == PID and is_project_id(addr.project)
    assert serialize(addr, now=AFTER_WINDOW) == wire
    assert addr.display_format() == wire  # display and wire are the same string
    assert warn_rows() == []


def test_project_id_address_builder_refuses_a_path():
    assert project_id_address(PID, host="h").serialize() == f"aef::host=h::project={PID}::"
    with pytest.raises(AddressError):
        project_id_address("/opt/p", host="h")


# ── migration option B: the window ───────────────────────────────────────


def test_path_form_inside_window_resolves_with_one_warn(clean_env):
    addr = parse(LEGACY_T3287_CIRCUIT, now=IN_WINDOW)  # labelled fixture
    assert addr.project == "/opt/999-Agentic-Engineering-Framework"
    parse(LEGACY_T3287_CIRCUIT, now=IN_WINDOW)  # same value again: no second row
    rows = warn_rows()
    assert len(rows) == 1
    assert rows[0]["level"] == "WARN"
    assert rows[0]["window_key"] == "AEF_PATH_FORM_UNTIL"
    assert rows[0]["window_end"] == "2027-02-09"
    summary = path_form_summary()
    assert summary["count"] == 1 and summary["distinct"] == 1
    assert summary["example"].startswith("aef::project=/opt/999-")


def test_path_form_after_window_is_refused_naming_the_key(clean_env):
    with pytest.raises(AddressError, match="AEF_PATH_FORM_UNTIL=2027-02-09"):
        parse(LEGACY_T3287_CIRCUIT, now=AFTER_WINDOW)
    with pytest.raises(AddressError, match="AEF_PATH_FORM_UNTIL"):
        serialize(AEFAddress(host="h", project="/opt/p"), now=AFTER_WINDOW)
    with pytest.raises(AddressError, match="AEF_PATH_FORM_UNTIL"):
        project_root("/opt/p", now=AFTER_WINDOW)
    assert warn_rows() == []  # a refusal is not a read


def test_window_end_comes_from_the_config_key(clean_env, monkeypatch):
    monkeypatch.setenv("FW_AEF_PATH_FORM_UNTIL", "2026-01-01")
    with pytest.raises(AddressError, match="AEF_PATH_FORM_UNTIL=2026-01-01"):
        check_project_slot("/opt/p", now=IN_WINDOW)
    monkeypatch.setenv("FW_AEF_PATH_FORM_UNTIL", "not-a-date")
    with pytest.raises(AddressError, match="not a YYYY-MM-DD"):
        check_project_slot("/opt/p", now=IN_WINDOW)


def test_window_end_read_from_framework_yaml(clean_env, monkeypatch, tmp_path):
    (tmp_path / ".framework.yaml").write_text("AEF_PATH_FORM_UNTIL: 2030-06-30\n")
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    assert aef_address.path_form_window_end().isoformat() == "2030-06-30"


def test_legacy_registry_entry_dual_read_then_refused(clean_env, monkeypatch, tmp_path):
    """A circuit-registry line in the pre-migration (path-form) shape.

    FIXTURE, not a real entry (none exists on the build host): the circuit id
    is LEGACY_T3287_CIRCUIT re-pointed at a tmp project root so the reconnect
    can actually load a fabric.
    """
    proj = make_project(tmp_path / "proj")
    cid = LEGACY_T3287_CIRCUIT.replace("/opt/999-Agentic-Engineering-Framework", str(proj))
    durable = cid.replace("::session=S-8f3c", "")
    reg_file = proj / ".context" / "circuits" / "registry.jsonl"
    reg_file.parent.mkdir(parents=True)
    rec = CircuitRecord(cid, durable, "dormant", "2026-10-01T00:00:00Z", "2026-10-01T00:00:00Z")
    reg_file.write_text(json.dumps(rec.__dict__) + "\n")

    registry = CircuitRegistry(proj, claim_timeout=0.0)
    profiles = {"S-8f3c": ["reviewer"]}
    monkeypatch.setenv("FW_AEF_PATH_FORM_UNTIL", "2099-12-31")  # inside
    res = registry.reactivate(cid, profiles)
    assert res.fabric_state["project"] == str(proj)
    assert res.fabric_state["project_id"] == PID
    assert any(r["project"] == str(proj) for r in warn_rows())

    monkeypatch.setenv("FW_AEF_PATH_FORM_UNTIL", "2000-01-01")  # after
    with pytest.raises(AddressError, match="AEF_PATH_FORM_UNTIL"):
        registry.reactivate(cid, profiles)


# ── the id -> local root resolver ────────────────────────────────────────


def test_register_then_resolve(clean_env, tmp_path):
    proj = make_project(tmp_path / "a")
    assert register(proj) == PID
    assert register(proj) == PID  # idempotent
    assert resolve_root(PID) == str(proj.resolve())
    assert project_root(PID) == str(proj.resolve())


def test_unknown_id_fails_clearly(clean_env):
    with pytest.raises(UnknownProjectId, match=f"{PID} has no local root on this host"):
        resolve_root(PID)
    with pytest.raises(ProjectRootError, match="not a project id"):
        resolve_root("demo")


def test_current_project_resolves_its_own_id_unregistered(clean_env, monkeypatch, tmp_path):
    proj = make_project(tmp_path / "self")
    monkeypatch.setenv("PROJECT_ROOT", str(proj))
    assert resolve_root(PID) == str(proj.resolve())


def test_stale_index_entry_drops_out(clean_env, tmp_path):
    proj = make_project(tmp_path / "moved")
    register(proj)
    (proj / ".framework.yaml").write_text(f"project_id: {OTHER_PID}\n")
    with pytest.raises(UnknownProjectId):
        resolve_root(PID)


def test_two_checkouts_prefer_current_else_ambiguous(clean_env, monkeypatch, tmp_path):
    a = make_project(tmp_path / "a")
    b = make_project(tmp_path / "b")
    register(a)
    register(b)
    with pytest.raises(AmbiguousProjectId):
        resolve_root(PID)
    monkeypatch.setenv("PROJECT_ROOT", str(b))
    assert resolve_root(PID) == str(b.resolve())


def test_register_refuses_a_root_without_an_id(clean_env, tmp_path):
    (tmp_path / "bare").mkdir()
    with pytest.raises(ProjectRootError, match="whoami --register"):
        register(tmp_path / "bare")


def test_project_present_unknown_id_is_absence_not_error(clean_env):
    assert project_present(PID, lambda p: True) is False


# ── every consumer goes through the resolver ─────────────────────────────


def _id_target(**kw) -> AEFAddress:
    return AEFAddress(host="h1.example", hub="H-1", project=PID, agent="reviewer", **kw)


def _provisioners(seen):
    def make(level):
        def prov(intended):
            seen.append((level, intended.project))
            if level == "session" and intended.session is None:
                return replace(intended, session="S-fresh")
            return None
        return prov
    return {lvl: make(lvl) for lvl in ("project", "session", "agent")}


def _probe_knowing(*existing):
    known = set(existing)
    return lambda addr: addr in known


def test_provision_resolves_id_for_presence_and_write_claim(clean_env, tmp_path):
    proj = make_project(tmp_path / "proj")
    register(proj)
    target = _id_target()
    claim_path = WriteClaim(proj.resolve()).path
    held = []
    seen = []
    provs = _provisioners(seen)
    inner = provs["session"]

    def session_prov(intended):
        held.append(claim_path.exists())  # claim anchored at the RESOLVED root
        return inner(intended)

    provs["session"] = session_prov
    asked = []

    def path_exists(p):
        asked.append(p)
        return Path(p).is_dir()

    found = AEFAddress(host=target.host, hub=target.hub)
    result = provision(target, _probe_knowing(found), provs, path_exists=path_exists)
    assert result.outcome == PROVISIONED
    assert asked == [str(proj.resolve())]  # probed the root, never the id
    assert held == [True]
    assert not claim_path.exists()
    assert all(p == PID for _, p in seen)  # the wire keeps the id


def test_provision_unknown_id_halts_to_s6(clean_env):
    target = _id_target()
    found = AEFAddress(host=target.host, hub=target.hub)
    result = provision(target, _probe_knowing(found), _provisioners([]))
    assert result.outcome == HALTED
    assert "no local root" in result.reason


def test_termlink_probe_project_rung_resolves_id(clean_env, tmp_path):
    proj = make_project(tmp_path / "proj")
    register(proj)
    asked = []
    probe = termlink_probe(invoke=lambda *a, **k: {}, path_exists=lambda p: asked.append(p) or True)
    assert probe(AEFAddress(host="h", hub="u", project=PID)) is True
    assert asked == [str(proj.resolve())]
    assert probe(AEFAddress(host="h", project=OTHER_PID)) is False  # unknown here


def test_reconnect_loads_fabric_at_resolved_root(clean_env, tmp_path):
    proj = make_project(tmp_path / "proj")
    register(proj)
    registry = CircuitRegistry(tmp_path / "regroot", claim_timeout=0.0)
    cid = serialize(_id_target(session="S-8f3c"))
    registry.establish(cid)
    res = registry.reactivate(cid, {"S-8f3c": ["reviewer"]})
    assert res.fabric_state["project"] == str(proj.resolve())
    assert res.fabric_state["project_id"] == PID


def test_reconnect_unknown_id_is_unavailable_state_unchanged(clean_env, tmp_path):
    registry = CircuitRegistry(tmp_path / "regroot", claim_timeout=0.0)
    cid = serialize(_id_target(session="S-8f3c"))
    registry.establish(cid)
    registry.mark_dormant(cid)
    with pytest.raises(ReactivationUnavailable, match="no local root"):
        registry.reactivate(cid, {"S-8f3c": ["reviewer"]})
    assert registry.get(cid).state == "dormant"


def test_no_consumer_dereferences_slot3_directly():
    """Static guard: slot 3 reaches the filesystem only via aef_project_root."""
    for rel in ("lib/aef_resolve.py", "lib/aef_circuit.py"):
        src = (ROOT / rel).read_text()
        for bad in ("_path_exists(addr.project)", "WriteClaim(\n                    intended.project",
                    "loader(addr.project)", "path_exists)(addr.project)"):
            assert bad not in src, f"{rel} dereferences slot 3 directly: {bad!r}"


def test_cli_resolve_reports_unknown_id(clean_env, tmp_path):
    out = subprocess.run(
        [sys.executable, str(ROOT / "lib/aef_project_root.py"), "resolve", PID],
        capture_output=True, text=True,
    )
    assert out.returncode == 1 and "no local root" in out.stderr
