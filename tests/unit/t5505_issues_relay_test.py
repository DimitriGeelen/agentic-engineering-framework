"""T-5505 (T-5007 GO): the shared host-detail cleaner and `fw issues relay`.

gh is always a stub on PATH: these tests never reach GitHub.
"""
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ISSUES_PY = ROOT / "lib" / "issues.py"
sys.path.insert(0, str(ROOT / "lib"))
import peer_report_clean as prc  # noqa: E402

# Operator terminal stand-in: only the ancestry probe is neutralised, in-process (as T-4108).
OPERATOR = ("import sys; sys.path.insert(0, %r); import issues; issues._agent_ancestry = lambda: False; "
            "sys.exit(issues.main(sys.argv[1:]))" % str(ROOT / "lib"))

GH_STUB = r'''#!/usr/bin/env python3
import json, os, sys
d = os.environ["STUB_DIR"]
args = sys.argv[1:]
open(os.path.join(d, "calls.log"), "a").write(json.dumps(args) + "\n")
if args[:2] == ["label", "list"]:
    sys.stdout.write("[]"); sys.exit(0)
if args[:2] == ["label", "create"]:
    sys.exit(0)
if args[:2] == ["issue", "create"]:
    open(os.path.join(d, "body.txt"), "w").write(sys.stdin.read())
    print("https://github.com/o/r/issues/4242"); sys.exit(0)
sys.exit(9)
'''

REPORT = """fw upgrade fails on ring20-dev.lan (192.168.10.107).
Trace at /home/alice/projects/peer/.agentic-framework/lib/issues.py and /var/log/fw/run.log.
"""


# ── the cleaner ──────────────────────────────────────────────────────────────

# Secret-shaped fixtures are assembled at run time so the commit secret-scan (T-1844) does not
# see a credential-shaped literal in this file; none of them is a real credential.
_GH = "gh" + "p_" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
_AWS = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
_PEM_KIND = "RSA " + "PRIVATE KEY"
_URL = "https://bob" + ":" + "s3cretpw" + "@git.example.com/x.git"

KIND_CASES = [
    ("secret", f"token {_GH} here", _GH[:14]),
    ("secret", "set password=hunter2secret now", "hunter2secret"),
    ("secret", "Authorization: Bearer abcdefghijklmnop1234567890XYZ", "abcdefghijklmnop1234567890XYZ"),
    ("secret", f"clone {_URL}", "s3cretpw"),
    ("secret", f"key {_AWS} in env", _AWS),
    ("secret", f"-----BEGIN {_PEM_KIND}-----\nMIIEow\n-----END {_PEM_KIND}-----", "MIIEow"),
    ("email", "mail ops.person@example.org please", "ops.person@example.org"),
    ("path", "see /srv/data/peer/run.log for it", "/srv/data/peer/run.log"),
    ("path", "home ~/projects/thing/file.txt", "~/projects/thing/file.txt"),
    ("path", r"on windows C:\Users\bob\repo\x.py fails", r"C:\Users\bob"),
    ("ip", "reached 10.0.4.17 then", "10.0.4.17"),
    ("ip", "v6 fe80::1ff:fe23:4567:890a link", "fe80::1ff:fe23:4567:890a"),
    ("host", "builds on buildbox.lan nightly", "buildbox.lan"),
    ("host", "root@ring20-manager:~# bin/fw doctor", "ring20-manager"),
    ("host", "ran ssh deploy@build-box.example.com", "build-box.example.com"),
    ("host", "hostname: peer-host-7 failed", "peer-host-7"),
    ("user", "account=mehdi-v and more", "mehdi-v"),
]


@pytest.mark.parametrize("kind,text,value", KIND_CASES)
def test_clean_removes_each_kind(kind, text, value):
    out, removed = prc.clean(text, include_own=False)
    assert value not in out, out
    assert kind in {r["kind"] for r in removed}, removed


def test_removed_lists_kinds_and_counts_only():
    out, removed = prc.clean(REPORT + " token=abcd1234efgh mail a.b@example.org", include_own=False)
    for r in removed:
        assert set(r) == {"kind", "count"} and r["kind"] in prc.KINDS and r["count"] > 0
    dumped = json.dumps(removed)
    for leaked in ("ring20-dev", "192.168", "alice", "abcd1234efgh", "a.b@example.org", "/var/log"):
        assert leaked not in dumped and leaked not in out


def test_normal_text_is_kept():
    text = ("The handover step fails after commit 5dd6a5f65abc1234def on v1.8.15-be.48.\n"
            "See lib/issues.py:120 and .agentic-framework/bin/fw; run /usr/bin/env python3 -m pytest.\n"
            "Watchtower on 127.0.0.1:3000 at 12:30:45 shows 3/4 panels. The host is fine.\n"
            "Upstream: https://github.com/DimitriGeelen/agentic-engineering-framework/issues/86\n"
            "Root cause: the user sees an empty list; output goes to /dev/null.")
    out, removed = prc.clean(text, include_own=False)
    assert out == text and removed == []


def test_repo_root_and_vendored_paths_become_relative():
    out, removed = prc.clean("broke in /opt/peer-x/lib/a.py and /srv/p/.agentic-framework/bin/fw.",
                             repo_roots=["/opt/peer-x"], include_own=False)
    assert out == "broke in lib/a.py and .agentic-framework/bin/fw."
    assert removed == [{"kind": "path", "count": 2}]


def test_extra_names_are_removed():
    out, removed = prc.clean("the box gandalf crashed", extra_names=["gandalf"], include_own=False)
    assert "gandalf" not in out and removed == [{"kind": "host", "count": 1}]


def test_cleaner_has_no_github_logic():
    src = (ROOT / "lib" / "peer_report_clean.py").read_text()
    for banned in ("import subprocess", "gh_links", "issues", "urllib", "requests"):
        assert banned not in src.split('"""', 2)[2], banned


# ── fw issues relay ──────────────────────────────────────────────────────────

@pytest.fixture
def env(tmp_path):
    stub = tmp_path / "stub"
    stub.mkdir()
    bindir = tmp_path / "bin"
    bindir.mkdir()
    gh = bindir / "gh"
    gh.write_text(GH_STUB)
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    body = tmp_path / "report.txt"
    body.write_text(REPORT)
    e = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", STUB_DIR=str(stub),
             FW_ISSUES_DIR=str(tmp_path / "issues"), FW_ISSUES_REPO="o/r", PROJECT_ROOT=str(ROOT))
    for k in ("CLAUDECODE", "AI_AGENT", "CLAUDE_CODE_ENTRYPOINT"):
        e.pop(k, None)
    return e, stub, tmp_path / "issues", body


def op(e, *args):
    return subprocess.run([sys.executable, "-c", OPERATOR, *args], env=e, capture_output=True, text=True)


def agent(e, *args):
    return op(dict(e, CLAUDECODE="1"), *args)


def relay_args(body, *extra, kind="bug"):
    return ("relay", "--from", "peer-project", "--kind", kind, "--title",
            "upgrade fails on ring20-dev.lan", "--body-file", str(body), *extra)


def calls(stub):
    p = stub / "calls.log"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


@pytest.mark.parametrize("kind", ["field-report", "consult", "notice", "reply", "question"])
def test_relay_refuses_other_kinds(env, kind):
    e, stub, ledger, body = env
    r = op(e, *relay_args(body, "--post", "--approved-by-operator", "X", kind=kind))
    assert r.returncode != 0 and "stay on the sidecar" in r.stderr
    assert calls(stub) == [] and not (ledger / "relayed.jsonl").exists()


def test_default_is_a_dry_run_that_prints_the_exact_issue(env):
    e, stub, ledger, body = env
    r = op(e, *relay_args(body))
    assert r.returncode == 0, r.stderr
    assert "DRY RUN: nothing posted" in r.stdout
    assert calls(stub) == [] and not (ledger / "relayed.jsonl").exists()
    sys.path.insert(0, str(ROOT / "lib"))
    import issues
    os.environ["FW_ISSUES_REPO"] = "o/r"
    try:
        it = issues.relay_issue("peer-project", "bug", "upgrade fails on ring20-dev.lan", REPORT,
                                repo_roots=[str(ROOT)])
    finally:
        os.environ.pop("FW_ISSUES_REPO", None)
    printed = r.stdout.split("----- body -----\n", 1)[1].split("----- end body -----", 1)[0]
    assert printed == it["body"]
    assert f"title: {it['title']}" in r.stdout and f"digest: {it['digest']}" in r.stdout
    assert printed.startswith("source project: peer-project\n")
    for leaked in ("ring20-dev", "192.168", "alice", "/var/log"):
        assert leaked not in r.stdout
    # the printed approval command comes from the fw command builder
    assert f"cd {ROOT} && bin/fw issues approve RELAY-{it['digest'][:12]} --stage relay" in r.stdout


def test_post_under_agent_control_is_refused_without_approval(env):
    e, stub, ledger, body = env
    r = agent(e, *relay_args(body, "--post", "--approved-by-operator", "RELAY-anything"))
    assert r.returncode != 0 and "operator approval of this exact text" in r.stderr
    assert calls(stub) == [] and not (ledger / "relayed.jsonl").exists()


def test_post_needs_a_ref_even_for_the_operator(env):
    e, stub, _, body = env
    r = op(e, *relay_args(body, "--post"))
    assert r.returncode != 0 and "--approved-by-operator" in r.stderr and calls(stub) == []


def test_agent_cannot_record_a_relay_approval(env):
    e, _, ledger, _ = env
    r = agent(e, "approve", "RELAY-1", "--stage", "relay", "--digest", "a" * 64, "--i-am-human")
    assert r.returncode != 0 and "operator action" in r.stderr
    assert not (ledger / "approvals.jsonl").exists()


def _digest(stdout):
    return next(x.split(": ", 1)[1] for x in stdout.splitlines() if x.startswith("digest: "))


def test_approved_post_files_once_and_other_digests_do_not_count(env):
    e, stub, ledger, body = env
    d = _digest(op(e, *relay_args(body)).stdout)
    # an approval for different text does not cover this one
    assert op(e, "approve", "RELAY-other", "--stage", "relay", "--digest", "b" * 64).returncode == 0
    r = agent(e, *relay_args(body, "--post", "--approved-by-operator", "RELAY-other"))
    assert r.returncode != 0 and calls(stub) == []
    # the operator approves the exact text; the agent may then file it (stubbed gh)
    assert op(e, "approve", "RELAY-ok", "--stage", "relay", "--digest", d).returncode == 0
    r = agent(e, *relay_args(body, "--post", "--approved-by-operator", "RELAY-ok"))
    assert r.returncode == 0, r.stderr
    assert "filed #4242" in r.stdout
    create = [c for c in calls(stub) if c[:2] == ["issue", "create"]]
    assert len(create) == 1 and "bug,relayed" in create[0]
    assert (stub / "body.txt").read_text().startswith("source project: peer-project\n")
    row = json.loads((ledger / "relayed.jsonl").read_text().splitlines()[0])
    assert row["issue"] == 4242 and row["digest"] == d and row["source_project"] == "peer-project"
    # filing the same text again is refused as already filed
    r = agent(e, *relay_args(body, "--post", "--approved-by-operator", "RELAY-ok"))
    assert r.returncode == 0 and "already filed" in r.stdout
    assert len([c for c in calls(stub) if c[:2] == ["issue", "create"]]) == 1
