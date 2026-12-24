"""T-5819: a claude review seat can record its verdict with nothing but the pinned settings.

The seat is launched with `--setting-sources user --settings <pinned>`. Where the user settings
allow nothing, only the pinned allow rules let it run its recording steps, so these tests check the
rules against the commands the brief really prints.

`allowed()` MODELS Claude Code's rule matching; it does not run Claude Code. The model follows a
probe of version 2.1.357 (recorded in the task): a compound command is split and each part needs a
rule, `cd` into the working directory needs none, and a `$` expansion or a redirect is refused even
when a rule matches. A second probe (R3, same version): a heredoc with a quoted end word runs under
the rule of its command, whatever its body holds; text after the end word on the first line is
refused; so is a quoted argument with a line starting with `#`, which is why the report is read from
standard input and not from an argument."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parents[2]
for p in (_HERE, _HERE / "lib", _HERE / "tests" / "unit"):
    sys.path.insert(0, str(p))

import t3580_round3_test as r3  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (autouse; T-5854: no host settings)
from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402

repo, rtrepo = r3.repo, r3.rtrepo   # fixtures

TID = "T-9200"
DID = "judge-t-9200-r1-a1b2c3d4e5f6"
REPORT = vl.seat_report_path(TID, 1, DID)
BODY = "## AC1 x\nEvidence: \"it's $5 `x` <b> && git push\""
SETTINGS = json.loads((_HERE / vl.WORKER_SETTINGS).read_text())
ALLOW, DENY = SETTINGS["permissions"]["allow"], SETTINGS["permissions"]["deny"]


def _bash_hit(cmd: str, rules: list[str]) -> bool:
    for r in rules:
        m = re.fullmatch(r"Bash\((.*):\*\)", r)
        if m and (cmd == m[1] or cmd.startswith(m[1] + " ") or
                  ("$(" in m[1] and cmd.startswith(m[1]))):
            return True
    return False


def allowed(cmd: str, root: Path) -> bool:
    m = re.fullmatch(r"([^\n]*) <<'(\w+)'\n(.*)\n\2", cmd, re.S)
    if m and m[2] not in m[3].splitlines():
        cmd = m[1]                        # the body is data
    if re.search(r"[$`<>\n]", cmd):
        return False
    parts = [p.strip() for p in re.split(r"&&|\|\||[;|&]", cmd)]
    allow = vl.derive_worker_settings(SETTINGS, root)["permissions"]["allow"]      # T-5854
    return all(p == f"cd {root}" or (_bash_hit(p, allow) and not _bash_hit(p, DENY)) for p in parts)


def _project(tmp_path: Path, vendored: bool) -> Path:
    fw = tmp_path / (".agentic-framework/bin/fw" if vendored else "bin/fw")
    fw.parent.mkdir(parents=True)
    fw.write_text("#!/bin/sh\n")
    fw.chmod(0o755)
    if not vendored:
        (tmp_path / "FRAMEWORK.md").write_text("x\n")
    return tmp_path


@pytest.fixture(params=[True, False], ids=["vendored", "framework"])
def seat(request, tmp_path, monkeypatch):
    """(project root, its fw path, the brief a claude seat gets there)"""
    root = _project(tmp_path, request.param)
    monkeypatch.setenv("PROJECT_ROOT", str(root))
    brief = judge_cli._build_brief(TID, [{"index": 1, "ac_index": 1, "body": "x"}], rung=1,
                                   run_id="run-x")
    return root, ".agentic-framework/bin/fw" if request.param else "bin/fw", brief


def _commands(brief: str) -> dict[str, str]:
    """Every `fw reviewer verdict` command the brief prints, by verb, placeholders filled."""
    out = {}
    m = re.search(r"^\S*bin/fw reviewer verdict write-report .*?^END_OF_REPORT$", brief, re.M | re.S)
    out["write-report"] = m[0].replace("<N>", "1").replace("<your report>", BODY)
    for ln in brief.replace(m[0], "").splitlines():
        spans = re.findall(r"`([^`]*bin/fw reviewer verdict [^`]*)`", ln)
        if re.match(r"\s*\S*bin/fw reviewer verdict ", ln):
            spans.append(ln.strip())
        for c in spans:
            for a, b in (("<N>", "1"), ("<OUTCOME>", "amber"), ("<DIGEST>", "ab12"),
                         ("<REPORT>", REPORT), ("<file>", "shot.png")):
                c = c.replace(a, b)
            out[re.search(r"verdict (\S+)", c)[1]] = c
    return out


def test_the_brief_names_an_fw_this_project_has(seat):
    root, fw, brief = seat
    cmds = _commands(brief)
    assert {c.split()[0] for c in cmds.values()} == {f"{root}/{fw}"} and (root / fw).is_file()
    assert cmds["digest"] == f"{root}/{fw} reviewer verdict digest {TID} --ac 1"


def test_the_brief_contains_no_expansion(seat):
    brief = seat[2]
    assert "$" not in brief and "printenv" not in brief


def test_every_protocol_step_is_allowed(seat):
    root, _fw, brief = seat
    cmds = _commands(brief)
    assert set(cmds) == {"digest", "write-report", "record", "store-evidence"}
    for c in cmds.values():
        assert allowed(c, root), c
    assert allowed(cmds["record"] + ' --evidence a.webp --guidance "say why, plainly"', root)


@pytest.mark.parametrize("cmd", [
    "bin/fw audit", "bin/fw reviewer T-9200", "bin/fw reviewer judge T-9200",
    "bin/fw reviewer verdict apply T-9200", "bin/fw reviewer verdict release T-9200 --ac 1",
    "bin/fw reviewer verdict discard V-1", "bin/fw reviewer verdict recorder",
    "bin/fw task update T-9200 --status work-completed", "printenv FW_SIDECAR_AGENT_ID",
    "bin/fw reviewer verdict digest T-9200 --ac 1 > out",
    "bin/fw reviewer verdict digest T-9200 --ac 1 && git push",
    "bin/fw reviewer verdict digest T-9200 --ac 1 | sh",
    'bin/fw reviewer verdict record T-9200 --dispatch-id "$FW_SIDECAR_AGENT_ID"',
    "bin/fw reviewer verdict write-report T-9200 --ac 1 < notes.md",
    "bin/fw reviewer verdict write-report T-9200 --ac 1 <<'E' && git push\nx\nE",
    "bin/fw reviewer verdict write-report T-9200 --ac 1 <<'E'\nx\nE\ngit push\nE",
    "/tmp/bin/fw reviewer verdict record T-9200", "git commit -m x", "rm -rf x"])
def test_out_of_scope_commands_match_no_allow_rule(cmd, tmp_path):
    root = _project(tmp_path, False)
    assert allowed(f"{root}/bin/fw reviewer verdict record T-9200", root)      # control
    # T-5854: on the absolute path, so the verb or the shape is what is refused, not the path
    assert not allowed(re.sub(r"^bin/fw", f"{root}/bin/fw", cmd), root)


def test_no_file_write_is_allowed_and_the_edit_glob_is_no_longer_accepted():
    """R3: the glob let a seat rewrite any other judge's report."""
    assert all(r.startswith("Bash(") for r in ALLOW)
    for s in vl.WORKER_SETTINGS_ACCEPTED:
        assert not re.search(r"Edit|Write", json.dumps(s))


def test_kill_patterns_are_still_denied_and_nothing_broad_is_allowed():
    for c in ("pkill -f x", "killall x", "kill $(pgrep x)", "kill -9 $(pgrep x)",
              "kill $(pidof x)", "kill -9 $(pidof x)"):
        assert _bash_hit(c, DENY), c
    assert len(ALLOW) == 8
    for r in ALLOW:
        assert re.fullmatch(r"Bash\((\.agentic-framework/)?bin/fw reviewer verdict "
                            r"(digest|write-report|record|store-evidence):\*\)", r), r


def test_the_file_is_the_pinned_content_and_the_older_pins_are_still_accepted():
    assert SETTINGS == vl.WORKER_SETTINGS_WANT
    assert SETTINGS in vl.WORKER_SETTINGS_ACCEPTED
    deny_only = {"crossSessionInbound": "refuse", "permissions": {"deny": DENY}}
    assert deny_only in vl.WORKER_SETTINGS_ACCEPTED        # revisions between T-5008 and T-5819
    assert len(vl.WORKER_SETTINGS_ACCEPTED) == 3


# ── the verbs take the seat's identity from its signed environment ──────────


def _verb(root, *args, stdin="", **env):
    e = {k: v for k, v in os.environ.items() if k not in ("FW_SIDECAR_AGENT_ID", "FW_REVIEW_WORKER")}
    return subprocess.run([sys.executable, str(_HERE / "lib/verdict_ledger.py"), *args], cwd=root,
                          env={**e, "PROJECT_ROOT": str(root), **env}, input=stdin, capture_output=True, text=True)


def test_a_real_run_records_under_the_signed_id(rtrepo):
    """Through the real run.sh: the stub seat runs the brief's own lines, which carry no id."""
    did, w, _ = r3._run_worker(rtrepo)
    rows = vl._read(vl.VERDICTS, rtrepo)
    assert [(r["dispatch_id"], r["reviewer"]) for r in rows] == [(did, f"reviewer-{did}:reviewer")], \
        (w / "stderr.log").read_text()


def test_digest_prints_a_report_path_only_inside_a_seat(rtrepo):
    did, _, _ = r3._run_worker(rtrepo, mode="fail")
    args = ("digest", TID, "--ac", "1")
    outside = _verb(rtrepo, *args)
    assert outside.returncode == 0 and len(outside.stdout.splitlines()) == 1
    # a dispatched worker that is not a review seat gets the plain digest too
    assert _verb(rtrepo, *args, FW_SIDECAR_AGENT_ID="w-1").stdout == outside.stdout
    inside = _verb(rtrepo, *args, FW_SIDECAR_AGENT_ID=did, FW_REVIEW_WORKER="1")
    assert inside.stdout == outside.stdout + f"report: {vl.seat_report_path(TID, 1, did)}\n"


def test_an_id_the_signed_environment_does_not_carry_is_refused(rtrepo):
    did, w, _ = r3._run_worker(rtrepo, mode="fail")
    rec = ("record", TID, "--ac", "1", "--outcome", "amber", "--rung", "r", "--digest", "d")
    before = vl._read(vl.VERDICTS, rtrepo)
    r = _verb(rtrepo, *rec, FW_SIDECAR_AGENT_ID="judge-unknown", FW_REVIEW_WORKER="1")
    assert r.returncode == 1 and "REFUSED" in r.stderr
    env = json.loads((w / "env.json").read_text())
    (w / "env.json").write_text(json.dumps({**env, "GIT_AUTHOR_NAME": "someone else"}))
    r = _verb(rtrepo, *rec, FW_SIDECAR_AGENT_ID=did, FW_REVIEW_WORKER="1")
    assert r.returncode == 1 and "not the environment registered" in r.stderr
    assert vl._read(vl.VERDICTS, rtrepo) == before


def test_outside_a_seat_the_reviewer_is_still_required(rtrepo):
    r = _verb(rtrepo, "record", TID, "--ac", "1", "--outcome", "amber", "--rung", "r", "--digest", "d")
    assert r.returncode == 2 and "--reviewer is required" in r.stderr


# ── round 3: R1 a seat records only as itself; R2 it cites and stores only its own evidence ──


@pytest.fixture()
def inseat(rtrepo):
    """(root, did, wdir, run) — `run(verb args)` runs a verb inside a registered seat. The seat has
    run and recorded once (its own report is on disk); tests compare rows with that state."""
    did, w, _ = r3._run_worker(rtrepo)
    assert len(vl._read(vl.VERDICTS, rtrepo)) == 1

    def run(*args, stdin="", **env):
        return _verb(rtrepo, *args, stdin=stdin, **{"FW_SIDECAR_AGENT_ID": did, "FW_REVIEW_WORKER": "1", **env})
    return rtrepo, did, w, run


def _rec(root, did, *extra, evidence=None):
    dg = _verb(root, "digest", TID, "--ac", "1").stdout.split()[0]
    ev = [vl.seat_report_path(TID, 1, did)] if evidence is None else evidence
    return ("record", TID, "--ac", "1", "--outcome", "green", "--rung", "r", "--digest", dg,
            *[x for e in ev for x in ("--evidence", e)], *extra)


def _png(path: Path) -> Path:
    from PIL import Image
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (8, 8), (200, 30, 30)).save(path, format="PNG")
    return path


@pytest.mark.parametrize("extra", [
    ("--reviewer", "reviewer-judge-other:reviewer"),
    ("--dispatch-id", "judge-other"),
    ("--reviewer", "reviewer-judge-other:reviewer", "--dispatch-id", "judge-other")],
    ids=["reviewer", "dispatch-id", "both"])
def test_a_seat_cannot_record_as_another(inseat, extra):
    root, did, _, run = inseat
    r = run(*_rec(root, did, *extra))
    assert r.returncode == 1 and "is not this review seat's own" in r.stderr
    assert len(vl._read(vl.VERDICTS, root)) == 1


@pytest.mark.parametrize("explicit", [False, True])
def test_absent_or_matching_flags_proceed(inseat, explicit):
    root, did, _, run = inseat
    flags = ("--reviewer", f"reviewer-{did}:reviewer", "--dispatch-id", did) if explicit else ()
    r = run(*_rec(root, did, *flags))
    assert r.returncode == 0, r.stderr
    assert {(x["dispatch_id"], x["reviewer"]) for x in vl._read(vl.VERDICTS, root)} == \
        {(did, f"reviewer-{did}:reviewer")}


def test_a_seat_cites_only_its_own_evidence(inseat):
    root, did, _, run = inseat
    own = vl.seat_report_path(TID, 1, did)
    other = vl.seat_report_path(TID, 1, "judge-other")
    (root / other).write_text((root / own).read_text())
    _png(root / "private.png")
    (root / "notes.md").write_text("x\n")
    link = Path(own).parent.parent / "blobs" / ("a" * 64 + ".webp")
    (root / link).parent.mkdir(parents=True, exist_ok=True)
    (root / link).symlink_to(root / "private.png")
    for ev in ([other], [], [own, other], [own, "private.png"], [own, "notes.md"],
               [own, str(root / "private.png")], [own, "../x.png"], [own, str(link)]):
        r = run(*_rec(root, did, evidence=ev))
        assert r.returncode == 1 and "REFUSED" in r.stderr, (ev, r.stderr)
    assert len(vl._read(vl.VERDICTS, root)) == 1


def test_a_seat_may_cite_screenshots_its_brief_lists_and_store_blobs(inseat):
    root, did, w, run = inseat
    drec = vl.dispatch_record(root, did)[0]
    own = vl.seat_report_path(TID, 1, did)
    shot = ".context/visual/T-9200/s-390.png"
    _png(root / shot)
    assert "nor an image your brief lists" in vl._seat_evidence_fault(root, drec, TID, 1, [own, shot])
    brief = (w / "brief.md").read_text() + f"- `{shot}`\n"
    (w / "brief.md").write_text(brief)       # edited after signing: it lists nothing
    assert vl._seat_evidence_fault(root, drec, TID, 1, [own, shot])
    signed = {**drec, "brief_sha256": vl.brief_digest(brief)}
    assert vl._seat_evidence_fault(root, signed, TID, 1, [own, shot]) == ""
    blob = run("store-evidence", str(_png(w / "tmp" / "a.png"))).stdout.strip()
    r = run(*_rec(root, did, evidence=[own, blob]))
    assert r.returncode == 0, r.stderr


def test_a_seat_stores_only_its_own_captures(inseat):
    root, _, w, run = inseat
    outside = _png(root / "private.png")
    link = w / "tmp" / "link.png"
    link.parent.mkdir(exist_ok=True)
    link.symlink_to(outside)
    other_task = _png(root / ".context/working/judge-evidence/T-1/a.png")
    own = _png(root / ".context/working/judge-evidence/T-9200/a.png")
    for f in (outside, link, other_task, "private.png", f"{w}/../../{root.name}/private.png"):
        r = run("store-evidence", str(own), str(f))
        assert r.returncode == 1 and not r.stdout and "outside this review seat's own" in r.stderr, f
    assert not list((root / ".context/reviews/evidence").glob("blobs/*"))
    assert run("store-evidence", str(own)).returncode == 0


def test_outside_a_seat_nothing_is_confined(inseat):
    root, did, _, _ = inseat
    _png(root / "private.png")
    assert _verb(root, "store-evidence", "private.png").returncode == 0
    r = _verb(root, *_rec(root, did, "--reviewer", f"reviewer-{did}:x", "--dispatch-id", did,
                          evidence=[vl.seat_report_path(TID, 1, did), "private.png"]))
    assert r.returncode == 0, r.stderr
    # another dispatch id is judged by the ledger's own rules, not by the seat check
    r = _verb(root, *_rec(root, did, "--reviewer", "x", "--dispatch-id", "judge-other"))
    assert r.returncode == 1 and "review seat's own" not in r.stderr


# ── round 4: R3 the seat's report is written by the verb, to the seat's own path only ──


def _wr(*extra, task=TID, ac="1"):
    return ("write-report", task, "--ac", ac, *extra)


@pytest.fixture()
def unrecorded(inseat):
    """The same seat before it recorded: no ledger row, and only another judge's report on disk."""
    root, did, _, run = inseat
    (root / vl.VERDICTS).unlink()
    (root / vl.seat_report_path(TID, 1, did)).unlink()
    other = root / vl.seat_report_path(TID, 1, "judge-other")
    other.write_text("theirs\n")
    return root, did, run, other


def _reports(root):
    return {p.name: p.read_text() for p in (root / vl.REPORT_DIR / TID).iterdir()}


def test_write_report_writes_only_the_seats_own_path(unrecorded):
    root, did, run, other = unrecorded
    own = vl.seat_report_path(TID, 1, did)
    for body in ("first\n", BODY + "\nü\n"):       # correctable until it is recorded
        r = run(*_wr(), stdin=body)
        assert r.returncode == 0 and r.stdout == f"report: {own}\n", r.stderr
        assert _reports(root) == {Path(own).name: body, other.name: "theirs\n"}


def test_write_report_refuses_any_other_target(unrecorded):
    root, did, run, other = unrecorded
    rel = str(other.relative_to(root))
    for args in (_wr(rel), _wr("--report", rel), _wr("--dispatch-id", "judge-other"),
                 _wr(task="T-9201"), _wr(task=f"../evidence/{TID}"), _wr(ac="2"), _wr(ac="-1")):
        r = run(*args, stdin="x\n")
        assert r.returncode != 0, args
    # naming the other dispatch in the environment is not enough: it must be a signed one
    assert run(*_wr(), stdin="x\n", FW_SIDECAR_AGENT_ID="judge-other").returncode == 1
    own = root / vl.seat_report_path(TID, 1, did)
    own.symlink_to(other)
    r = run(*_wr(), stdin="x\n")
    assert r.returncode == 1 and "symlink" in r.stderr
    own.unlink()
    assert _reports(root) == {other.name: "theirs\n"}


def test_write_report_refuses_an_empty_report(unrecorded):
    root, _, run, other = unrecorded
    assert "empty" in run(*_wr(), stdin=" \n").stderr
    assert _reports(root) == {other.name: "theirs\n"}


def test_write_report_refuses_outside_a_seat(unrecorded):
    root, did, _, other = unrecorded
    for env in ({}, {"FW_SIDECAR_AGENT_ID": did}, {"FW_REVIEW_WORKER": "1"}):
        r = _verb(root, *_wr(), stdin="x\n", **env)
        assert r.returncode == 1 and "only inside a review seat" in r.stderr
    assert _reports(root) == {other.name: "theirs\n"}


def test_write_report_never_rewrites_a_recorded_report(inseat):
    root, _, _, run = inseat
    before = _reports(root)
    r = run(*_wr(), stdin="changed\n")
    assert r.returncode == 1 and "already recorded" in r.stderr
    ledger = root / vl.VERDICTS
    ledger.write_text(ledger.read_text().rstrip("\n")[:-5])      # a torn row still counts
    assert run(*_wr(), stdin="changed\n").returncode == 1
    assert _reports(root) == before
