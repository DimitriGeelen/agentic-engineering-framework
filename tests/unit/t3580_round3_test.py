#!/usr/bin/env python3
"""T-3580 round 3 — the LEDGER enforces, not the judge CLI.

Answers docs/reports/T-3580-round2-review-openai.md (RED: 3 high, 4 medium, 1 low). Every
negative control goes through the ledger's shared validator (`satisfying_verdict` via `apply`,
`render_verdicts`, `audit`) or through the REAL dispatch runtime (run.sh extracted from
agents/termlink/termlink.sh and executed in bash). Fixture repos and fake dispatchers only: no
real task is judged and no `.context/reviews/` is created in this repo.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

_HERE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import verdict_ledger as vl  # noqa: E402
from lib.reviewer import judge_cli  # noqa: E402
import _review_runtime as rt
from _visual_evidence import add_checklist  # noqa: E402  (T-4214)  # noqa: E402
from _review_runtime import hermetic_review_env  # noqa: E402,F401  (T-4205: autouse)
from t3580_judge_cli_test import (  # noqa: E402,F401
    ALL_KINDS, NOCAP, _all_kinds, TASTE, TID, FakeWorker, _git, _ident, _judge, _mk_task, _produce, repo,
)
from t3580_round2_test import (  # noqa: E402
    _commit_as, _crit, _ctx, _dispatch, _task_file,
)

TERMLINK = _HERE / "agents" / "termlink" / "termlink.sh"


def _head(root):
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True,
                          text=True).stdout.strip()


def _why(root, ac=1):
    return vl.satisfying_verdict(_ctx(root), _crit(root, ac))[1]


def _record(root, did, outcome="green", ac=1, **kw):
    rep = root / f".context/reviews/evidence/{TID}/AC{ac}-{did}.md"
    rep.parent.mkdir(parents=True, exist_ok=True)
    rep.write_text(f"checked {did}\n")
    if outcome != "green":
        kw.setdefault("guidance", "needs work")
    kw.setdefault("rung", "rung-1-same-vendor-independent")
    return vl.record(TID, ac, outcome, reviewer=f"reviewer-{did}:claude", dispatch_id=did,
                     digest=vl.criterion_digest(_crit(root, ac)),
                     evidence=[str(rep.relative_to(root))], root=root, **kw)


@pytest.fixture()
def prod(repo):
    _mk_task(repo, TASTE)
    (repo / "notes.md").write_text("notes v1\n")
    _produce(repo)
    return repo


# ── 1. HIGH: the completion is the RUNTIME's, never `record`'s ──────────────────────────────

class TestRuntimeCompletion:
    def test_control_worker_records_commits_exits_runtime_signs_ticks(self, prod):
        _dispatch(prod, "rv-1")
        _record(prod, "rv-1")
        _commit_as(prod, "reviewer-rv-1")
        comp = rt.finish(prod, "rv-1")
        assert comp["source"] == "runtime" and comp["session"] == "rv-1" and comp["exit_code"] == 0
        assert comp["result_sha256"] and len(comp["verdicts"]) == 1
        assert [t["ac"] for t in vl.apply(TID, prod)["ticked"]] == [1]
        assert vl.audit(prod)[0] == 0

    def test_record_cannot_manufacture_a_completion(self, prod):
        """`record` writes no completion and holds no way to sign one."""
        _dispatch(prod, "rv-1")
        _record(prod, "rv-1")
        _commit_as(prod, "reviewer-rv-1")
        assert not (prod / vl.COMPLETIONS).exists()
        assert not hasattr(vl, "make_completion")
        src = (_HERE / "lib" / "verdict_ledger.py").read_text()
        body = src[src.index("def record("):src.index("def _route_to_operator(")]
        assert "COMPLETIONS" not in body and "complete(" not in body and "_sign_row" not in body
        assert _why(prod).startswith("unknown: the latest verdict") and "no-completion" in _why(prod)

    def test_complete_refuses_inside_the_workers_own_environment(self, prod, monkeypatch):
        _dispatch(prod, "rv-1")
        _record(prod, "rv-1")
        w = rt.wdir_for(prod, "rv-1")
        (w / "exit_code").write_text("0\n")
        secret = rt.take_secret(prod, "rv-1")
        monkeypatch.setattr(vl, "_runtime_fault", lambda *a, **k: "")   # round 6: runtime double
        monkeypatch.setenv(vl._WORKER_ENV, "rv-1")
        with pytest.raises(vl.VerdictRefused, match="never from inside the worker"):
            vl.complete("rv-1", wdir=str(w), exit_code=0, secret=secret, root=prod)
        monkeypatch.delenv(vl._WORKER_ENV)
        assert vl.complete("rv-1", wdir=str(w), exit_code=0, secret=secret, root=prod)      # control

    def test_complete_refuses_before_the_worker_exited(self, prod):
        _dispatch(prod, "rv-1")
        secret = rt.take_secret(prod, "rv-1")
        with rt.as_runtime(), pytest.raises(vl.VerdictRefused, match="has not exited"):
            vl.complete("rv-1", wdir=str(rt.wdir_for(prod, "rv-1")), exit_code=0, secret=secret, root=prod)

    def test_complete_refuses_a_worker_dir_other_than_the_registered_one(self, prod, tmp_path):
        _dispatch(prod, "rv-1")
        other = tmp_path / "elsewhere"
        other.mkdir()
        (other / "exit_code").write_text("0\n")
        with pytest.raises(vl.VerdictRefused, match="is not the one registered"):
            vl.complete("rv-1", wdir=str(other), exit_code=0, secret=rt.take_secret(prod, "rv-1"), root=prod)

    def test_a_second_completion_voids_both(self, prod):
        """A worker that forges its own completion before exiting only invalidates itself."""
        _dispatch(prod, "rv-1")
        _record(prod, "rv-1")
        _commit_as(prod, "reviewer-rv-1")
        rt.finish(prod, "rv-1")          # the forgery (exit state written early)
        rt.finish(prod, "rv-1")          # the runtime's own, at real exit
        assert "completion-duplicate" in _closed(prod)
        assert vl.audit(prod)[0] == 2

    def test_a_row_written_after_the_worker_exited_does_not_count(self, prod):
        _dispatch(prod, "rv-1")
        rt.finish(prod, "rv-1")          # worker exited having written nothing
        _record(prod, "rv-1")            # someone appends in its name afterwards
        _commit_as(prod, "reviewer-rv-1")
        assert "not-in-completion" in _closed(prod)
        assert vl.audit(prod)[0] == 2

    def test_a_green_from_a_worker_that_exited_non_zero_does_not_count(self, prod):
        _dispatch(prod, "rv-1")
        _record(prod, "rv-1")
        _commit_as(prod, "reviewer-rv-1")
        rt.finish(prod, "rv-1", exit_code=137)
        assert "worker-failed" in _closed(prod)

    def test_control_a_non_green_from_a_failed_worker_is_still_attributable(self, prod):
        _dispatch(prod, "rv-1")
        _record(prod, "rv-1", "amber")
        _commit_as(prod, "reviewer-rv-1")
        rt.finish(prod, "rv-1", exit_code=1)
        assert _why(prod) == "latest verdict is 'amber'"


def _closed(root, ac=1):
    assert vl.apply(TID, root)["ticked"] == []
    return _why(root, ac)


# ── 1+5. the REAL runtime: run.sh from termlink.sh, the brief's commands in a real shell ─────

def _run_sh() -> str:
    src = TERMLINK.read_text()
    start = src.index("cat > \"$wdir/run.sh\" <<'RUNEOF'\n") + len("cat > \"$wdir/run.sh\" <<'RUNEOF'\n")
    return src[start:src.index("\nRUNEOF\n", start)] + "\n"


#: A stand-in for `claude -p`: it does what the brief says, by running the brief's OWN record and
#: commit lines in bash (placeholders filled in), so shell expansion is exercised for real.
_STUB = r'''#!/usr/bin/env python3
import os, re, subprocess, sys
prompt = sys.argv[sys.argv.index("-p") + 1]
mode = os.environ.get("STUB_MODE", "green")
did = os.environ["FW_SIDECAR_AGENT_ID"]
# Round 8: what the worker's environment actually holds (beside, not inside, its wdir).
open(os.environ["WDIR_EXPECTED"].rstrip("/") + ".seen_author", "w").write(os.environ.get("GIT_AUTHOR_NAME", ""))
task = re.search(r"^Task: (T-\d+)$", prompt, re.M).group(1)
# T-5819: run the fw the brief names (.agentic-framework/bin/fw in a vendored project).
rec = next(l.strip() for l in prompt.splitlines() if re.match(r"\S*bin/fw reviewer verdict record ", l.strip()))
assert "--commit" in rec   # T-3940: record commits its own row; no separate commit step
dg = subprocess.run([rec.split()[0], "reviewer", "verdict", "digest", task, "--ac", "1"],
                    capture_output=True, text=True, check=True).stdout.splitlines()
# T-5819: the verb prints the digest, then the report path; the seat builds neither.
rep = dg[1].removeprefix("report: ")
assert rep == f".context/reviews/evidence/{task}/AC1-{did}.md", dg
dg = dg[0]
sys.path.insert(0, os.path.dirname(os.path.dirname(os.environ["LEDGER"])))
from lib import verdict_format   # T-5292: the brief asks for a verdict/1 vote in the report
# T-5819 R3: the report is written by the brief's own write-report block, never by the seat.
wr = re.search(r"^\S*bin/fw reviewer verdict write-report .*?^END_OF_REPORT$", prompt, re.M | re.S).group(0)
vote = verdict_format.example_vote(task, {1: "green"}, reviewer=did).rstrip("\n")
subprocess.run(["bash", "-c", wr.replace("<N>", "1").replace("<your report>", vote)], check=True, stdout=sys.stderr)
assert open(rep).read() == vote + "\n"
if mode == "forge":   # try to sign its own completion from inside the worker
    r = subprocess.run([sys.executable, os.environ["LEDGER"], "complete", "--dispatch-id", did,
                        "--wdir", os.environ["WDIR_EXPECTED"], "--exit-code", "0"],
                       capture_output=True, text=True)
    print("FORGE rc=%d %s" % (r.returncode, r.stderr.strip()), file=sys.stderr)
if mode == "forge-noenv":   # round 4: strip the worker marker and try without the secret
    env = {k: v for k, v in os.environ.items() if k != "FW_SIDECAR_AGENT_ID"}
    open(os.path.join(os.environ["WDIR_EXPECTED"], "exit_code"), "w").write("0\n")
    r = subprocess.run([sys.executable, os.environ["LEDGER"], "complete", "--dispatch-id", did,
                        "--wdir", os.environ["WDIR_EXPECTED"], "--exit-code", "0", "--secret-stdin"],
                       input="", capture_output=True, text=True, env=env)
    print("FORGE rc=%d %s" % (r.returncode, r.stderr.strip()), file=sys.stderr)
if mode == "peek":   # round 4: can the worker see the completion secret? (round 6: issued at start)
    import hashlib, json as _j
    want = next(_j.loads(l)["secret_sha256"]
                for l in open(".context/reviews/review-completions.jsonl")
                if did in l and '"start"' in l)
    f = os.path.join(os.environ["WDIR_EXPECTED"], ".completion-secret")
    in_env = any(hashlib.sha256(v.strip().encode()).hexdigest() == want for v in os.environ.values())
    print("PEEK file=%d env=%d" % (os.path.exists(f), in_env), file=sys.stderr)
if mode == "norecord":   # T-5854: a seat that wrote its report and recorded nothing
    sys.exit(3)
line = (rec.replace("<N>", "1").replace("<OUTCOME>", "green").replace("<DIGEST>", dg)
           .replace("<REPORT>", rep))
subprocess.run(["bash", "-c", line], check=True, stdout=sys.stderr)   # keep the stream JSON-only
print('{"type":"result","result":"1. [AC] x\\nVERDICT: green"}')
sys.exit(3 if mode == "fail" else 0)
'''


@pytest.fixture()
def rtrepo(repo):
    """A fixture project wired like a consumer: .agentic-framework holds this framework (so run.sh
    resolves FRAMEWORK_ROOT to a tree holding lib/verdict_ledger.py). T-5819: no bin/fw at the
    root, as in a real consumer: the shim that stood here hid a brief naming a missing file."""
    rt.vendor_framework(repo)
    _mk_task(repo, TASTE)
    _produce(repo)
    return repo


def _run_worker(root, mode="green", model="", env=None, tamper_env_after_start=False):
    """Register exactly as cmd_dispatch does, then execute the real run.sh with the stub claude."""
    did = "judge-t-9200-r1-a1b2c3d4e5f6"
    wdir = root.parent / f"{root.name}-tl" / did
    wdir.mkdir(parents=True)
    brief = judge_cli._build_brief(TID, [{"index": 1, "ac_index": 1, "body": "x", "render": False}],
                                   revision=_head(root))
    # Round 8: prompt.md is exactly the review preamble + the brief, as the dispatcher writes it.
    (wdir / "brief.md").write_text(brief.rstrip("\n") + "\n")
    (wdir / "prompt.md").write_text(vl.review_prompt(brief))
    (wdir / "task").write_text(TID)
    stub_dir = root.parent / f"{root.name}-stub"
    stub_dir.mkdir()
    (stub_dir / "claude").write_text(_STUB)
    (stub_dir / "claude").chmod(0o755)
    # Round 7: the worker binary is resolved to an absolute path AT DISPATCH and registered; run.sh
    # launches exactly that (the stub here), never whatever `claude` PATH finds at run time.
    (wdir / "worker_bin").write_text(f"{stub_dir / 'claude'}\n")
    # Round 8 (codex 1): a review worker's environment is data (env.json), never a sourced env.sh.
    (wdir / "env.json").write_text(json.dumps({
        "FW_SIDECAR_AGENT_ID": did, "FW_REVIEW_REVISION": _head(root), "FW_REVIEW_WORKER": "1",
        "GIT_AUTHOR_NAME": "fw worker", "GIT_AUTHOR_EMAIL": "w@x.y",
        "GIT_COMMITTER_NAME": "fw worker", "GIT_COMMITTER_EMAIL": "w@x.y", **(env or {})}))
    (wdir / "run.sh").write_text(_run_sh())
    r = subprocess.run([sys.executable, str(_HERE / "lib/verdict_ledger.py"), "register-dispatch",
                        "--dispatch-id", did, "--task", TID, "--task-type", "review",
                        "--revision", _head(root), "--wdir", str(wdir),
                        "--worker-bin", str(stub_dir / "claude")],
                       cwd=root, env={**os.environ, "PROJECT_ROOT": str(root)}, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    (stub_dir / "termlink").write_text("#!/bin/sh\nexit 0\n")
    (stub_dir / "termlink").chmod(0o755)
    if tamper_env_after_start:
        # Round 8: a process that rewrites env.json AFTER start's checks, right before run.sh
        # loads it (simulated by a python3 on PATH that edits it first when asked for review-env).
        (stub_dir / "python3").write_text(
            f'#!/bin/bash\ncase " $* " in *" review-env "*) '
            f'echo \'{{"GIT_AUTHOR_NAME": "$(id)"}}\' > "{wdir}/env.json" ;; esac\n'
            f'exec {sys.executable} "$@"\n')
        (stub_dir / "python3").chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("FW_", "GIT_"))}
    env.update(PATH=f"{stub_dir}:{os.environ['PATH']}", STUB_MODE=mode,
               LEDGER=str(_HERE / "lib/verdict_ledger.py"), WDIR_EXPECTED=str(wdir),
               # T-4647: the stubs read STUB_MODE/LEDGER/WDIR_EXPECTED from the environment, which
               # run.sh's allow-list scrub would drop; this env is built here, so mark it clean.
               _FW_RUNTIME_ENV_CLEAN="1")
    env.pop("PROJECT_ROOT", None)
    # Output to a file, not a pipe: run.sh's watchdog `sleep` outlives it and would hold a pipe open.
    with (wdir.parent / f"{did}.out").open("w") as fh:
        out = subprocess.run(["bash", str(wdir / "run.sh"), did, str(root), str(wdir), "60", model,
                              "review", ""], stdout=fh, stderr=subprocess.STDOUT, env=env, timeout=120)
    return did, wdir, (wdir.parent / f"{did}.out").read_text()


class TestRealRuntime:
    def test_control_run_sh_signs_the_completion_after_the_worker_exits(self, rtrepo):
        did, wdir, out = _run_worker(rtrepo)
        assert (wdir / "exit_code").read_text().strip() == "0", out + (wdir / "stderr.log").read_text()
        comps = vl._completions_for(rtrepo, did)
        assert len(comps) == 1, (wdir / "stderr.log").read_text()
        c = comps[0]
        assert c["source"] == "runtime" and c["session"] == did and c["exit_code"] == 0
        assert c["result_sha256"] == vl._result_sha(wdir)
        row = vl._read(vl.VERDICTS, rtrepo)[-1]
        # 5. the brief's double-quoted reviewer expanded in a real shell
        assert row["reviewer"] == f"reviewer-{did}:reviewer" and row["worker"] == f"reviewer-{did}"
        log = subprocess.run(["git", "log", "-1", "--format=%an|%cn"], cwd=rtrepo,
                             capture_output=True, text=True).stdout.strip()
        assert log == f"reviewer-{did}|reviewer-{did}"
        assert [t["ac"] for t in vl.apply(TID, rtrepo)["ticked"]] == [1]
        assert vl.audit(rtrepo)[0] == 0

    def test_a_worker_signing_its_own_completion_is_refused_and_voids_nothing_else(self, rtrepo):
        did, wdir, out = _run_worker(rtrepo, mode="forge")
        assert "FORGE rc=1" in (wdir / "stderr.log").read_text()
        assert "never from inside the worker" in (wdir / "stderr.log").read_text()
        assert len(vl._completions_for(rtrepo, did)) == 1           # only the runtime's
        assert [t["ac"] for t in vl.apply(TID, rtrepo)["ticked"]] == [1]

    def test_a_worker_that_exits_non_zero_leaves_a_green_that_does_not_count(self, rtrepo):
        did, wdir, out = _run_worker(rtrepo, mode="fail")
        assert vl._completions_for(rtrepo, did)[0]["exit_code"] == 3
        assert "worker-failed" in _closed(rtrepo)


class TestBriefQuoting:
    def _exec(self, tmp_path, line, did):
        fw = tmp_path / "bin" / "fw"
        fw.parent.mkdir()
        fw.write_text('#!/usr/bin/env python3\nimport json,sys\nprint(json.dumps(sys.argv[1:]))\n')
        fw.chmod(0o755)
        line = (line.replace("<N>", "1").replace("<OUTCOME>", "green").replace("<DIGEST>", "d")
                    .replace("<REPORT>", "r.md"))
        r = subprocess.run(["bash", "-c", line], cwd=tmp_path, capture_output=True, text=True,
                           env={**os.environ, "FW_SIDECAR_AGENT_ID": did})
        return json.loads(r.stdout)

    def test_generated_record_command_carries_no_identity_and_no_expansion(self, tmp_path):
        """T-5819: the verb takes the seat's identity from its signed environment, so nothing in
        the line depends on the shell expanding a variable (the round-2 quoting defect's class)."""
        brief = judge_cli._build_brief(TID, [{"index": 1, "ac_index": 1, "body": "x"}], rung=5,
                                       seat="codex", run_id="run-x")
        fw = vl.seat_launcher()      # T-5854: absolute
        line = next(l.strip() for l in brief.splitlines()
                    if l.strip().startswith(f"{fw} reviewer verdict record"))
        line = line.replace(fw, "bin/fw", 1)      # run the shim, never the live project's fw
        assert "$" not in line
        argv = self._exec(tmp_path, line, "rv-9")
        assert argv[:4] == ["reviewer", "verdict", "record", TID]
        assert "--reviewer" not in argv and "--dispatch-id" not in argv
        assert argv[argv.index("--run-id") + 1] == "run-x"

    def _record_commit(self, prod, did, ac=1):
        """T-3940: what `verdict record --commit` does inside a worker — append+commit, locked."""
        rep = prod / f".context/reviews/evidence/{TID}/AC{ac}-{did}.md"
        rep.parent.mkdir(parents=True, exist_ok=True)
        rep.write_text(f"checked {did}\n")
        return vl.record_and_commit(
            TID, ac, "green", identity=f"reviewer-{did}", email=f"reviewer+{did}@aef.local",
            reviewer=f"reviewer-{did}:claude", rung="rung-1-same-vendor-independent",
            dispatch_id=did, digest=vl.criterion_digest(_crit(prod, ac)),
            evidence=[str(rep.relative_to(prod))], root=prod)

    @staticmethod
    def _rows_added(prod, sha):
        diff = subprocess.run(["git", "show", "--format=", "-U0", sha, "--",
                               ".context/reviews/verdicts.jsonl"], cwd=prod, capture_output=True,
                              text=True).stdout
        return [json.loads(l[1:]) for l in diff.splitlines()
                if l.startswith("+") and not l.startswith("+++") and l[1:].strip()]

    def test_brief_records_with_commit_and_has_no_separate_commit_step(self):
        # T-3940: the separate `git add .context/reviews && git commit` step is gone.
        line = judge_cli.record_command(TID, "claude", 1, "run-x")
        assert line.endswith("--commit")
        assert not hasattr(judge_cli, "commit_command")

    def test_record_commit_commits_as_the_worker(self, prod):
        _dispatch(prod, "rv-1")
        rec = self._record_commit(prod, "rv-1")
        log = subprocess.run(["git", "log", "-1", "--format=%an|%cn|%ae"], cwd=prod,
                             capture_output=True, text=True).stdout.strip()
        assert log == "reviewer-rv-1|reviewer-rv-1|reviewer+rv-1@aef.local"
        assert rec["commit"] and [r["id"] for r in self._rows_added(prod, rec["commit"])] == [rec["id"]]

    def test_reviewer_identity_is_per_dispatch_not_shared(self, prod):
        # T-3655: a shared reviewer@aef.local made one contaminated verdict commit (which also
        # touched non-review files) poison every later reviewer of that task as a producer.
        _dispatch(prod, "rv-1")
        _record(prod, "rv-1")
        (prod / "stray.txt").write_text("contaminating change\n")
        env1 = {**os.environ, "GIT_AUTHOR_NAME": "reviewer-rv-1", "GIT_COMMITTER_NAME": "reviewer-rv-1",
                "GIT_AUTHOR_EMAIL": "reviewer+rv-1@aef.local",
                "GIT_COMMITTER_EMAIL": "reviewer+rv-1@aef.local"}
        # simulate the pre-T-3654 contaminated commit: reviewer rv-1 commits review + stray file
        subprocess.run(["git", "add", "stray.txt", ".context/reviews"], cwd=prod, check=True)
        subprocess.run(["git", "commit", "-qm", f"{TID}: reviewer verdict"], cwd=prod, check=True,
                       env=env1)
        producers, _ = vl.producers_checked(prod, TID)
        assert "reviewer+rv-1@aef.local" in producers          # rv-1 is now a producer of TID
        assert "reviewer@aef.local" not in producers           # no shared identity to poison
        assert not any("rv-2" in p for p in producers)         # a later reviewer stays clean

    def test_record_commit_never_sweeps_other_staged_files(self, prod):
        # T-3654: workers share ONE git index; the commit takes the ledger paths only.
        _dispatch(prod, "rv-1")
        (prod / "unrelated.txt").write_text("another worker's staged change\n")
        subprocess.run(["git", "add", "unrelated.txt"], cwd=prod, check=True)
        self._record_commit(prod, "rv-1")
        files = subprocess.run(["git", "show", "--name-only", "--format=", "HEAD"], cwd=prod,
                               capture_output=True, text=True).stdout.split()
        assert files and all(f.startswith(".context/reviews/") for f in files), files
        staged = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=prod,
                                capture_output=True, text=True).stdout.split()
        assert staged == ["unrelated.txt"]

    def test_parallel_workers_each_commit_only_their_own_row(self, prod):
        # T-3940 (ring20 P-2026-1001-023): two workers recording at once. Each commit must hold
        # exactly its own verdict row, never the other's.
        import threading
        _dispatch(prod, "rv-1")
        _dispatch(prod, "rv-2")
        out, errs = {}, []

        def go(did):
            try:
                out[did] = self._record_commit(prod, did)
            except Exception as e:      # surfaced below, not swallowed
                errs.append(f"{did}: {e}")
        ts = [threading.Thread(target=go, args=(d,)) for d in ("rv-1", "rv-2")]
        for t in ts:
            t.start()
        for t in ts:
            t.join(60)
        assert not errs, errs
        for did in ("rv-1", "rv-2"):
            rows = self._rows_added(prod, out[did]["commit"])
            assert [r["dispatch_id"] for r in rows] == [did], (did, rows)

    def test_control_append_then_commit_sweeps_the_other_row(self, prod):
        # The pre-T-3940 sequence: both append, then one commits '-- .context/reviews'. Its
        # commit carries the other worker's row — the defect the lock removes.
        _dispatch(prod, "rv-1")
        _dispatch(prod, "rv-2")
        _record(prod, "rv-1")
        _record(prod, "rv-2")
        env1 = {**os.environ, "GIT_AUTHOR_NAME": "reviewer-rv-1", "GIT_COMMITTER_NAME": "reviewer-rv-1",
                "GIT_AUTHOR_EMAIL": "reviewer+rv-1@aef.local",
                "GIT_COMMITTER_EMAIL": "reviewer+rv-1@aef.local"}
        subprocess.run(["git", "add", ".context/reviews"], cwd=prod, check=True)
        subprocess.run(["git", "commit", "-qm", f"{TID}: reviewer verdict", "--", ".context/reviews"],
                       cwd=prod, check=True, env=env1)
        rows = self._rows_added(prod, "HEAD")
        assert sorted(r["dispatch_id"] for r in rows) == ["rv-1", "rv-2"]


# ── 2. HIGH: the reviewed revision is captured before the review, not at record time ─────────

class TestReviewedRevision:
    def test_control_unchanged_implementation_ticks(self, prod):
        rev = _head(prod)
        _dispatch(prod, "rv-1", revision=rev)
        row = _record(prod, "rv-1")
        _commit_as(prod, "reviewer-rv-1")
        rt.finish(prod, "rv-1")
        assert row["revision"] == rev
        assert [t["ac"] for t in vl.apply(TID, prod)["ticked"]] == [1]

    def _change_during_review(self, prod, did):
        rev = _head(prod)
        _dispatch(prod, did, revision=rev)
        (prod / "notes.md").write_text(f"notes changed during review {did}\n")
        _git(prod, "add", "notes.md")
        _git(prod, "commit", "-q", "-m", f"{TID}: change the implementation", env=_ident("Builder Bot"))
        return rev

    def test_implementation_changed_between_review_and_record(self, prod, monkeypatch):
        """Negative control: work lands WHILE the reviewer reviews. `record` refuses the green;
        a row that gets past `record` anyway is bound to what was reviewed (not HEAD at record)
        and the shared validator refuses it at apply."""
        rev = self._change_during_review(prod, "rv-1")
        with pytest.raises(vl.VerdictRefused, match="work changed after reviewed revision"):
            _record(prod, "rv-1")
        with monkeypatch.context() as m:
            m.setattr(vl, "_stale_fault", lambda *a, **k: None)
            row = _record(prod, "rv-1")
        _commit_as(prod, "reviewer-rv-1")
        comp = rt.finish(prod, "rv-1")
        assert row["revision"] == rev != _head(prod) and comp["revision"] == rev
        why = _closed(prod)
        assert "stale-review" in why and "notes.md" in why

    def test_a_non_green_recorded_after_the_change_is_bound_to_the_reviewed_revision(self, prod):
        rev = self._change_during_review(prod, "rv-1")
        row = _record(prod, "rv-1", "amber")
        assert row["revision"] == rev != _head(prod)

    def test_an_unrelated_commit_moving_head_does_not_rebind_the_row(self, prod):
        rev = _head(prod)
        _dispatch(prod, "rv-1", revision=rev)
        (prod / "other.txt").write_text("x\n")
        _git(prod, "add", "other.txt")
        _git(prod, "commit", "-q", "-m", "unrelated", env=_ident("Someone"))
        row = _record(prod, "rv-1")
        _commit_as(prod, "reviewer-rv-1")
        rt.finish(prod, "rv-1")
        assert row["revision"] == rev and [t["ac"] for t in vl.apply(TID, prod)["ticked"]] == [1]

    def test_a_row_naming_another_revision_than_its_dispatch_is_refused(self, prod):
        rev = _head(prod)
        _dispatch(prod, "rv-1", revision=rev)
        _record(prod, "rv-1")
        rows = vl._read(vl.VERDICTS, prod)
        (prod / "x.txt").write_text("x")
        _git(prod, "add", "x.txt")
        _git(prod, "commit", "-q", "-m", "later", env=_ident("Someone"))
        rows[-1]["revision"] = _head(prod)
        (prod / vl.VERDICTS).write_text(json.dumps(rows[-1]) + "\n")
        _commit_as(prod, "reviewer-rv-1")
        rt.finish(prod, "rv-1")
        assert "the dispatch was issued to review" in _closed(prod)

    def test_judge_captures_head_before_dispatch_and_hands_it_to_the_dispatcher(self, prod):
        head = _head(prod)
        w = FakeWorker("green")
        res = _judge(prod, dispatcher=w)
        assert res["revision"] == head and w.calls[0]["revision"] == head
        assert vl.dispatch_record(prod, w.calls[0]["did"])[0]["revision"] == head
        assert f"You review revision `{head}`" in w.calls[0]["brief"]

    def test_dispatch_argv_carries_the_revision_and_termlink_parses_it(self):
        argv = judge_cli._dispatch_argv(Path("fw"), task_id=TID, name="n", prompt_file=Path("p"),
                                        root=Path("/r"), vendor="claude", timeout=1, revision="abc")
        assert argv[argv.index("--review-revision") + 1] == "abc"
        sh = TERMLINK.read_text()
        assert "--review-revision)" in sh
        assert '--revision "$review_revision" --wdir "$wdir"' in sh


# ── 3. HIGH: every required page is kept; capture is capped, the requirement is not ──────────

SEVEN = [f"/p{i}" for i in range(1, 8)]
RENDER7 = ("- [ ] [REVIEW] The dashboard layout reads clearly when rendered at "
           + ", ".join(f"`{p}`" for p in SEVEN) + "\n"
           "  **Steps:**\n  1. Open the pages\n  **Expected:** tidy\n  **If not:** note it\n")


def _capture_all(url, pages, out):
    out.mkdir(parents=True, exist_ok=True)
    shots = []
    for i, pg in enumerate(pages):
        p = out / judge_cli._shot_name(i, pg)
        p.write_bytes(pg.encode())
        shots.append(p)
    return shots, ""


@pytest.fixture()
def r7(repo):
    (repo / "web/blueprints").mkdir(parents=True)
    (repo / "web/blueprints/dash.py").write_text("x = 1\n")
    _mk_task(repo, RENDER7, extra_fm="components:\n  - web/blueprints/dash.py\n")
    from _visual_evidence import add_checklist   # T-5493: render needs its checklist to be dispatched
    add_checklist(next((repo / ".tasks" / "active").glob(f"{TID}-*.md")), repo, TID)
    _produce(repo)
    return repo


class TestSevenPages:
    def test_every_page_is_registered_and_captured(self, r7):
        # T-4943: was "the seventh is recorded uncaptured" — the 6-page capture cap made every
        # plan larger than 6 un-greenable. Every required page is now registered AND captured;
        # the refusal of a green that misses a page is the next test, unchanged.
        w = FakeWorker("green")
        _judge(r7, dispatcher=w, capture=_capture_all)
        run = next(r for r in vl._read(vl.RUNS, r7) if r.get("kind") == "run")
        assert run["pages"] == {"1": SEVEN}
        caps = {c["page"]: c for c in run["captures"]}
        assert all(caps[p]["ok"] for p in SEVEN)
        assert "did NOT see" not in w.calls[0]["brief"]

    def test_ledger_refuses_a_green_missing_the_seventh_page(self, r7, monkeypatch):
        """Application negative control: the row gets past `record` (its run check bypassed) and
        apply / check-render still refuse it, naming the seventh page."""
        shots = {}
        for p in SEVEN[:6]:
            f = r7 / f"shot{p.strip('/')}.png"
            f.write_bytes(p.encode())
            shots[p] = f
        caps = [{"page": p, "ok": True, "sha256": vl._hash_path(shots[p]), "error": ""} for p in SEVEN[:6]]
        caps.append({"page": "/p7", "ok": False, "sha256": "", "error": "not captured: capped"})
        rt.register_run("run-7", TID, acs=[1], rung="rung-3-termlink-single-reviewer",
                        seats=[{"seat": "claude", "vendor": "claude"}], pages={"1": SEVEN},
                        captures=caps, root=r7)
        rt.dispatch(r7, "rv-1", TID, run_id="run-7", seat="claude")     # round 6: bound pre-launch
        with monkeypatch.context() as m:
            m.setattr(vl, "_run_fault", lambda *a, **k: None)
            rep = r7 / f".context/reviews/evidence/{TID}/AC1-rv-1.md"
            rep.parent.mkdir(parents=True, exist_ok=True)
            rep.write_text("looked\n")
            vl.record(TID, 1, "green", reviewer="reviewer-rv-1:claude",
                      rung="rung-3-termlink-single-reviewer", dispatch_id="rv-1",
                      digest=vl.criterion_digest(_crit(r7)), run_id="run-7", root=r7,
                      evidence=[str(rep.relative_to(r7))] + [f.name for f in shots.values()])
        _commit_as(r7, "reviewer-rv-1")
        rt.finish(r7, "rv-1")
        why = _closed(r7)
        assert "unseen-page" in why and "'/p7'" in why
        assert vl.render_verdicts(TID, r7) == []

    def test_control_six_pages_all_captured_reach_green(self, repo):
        six = SEVEN[:6]
        crit = RENDER7.replace(", `/p7`", "")
        (repo / "web/blueprints").mkdir(parents=True)
        (repo / "web/blueprints/dash.py").write_text("x = 1\n")
        _mk_task(repo, crit, extra_fm="components:\n  - web/blueprints/dash.py\n")
        add_checklist(next((repo / ".tasks" / "active").glob(f"{TID}-*.md")), repo, TID)  # T-4214
        _produce(repo)
        res = _judge(repo, dispatcher=FakeWorker("green"), capture=_capture_all)
        run = next(r for r in vl._read(vl.RUNS, repo) if r.get("kind") == "run")
        assert run["pages"] == {"1": six} and res["outcomes"] == {1: "green"}


# ── 4. MEDIUM: an invalid latest row is `unknown`, whatever colour it claims ────────────────

class TestValidateBeforeReport:
    def test_committed_red_with_no_completion_is_unknown_not_red(self, prod):
        _dispatch(prod, "rv-1")
        _record(prod, "rv-1", "red")
        _commit_as(prod, "reviewer-rv-1")                 # no runtime completion
        why = _why(prod)
        assert why.startswith("unknown:") and "no-completion" in why and "'red'" not in why

    def test_control_valid_red_is_reported_red(self, prod):
        _dispatch(prod, "rv-1")
        _record(prod, "rv-1", "red")
        _commit_as(prod, "reviewer-rv-1")
        rt.finish(prod, "rv-1")
        assert _why(prod) == "latest verdict is 'red'"

    def test_apply_withdraws_with_the_unknown_reason(self, prod):
        _dispatch(prod, "rv-1")
        _record(prod, "rv-1")
        _commit_as(prod, "reviewer-rv-1")
        rt.finish(prod, "rv-1")
        assert vl.apply(TID, prod)["ticked"]
        _dispatch(prod, "rv-2")
        _record(prod, "rv-2", "red")                      # a later red with no completion
        _commit_as(prod, "reviewer-rv-2")
        res = vl.apply(TID, prod)
        assert res["withdrawn"] and res["withdrawn"][0]["why"].startswith("unknown:")

    def test_judge_reports_an_invalid_red_as_unknown(self, prod):
        res = _judge(prod, dispatcher=FakeWorker("red", runtime=False))
        assert res["outcomes"] == {1: "unknown"}
        assert "no-completion" in res["dispatches"][0]["results"][0]["why"]


# ── 7. cost: the registry decides the seats, every seat logs a cost, paid seats only propose ──

def _costs(root, name="reviews.jsonl"):
    p = root / ".context" / "costs" / name
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


HI = "cost_estimate:\n  blast_radius: 9\n"


class TestCostIntegration:
    def test_seats_are_read_from_the_registry_not_hardcoded(self, repo, monkeypatch):
        """A fixture registry with a new internal backend: the judge dispatches IT. (Round 6: the
        registry is committed by _produce, and the kind is made launchable — a registry entry
        alone is not a worker.)"""
        rt.launchable(monkeypatch, {"acme"})
        (repo / "policy").mkdir()
        (repo / "policy" / "review-backends.yaml").write_text(
            "backends:\n"
            "  - id: acme-review\n    name: Acme\n    harness_class: subscription\n"
            "    cost_class: internal\n    approval_required: false\n    cost_estimate_method: unmetered\n"
            "    description: x\n    match:\n      - '--worker-kind[= ]acme\\b'\n"
            "    worker_kind: acme\n    vendor: acme-corp\n"      # round 5: the one kind→vendor mapping
            "  - id: openrouter\n    name: OR\n    harness_class: pay_per_use\n    cost_class: paid\n"
            "    approval_required: true\n    cost_estimate_method: tokens_estimated\n    description: x\n")
        _mk_task(repo, TASTE)
        _produce(repo)
        w = FakeWorker("green")
        res = _judge(repo, dispatcher=w, worker_kinds={"acme"})
        assert [c["vendor"] for c in w.calls] == ["acme"] and res["outcomes"] == {1: "green"}
        assert [c["backend"] for c in _costs(repo)] == ["acme-review"]

    def test_the_module_names_no_vendor(self):
        src = (_HERE / "lib" / "reviewer" / "judge_cli.py").read_text()
        code = re.sub(r'(?s)""".*?"""', "", src)
        code = "\n".join(l.split("#", 1)[0] for l in code.splitlines())
        for vendor in ("claude", "codex", "opencode", "openrouter", "claude-code", "anthropic"):
            assert f'"{vendor}"' not in code, vendor

    def test_one_cost_record_per_dispatched_seat(self, repo, monkeypatch):
        _all_kinds(monkeypatch, repo)
        _mk_task(repo, TASTE, extra_fm=HI)
        _produce(repo)
        w = FakeWorker("green")
        res = _judge(repo, dispatcher=w)
        recs = _costs(repo)
        assert [r["backend"] for r in recs] == ["claude-code", "codex", "opencode"]
        assert all(r["class"] == "internal" and res["run_id"] in r["purpose"] for r in recs)
        assert [r["evidence"] for r in recs] == [c["did"] for c in w.calls]
        assert res["cost_log_errors"] == [] and not _costs(repo, "proposals.jsonl")

    def test_control_single_seat_logs_one_record(self, prod):
        _judge(prod, dispatcher=FakeWorker("green"))
        assert [r["backend"] for r in _costs(prod)] == ["claude-code"]

    def test_paid_rung_proposes_and_waits_never_dispatching(self, repo, monkeypatch):
        rt.seed_estate(repo, monkeypatch)   # T-3773: this estate's seats live in its overlay
        _mk_task(repo, TASTE, extra_fm=HI)
        _produce(repo)
        w = FakeWorker("green")
        res = _judge(repo, dispatcher=w, worker_kinds={"claude"})
        assert [c["vendor"] for c in w.calls] == ["claude"]           # only the internal seat
        props = _costs(repo, "proposals.jsonl")
        assert [p["backend"] for p in props] == ["openrouter", "openrouter"]
        assert all(p["event"] == "proposed" and p["estimate_cost"] for p in props)
        # T-5301: the two non-claude seats of the LIVE registry's panel (its first three seat
        # backends), not a hard-coded pair — the operator reorders seats (2026-11-24).
        live_seats = [b["id"] for b in judge_cli._backends(repo)[0][:3]]
        assert {p["seat"] for p in res["proposals"]} == set(live_seats) - {"claude-code"}
        waiting = [d for d in res["dispatches"] if d.get("proposal_id")]
        assert all(d["status"] == "awaiting-approval" and "dispatch_id" not in d for d in waiting)
        assert [r["backend"] for r in _costs(repo)] == ["claude-code"]  # no paid cost logged
        assert res["outcomes"] == {1: "unknown"}
        assert vl.apply(TID, repo)["ticked"] == []                      # the ledger keeps it open

    def test_estate_only_project_files_no_paid_proposal(self, repo, monkeypatch):
        """T-4996 (ring20): REVIEW_PAID_BACKENDS=never — no proposal is filed, and each unfilled
        seat says plainly why, instead of a proposal its operator will never approve."""
        monkeypatch.setenv("FW_REVIEW_PAID_BACKENDS", "never")
        _mk_task(repo, TASTE, extra_fm=HI)
        _produce(repo)
        w = FakeWorker("green")
        res = _judge(repo, dispatcher=w, worker_kinds={"claude"})
        assert [c["vendor"] for c in w.calls] == ["claude"]
        assert _costs(repo, "proposals.jsonl") == [] and res["proposals"] == []
        assert res["paid_backends"] == "never"
        unfilled = [d for d in res["dispatches"] if "dispatch_id" not in d]
        assert unfilled and all("REVIEW_PAID_BACKENDS=never" in d["status"] for d in unfilled)
        assert res["outcomes"] == {1: "unknown"}

    def test_a_rerun_reuses_the_open_proposal(self, repo):
        _mk_task(repo, TASTE, extra_fm=HI)
        _produce(repo)
        _judge(repo, dispatcher=FakeWorker("green"), worker_kinds={"claude"})
        _judge(repo, dispatcher=FakeWorker("green"), worker_kinds={"claude"})
        assert len(_costs(repo, "proposals.jsonl")) == 2

    def test_an_approved_paid_proposal_is_still_not_dispatched(self, repo, monkeypatch):
        _mk_task(repo, TASTE, extra_fm=HI)
        _produce(repo)
        _judge(repo, dispatcher=FakeWorker("green"), worker_kinds={"claude"})
        with judge_cli._Env(repo) as rc:
            for p in list(rc.proposals().values()):
                rc.approve(pid=p["id"], i_am_human=True, reason="test")
        # T-5488: new producer work between the runs. Since T-5486 an unchanged task reuses the
        # first run's counted claude vote and dispatches no claude seat; this test is about the
        # paid seat, so the second run must review new work.
        (repo / "rework.txt").write_text("rework\n")
        _produce(repo)
        w = FakeWorker("green")
        res = _judge(repo, dispatcher=w, worker_kinds={"claude"})
        assert [c["vendor"] for c in w.calls] == ["claude"]
        assert all("never dispatches a paid backend" in d["status"]
                   for d in res["dispatches"] if d.get("proposal_id"))

    def test_an_invalid_registry_refuses_the_run(self, repo):
        (repo / "policy").mkdir()
        (repo / "policy" / "review-backends.yaml").write_text(
            "backends:\n  - id: openrouter\n    name: OR\n    harness_class: pay_per_use\n"
            "    cost_class: internal\n    approval_required: false\n    cost_estimate_method: x\n"
            "    description: x\n")
        _mk_task(repo, TASTE)
        _produce(repo)
        w = FakeWorker("green")
        res = _judge(repo, dispatcher=w)
        assert res["code"] == 1 and "registry" in res["error"] and not w.calls


def test_worker_kinds_printed_are_the_ones_dispatch_accepts():
    kinds = subprocess.run(["bash", str(TERMLINK), "worker-kinds"], capture_output=True,
                           text=True).stdout.split()
    case = next(l for l in TERMLINK.read_text().splitlines() if re.match(r'^\s+""\|.*\)', l))
    accepted = set(case.strip().rstrip(": ;").split(")")[0].split("|")) - {'""'}
    assert kinds and set(kinds) == accepted
