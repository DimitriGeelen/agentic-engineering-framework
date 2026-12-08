"""T-5633: jobs of an earlier node1 nightly still open in pool-client's state.

2026-12-08: three jobs of the 12-07 run were delayed ~22 h by ring20's relay (not lost). They
filled pool-client's window (NODE1_MAX_OPEN=3), every submit was refused (exit 3) and the run
retried silently for hours. Ring20's rule: collect such jobs again, never withdraw them.

Hermetic like test_t5401_node1_batches.py (reuses test_t5392's fakes): no network, no termlink,
no pool-client, no real submission.
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("t5392_fakes_t5633", ROOT / "tests/unit/test_t5392_node1_nightly.py")
assert _spec and _spec.loader
fk = importlib.util.module_from_spec(_spec)
sys.modules["t5392_fakes_t5633"] = fk
_spec.loader.exec_module(fk)
nn = fk.nn
NOW = fk.NOW
OLD_RUN = "202612070233"


@pytest.fixture(autouse=True)
def pinned(tmp_path, monkeypatch):
    d = tmp_path / "_pin"
    d.mkdir()
    client = d / "pool-client.py"
    client.write_bytes(fk.CLIENT_BODY)
    pin = d / "pool-client.sha256"
    pin.write_text(f"{fk.CLIENT_SHA}  {client}\n")
    monkeypatch.setenv("POOL_CLIENT", str(client))
    monkeypatch.setenv("NODE1_POOL_CLIENT_PIN", str(pin))
    for k in ("CLAUDECODE", "AI_AGENT", "CLAUDE_CODE_ENTRYPOINT", "NODE1_BATCH", "NODE1_BATCH_MAX",
              "NODE1_BATCH_TARGET_S", "NODE1_JOB_OVERHEAD_S", "NODE1_BATCH_FALLBACK",
              "NODE1_WINDOW_FULL_MIN", "NODE1_EARLIER_WAIT_S", "NODE1_MAX_WALL_S"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("NODE1_MAX_OPEN", "3")
    monkeypatch.setattr(nn, "_agent_ancestry", lambda: False)


class EarlierPool(fk.StatePool):
    """StatePool plus earlier-run jobs: each has a clock time its result reaches pool:out
    (None = never). `status` prints {"open": [...]} as pool-client does; submit-cmd is refused
    with exit 3 when the client's own open count is at the window, as pool-client does; every
    command is recorded so a withdraw would be seen."""

    def __init__(self, clock, state_dir, earlier, fail_late=(), refuse_until=None):
        super().__init__(clock, state_dir, ["healthy"])
        self.earlier = dict(earlier)            # name → (arrival time or None, files)
        self.fail_late = set(fail_late)
        self.refuse_until = refuse_until
        self.cmds, self.refused, self.peak_total = [], 0, 0

    def _arrive(self):
        res = self.state_dir / "results"
        res.mkdir(parents=True, exist_ok=True)
        for name, (t, _f) in self.earlier.items():
            if t is not None and t <= self.clock.t:
                (res / f"{name}.json").write_text("{}")

    def _open(self):
        res = self.state_dir / "results"
        mine = [n for n in self.inflight if len(self.inflight[n]) < 3]
        return [n for n in self.earlier if not (res / f"{n}.json").exists()] + mine

    def __call__(self, cmd, input=None, timeout=120):
        self.cmds.append(list(cmd))
        if cmd[1:3] == ["channel", "subscribe"]:
            return super().__call__(cmd, input, timeout)
        args = cmd[cmd.index("--window") + 2:]
        self._arrive()
        if args[0] == "status":
            super().__call__(cmd, input, timeout)
            return subprocess.CompletedProcess(cmd, 0, json.dumps({"open": self._open(), "window": 3}) + "\n", "")
        if args[0] == "wait" and args[1] in self.earlier:
            name, out = args[1], Path(args[args.index("--dir") + 1])
            if not (self.state_dir / "results" / f"{name}.json").exists():
                self.clock.t += float(args[args.index("--timeout") + 1])
                self._arrive()
                if not (self.state_dir / "results" / f"{name}.json").exists():
                    return subprocess.CompletedProcess(cmd, 1, "", f"{name}: no result")
            files = self.earlier[name][1]
            log, ec = fk.batch_log(files, fail=self.fail_late)
            (out / name).mkdir(parents=True, exist_ok=True)
            (out / name / "unit.log").write_text(log)
            (out / name / "exit_code").write_text(f"{ec}\n")
            (out / name / "pool-result.json").write_text('{"outcome": "done"}')
            return subprocess.CompletedProcess(cmd, 0, "", "")
        if args[0] == "submit-cmd":
            refusing = self.refuse_until is not None and self.clock.t < self.refuse_until
            if refusing or len(self._open()) >= int(cmd[cmd.index("--window") + 1]):
                self.refused += 1
                return subprocess.CompletedProcess(cmd, 3, "", "window full")
            r = super().__call__(cmd, input, timeout)
            self.peak_total = max(self.peak_total, len(self._open()))
            return r
        return super().__call__(cmd, input, timeout)


OLD_FILES = {
    f"aef-n1-{OLD_RUN}-lib-release-bats": ["tests/unit/lib_release.bats"],
    f"aef-n1-{OLD_RUN}-lib-review-bats": ["tests/unit/lib_review.bats"],
    f"aef-n1-{OLD_RUN}-b0007-bats": ["tests/unit/lib_runtime.bats", "tests/unit/lib_x.bats"],
}


def _old_run(tmp_path, latest=True):
    """The 12-07 run on disk: its job folders and its report with those files not_collected."""
    for name, files in OLD_FILES.items():
        jd = tmp_path / ".context/scratch/node1-nightly" / OLD_RUN / "jobs" / name
        jd.mkdir(parents=True)
        (jd / "target.txt").write_text(nn.target_text(files))
    allf = [f for fl in OLD_FILES.values() for f in fl]
    outcomes = {f: {"status": "not-collected", "detail": "no result before the run's wall-clock cap",
                    "name": n} for n, fl in OLD_FILES.items() for f in fl}
    outcomes["tests/unit/ok.bats"] = {"status": "passed"}
    r = nn.build_report(run_id=OLD_RUN, commit="c", bundle_sha="s", discovered=5, excluded=[], exclusions=[],
                        to_send=allf + ["tests/unit/ok.bats"], outcomes=outcomes, not_sent={}, holds=[],
                        started=nn.iso(NOW - 86400), finished="f", gave_up=None)
    rd = tmp_path / ".context/audits/unit-suite/node1"
    rd.mkdir(parents=True)
    (rd / "2026-12-07.yaml").write_text(nn.to_yaml(r))
    if latest:
        (rd / "LATEST.yaml").write_text(nn.to_yaml(r))
    return rd


def _nr(tmp_path, arrivals, **kw):
    clock = fk.Clock()
    earlier = {n: (arrivals.get(n, None), fl) for n, fl in OLD_FILES.items()}
    pool = EarlierPool(clock, tmp_path / ".context/scratch/node1-pool-state", earlier, **kw)
    nr = nn.Node1Run(tmp_path, run=pool, sleep=clock.sleep, now=clock.now, log=lambda _m: None)
    nr.pinned = fk.CLIENT_SHA
    return nr, pool, clock


def _load(p):
    import yaml
    return yaml.safe_load(p.read_text())


def bats(n):
    return [f"tests/unit/f{i:03d}.bats" for i in range(n)]


# ── listing and recording ───────────────────────────────────────────────────────────

def test_earlier_open_lists_other_runs_jobs_with_their_files(tmp_path):
    _old_run(tmp_path)
    nr, _p, _c = _nr(tmp_path, {})
    e = nr.earlier_open("202612080233")
    assert set(e) == set(OLD_FILES)
    assert e[f"aef-n1-{OLD_RUN}-b0007-bats"]["files"] == OLD_FILES[f"aef-n1-{OLD_RUN}-b0007-bats"]
    assert all(v["run"] == OLD_RUN for v in e.values())
    assert nr.earlier_open(OLD_RUN) == {}, "a run's own jobs are not 'earlier'"


def test_open_jobs_falls_back_to_the_state_folder(tmp_path):
    st = tmp_path / "state"
    (st / "results").mkdir(parents=True)
    (st / "submitted.jsonl").write_text("".join(json.dumps({"name": n}) + "\n" for n in ("a", "b", "c")))
    (st / "results" / "b.json").write_text("{}")
    assert nn.open_jobs_local(st) == ["a", "c"]


def test_late_result_moves_files_out_of_not_collected_in_dated_and_latest(tmp_path):
    rd = _old_run(tmp_path)
    nr, _p, _c = _nr(tmp_path, {})
    name = f"aef-n1-{OLD_RUN}-b0007-bats"
    outs = {"tests/unit/lib_runtime.bats": {"status": "passed", "detail": ""},
            "tests/unit/lib_x.bats": {"status": "failed", "detail": "rc 1"}}
    changed = nr.record_late(OLD_RUN, name, outs, ["tests/unit/lib_x.bats"], "202612080233")
    assert sorted(changed) == ["2026-12-07.yaml", "LATEST.yaml"]
    for p in (rd / "2026-12-07.yaml", rd / "LATEST.yaml"):
        r = _load(p)
        assert {e["file"] for e in r["not_collected"]} == {"tests/unit/lib_release.bats", "tests/unit/lib_review.bats"}
        assert r["counts"]["not_collected"] == 2 and r["counts"]["passed"] == 2 and r["counts"]["failed"] == 1
        assert r["counts"]["new_failures"] == 0, "lib_x is on the exclusion list: known, not NEW"
        assert [x["file"] for x in r["late_results"]] == list(outs) and r["status"] == "incomplete"
    # previous_not_sent (carry-over) no longer names the files that now have a verdict
    assert set(nn.previous_not_sent(rd / "LATEST.yaml")) == {"tests/unit/lib_release.bats",
                                                              "tests/unit/lib_review.bats"}


def test_all_late_results_make_the_earlier_run_complete_and_unreadable_stays_not_collected():
    doc = nn.build_report(run_id="r", commit="c", bundle_sha="s", discovered=2, excluded=[], exclusions=[],
                          to_send=["tests/unit/a.bats", "tests/unit/b.bats"],
                          outcomes={"tests/unit/a.bats": {"status": "not-collected", "name": "j", "detail": "x"},
                                    "tests/unit/b.bats": {"status": "not-collected", "name": "j", "detail": "x"}},
                          not_sent={}, holds=[], started="s", finished="f", gave_up=None)
    nn.apply_late_result(doc, "j", {"tests/unit/a.bats": {"status": "not-collected", "detail": "log cut"}},
                         [], "t", "r2")
    assert doc["status"] == "incomplete" and "late result unreadable" in doc["not_collected"][0]["reason"]
    nn.apply_late_result(doc, "j", {"tests/unit/a.bats": {"status": "passed"},
                                    "tests/unit/b.bats": {"status": "timeout", "detail": "cap"}}, [], "t", "r2")
    assert doc["status"] == "complete" and doc["counts"]["not_collected"] == 0
    assert doc["counts"]["timeout"] == 1 and doc["counts"]["new_failures"] == 1
    assert doc["failures"][-1]["late"] is True


# ── the submit loop ─────────────────────────────────────────────────────────────────

def test_earlier_jobs_count_against_the_window_and_free_it_when_they_arrive(tmp_path):
    _old_run(tmp_path)
    nr, pool, clock = _nr(tmp_path, {n: NOW + 600 for n in OLD_FILES})
    earlier = nr.earlier_open("r")
    late = []
    files = bats(6)
    outcomes, not_sent, gave_up = nn.submit_and_collect(
        nr, files, "r", "a" * 64, tmp_path / "j", tmp_path / "o", [], NOW + 100_000,
        earlier=earlier, on_late=lambda n, i, o: late.append((n, o)))
    assert gave_up is None and not_sent == {} and len(outcomes) == 6
    assert pool.refused == 0, "no submit is sent into a window the earlier jobs fill"
    assert pool.peak_total <= 3
    first_submit = next(i for i, c in enumerate(pool.cmds) if "submit-cmd" in c)
    assert clock.t >= NOW + 600 and first_submit > 0
    assert {n for n, _o in late} == set(OLD_FILES) and earlier == {}
    assert all(o for _n, o in late), "each late job carries its per-file verdicts"


def test_window_full_of_earlier_jobs_is_reported_with_names_not_silent(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_WINDOW_FULL_MIN", "10")
    _old_run(tmp_path)
    nr, pool, _clock = _nr(tmp_path, {})          # never arrive
    earlier = nr.earlier_open("r")
    holds = []
    files = bats(4)
    _o, not_sent, gave_up = nn.submit_and_collect(nr, files, "r", "a" * 64, tmp_path / "j", tmp_path / "o",
                                                  [], NOW + 3600, earlier=earlier, window_holds=holds)
    assert not any("submit-cmd" in c for c in pool.cmds)
    assert len(holds) == 1 and holds[0]["phase"] == "window-full" and "gave_up" in holds[0]
    assert set(holds[0]["earlier_jobs"]) == set(OLD_FILES)
    assert "window full" in holds[0]["reason"] and OLD_RUN in holds[0]["reason"]
    assert gave_up and "window full" in gave_up
    assert set(not_sent) == set(files) and all("window full" in w for w in not_sent.values())


def test_short_window_full_is_not_reported_and_hold_closes_when_room(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_WINDOW_FULL_MIN", "5")
    _old_run(tmp_path)
    nr, _pool, _c = _nr(tmp_path, {n: NOW + 120 for n in OLD_FILES})
    holds = []
    nn.submit_and_collect(nr, bats(2), "r", "a" * 64, tmp_path / "j", tmp_path / "o", [], NOW + 100_000,
                          earlier=nr.earlier_open("r"), window_holds=holds)
    assert holds == []
    monkeypatch.setenv("NODE1_WINDOW_FULL_MIN", "1")
    tmp2 = tmp_path / "second"
    tmp2.mkdir()
    _old_run(tmp2)
    nr, _pool, _c = _nr(tmp2, {n: NOW + 900 for n in OLD_FILES})
    nn.submit_and_collect(nr, bats(2), "r", "a" * 64, tmp2 / "j", tmp2 / "o", [], NOW + 100_000,
                          earlier=nr.earlier_open("r"), window_holds=holds)
    assert len(holds) == 1 and holds[0].get("until") and "gave_up" not in holds[0]


def test_client_refusing_submits_exit_3_is_reported_after_the_configured_minutes(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_WINDOW_FULL_MIN", "2")
    clock = fk.Clock()
    pool = EarlierPool(clock, tmp_path / "state", {}, refuse_until=NOW + 600)
    nr = nn.Node1Run(tmp_path, run=pool, sleep=clock.sleep, now=clock.now, log=lambda _m: None)
    nr.pinned = fk.CLIENT_SHA
    holds = []
    outcomes, not_sent, gave_up = nn.submit_and_collect(nr, bats(3), "r", "a" * 64, tmp_path / "j",
                                                        tmp_path / "o", [], NOW + 100_000, window_holds=holds)
    assert gave_up is None and not_sent == {} and len(outcomes) == 3
    assert pool.refused >= 1 and len(holds) == 1 and "exit 3" in holds[0]["reason"] and holds[0].get("until")


# ── a whole run through main() ──────────────────────────────────────────────────────

def _main_env(tmp_path, monkeypatch, arrivals):
    d = tmp_path / "tests/unit"
    d.mkdir(parents=True)
    for n in ("a.bats", "b.bats"):
        (d / n).write_text("")
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    rd = _old_run(tmp_path)
    clock = fk.Clock()
    earlier = {n: (arrivals.get(n), fl) for n, fl in OLD_FILES.items()}
    pool = EarlierPool(clock, tmp_path / ".context/scratch/node1-pool-state", earlier)
    monkeypatch.setattr(nn, "Node1Run", lambda root: fk.MainRun(root, run=pool, sleep=clock.sleep,
                                                                now=clock.now, log=lambda _m: None))
    monkeypatch.setattr(nn, "git_head", lambda root: "c" * 40)
    ex = tmp_path / "ex.txt"
    ex.write_text("")
    return ex, rd, pool


@pytest.mark.parametrize("arrive", [-60, 10], ids=["already-drained-not-open", "arrives-in-short-wait"])
def test_main_collects_earlier_jobs_at_start_and_records_them(tmp_path, monkeypatch, capsys, arrive):
    ex, rd, pool = _main_env(tmp_path, monkeypatch, {n: NOW + arrive for n in OLD_FILES})
    assert nn.main(["--exclude-file", str(ex)]) == 0
    old = _load(rd / "2026-12-07.yaml")
    assert old["status"] == "complete" and old["counts"]["not_collected"] == 0
    assert old["counts"]["passed"] == 5 and len(old["late_results"]) == 4
    new = _load(rd / "LATEST.yaml")
    assert len(new["earlier_jobs"]["collected"]) == 3 and new["earlier_jobs"]["still_open"] == []
    assert new["window_holds"] == [] and new["status"] == "complete"
    out = capsys.readouterr().out
    assert "collected now: 3" in out
    assert not any("withdraw" in c for c in pool.cmds), "never withdraw (ring20)"


def test_main_window_full_all_night_prints_the_reason_and_is_incomplete(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("NODE1_WINDOW_FULL_MIN", "30")
    monkeypatch.setenv("NODE1_MAX_WALL_S", "7200")
    ex, rd, pool = _main_env(tmp_path, monkeypatch, {})
    assert nn.main(["--exclude-file", str(ex)]) == 3
    new = _load(rd / "LATEST.yaml")
    assert new["status"] == "incomplete" and len(new["window_holds"]) == 1
    assert set(new["earlier_jobs"]["still_open"]) == set(OLD_FILES)
    assert all("window full" in x["reason"] for x in new["not_sent"])
    assert "window full" in (new["gave_up"] or "")
    out = capsys.readouterr().out
    assert "WINDOW FULL since" in out and OLD_RUN in out
    assert not any("withdraw" in c for c in pool.cmds)
    assert not any("submit-cmd" in c for c in pool.cmds)


def test_dry_run_contacts_nothing_even_with_earlier_jobs(tmp_path, monkeypatch):
    d = tmp_path / "tests/unit"
    d.mkdir(parents=True)
    (d / "a.bats").write_text("")
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    _old_run(tmp_path)

    def boom(*a, **k):
        raise AssertionError(f"dry run contacted something: {a}")

    class NR(nn.Node1Run):
        def __init__(self, root):
            super().__init__(root, run=boom)
    monkeypatch.setattr(nn, "Node1Run", NR)
    monkeypatch.setattr(nn, "default_runner", lambda cmd, **k: subprocess.CompletedProcess(cmd, 1, "", "no git"))
    ex = tmp_path / "ex.txt"
    ex.write_text("")
    assert nn.main(["--dry-run", "--exclude-file", str(ex)]) == 0
