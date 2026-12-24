"""T-5819: a claude review seat can record its verdict with nothing but the pinned settings.

The seat is launched with `--setting-sources user --settings <pinned>`. Where the user settings
allow nothing, only the pinned allow rules let it run its recording steps, so these tests check the
rules against the commands the brief really prints.

`allowed()` MODELS Claude Code's rule matching; it does not run Claude Code. The model follows a
probe of version 2.1.357 (recorded in the task): a compound command is split and each part needs a
rule, `cd` into the working directory needs none, and a `$` expansion or a redirect is refused even
when a rule matches."""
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
from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402

repo, rtrepo = r3.repo, r3.rtrepo   # fixtures

TID = "T-9200"
DID = "judge-t-9200-r1-a1b2c3d4e5f6"
REPORT = vl.seat_report_path(TID, 1, DID)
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
    if re.search(r"[$`<>\n]", cmd):
        return False
    parts = [p.strip() for p in re.split(r"&&|\|\||[;|&]", cmd)]
    return all(p == f"cd {root}" or (_bash_hit(p, ALLOW) and not _bash_hit(p, DENY)) for p in parts)


def write_allowed(path: str) -> bool:
    """gitignore-style: `*` never crosses a `/`; the path is normalised first."""
    path = os.path.normpath(path)
    globs = [r[len("Edit("):-1] for r in ALLOW if r.startswith("Edit(")]
    return any(re.fullmatch(re.escape(g).replace(r"\*", "[^/]*"), path) for g in globs)


def _project(tmp_path: Path, vendored: bool) -> Path:
    fw = tmp_path / (".agentic-framework/bin/fw" if vendored else "bin/fw")
    fw.parent.mkdir(parents=True)
    fw.write_text("#!/bin/sh\n")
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
    for ln in brief.splitlines():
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
    assert cmds["record"].split()[0] == fw and (root / fw).is_file()
    assert cmds["digest"] == f"cd {root} && {fw} reviewer verdict digest {TID} --ac 1"


def test_the_brief_contains_no_expansion(seat):
    brief = seat[2]
    assert "$" not in brief and "printenv" not in brief


def test_every_protocol_step_is_allowed(seat):
    root, _fw, brief = seat
    cmds = _commands(brief)
    assert set(cmds) == {"digest", "record", "store-evidence"}
    for c in cmds.values():
        assert allowed(c, root), c
    assert allowed(cmds["record"] + ' --evidence a.webp --guidance "say why, plainly"', root)
    assert write_allowed(REPORT)


@pytest.mark.parametrize("cmd", [
    "bin/fw audit", "bin/fw reviewer T-9200", "bin/fw reviewer judge T-9200",
    "bin/fw reviewer verdict apply T-9200", "bin/fw reviewer verdict release T-9200 --ac 1",
    "bin/fw reviewer verdict discard V-1", "bin/fw reviewer verdict recorder",
    "bin/fw task update T-9200 --status work-completed", "printenv FW_SIDECAR_AGENT_ID",
    "bin/fw reviewer verdict digest T-9200 --ac 1 > out",
    "bin/fw reviewer verdict digest T-9200 --ac 1 && git push",
    "bin/fw reviewer verdict digest T-9200 --ac 1 | sh",
    'bin/fw reviewer verdict record T-9200 --dispatch-id "$FW_SIDECAR_AGENT_ID"',
    "/tmp/bin/fw reviewer verdict record T-9200", "git commit -m x", "rm -rf x"])
def test_out_of_scope_commands_match_no_allow_rule(cmd, tmp_path):
    assert not allowed(cmd, tmp_path)


@pytest.mark.parametrize("path", [
    "README.md", "lib/verdict_ledger.py", ".tasks/active/T-9200-x.md",
    ".context/reviews/verdicts.jsonl", ".context/reviews/evidence/blobs/ab.webp",
    ".context/reviews/evidence/T-9200/notes.md", ".context/reviews/evidence/T-9200/AC1-judge-x.png",
    ".context/reviews/evidence/T-9200/sub/AC1-judge-x.md",
    ".context/reviews/evidence/T-9200/../../AC1-judge-x.md"])
def test_writes_outside_the_report_glob_match_no_allow_rule(path):
    assert not write_allowed(path)


def test_kill_patterns_are_still_denied_and_nothing_broad_is_allowed():
    for c in ("pkill -f x", "killall x", "kill $(pgrep x)", "kill -9 $(pgrep x)",
              "kill $(pidof x)", "kill -9 $(pidof x)"):
        assert _bash_hit(c, DENY), c
    assert len(ALLOW) == 7
    for r in ALLOW:
        assert re.fullmatch(r"Bash\((\.agentic-framework/)?bin/fw reviewer verdict "
                            r"(digest|record|store-evidence):\*\)", r) \
            or r == "Edit(.context/reviews/evidence/T-*/AC*-judge-*.md)", r


def test_the_file_is_the_pinned_content_and_the_older_pins_are_still_accepted():
    assert SETTINGS == vl.WORKER_SETTINGS_WANT
    assert SETTINGS in vl.WORKER_SETTINGS_ACCEPTED
    deny_only = {"crossSessionInbound": "refuse", "permissions": {"deny": DENY}}
    assert deny_only in vl.WORKER_SETTINGS_ACCEPTED        # revisions between T-5008 and T-5819
    assert len(vl.WORKER_SETTINGS_ACCEPTED) == 3


# ── the verbs take the seat's identity from its signed environment ──────────


def _verb(root, *args, **env):
    e = {k: v for k, v in os.environ.items() if k not in ("FW_SIDECAR_AGENT_ID", "FW_REVIEW_WORKER")}
    return subprocess.run([sys.executable, str(_HERE / "lib/verdict_ledger.py"), *args], cwd=root,
                          env={**e, "PROJECT_ROOT": str(root), **env}, capture_output=True, text=True)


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

    def run(*args, **env):
        return _verb(rtrepo, *args, **{"FW_SIDECAR_AGENT_ID": did, "FW_REVIEW_WORKER": "1", **env})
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
