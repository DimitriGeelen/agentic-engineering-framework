"""T-5401: the node1 nightly sends several test files per pool job (ring20 T-2946 contract:
entries aef2.bats / aef2.pytest, 1-40 paths per target.txt, per-file result lines in unit.log).

Hermetic like test_t5392_node1_nightly.py, whose fakes (clock, pool, pin) this file reuses:
no network, no termlink, no pool-client, no real submission.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("t5392_fakes", ROOT / "tests/unit/test_t5392_node1_nightly.py")
assert _spec and _spec.loader
fk = importlib.util.module_from_spec(_spec)
sys.modules["t5392_fakes"] = fk
_spec.loader.exec_module(fk)
nn = fk.nn
NOW = fk.NOW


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
              "NODE1_BATCH_TARGET_S", "NODE1_JOB_OVERHEAD_S", "NODE1_BATCH_FALLBACK"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(nn, "_agent_ancestry", lambda: False)


def bats(n, start=0):
    return [f"tests/unit/f{i:03d}.bats" for i in range(start, start + n)]


def pys(n):
    return [f"tests/unit/test_p{i:03d}.py" for i in range(n)]


class RecPool(fk.StatePool):
    """StatePool that keeps every command it was given (FakeRun records feed reads only)."""

    def __call__(self, cmd, input=None, timeout=120):
        self.__dict__.setdefault("cmds", []).append(list(cmd))
        return super().__call__(cmd, input, timeout)


def _pool(tmp_path, clock, states=("healthy",), fail=()):
    pool = RecPool(clock, tmp_path / ".context/scratch/node1-pool-state", list(states), fail=fail)
    nr = nn.Node1Run(tmp_path, run=pool, sleep=clock.sleep, now=clock.now, log=lambda _m: None)
    nr.pinned = fk.CLIENT_SHA
    return nr, pool


def _submits(pool):
    """[(entry, env, [paths])] for every submit-cmd the stub pool saw."""
    out = []
    for c in getattr(pool, "cmds", []):
        if "submit-cmd" in c:
            jd = Path(c[c.index("submit-cmd") + 1])
            out.append((c[c.index("--entry") + 1], c[c.index("--env") + 1],
                        (jd / "target.txt").read_text().splitlines()))
    return out


# ── batching and kind split ─────────────────────────────────────────────────────────

def test_batches_split_by_kind_and_keep_order():
    files = bats(3) + pys(2) + bats(2, 3)
    plan = nn.plan_batches(files, {}, target_s=1500, overhead_s=100, max_files=40, fallback=10)
    assert plan == [("bats", bats(5)), ("pytest", pys(2))]
    assert all(nn.kind_of(f) == k for k, fl in plan for f in fl)


def test_carried_files_stay_in_the_first_jobs():
    carried = ["tests/unit/test_late.py", "tests/unit/z.bats"]
    files = nn.carry_over_first(bats(30) + pys(30) + carried, carried)
    plan = nn.plan_batches(files, {}, fallback=10)
    assert "tests/unit/test_late.py" in plan[0][1] + plan[1][1]
    assert "tests/unit/z.bats" in plan[0][1] + plan[1][1]


def test_no_history_uses_the_conservative_fallback_count():
    plan = nn.plan_batches(bats(35), {}, fallback=10)
    assert [len(fl) for _k, fl in plan] == [10, 10, 10, 5]


def test_durations_size_batches_to_the_target():
    files = bats(60)
    dur = {f: 30.0 for f in files}                      # 1500-120 = 1380 s budget → 46 → capped 40
    assert [len(fl) for _k, fl in nn.plan_batches(files, dur)] == [40, 20]
    dur = {f: 200.0 for f in files}                     # 1380 / 200 → 6 per job
    plan = nn.plan_batches(files, dur)
    assert {len(fl) for _k, fl in plan[:-1]} == {6}
    assert all(sum(dur[f] for f in fl) <= 1380 for _k, fl in plan)
    slow = {files[0]: 5000.0}                           # over the budget: alone
    assert nn.plan_batches(files[:3], slow, fallback=10)[0] == ("bats", [files[0]])


def test_never_more_than_forty_even_if_configured_higher(monkeypatch):
    monkeypatch.setenv("NODE1_BATCH_MAX", "500")
    plan = nn.plan_batches(bats(100), {f: 1.0 for f in bats(100)})
    assert max(len(fl) for _k, fl in plan) == 40


# ── contract validation refuses locally ─────────────────────────────────────────────

@pytest.mark.parametrize("path,why", [
    ("tests/unit/a/../etc.bats", ".."),
    ("tests/unit/../etc.bats", "does not match"),
    ("tests/unit/-x.bats", "does not match"),
    ("tests/integration/a.bats", "does not match"),
    ("tests/unit/a b.bats", "does not match"),
    ("tests/unit/README.md", "neither"),
    ("tests/unit/gone.bats", "not in the bundle"),
])
def test_contract_problem_names_each_refusal(path, why):
    assert why in (nn.contract_problem(path, None, {"tests/unit/a.bats"}) or "")


def test_batch_problems_duplicates_kind_and_size():
    b = {"tests/unit/a.bats", "tests/unit/test_x.py"}
    assert nn.batch_problems(["tests/unit/a.bats"], "bats", b) == []
    assert any("duplicate" in p for p in nn.batch_problems(["tests/unit/a.bats"] * 2, "bats", b))
    assert any("the job is bats" in p for p in nn.batch_problems(["tests/unit/test_x.py"], "bats", b))
    many = bats(41)
    assert any("more than 40" in p for p in nn.batch_problems(many, "bats", set(many)))


def test_prepare_refuses_bad_paths_and_never_sends_them(tmp_path):
    good = bats(3)
    batches, refused = nn.prepare_batches(good + ["tests/unit/untracked.bats"], good, {})
    assert set(refused) == {"tests/unit/untracked.bats"} and "not in the bundle" in refused["tests/unit/untracked.bats"]
    assert batches == [("bats", good)]


def test_submit_loop_refuses_a_bad_batch_locally_and_sends_the_rest(tmp_path):
    clock = fk.Clock()
    nr, pool = _pool(tmp_path, clock)
    bad = ("bats", ["tests/unit/a.bats", "tests/unit/a.bats"])
    good = ("bats", bats(3))
    outcomes, not_sent, gave_up = nn.submit_and_collect(
        nr, [bad, good], "r", "a" * 64, tmp_path / "j", tmp_path / "o", [], NOW + 100_000,
        bundle_files=set(bats(3)) | {"tests/unit/a.bats"})
    assert [p for _e, _v, p in _submits(pool)] == [bats(3)], "the refused target.txt was never sent"
    assert "duplicate" in not_sent["tests/unit/a.bats"]
    assert {outcomes[f]["status"] for f in bats(3)} == {"passed"}


# ── per-file parsing of unit.log ────────────────────────────────────────────────────

def test_parse_batch_log_one_verdict_per_file():
    files = bats(4)
    log, _ec = fk.batch_log(files, fail={files[1]}, not_run={files[3]})
    per, why = nn.parse_batch_log(log, files)
    assert why == ""
    assert {f: o["status"] for f, o in per.items()} == {
        files[0]: "passed", files[1]: "failed", files[2]: "passed", files[3]: "not-run"}
    assert per[files[0]]["seconds"] == 7.0


def test_parse_batch_log_rc124_is_timeout():
    files = bats(2)
    log = "\n".join([f"aef-run-unit: file 1/2 {files[0]}", f"aef-run-unit: result {files[0]} rc=124 s=900",
                     f"aef-run-unit: file 2/2 {files[1]}", "ok 1 x", f"aef-run-unit: result {files[1]} rc=0 s=3",
                     "aef-run-unit: summary files=2 pass=1 fail=1 not-run=0", "aef-run-unit: exit 124"]) + "\n"
    per, _ = nn.parse_batch_log(log, files)
    assert per[files[0]]["status"] == "timeout" and per[files[1]]["status"] == "passed"


@pytest.mark.parametrize("cut", ["summary", "exit", "last-result"])
def test_truncated_or_inconsistent_log_is_unparseable(cut):
    files = bats(3)
    log, _ = fk.batch_log(files)
    lines = log.splitlines()
    if cut == "summary":
        lines = [ln for ln in lines if "summary" not in ln]
    elif cut == "exit":
        lines = [ln for ln in lines if "aef-run-unit: exit" not in ln]
    else:
        lines = lines[:lines.index(f"aef-run-unit: result {files[2]} rc=0 s=7")]
    per, why = nn.parse_batch_log("\n".join(lines) + "\n", files)
    assert per is None and why


def test_summary_or_exit_disagreeing_with_results_is_unparseable():
    files = bats(2)
    log, _ = fk.batch_log(files)
    assert nn.parse_batch_log(log.replace("pass=2", "pass=1"), files)[0] is None
    assert nn.parse_batch_log(log.replace("aef-run-unit: exit 0", "aef-run-unit: exit 1"), files)[0] is None
    assert nn.parse_batch_log(log.replace(files[1], "tests/unit/other.bats"), files)[0] is None


class LogPool(RecPool):
    """StatePool whose batch logs are replaced by a function of the job's paths."""

    def __init__(self, clock, state_dir, make_log):
        super().__init__(clock, state_dir, ["healthy"])
        self.make_log = make_log

    def __call__(self, cmd, input=None, timeout=120):
        r = super().__call__(cmd, input, timeout)
        if "wait" in cmd:
            name, out = cmd[cmd.index("wait") + 1], Path(cmd[cmd.index("--dir") + 1])
            jd = [c for c in self.cmds if "submit-cmd" in c and name in c][0]
            paths = (Path(jd[jd.index("submit-cmd") + 1]) / "target.txt").read_text().splitlines()
            (out / name / "unit.log").write_text(self.make_log(paths))
        return r


def _log_pool(tmp_path, make_log):
    clock = fk.Clock()
    pool = LogPool(clock, tmp_path / ".context/scratch/node1-pool-state", make_log)
    nr = nn.Node1Run(tmp_path, run=pool, sleep=clock.sleep, now=clock.now, log=lambda _m: None)
    nr.pinned = fk.CLIENT_SHA
    return nr, pool


def test_not_run_files_are_never_passed_and_are_carried_over(tmp_path):
    files = bats(4)
    nr, _pool_ = _log_pool(tmp_path, lambda p: fk.batch_log(p, not_run={files[2], files[3]})[0])
    outcomes, not_sent, _g = nn.submit_and_collect(nr, [("bats", files)], "r", "a" * 64, tmp_path / "j",
                                                   tmp_path / "o", [], NOW + 100_000, bundle_files=files)
    assert outcomes[files[2]]["status"] == "not-run" and outcomes[files[0]]["status"] == "passed"
    r = nn.build_report(run_id="r", commit="c", bundle_sha="s", discovered=4, excluded=[], exclusions=[],
                        to_send=files, outcomes=outcomes, not_sent=not_sent, holds=[], started="s",
                        finished="f", gave_up=None)
    assert r["counts"]["passed"] == 2 and r["counts"]["not_run"] == 2 and r["counts"]["not_collected"] == 2
    assert r["status"] == "incomplete" and nn.exit_code(r, False) == 3
    latest = tmp_path / "LATEST.yaml"
    latest.write_text(json.dumps(r))
    assert nn.previous_not_sent(latest) == files[2:]
    assert nn.carry_over_first(bats(6), nn.previous_not_sent(latest))[:2] == files[2:]


def test_truncated_batch_log_fails_the_whole_batch_closed(tmp_path):
    files = bats(3)
    nr, _p = _log_pool(tmp_path, lambda p: "\n".join(fk.batch_log(p)[0].splitlines()[:4]) + "\n")
    outcomes, _ns, _g = nn.submit_and_collect(nr, [("bats", files)], "r", "a" * 64, tmp_path / "j",
                                              tmp_path / "o", [], NOW + 100_000, bundle_files=files)
    assert {outcomes[f]["status"] for f in files} == {"not-collected"}
    assert all("batch log unreadable" in outcomes[f]["detail"] for f in files)
    r = nn.build_report(run_id="r", commit="c", bundle_sha="s", discovered=3, excluded=[], exclusions=[],
                        to_send=files, outcomes=outcomes, not_sent={}, holds=[], started="s",
                        finished="f", gave_up=None)
    assert r["counts"]["passed"] == 0 and r["status"] == "incomplete"


def test_failed_file_in_a_batch_is_one_new_failure(tmp_path):
    clock = fk.Clock()
    files = bats(5)
    nr, pool = _pool(tmp_path, clock, fail={files[1]})
    outcomes, not_sent, _g = nn.submit_and_collect(nr, [("bats", files)], "r", "a" * 64, tmp_path / "j",
                                                   tmp_path / "o", [], NOW + 100_000, bundle_files=files)
    assert not not_sent and len(_submits(pool)) == 1
    assert [f for f, o in outcomes.items() if o["status"] == "failed"] == [files[1]]


# ── T-5600 holds still apply to batches ─────────────────────────────────────────────

def test_open_cap_and_feed_read_apply_to_batch_jobs(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_MAX_OPEN", "3")
    clock = fk.Clock()
    nr, pool = _pool(tmp_path, clock)
    files = bats(100)
    plan = nn.plan_batches(files, {}, fallback=10)
    outcomes, not_sent, _g = nn.submit_and_collect(nr, plan, "r", "a" * 64, tmp_path / "j", tmp_path / "o",
                                                   [], NOW + 100_000, bundle_files=files)
    assert len(_submits(pool)) == 10 and not not_sent and len(outcomes) == 100
    assert 1 <= pool.peak <= 3 and pool.window == "3"
    assert pool.unread_submits == 0, "every batch submission follows its own feed read"
    assert all(e == "aef2.bats" and v == "aef-unit-2" for e, v, _p in _submits(pool))


def test_unhealthy_mid_run_pauses_batches_and_give_up_marks_their_files(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_MAX_OPEN", "1")
    monkeypatch.setenv("NODE1_HOLD_MAX_S", "900")
    clock = fk.Clock()
    nr, pool = _pool(tmp_path, clock, states=["healthy", "canary"])
    files = bats(30)
    plan = nn.plan_batches(files, {}, fallback=10)
    holds = []
    outcomes, not_sent, gave_up = nn.submit_and_collect(nr, plan, "r", "a" * 64, tmp_path / "j",
                                                        tmp_path / "o", holds, NOW + 100_000, bundle_files=files)
    assert gave_up and "canary" in gave_up
    assert len(_submits(pool)) == 1 and set(not_sent) == set(files[10:])
    assert holds[-1]["phase"] == "mid-run" and "gave_up" in holds[-1]


# ── fallback switch and durations ───────────────────────────────────────────────────

def test_fallback_switch_sends_one_file_per_job_on_the_single_entries(tmp_path, monkeypatch):
    monkeypatch.setenv("NODE1_BATCH", "0")
    monkeypatch.setenv("NODE1_SINGLE_ENTRY_BATS", "aef.bats")
    monkeypatch.setenv("NODE1_SINGLE_ENV", "aef-unit-1")
    clock = fk.Clock()
    nr, pool = _pool(tmp_path, clock)
    files = bats(4)
    plan = nn.plan_batches(files, {}, batch=nn.cfg("NODE1_BATCH") != "0")
    assert plan == [("bats", [f]) for f in files]
    nn.submit_and_collect(nr, plan, "r", "a" * 64, tmp_path / "j", tmp_path / "o", [], NOW + 100_000,
                          bundle_files=files)
    subs = _submits(pool)
    assert [p for _e, _v, p in subs] == [[f] for f in files]
    assert {(e, v) for e, v, _p in subs} == {("aef.bats", "aef-unit-1")}


def test_durations_recorded_and_seeded_from_last_single_file_run(tmp_path):
    rep = tmp_path / "rep"
    scratch = tmp_path / "scratch"
    job = scratch / "202612060233" / "jobs" / "aef-n1-x"
    res = scratch / "202612060233" / "results" / "aef-n1-x"
    job.mkdir(parents=True)
    res.mkdir(parents=True)
    (job / "target.txt").write_text("tests/unit/a.bats\n")
    (res / "pool-result.json").write_text(json.dumps({"node_times": {"run_s": 51}}))
    assert nn.load_durations(rep, scratch) == {"tests/unit/a.bats": 51.0}
    nn.save_durations(rep, {"tests/unit/a.bats": 51.0},
                      {"tests/unit/a.bats": {"status": "passed", "seconds": 12.0},
                       "tests/unit/b.bats": {"status": "not-run", "seconds": None}})
    assert nn.load_durations(rep, scratch) == {"tests/unit/a.bats": 12.0}


def test_main_dry_run_shows_batches_and_contacts_nothing(tmp_path, monkeypatch, capsys):
    d = tmp_path / "tests/unit"
    d.mkdir(parents=True)
    for n in ("a.bats", "b.bats", "test_c.py"):
        (d / n).write_text("def test_x():\n    pass\n" if n.endswith(".py") else "")
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))
    calls = []
    base = nn.Node1Run
    monkeypatch.setattr(nn, "Node1Run", lambda root: type("NR", (base,), {
        "bundle_files": lambda self, c: ["tests/unit/a.bats", "tests/unit/b.bats", "tests/unit/test_c.py"]})(
        root, run=lambda *a, **k: calls.append(a) or None, log=lambda _m: None))
    ex = tmp_path / "ex.txt"
    ex.write_text("")
    assert nn.main(["--dry-run", "--exclude-file", str(ex)]) == 0
    out = capsys.readouterr().out
    assert "aef2.bats aef-unit-2  2 file(s)" in out and "aef2.pytest aef-unit-2  1 file(s)" in out
    assert "2 job(s) for 3 file(s)" in out and "nothing contacted" in out
    assert calls == [], "a dry run runs nothing through the runner"
