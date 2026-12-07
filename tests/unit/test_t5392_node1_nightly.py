"""T-5392: the node1 nightly run (scripts/node1/node1_nightly.py — this project's ring20
adapter, outside every path `fw vendor` ships).

Hermetic: no network, no termlink, no pool-client — every external call goes through a
fake runner, time through a fake clock.
"""
import base64
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("node1_nightly", ROOT / "scripts/node1/node1_nightly.py")
assert spec and spec.loader
nn = importlib.util.module_from_spec(spec)
sys.modules["node1_nightly"] = nn
spec.loader.exec_module(nn)

NOW = 1_800_000_000.0

import pytest  # noqa: E402

CLIENT_BODY = b"#!/usr/bin/env python3\n# fake pool client\n"
CLIENT_SHA = nn.hashlib.sha256(CLIENT_BODY).hexdigest()


@pytest.fixture(autouse=True)
def pinned_client(tmp_path, monkeypatch):
    """T-5410: every test runs against a fake pool client and its own pin, never the host's."""
    d = tmp_path / "_pin"
    d.mkdir()
    client = d / "pool-client.py"
    client.write_bytes(CLIENT_BODY)
    pin = d / "pool-client.sha256"
    pin.write_text(f"# test pin\n{CLIENT_SHA}  {client}\n")
    monkeypatch.setenv("POOL_CLIENT", str(client))
    monkeypatch.setenv("NODE1_POOL_CLIENT_PIN", str(pin))
    for k in ("CLAUDECODE", "AI_AGENT", "CLAUDE_CODE_ENTRYPOINT"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(nn, "_agent_ancestry", lambda: False)
    return client, pin


def feed(state="healthy", age=10, stale=180, reasons=(), now=NOW):
    return {"generated_at": nn.iso(now - age), "stale_after_s": stale,
            "health": {"state": state, "reasons": list(reasons)}}


# ── exclusions and selection ────────────────────────────────────────────────────────

def test_load_exclusions_strips_comments_blanks_and_duplicates(tmp_path):
    f = tmp_path / "x.txt"
    f.write_text("# head\n\ntests/unit/a.bats  # why\ntests/unit/b.py\ntests/unit/a.bats\n")
    assert nn.load_exclusions(f) == ["tests/unit/a.bats", "tests/unit/b.py"]


def test_select_drops_excluded_and_counts_them():
    files = ["tests/unit/a.bats", "tests/unit/b.bats", "tests/unit/c.py"]
    send, hits = nn.select(files, ["tests/unit/b.bats", "tests/unit/zz.bats"])
    assert send == ["tests/unit/a.bats", "tests/unit/c.py"]
    assert hits == ["tests/unit/b.bats"]


def test_select_only_limit_and_include_excluded():
    files = ["tests/unit/a.bats", "tests/unit/b.bats", "tests/unit/c.py"]
    send, hits = nn.select(files, ["tests/unit/b.bats"], only=["tests/unit/b.bats", "tests/unit/c.py"])
    assert send == ["tests/unit/c.py"] and hits == ["tests/unit/b.bats"]
    send, _ = nn.select(files, ["tests/unit/b.bats"], only=["tests/unit/b.bats"], include_excluded=True)
    assert send == ["tests/unit/b.bats"]
    send, _ = nn.select(files, [], limit=2)
    assert send == ["tests/unit/a.bats", "tests/unit/b.bats"]


def test_discover_matches_unit_suite_rules(tmp_path):
    d = tmp_path / "tests/unit"
    d.mkdir(parents=True)
    for n, body in {"a.bats": "", "test_x.py": "", "y_test.py": "", "t1_z.py": "def test_q():\n    pass\n",
                    "helper.py": "X = 1\n", "conftest.py": "def test_no(): pass\n",
                    "_private.py": "def test_no(): pass\n", "notes.txt": ""}.items():
        (d / n).write_text(body)
    assert nn.discover(d, tmp_path) == ["tests/unit/a.bats", "tests/unit/t1_z.py",
                                        "tests/unit/test_x.py", "tests/unit/y_test.py"]


def test_committed_exclusion_file_is_well_formed():
    items = nn.load_exclusions(nn.DEFAULT_EXCLUDE)
    assert items, "exclusion list is empty"
    for p in items:
        assert p.startswith("tests/unit/") and (p.endswith(".bats") or p.endswith(".py")), p


# ── feed health ─────────────────────────────────────────────────────────────────────

def test_feed_health_healthy():
    assert nn.feed_health(feed(), NOW) == (True, "healthy")


def test_feed_health_degraded_names_state_and_reasons():
    ok, why = nn.feed_health(feed("degraded", reasons=["canary failing"]), NOW)
    assert not ok and "health.state=degraded" in why and "canary failing" in why


def test_feed_health_stale_or_missing_is_unhealthy():
    ok, why = nn.feed_health(feed(age=500, stale=180), NOW)
    assert not ok and "stale" in why
    assert nn.feed_health(None, NOW)[0] is False
    assert nn.feed_health({"health": {"state": "healthy"}}, NOW)[0] is False


class Clock:
    def __init__(self):
        self.t = NOW

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


class FakeRun:
    """Answers termlink pool:feed reads with a fresh feed doc per call; the health states
    come from a list (the last one repeats)."""

    def __init__(self, states, clock):
        self.states, self.clock, self.calls = list(states), clock, []

    def __call__(self, cmd, input=None, timeout=120):
        self.calls.append(list(cmd))
        state = self.states.pop(0) if len(self.states) > 1 else self.states[0]
        doc = feed(state, now=self.clock.t)
        line = json.dumps({"offset": 1, "payload_b64": base64.b64encode(json.dumps(doc).encode()).decode()})
        return subprocess.CompletedProcess(cmd, 0, line + "\n", "")


def make_run(tmp_path, states, clock):
    run = FakeRun(states, clock)
    nr = nn.Node1Run(tmp_path, run=run, sleep=clock.sleep, now=clock.now, log=lambda _m: None)
    nr.pinned = CLIENT_SHA
    return nr, run


def test_hold_never_sends_and_gives_up_with_reason(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_HOLD_POLL_S", "300")
    monkeypatch.setenv("NODE1_HOLD_MAX_S", "900")
    clock = Clock()
    nr, run = make_run(tmp_path, ["degraded"], clock)
    holds = []
    why = nr.wait_healthy(holds, deadline=NOW + 10_000)
    assert why and "health.state=degraded" in why
    assert holds and holds[0]["reason"].startswith("health.state=degraded") and "gave_up" in holds[0]
    assert all(c[1:3] == ["channel", "subscribe"] for c in run.calls), "only feed reads while held"
    assert clock.t - NOW >= 900


def test_hold_resumes_when_feed_turns_healthy(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_HOLD_POLL_S", "300")
    monkeypatch.setenv("NODE1_HOLD_MAX_S", "10800")
    clock = Clock()
    nr, _ = make_run(tmp_path, ["degraded", "degraded", "healthy"], clock)
    holds = []
    assert nr.wait_healthy(holds, deadline=NOW + 100_000) is None
    assert holds[0].get("until") and "gave_up" not in holds[0]


def test_submit_loop_holds_on_unhealthy_feed_and_marks_rest_not_sent(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_HOLD_MAX_S", "600")
    monkeypatch.setenv("NODE1_HOLD_POLL_S", "300")
    clock = Clock()
    nr, run = make_run(tmp_path, ["degraded"], clock)
    _outcomes, not_sent, gave_up = nn.submit_and_collect(
        nr, ["tests/unit/a.bats", "tests/unit/b.py"], "202611240000", "f" * 64,
        tmp_path / "jobs", tmp_path / "res", [], NOW + 100_000)
    assert gave_up and set(not_sent) == {"tests/unit/a.bats", "tests/unit/b.py"}
    assert not any("submit-cmd" in c for c in run.calls)


# ── grading and report ──────────────────────────────────────────────────────────────

def test_grade():
    assert nn.grade(0, "ok 1 x\naef-run-unit: exit 0\n") == ("passed", "")
    st, d = nn.grade(1, "ok 1 x\nnot ok 2 y\naef-run-unit: exit 1\n")
    assert st == "failed" and "1 not ok" in d
    st, d = nn.grade(1, "FAILED tests/unit/t.py::test_a - x\n1 failed\naef-run-unit: exit 1\n")
    assert st == "failed" and "1 FAILED" in d
    assert nn.grade(0, "aef-run-unit: exit 124\n")[0] == "timeout"
    assert nn.grade(0, "not ok 1 hidden red\naef-run-unit: exit 0\n")[0] == "failed"


def test_report_counts_and_new_marking():
    to_send = ["tests/unit/a.bats", "tests/unit/b.bats", "tests/unit/c.py", "tests/unit/d.py",
               "tests/unit/e.bats", "tests/unit/f.bats"]
    outcomes = {"tests/unit/a.bats": {"status": "passed"},
                "tests/unit/b.bats": {"status": "failed", "detail": "exit 1, 1 not ok"},
                "tests/unit/c.py": {"status": "timeout", "detail": "cap"},
                "tests/unit/d.py": {"status": "failed", "detail": "exit 1"},
                "tests/unit/e.bats": {"status": "not-collected", "detail": "no unit.log"}}
    r = nn.build_report(run_id="r", commit="c", bundle_sha="s", discovered=10,
                        excluded=["tests/unit/d.py", "tests/unit/x.bats"],
                        exclusions=["tests/unit/d.py", "tests/unit/x.bats"], to_send=to_send,
                        outcomes=outcomes, not_sent={"tests/unit/f.bats": "held"}, holds=[],
                        started="s", finished="f", gave_up=None)
    c = r["counts"]
    assert (c["discovered"], c["excluded"], c["submitted"], c["passed"], c["failed"], c["timeout"],
            c["not_collected"], c["not_sent"], c["new_failures"]) == (10, 2, 5, 1, 2, 1, 1, 1, 2)
    new = {f["file"]: f["new"] for f in r["failures"]}
    assert new == {"tests/unit/b.bats": True, "tests/unit/c.py": True, "tests/unit/d.py": False}
    assert r["not_collected"][0]["reason"] == "no unit.log"


def test_job_name_is_stable_and_bounded():
    assert nn.job_name("202611240300", "tests/unit/t3051_exec_bit_gates.bats") == \
        "aef-n1-202611240300-t3051-exec-bit-gates-bats"
    assert len(nn.job_name("2026", "tests/unit/" + "x" * 300 + ".py")) == 100


def batch_log(paths, fail=(), not_run=(), secs=7):
    """T-5401: a unit.log as ring20's aef-run-unit writes it for a job of several files."""
    out, npass, nfail, nnr, ec = [], 0, 0, 0, 0
    for i, pth in enumerate(paths, 1):
        out.append(f"aef-run-unit: file {i}/{len(paths)} {pth}")
        if pth in not_run:
            out.append(f"aef-run-unit: result {pth} rc=not-run s=0")
            nnr += 1
            ec = ec or 124
            continue
        bad = pth in fail
        out.append("not ok 1 x" if bad else "ok 1 x")
        out.append(f"aef-run-unit: result {pth} rc={1 if bad else 0} s={secs}")
        nfail += int(bad)
        npass += int(not bad)
        if bad and ec in (0, 124):
            ec = 1
    out.append(f"aef-run-unit: summary files={len(paths)} pass={npass} fail={nfail} not-run={nnr}")
    out.append("aef-run-unit: install-hooks ok")
    out.append(f"aef-run-unit: exit {ec}")
    return "\n".join(out) + "\n", ec


class FakePool(FakeRun):
    """Feed reads healthy; pool-client submit-cmd/status/wait simulated on disk. A job's
    result arrives two polls after submission; never more than max_open in flight."""

    def __init__(self, clock, state_dir, fail=()):
        super().__init__(["healthy"], clock)
        self.state_dir, self.fail = state_dir, set(fail)
        self.inflight, self.peak, self.submitted = {}, 0, []

    def __call__(self, cmd, input=None, timeout=120):
        if cmd[1:3] == ["channel", "subscribe"]:
            return super().__call__(cmd, input, timeout)
        args = cmd[cmd.index("--window") + 2:]
        res = self.state_dir / "results"
        res.mkdir(parents=True, exist_ok=True)
        if args[0] == "submit-cmd":
            name = args[args.index("--name") + 1]
            target = (Path(args[1]) / "target.txt").read_text().strip()
            self.inflight[name] = [2, target]
            self.submitted.append(name)
            self.peak = max(self.peak, len(self.inflight))
        elif args[0] == "status":
            for name in list(self.inflight):
                self.inflight[name][0] -= 1
                if self.inflight[name][0] <= 0:
                    (res / f"{name}.json").write_text("{}")
                    self.inflight[name].append("done")
        elif args[0] == "wait":
            name, out = args[1], Path(args[args.index("--dir") + 1])
            target = self.inflight.pop(name)[1]
            d = out / name
            d.mkdir(parents=True, exist_ok=True)
            paths = target.split("\n")
            if len(paths) > 1:                  # T-5401: the aef-run-unit batch log, per file
                log, ec = batch_log(paths, fail=self.fail)
                (d / "exit_code").write_text(f"{ec}\n")
                (d / "unit.log").write_text(log)
                (d / "pool-result.json").write_text('{"outcome": "done"}')
                return subprocess.CompletedProcess(cmd, 0, "", "")
            bad = target in self.fail
            (d / "exit_code").write_text("1\n" if bad else "0\n")
            (d / "unit.log").write_text(("not ok 1 x\n" if bad else "ok 1 x\n")
                                        + f"aef-run-unit: exit {1 if bad else 0}\n")
            (d / "pool-result.json").write_text('{"outcome": "done"}')
        return subprocess.CompletedProcess(cmd, 0, "", "")


def test_submit_loop_caps_open_jobs_and_collects_everything(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_MAX_OPEN", "3")
    clock = Clock()
    files = [f"tests/unit/f{i}.bats" for i in range(8)] + ["tests/unit/test_p.py"]
    pool = FakePool(clock, tmp_path / ".context/scratch/node1-pool-state", fail={"tests/unit/f3.bats"})
    nr = nn.Node1Run(tmp_path, run=pool, sleep=clock.sleep, now=clock.now, log=lambda _m: None)
    nr.pinned = CLIENT_SHA
    outcomes, not_sent, gave_up = nn.submit_and_collect(nr, files, "r1", "a" * 64, tmp_path / "jobs",
                                                        tmp_path / "res", [], NOW + 100_000)
    assert gave_up is None and not_sent == {}
    assert pool.peak <= 3 and len(pool.submitted) == len(files)
    assert {f: o["status"] for f, o in outcomes.items()} == {
        **{f: "passed" for f in files if f != "tests/unit/f3.bats"}, "tests/unit/f3.bats": "failed"}
    assert (tmp_path / "jobs" / nn.job_name("r1", "tests/unit/test_p.py") / "target.txt").read_text() == \
        "tests/unit/test_p.py\n"


# ── option 1 (external review): incomplete is never green, exclusion file named ─────

def _report(**kw):
    base = dict(run_id="r", commit="c", bundle_sha="s", discovered=3, excluded=[], exclusions=[],
                to_send=["tests/unit/a.bats", "tests/unit/b.bats"],
                outcomes={"tests/unit/a.bats": {"status": "passed"}, "tests/unit/b.bats": {"status": "passed"}},
                not_sent={}, holds=[], started="s", finished="f", gave_up=None)
    base.update(kw)
    return nn.build_report(**base)


def test_status_complete_and_exit_zero_when_everything_collected():
    r = _report()
    assert r["status"] == "complete" and nn.exit_code(r, False) == 0


def test_not_collected_makes_run_incomplete_and_non_zero():
    r = _report(outcomes={"tests/unit/a.bats": {"status": "passed"}})
    assert r["counts"]["not_collected"] == 1
    assert r["status"] == "incomplete" and nn.exit_code(r, False) == 3


def test_not_sent_makes_run_incomplete_and_non_zero():
    r = _report(outcomes={"tests/unit/a.bats": {"status": "passed"}}, not_sent={"tests/unit/b.bats": "held"})
    assert r["status"] == "incomplete" and nn.exit_code(r, False) == 3


def test_new_failure_on_complete_run_is_one_and_incomplete_outranks_it():
    r = _report(outcomes={"tests/unit/a.bats": {"status": "passed"},
                          "tests/unit/b.bats": {"status": "failed", "detail": "x"}})
    assert r["status"] == "complete" and nn.exit_code(r, False) == 1
    r = _report(to_send=["tests/unit/a.bats", "tests/unit/b.bats", "tests/unit/c.bats"],
                outcomes={"tests/unit/a.bats": {"status": "passed"},
                          "tests/unit/b.bats": {"status": "failed", "detail": "x"}})
    assert r["status"] == "incomplete" and nn.exit_code(r, False) == 3
    assert nn.exit_code(r, True) == 2


class MainRun(nn.Node1Run):
    """Node1Run with bundle build and staging stubbed: the submit loop runs on FakePool."""

    def build_bundle(self):
        return "b" * 64, self.bundles / "x.bundle", "c" * 40

    def prune_bundles(self, keep, n=3):
        pass

    def bundle_files(self, commit):              # T-5401: the bundle holds the fixture's files
        return nn.discover(self.root / "tests/unit", self.root)

    def stage(self, path, sha):
        return "stub"


def _main_env(tmp_path, monkeypatch, fail=(), max_wall=None):
    d = tmp_path / "tests/unit"
    d.mkdir(parents=True)
    for n in ("a.bats", "b.bats", "test_c.py"):
        (d / n).write_text("")
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("NODE1_MAX_OPEN", "3")
    if max_wall is not None:
        monkeypatch.setenv("NODE1_MAX_WALL_S", str(max_wall))
    clock = Clock()
    pool = FakePool(clock, tmp_path / ".context/scratch/node1-pool-state", fail=set(fail))
    monkeypatch.setattr(nn, "Node1Run", lambda root: MainRun(root, run=pool, sleep=clock.sleep,
                                                             now=clock.now, log=lambda _m: None))
    monkeypatch.setattr(nn, "git_head", lambda root: "c" * 40)
    ex = tmp_path / "my-exclusions.txt"
    ex.write_text("tests/unit/test_c.py\n")
    _main_env.pool = pool
    return ex


def _latest(tmp_path):
    import yaml
    return yaml.safe_load((tmp_path / ".context/audits/unit-suite/node1/LATEST.yaml").read_text())


def test_main_complete_run_exits_zero_and_names_the_exclusion_file_used(tmp_path, monkeypatch, capsys):
    ex = _main_env(tmp_path, monkeypatch)
    assert nn.main(["--exclude-file", str(ex)]) == 0
    r = _latest(tmp_path)
    assert r["status"] == "complete"
    assert r["excluded_list"] == "my-exclusions.txt"
    assert r["excluded_list_sha256"] == nn.hashlib.sha256(ex.read_bytes()).hexdigest()
    assert "status=complete" in capsys.readouterr().out


def test_main_new_failure_exits_one(tmp_path, monkeypatch):
    ex = _main_env(tmp_path, monkeypatch, fail={"tests/unit/b.bats"})
    assert nn.main(["--exclude-file", str(ex)]) == 1
    r = _latest(tmp_path)
    assert r["status"] == "complete" and r["counts"]["new_failures"] == 1


def test_main_incomplete_run_exits_three_and_says_so(tmp_path, monkeypatch, capsys):
    ex = _main_env(tmp_path, monkeypatch, max_wall=1)     # the wall-clock cap hits before collection
    assert nn.main(["--exclude-file", str(ex)]) == 3
    r = _latest(tmp_path)
    assert r["status"] == "incomplete"
    assert r["counts"]["not_collected"] + r["counts"]["not_sent"] > 0
    out = capsys.readouterr().out
    assert "INCOMPLETE" in out and "status=incomplete" in out


def test_exclusion_file_outside_repo_is_named_absolute(tmp_path):
    other = tmp_path / "elsewhere" / "x.txt"
    other.parent.mkdir()
    other.write_text("")
    root = tmp_path / "repo"
    root.mkdir()
    assert nn.display_path(other, root) == str(other.resolve())
    assert nn.display_path(nn.DEFAULT_EXCLUDE, ROOT) == "scripts/node1/node1-incompatible.txt"


def test_build_bundle_passes_node1_path_and_cap_explicitly(tmp_path, monkeypatch):
    seen = []

    def run(cmd, input=None, timeout=120):
        seen.append(list(cmd))
        out = tmp_path / "f.bundle"
        return subprocess.CompletedProcess(cmd, 0, f"source_ref:     {'d' * 40} (x)\nsha256:         {'e' * 64}\nfile:           {out}\n", "")

    monkeypatch.setattr(nn, "git_head", lambda root: "d" * 40)
    nr = nn.Node1Run(tmp_path, run=run, log=lambda _m: None)
    sha, path, src = nr.build_bundle()
    cmd = seen[0]
    assert cmd[1:3] == ["test", "bundle"]
    assert cmd[cmd.index("--out") + 1] == str(tmp_path / ".context/scratch/node1-bundles" / f"aef-unit-suite-{'d' * 12}.bundle")
    assert cmd[cmd.index("--max-mb") + 1] == "64"
    assert cmd[cmd.index("--ref") + 1] == "d" * 40
    assert sha == "e" * 64


def test_runner_lives_outside_every_vendored_path():
    assert nn.HERE == ROOT / "scripts/node1"
    for gone in ("agents/audit/node1-nightly.sh", "agents/audit/node1_nightly.py",
                 "agents/audit/node1-incompatible.txt", ".agentic-framework/agents/audit/node1_nightly.py",
                 ".agentic-framework/agents/audit/node1-nightly.sh"):
        assert not (ROOT / gone).exists(), gone


# ── T-5410: the pool client is pinned and verified before every run ─────────────────

def test_committed_pin_is_the_operator_approved_hash():
    assert nn.read_pin(nn.HERE / "pool-client.sha256") == \
        "37328a0b43da6ff691d3d3865ab94af4b5e47f1bed082adabc77bdfbf98cb1b2"


def test_check_states_match_mismatch_missing_no_pin(pinned_client, tmp_path):
    client, pin = pinned_client
    assert nn.check_pool_client()["state"] == "match"
    assert nn.check_pool_client(str(tmp_path / "nope"))["state"] == "missing"
    assert nn.check_pool_client(pin_file=tmp_path / "nopin")["state"] == "no-pin"
    client.write_bytes(CLIENT_BODY + b"# changed\n")
    c = nn.check_pool_client()
    assert c["state"] == "mismatch" and c["pinned"] == CLIENT_SHA and c["found"] != CLIENT_SHA


def test_symlinked_client_is_hashed_at_its_target(pinned_client, tmp_path):
    client, _ = pinned_client
    link = tmp_path / "pool-client"
    link.symlink_to(client)
    c = nn.check_pool_client(str(link))
    assert c["state"] == "match" and c["path"] == str(client.resolve())


def test_main_match_runs_and_report_records_client_sha(tmp_path, monkeypatch):
    ex = _main_env(tmp_path, monkeypatch)
    assert nn.main(["--exclude-file", str(ex)]) == 0
    assert _latest(tmp_path)["pool_client_sha256"] == CLIENT_SHA
    assert _main_env.pool.submitted


def test_main_mismatch_exits_two_submits_nothing_and_names_both_hashes(tmp_path, monkeypatch, capsys,
                                                                     pinned_client):
    client, _ = pinned_client
    ex = _main_env(tmp_path, monkeypatch)
    client.write_bytes(b"#!/bin/sh\necho replaced\n")
    found = nn.hashlib.sha256(client.read_bytes()).hexdigest()
    assert nn.main(["--exclude-file", str(ex)]) == 2
    err = capsys.readouterr().err
    assert found in err and CLIENT_SHA in err and "--repin" in err and "Nothing was submitted" in err
    assert _main_env.pool.submitted == [] and _main_env.pool.calls == [], "no feed read, no pool-client call"
    r = _latest(tmp_path)
    assert r["pool_client_sha256"] == found and r["counts"]["submitted"] == 0


def test_main_missing_client_exits_two(tmp_path, monkeypatch, capsys):
    ex = _main_env(tmp_path, monkeypatch)
    monkeypatch.setenv("POOL_CLIENT", str(tmp_path / "gone.py"))
    assert nn.main(["--exclude-file", str(ex)]) == 2
    assert "is missing" in capsys.readouterr().err and _main_env.pool.submitted == []


def test_main_missing_pin_exits_two(tmp_path, monkeypatch, capsys, pinned_client):
    _, pin = pinned_client
    ex = _main_env(tmp_path, monkeypatch)
    pin.unlink()
    assert nn.main(["--exclude-file", str(ex)]) == 2
    assert "pin file is missing" in capsys.readouterr().err and _main_env.pool.submitted == []


def test_client_changed_mid_run_stops_further_submits(tmp_path, monkeypatch, pinned_client):
    client, _ = pinned_client
    monkeypatch.setenv("NODE1_MAX_OPEN", "1")
    clock = Clock()
    pool = FakePool(clock, tmp_path / ".context/scratch/node1-pool-state")
    orig = pool.__call__

    def swap(cmd, input=None, timeout=120):
        r = orig(cmd, input, timeout)
        if "submit-cmd" in cmd:
            client.write_bytes(b"# republished\n")
        return r

    nr = nn.Node1Run(tmp_path, run=swap, sleep=clock.sleep, now=clock.now, log=lambda _m: None)
    nr.pinned = CLIENT_SHA
    files = ["tests/unit/a.bats", "tests/unit/b.bats", "tests/unit/c.bats"]
    outcomes, not_sent, gave_up = nn.submit_and_collect(nr, files, "r", "a" * 64, tmp_path / "j",
                                                        tmp_path / "o", [], NOW + 100_000)
    assert len(pool.submitted) == 1 and gave_up and "changed mid-run" in gave_up
    assert set(not_sent) == {"tests/unit/b.bats", "tests/unit/c.bats"}
    assert outcomes["tests/unit/a.bats"]["status"] == "not-collected"


def test_dry_run_prints_pin_state_without_network(tmp_path, monkeypatch, capsys, pinned_client):
    client, _ = pinned_client
    ex = _main_env(tmp_path, monkeypatch)
    assert nn.main(["--dry-run", "--exclude-file", str(ex)]) == 0
    assert "pool client pin match" in capsys.readouterr().out
    client.write_bytes(b"x")
    assert nn.main(["--dry-run", "--exclude-file", str(ex)]) == 0
    out = capsys.readouterr().out
    assert "pool client pin mismatch" in out and "would stop here (exit 2)" in out
    assert _main_env.pool.calls == []


def test_repin_refused_under_agent_control(pinned_client, monkeypatch, capsys):
    client, pin = pinned_client
    client.write_bytes(b"# new release\n")
    before = pin.read_text()
    monkeypatch.setenv("CLAUDECODE", "1")
    assert nn.main(["--repin", "--confirm-sha", nn.file_sha256(client), "--no-commit"]) == 2
    err = capsys.readouterr().err
    assert "refused under agent control" in err and "bin/fw runme new node1-repin" in err
    assert pin.read_text() == before


def test_repin_refused_by_ancestry_even_without_env(pinned_client, monkeypatch):
    client, pin = pinned_client
    client.write_bytes(b"# new release\n")
    before = pin.read_text()
    monkeypatch.setattr(nn, "_agent_ancestry", lambda: True)
    assert nn.main(["--repin", "--confirm-sha", nn.file_sha256(client), "--no-commit"]) == 2
    assert pin.read_text() == before


def test_repin_operator_sees_hash_and_confirms(pinned_client, capsys):
    client, pin = pinned_client
    client.write_bytes(b"# new release\n")
    new = nn.file_sha256(client)
    asked = []
    assert nn.repin(ROOT, None, ask=lambda q: asked.append(q) or "no", commit=False) == 1
    assert nn.read_pin(pin) == CLIENT_SHA
    out = capsys.readouterr().out
    assert new in out and CLIENT_SHA in out and asked
    assert nn.repin(ROOT, None, ask=lambda q: "yes", commit=False) == 0
    assert nn.read_pin(pin) == new and f"previous {CLIENT_SHA}" in pin.read_text()
    assert nn.check_pool_client()["state"] == "match"


def test_repin_confirm_sha_must_equal_the_hash_shown(pinned_client):
    client, pin = pinned_client
    client.write_bytes(b"# new release\n")
    assert nn.repin(ROOT, "0" * 64, commit=False) == 2 and nn.read_pin(pin) == CLIENT_SHA
    assert nn.repin(ROOT, nn.file_sha256(client), commit=False) == 0
    assert nn.read_pin(pin) == nn.file_sha256(client)


# ── T-5417: ring20's poold.py (loaded by pool-client.py) is pinned too ──────────────

POOLD_BODY = b"# fake poold\nHEX64 = None\n"
POOLD_SHA = nn.hashlib.sha256(POOLD_BODY).hexdigest()


@pytest.fixture
def pinned_both(pinned_client):
    client, pin = pinned_client
    poold = client.parent / "poold.py"
    poold.write_bytes(POOLD_BODY)
    pin.write_text(f"# test pin\n{CLIENT_SHA}  {client}\n{POOLD_SHA}  {poold}\n")
    return client, poold, pin


def test_committed_pin_lists_client_and_poold():
    assert nn.pin_entries(nn.HERE / "pool-client.sha256") == [
        ("37328a0b43da6ff691d3d3865ab94af4b5e47f1bed082adabc77bdfbf98cb1b2",
         "/usr/local/lib/ring20-pool-client/pool-client.py"),
        ("f7a96c5b6f2d4a5a28f0672b1932213fc849d156d3af38624a45a4338385d9e9",
         "/usr/local/lib/ring20-pool-client/poold.py")]


def test_single_line_t5410_pin_still_reads(pinned_client, tmp_path):
    _, pin = pinned_client
    assert nn.pin_entries(pin) == [(CLIENT_SHA, str(pinned_client[0]))]
    bare = tmp_path / "bare.sha256"
    bare.write_text(f"# old\n{CLIENT_SHA}\n")
    assert nn.read_pin(bare) == CLIENT_SHA
    assert nn.check_pool_client(pin_file=bare)["state"] == "match"


def test_malformed_later_line_is_no_pin(pinned_client, tmp_path):
    bad = tmp_path / "bad.sha256"
    bad.write_text(f"{CLIENT_SHA}  /x/pool-client.py\n{POOLD_SHA}\n")      # second line has no path
    assert nn.check_pool_client(pin_file=bad)["state"] == "no-pin"
    bad.write_text(f"{CLIENT_SHA}\nnot-a-sha  /x/poold.py\n")
    assert nn.check_pool_client(pin_file=bad)["state"] == "no-pin"


def test_both_match_runs_and_report_records_every_pinned_file(tmp_path, monkeypatch, pinned_both, capsys):
    client, poold, _ = pinned_both
    ex = _main_env(tmp_path, monkeypatch)
    assert nn.main(["--exclude-file", str(ex)]) == 0
    r = _latest(tmp_path)
    assert r["pool_client_sha256"] == CLIENT_SHA
    assert r["pinned_files_sha256"] == {str(client): CLIENT_SHA, str(poold): POOLD_SHA}
    assert _main_env.pool.submitted


def test_poold_mismatch_stops_names_poold_and_both_hashes(tmp_path, monkeypatch, capsys, pinned_both):
    _, poold, _ = pinned_both
    ex = _main_env(tmp_path, monkeypatch)
    poold.write_bytes(b"# republished poold\n")
    found = nn.file_sha256(poold)
    assert nn.main(["--exclude-file", str(ex)]) == 2
    err = capsys.readouterr().err
    assert str(poold) in err and "does not match the pin" in err
    assert found in err and POOLD_SHA in err and "--repin" in err and "Nothing was submitted" in err
    assert _main_env.pool.submitted == [] and _main_env.pool.calls == []
    assert _latest(tmp_path)["pinned_files_sha256"][str(poold)] == found


def test_poold_missing_stops(tmp_path, monkeypatch, capsys, pinned_both):
    _, poold, _ = pinned_both
    ex = _main_env(tmp_path, monkeypatch)
    poold.unlink()
    assert nn.main(["--exclude-file", str(ex)]) == 2
    err = capsys.readouterr().err
    assert str(poold) in err and "is missing" in err and POOLD_SHA in err
    assert _main_env.pool.submitted == [] and _main_env.pool.calls == []


def test_poold_changed_mid_run_stops_further_submits(tmp_path, monkeypatch, pinned_both):
    client, poold, _ = pinned_both
    monkeypatch.setenv("NODE1_MAX_OPEN", "1")
    clock = Clock()
    pool = FakePool(clock, tmp_path / ".context/scratch/node1-pool-state")
    orig = pool.__call__

    def swap(cmd, input=None, timeout=120):
        r = orig(cmd, input, timeout)
        if "submit-cmd" in cmd:
            poold.write_bytes(b"# republished mid-run\n")
        return r

    nr = nn.Node1Run(tmp_path, run=swap, sleep=clock.sleep, now=clock.now, log=lambda _m: None)
    chk = nn.check_pool_client()
    nr.pinned, nr.pinned_files = chk["found"], nn.pin_signature(chk)
    files = ["tests/unit/a.bats", "tests/unit/b.bats"]
    _, not_sent, gave_up = nn.submit_and_collect(nr, files, "r", "a" * 64, tmp_path / "j",
                                                 tmp_path / "o", [], NOW + 100_000)
    assert len(pool.submitted) == 1 and gave_up and str(poold) in gave_up
    assert set(not_sent) == {"tests/unit/b.bats"}


def test_pin_edited_mid_run_to_match_new_poold_still_stops(tmp_path, monkeypatch, pinned_both):
    """A run verified one set of files; a pin rewritten under it does not re-bless the run."""
    _, poold, pin = pinned_both
    nr = nn.Node1Run(tmp_path, run=lambda *a, **k: subprocess.CompletedProcess(a, 0, "", ""))
    chk = nn.check_pool_client()
    nr.pinned, nr.pinned_files = chk["found"], nn.pin_signature(chk)
    poold.write_bytes(b"# new\n")
    pin.write_text(pin.read_text().replace(POOLD_SHA, nn.file_sha256(poold)))
    assert nn.check_pool_client()["state"] == "match"
    assert nr.pc("list").returncode == 126 and nr.pin_broken


def test_dry_run_shows_state_per_file(tmp_path, monkeypatch, capsys, pinned_both):
    client, poold, _ = pinned_both
    ex = _main_env(tmp_path, monkeypatch)
    assert nn.main(["--dry-run", "--exclude-file", str(ex)]) == 0
    out = capsys.readouterr().out
    assert f"pinned file match: {client} " in out and f"pinned file match: {poold} " in out
    poold.write_bytes(b"x")
    assert nn.main(["--dry-run", "--exclude-file", str(ex)]) == 0
    out = capsys.readouterr().out
    assert f"pinned file match: {client} " in out and f"pinned file mismatch: {poold} " in out
    assert "would stop here (exit 2)" in out and _main_env.pool.calls == []


def test_repin_shows_both_and_writes_both_on_one_confirmation(pinned_both, capsys):
    client, poold, pin = pinned_both
    client.write_bytes(b"# new client\n")
    poold.write_bytes(b"# new poold\n")
    nc, npd = nn.file_sha256(client), nn.file_sha256(poold)
    asked = []
    assert nn.repin(ROOT, None, ask=lambda q: asked.append(q) or "yes", commit=False) == 0
    assert len(asked) == 1
    out = capsys.readouterr().out
    for h in (nc, npd, CLIENT_SHA, POOLD_SHA):
        assert h in out
    assert nn.pin_entries(pin) == [(nc, str(client)), (npd, str(poold))]
    assert nn.check_pool_client()["state"] == "match"


def test_repin_confirm_sha_must_name_every_changed_file(pinned_both):
    client, poold, pin = pinned_both
    poold.write_bytes(b"# new poold\n")
    before = pin.read_text()
    assert nn.repin(ROOT, CLIENT_SHA, commit=False) == 2 and pin.read_text() == before
    assert nn.repin(ROOT, nn.file_sha256(poold), commit=False) == 0
    assert nn.pin_entries(pin)[1] == (nn.file_sha256(poold), str(poold))


def test_repin_refuses_when_poold_missing(pinned_both):
    _, poold, pin = pinned_both
    poold.unlink()
    before = pin.read_text()
    assert nn.repin(ROOT, None, ask=lambda q: "yes", commit=False) == 2 and pin.read_text() == before


def test_agent_repin_refused_for_poold(pinned_both, monkeypatch, capsys):
    _, poold, pin = pinned_both
    poold.write_bytes(b"# new poold\n")
    before = pin.read_text()
    monkeypatch.setenv("CLAUDECODE", "1")
    assert nn.main(["--repin", "--confirm-sha", nn.file_sha256(poold), "--no-commit"]) == 2
    assert "refused under agent control" in capsys.readouterr().err and pin.read_text() == before


# ── T-5600: room for ring20's canary; health read before every submission ───────────

class StatePool(FakePool):
    """FakePool whose feed states come from a list (the last repeats); records the health
    state last read before each submission and the peak of our open jobs."""

    def __init__(self, clock, state_dir, states, fail=()):
        super().__init__(clock, state_dir, fail)
        self.states = list(states)
        self.last_state, self.sent_under = None, []
        self.reads_since_submit, self.unread_submits = 0, 0

    def __call__(self, cmd, input=None, timeout=120):
        if cmd[1:3] == ["channel", "subscribe"]:
            self.last_state = self.states[0]
            self.reads_since_submit += 1
            return FakeRun.__call__(self, cmd, input, timeout)
        if "submit-cmd" in cmd:
            self.sent_under.append(self.last_state)
            self.unread_submits += int(self.reads_since_submit == 0)
            self.reads_since_submit = 0
            self.window = cmd[cmd.index("--window") + 1]
        return super().__call__(cmd, input, timeout)


def _state_pool(tmp_path, states, clock):
    pool = StatePool(clock, tmp_path / ".context/scratch/node1-pool-state", states)
    nr = nn.Node1Run(tmp_path, run=pool, sleep=clock.sleep, now=clock.now, log=lambda _m: None)
    nr.pinned = CLIENT_SHA
    return nr, pool


def test_t5600_default_open_cap_is_small_and_respected(tmp_path, monkeypatch):
    monkeypatch.delenv("NODE1_MAX_OPEN", raising=False)
    assert nn.CFG_DEFAULTS["NODE1_MAX_OPEN"] == "3"
    clock = Clock()
    files = [f"tests/unit/f{i}.bats" for i in range(12)]
    nr, pool = _state_pool(tmp_path, ["healthy"], clock)
    outcomes, not_sent, gave_up = nn.submit_and_collect(nr, files, "r", "a" * 64, tmp_path / "j",
                                                        tmp_path / "o", [], NOW + 100_000)
    assert gave_up is None and not_sent == {} and len(outcomes) == 12
    assert 1 <= pool.peak <= 3
    assert pool.window == "3", "pool-client's own window matches our cap"


def test_t5600_feed_is_read_before_every_submission(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_MAX_OPEN", "3")
    clock = Clock()
    files = [f"tests/unit/f{i}.bats" for i in range(6)]
    nr, pool = _state_pool(tmp_path, ["healthy"], clock)
    nn.submit_and_collect(nr, files, "r", "a" * 64, tmp_path / "j", tmp_path / "o", [], NOW + 100_000)
    assert len(pool.sent_under) == 6
    assert pool.unread_submits == 0, "every submission follows its own feed read"


def test_t5600_mid_run_unhealthy_pauses_sending_and_resumes(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_MAX_OPEN", "2")
    monkeypatch.setenv("NODE1_HOLD_POLL_S", "300")
    monkeypatch.setenv("NODE1_HOLD_MAX_S", "10800")
    clock = Clock()
    files = [f"tests/unit/f{i}.bats" for i in range(5)]
    nr, pool = _state_pool(tmp_path, ["healthy", "healthy", "degraded", "degraded", "degraded",
                                      "healthy"], clock)
    holds = []
    outcomes, not_sent, gave_up = nn.submit_and_collect(nr, files, "r", "a" * 64, tmp_path / "j",
                                                        tmp_path / "o", holds, NOW + 100_000)
    assert gave_up is None and not_sent == {} and len(outcomes) == 5
    assert set(pool.sent_under) == {"healthy"}, "nothing is submitted while the feed is not healthy"
    assert len(holds) == 1 and holds[0]["phase"] == "mid-run" and holds[0].get("until")
    assert holds[0]["reason"].startswith("health.state=degraded") and "gave_up" not in holds[0]


def test_t5600_mid_run_give_up_is_reported_incomplete_never_green(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_MAX_OPEN", "2")
    monkeypatch.setenv("NODE1_HOLD_POLL_S", "300")
    monkeypatch.setenv("NODE1_HOLD_MAX_S", "900")
    clock = Clock()
    files = [f"tests/unit/f{i}.bats" for i in range(6)]
    nr, pool = _state_pool(tmp_path, ["healthy", "healthy", "canary"], clock)
    holds = []
    outcomes, not_sent, gave_up = nn.submit_and_collect(nr, files, "r", "a" * 64, tmp_path / "j",
                                                        tmp_path / "o", holds, NOW + 100_000)
    assert gave_up and "health.state=canary" in gave_up
    assert len(pool.submitted) == 2 and set(not_sent) == set(files[2:])
    assert {o["status"] for o in outcomes.values()} == {"passed"}, "open jobs are still collected"
    assert holds[-1]["phase"] == "mid-run" and "gave_up" in holds[-1]
    r = nn.build_report(run_id="r", commit="c", bundle_sha="s", discovered=6, excluded=[], exclusions=[],
                        to_send=files, outcomes=outcomes, not_sent=not_sent, holds=holds,
                        started="s", finished="f", gave_up=gave_up)
    assert r["status"] == "incomplete" and nn.exit_code(r, False) == 3
    assert r["health_holds"][-1]["gave_up"]


def test_t5600_carry_over_puts_last_runs_unsent_files_first():
    files = ["tests/unit/a.bats", "tests/unit/b.bats", "tests/unit/c.py", "tests/unit/d.bats"]
    assert nn.carry_over_first(files, ["tests/unit/d.bats", "tests/unit/c.py", "tests/unit/gone.bats"]) == \
        ["tests/unit/c.py", "tests/unit/d.bats", "tests/unit/a.bats", "tests/unit/b.bats"]
    assert nn.carry_over_first(files, []) == files


def test_t5600_previous_not_sent_reads_latest_and_fails_safe(tmp_path):
    p = tmp_path / "LATEST.yaml"
    assert nn.previous_not_sent(p) == []
    p.write_text("not_sent:\n- file: tests/unit/b.bats\n  reason: cap\n")
    assert nn.previous_not_sent(p) == ["tests/unit/b.bats"]
    p.write_text(": : not yaml [\n")
    assert nn.previous_not_sent(p) == []


def test_t5600_dry_run_lists_carried_files_first(tmp_path, monkeypatch, capsys):
    ex = _main_env(tmp_path, monkeypatch)
    rep = tmp_path / ".context/audits/unit-suite/node1"
    rep.mkdir(parents=True)
    (rep / "LATEST.yaml").write_text("not_sent:\n- file: tests/unit/b.bats\n  reason: wall-clock cap\n")
    assert nn.main(["--dry-run", "--exclude-file", str(ex)]) == 0
    out = capsys.readouterr().out
    sends = [ln.split()[-1] for ln in out.splitlines() if "would send" in ln]
    assert sends == ["tests/unit/b.bats", "tests/unit/a.bats"]
    assert "1 file(s) left unsent by the last run go first" in out
    assert not _main_env.pool.submitted
