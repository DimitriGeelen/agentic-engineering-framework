"""T-5602: the outside-PR intake (`fw issues sync`) records pr_paths: on the PR's task, so the
T-5581 protected-path rating applies; an incomplete read rates the task high.

Hermetic: a stub gh on PATH answers the pull-request list, the REST file list and `gh pr diff`
from JSON/text files in a temp directory. No network, no GitHub calls, no PR code fetched.
`T5602_LIB` points the sync at another lib/ (used once to show the gap on the pre-fix code).
"""
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
LIB = Path(os.environ.get("T5602_LIB") or ROOT / "lib")
sys.path.insert(0, str(ROOT / "lib"))
import pr_intake_paths as pip  # noqa: E402
import review_policy as rp  # noqa: E402

WRAP = ("import sys; sys.path.insert(0, %r); import issues; issues._agent_ancestry = lambda: False; "
        "sys.exit(issues.main(sys.argv[1:]))" % str(LIB))

GH_STUB = r'''#!/usr/bin/env python3
import json, os, sys
d = os.environ["STUB_DIR"]
args = sys.argv[1:]
open(os.path.join(d, "calls.log"), "a").write(json.dumps(args) + "\n")
def rd(name, default=None):
    p = os.path.join(d, name)
    return open(p).read() if os.path.exists(p) else default
if args[:2] == ["issue", "list"]:
    print("[]"); sys.exit(0)
if args[:2] == ["pr", "list"]:
    prs = json.loads(rd("prs.json", "[]"))
    if args[args.index("--state") + 1] == "open":
        prs = [p for p in prs if p["state"] == "OPEN"]
    print(json.dumps(prs)); sys.exit(0)
if args[:2] == ["api", "user"]:
    print("maint"); sys.exit(0)
if args[:2] == ["pr", "diff"]:
    t = rd("diff-%s.txt" % args[2])
    if t is None:
        sys.stderr.write("HTTP 406: diff too large\n"); sys.exit(1)
    sys.stdout.write(t); sys.exit(0)
if args[0] == "api" and args[1] == "--paginate":
    n = args[2].split("/")[4]
    files = rd("files-%s.json" % n)
    if files is None:
        sys.stderr.write("HTTP 500\n"); sys.exit(1)
    for f in json.loads(files):
        print(json.dumps([f[0], f[1] if len(f) > 1 else ""]))
    sys.exit(0)
if args[0] == "api" and "/pulls/" in args[1]:
    n = args[1].split("/")[-1]
    c = rd("count-%s" % n)
    if c is None:
        files = rd("files-%s.json" % n)
        c = str(len(json.loads(files))) if files else "0"
    print(c); sys.exit(0)
sys.exit(9)
'''

TASK = """---
id: T-5301
name: "Doctor watchtower remedy"
description: x
status: started-work
workflow_type: build
owner: agent
tags: [ui]
components: []
---

# T-5301

## Context
body
"""


def block(path, mode="100644", new=False, prev=None):
    a = prev or path
    head = f"diff --git a/{a} b/{path}\n"
    if new:
        head += f"new file mode {mode}\nindex 0000000..1111111\n"
    elif prev:
        head += f"similarity index 90%\nrename from {prev}\nrename to {path}\nindex 1..2 {mode}\n"
    else:
        head += f"index 1111111..2222222 {mode}\n"
    return head + f"--- a/{a}\n+++ b/{path}\n@@ -1 +1 @@\n-x\n+y\n"


@pytest.fixture
def env(tmp_path):
    stub = tmp_path / "stub"
    stub.mkdir()
    bindir = tmp_path / "bin"
    bindir.mkdir()
    gh = bindir / "gh"
    gh.write_text(GH_STUB)
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    project = tmp_path / "project"
    (project / ".tasks" / "active").mkdir(parents=True)
    (project / ".tasks" / "completed").mkdir(parents=True)
    task = project / ".tasks" / "active" / "T-5301-doctor-watchtower-remedy.md"
    task.write_text(TASK)
    ledger = tmp_path / "issues"
    ledger.mkdir()
    (ledger / "intake.jsonl").write_text(
        json.dumps({"issue": 68, "stage": "in-progress", "tasks": ["T-5301"]}) + "\n"
        + json.dumps({"issue": 70, "stage": "in-progress", "tasks": ["T-5302"]}) + "\n")
    (project / ".tasks" / "completed" / "T-5302-done.md").write_text(TASK.replace("T-5301", "T-5302"))
    e = dict(os.environ, PATH=f"{bindir}:{os.environ['PATH']}", STUB_DIR=str(stub),
             FW_ISSUES_DIR=str(ledger), FW_ISSUES_REPO="o/r", PROJECT_ROOT=str(project),
             FW_ISSUES_PR_PROCESS_COMMENT="0", FW_ISSUES_DECISIONS_STANDING_PERMISSION="0")
    for k in ("CLAUDECODE", "AI_AGENT", "CLAUDE_CODE_ENTRYPOINT"):
        e.pop(k, None)
    return e, stub, task


def pr(n, author="contrib", state="OPEN", body="Fixes #68\n"):
    return {"number": n, "author": {"login": author}, "state": state, "body": body,
            "statusCheckRollup": [], "mergeCommit": None, "comments": []}


def put(stub, prs, files=None, diffs=None, counts=None):
    (stub / "prs.json").write_text(json.dumps(prs))
    for n, fl in (files or {}).items():
        (stub / f"files-{n}.json").write_text(json.dumps(fl))
    for n, d in (diffs or {}).items():
        (stub / f"diff-{n}.txt").write_text(d)
    for n, c in (counts or {}).items():
        (stub / f"count-{n}").write_text(str(c))


def sync(e, *extra):
    r = subprocess.run([sys.executable, "-c", WRAP, "sync", *extra], env=e,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r


def fm(task):
    return yaml.safe_load(task.read_text().split("---\n")[1])


def calls(stub):
    p = stub / "calls.log"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


# ── reproduction: the intake records the paths and the rating rises ────────────────────────────

def test_sync_records_pr_paths_and_protected_path_rates_high(env):
    e, stub, task = env
    put(stub, [pr(116)], files={116: [["docs/a.md"], ["CLAUDE.md"]]},
        diffs={116: block("docs/a.md") + block("CLAUDE.md")})
    r = sync(e)
    f = fm(task)
    assert f.get("pr_paths") == ["CLAUDE.md", "docs/a.md"], r.stdout
    assert f["prs"] == [116] and "pr_paths_error" not in f and "pr_modes" not in f
    assert "T-5301: recorded PR paths for #116: 2 path(s)" in r.stdout
    imp = rp.impact(f, [])
    assert imp["tier"] == "high" and any("CLAUDE.md" in x for x in imp["reasons"])
    # the body below the frontmatter is unchanged; a second sync writes nothing new
    assert task.read_text().endswith("## Context\nbody\n")
    before = task.read_text()
    assert "PR paths current" in sync(e).stdout and task.read_text() == before


def test_prs_field_counts_as_outside_without_the_tag(env):
    e, stub, task = env
    put(stub, [pr(116)], files={116: [["docs/a.md"]]}, diffs={116: block("docs/a.md")})
    sync(e)
    f = fm(task)
    assert "outside-contributor" not in f["tags"]
    imp = rp.impact(f, [])
    assert imp["inputs"]["outside_contributor"] is True
    # negative control: documentation only stays at the T-5364 level, not raised by paths
    assert imp["tier"] == "medium" and imp["inputs"]["protected_paths"] == []


def test_union_never_shrinks_and_rename_records_both_sides(env):
    e, stub, task = env
    put(stub, [pr(116)], files={116: [["docs/a.md"], ["CLAUDE.md"]]},
        diffs={116: block("docs/a.md") + block("CLAUDE.md")})
    sync(e)
    put(stub, [pr(116)], files={116: [["docs/b.md", "docs/old.md"]]},
        diffs={116: block("docs/b.md", prev="docs/old.md")})
    sync(e)
    assert fm(task)["pr_paths"] == ["CLAUDE.md", "docs/a.md", "docs/b.md", "docs/old.md"]


# ── fail closed ─────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("case", ["files-fail", "count-mismatch", "diff-fail", "extra-block",
                                  "missing-block", "duplicate-block", "quoted-path"])
def test_incomplete_read_records_error_and_rates_high(env, case):
    e, stub, task = env
    files = {116: [["docs/a.md"], ["docs/b.md"]]}
    diffs = {116: block("docs/a.md") + block("docs/b.md")}
    counts = {}
    if case == "files-fail":
        files = {}
        counts = {116: 2}
    elif case == "count-mismatch":
        counts = {116: 3001}
    elif case == "diff-fail":
        diffs = {}
    elif case == "extra-block":
        diffs[116] += block("CLAUDE.md")
    elif case == "missing-block":
        diffs[116] = block("docs/a.md")
    elif case == "duplicate-block":
        diffs[116] += block("docs/a.md")
    elif case == "quoted-path":
        diffs[116] = block("docs/a.md") + block("docs/b.md").replace(
            "diff --git a/docs/b.md b/docs/b.md", 'diff --git "a/docs/b.md" "b/docs/b.md"')
    put(stub, [pr(116)], files=files, diffs=diffs, counts=counts)
    r = sync(e)
    f = fm(task)
    assert f.get("pr_paths_error", "").startswith("PR #116: "), (case, r.stdout)
    assert f["prs"] == [116] and f.get("pr_paths") == []
    assert "paths unreadable" in r.stdout
    imp = rp.impact(f, [])
    assert imp["tier"] == "high" and any("cannot classify" in x for x in imp["reasons"])


def test_error_keeps_earlier_paths_and_a_later_complete_read_clears_it(env):
    e, stub, task = env
    put(stub, [pr(116)], files={116: [["CLAUDE.md"]]}, diffs={116: block("CLAUDE.md")})
    sync(e)
    (stub / "diff-116.txt").unlink()
    sync(e)
    f = fm(task)
    assert f["pr_paths"] == ["CLAUDE.md"] and "pr_paths_error" in f
    (stub / "diff-116.txt").write_text(block("CLAUDE.md"))
    sync(e)
    assert "pr_paths_error" not in fm(task)


@pytest.mark.parametrize("mode", ["120000", "100755", "160000"])
def test_non_plain_mode_is_recorded_and_protected(env, mode):
    e, stub, task = env
    put(stub, [pr(116)], files={116: [["docs/a.md"]]}, diffs={116: block("docs/a.md", mode, new=True)})
    sync(e)
    f = fm(task)
    assert f["pr_modes"] == {"docs/a.md": mode}
    imp = rp.impact(f, [])
    assert imp["tier"] == "high" and any("docs/a.md" in x for x in imp["reasons"])


def test_block_without_mode_is_unknown_and_protected(env):
    e, stub, task = env
    d = "diff --git a/docs/a.md b/docs/a.md\nsimilarity index 100%\n"
    put(stub, [pr(116)], files={116: [["docs/a.md"]]}, diffs={116: d})
    sync(e)
    f = fm(task)
    assert f["pr_modes"] == {"docs/a.md": "unknown"}
    assert rp.impact(f, [])["tier"] == "high"


def test_policy_fails_closed_on_malformed_modes():
    base = {"name": "x", "tags": [], "prs": [1], "pr_paths": ["docs/a.md"]}
    assert rp.impact(base, [])["tier"] == "medium"
    assert rp.impact({**base, "pr_modes": "120000"}, [])["tier"] == "high"
    assert rp.impact({**base, "pr_paths_error": "PR #1: x"}, [])["tier"] == "high"


# ── negative controls ───────────────────────────────────────────────────────────────────────────

def test_dry_run_writes_nothing(env):
    e, stub, task = env
    put(stub, [pr(116)], files={116: [["CLAUDE.md"]]}, diffs={116: block("CLAUDE.md")})
    before = task.read_text()
    r = sync(e, "--dry-run")
    assert task.read_text() == before and "would record PR paths for #116" in r.stdout


def test_internal_closed_unlinked_and_completed_are_not_touched(env):
    e, stub, task = env
    done = task.parent.parent / "completed" / "T-5302-done.md"
    before, before_done = task.read_text(), done.read_text()
    put(stub, [pr(120, author="o"), pr(121, state="MERGED"), pr(122, body="no link"),
               pr(123, body="Fixes #70\n")],
        files={n: [["CLAUDE.md"]] for n in (120, 121, 122, 123)},
        diffs={n: block("CLAUDE.md") for n in (120, 121, 122, 123)})
    sync(e)
    assert task.read_text() == before and done.read_text() == before_done
    assert not any(c[:2] == ["pr", "diff"] for c in calls(stub))


def test_only_text_reads_no_pr_code_fetch(env):
    e, stub, task = env
    put(stub, [pr(116)], files={116: [["docs/a.md"]]}, diffs={116: block("docs/a.md")})
    sync(e)
    pr_calls = [c for c in calls(stub) if c[:2] not in (["issue", "list"], ["pr", "list"],
                                                        ["api", "user"])]
    assert pr_calls and all(c[0] == "api" and "-X" not in c or c[:2] == ["pr", "diff"]
                            for c in pr_calls)
    assert not any("checkout" in c or "pull/" in " ".join(c) for c in calls(stub))


def test_no_frontmatter_task_is_reported_not_written(env):
    e, stub, task = env
    task.write_text("x")
    put(stub, [pr(116)], files={116: [["CLAUDE.md"]]}, diffs={116: block("CLAUDE.md")})
    r = sync(e)
    assert task.read_text() == "x" and "WARN T-5301: no readable frontmatter" in r.stdout


def test_parse_diff_modes_unit():
    files = [("b.md", "a.md"), ("c.sh", "")]
    d = block("b.md", prev="a.md") + block("c.sh", "100755")
    assert pip.parse_diff_modes(d, files) == {"b.md": "100644", "a.md": "100644", "c.sh": "100755"}
    with pytest.raises(pip.ReadError):
        pip.parse_diff_modes(block("c.sh"), files)
