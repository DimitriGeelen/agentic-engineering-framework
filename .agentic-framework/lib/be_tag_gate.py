#!/usr/bin/env python3
"""be_tag_gate.py — hold the field-test announcement of a be-tag that carries a merged outside
change to protected files until one credential-free throwaway run has passed (T-5595).

Operator ruling 2026-12-05 (decision 2 of the T-5577 brief, answer "1"): when a be-tag contains a
merged outside change that touches protected files, the tag is first upgraded and tested once in a
disposable environment with no credentials and no reach to anything that matters; peers are asked
to field-test only after that passes.

Detection (``scan``): the commits in <previous v*-tag>..<tag>. A commit counts when
  1. its own change (against its first parent) touches a protected path — the ONE list,
     lib/protected_paths.py (T-5581), which fails closed on anything unclassified; and
  2. GitHub places it in a merged pull request — verified PR membership, the same GitHub calls as
     lib/outside_commits.py (T-5580): the commit-to-PR association, the PR's merge commit or the
     PR's commit list. A PR number in a subject is only a hint. Author e-mail plays no part.
A commit GitHub has never seen was made on this host and is not an outside change. A commit that
changes only documentation is not judged at all (no GitHub call).

Fails closed: when the range cannot be read, the project has the outside-intake policy but no
GitHub repository to ask, or GitHub cannot answer for a commit that touches protected paths, the
verdict is "cannot decide" and the announcement is held. A passing run record settles it either way.

Record (``record``, written by lib/be-throwaway-run.sh): one JSON line per run in
.context/releases/throwaway-runs.jsonl, bound to the tag AND the commit it names.

CLI:
  be_tag_gate.py scan <tag> [--since REV] [--json]     0 not required, 1 required, 2 cannot decide
  be_tag_gate.py announce <tag> [--since REV] [--bypass --reason R [--i-am-human]]
                                                       0 announce, 1 held (run required), 2 held
                                                       (cannot decide), 3 usage / refused bypass
  be_tag_gate.py record <tag> --result pass|fail --engine E --image I --tests T [--log P]

Bypass: --bypass --reason "<why>" is the operator's. It is refused when CLAUDECODE=1 unless
--i-am-human is also given, and every use is logged Tier 2 to .context/working/.gate-bypass-log.yaml.

Env: PROJECT_ROOT, FW_GH_BIN, FW_GITHUB_REPO, FW_INTERNAL_IDENTITIES (as lib/outside_commits.py),
FW_THROWAWAY_LEDGER (default .context/releases/throwaway-runs.jsonl).
"""
from __future__ import annotations

import datetime
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import outside_commits as oc  # noqa: E402  (T-5580: verified PR membership)
import protected_paths as pp  # noqa: E402  (T-5581: the protected-path list)
from fw_command import user_command  # noqa: E402  (T-5302: printed fw commands)

NOT_REQUIRED, REQUIRED, UNDECIDED = "not-required", "required", "cannot-decide"

DOES_NOT_PROVE = (
    "A pass shows that this tag initialised and upgraded a fixture consumer and passed the "
    "consumer-facing upgrade tests in a fresh container with no credentials and no network. It "
    "does not prove the change is safe on a peer's host: code can behave differently when "
    "credentials, network, a real project, another date or another command path are present, "
    "and it says nothing about later peer runs.")


def _root() -> Path:
    return Path(os.environ.get("PROJECT_ROOT") or Path.cwd())


def ledger_path() -> Path:
    env = os.environ.get("FW_THROWAWAY_LEDGER")
    return Path(env) if env else _root() / ".context" / "releases" / "throwaway-runs.jsonl"


def tag_commit(tag: str) -> str:
    if not tag or tag.startswith("-"):
        raise oc.CheckError(f"not a tag: {tag!r}")
    sha = oc._git("rev-parse", "--verify", "-q", f"refs/tags/{tag}^{{commit}}", check=False).strip()
    if not sha:
        raise oc.CheckError(f"tag {tag} does not exist here")
    return sha


def previous_tag(commit: str) -> str:
    """The nearest v* tag (be-tag OR release, so deliberately not release_tags_describe, which
    excludes -be tags) on the history strictly before ``commit``: fewest commits away."""
    tags = oc._git("tag", "--merged", f"{commit}^", "-l", "v[0-9]*", check=False).split()
    best, prev = None, ""
    for t in tags:
        n = oc._git("rev-list", "--count", f"refs/tags/{t}..{commit}^", check=False).strip()
        if n.isdigit() and (best is None or int(n) < best):
            best, prev = int(n), t
    if not prev:
        raise oc.CheckError(f"no earlier v* tag before {commit[:12]}: pass --since <rev>")
    return prev


def _judge(repo: str, c: dict, hints: list[int], cache: dict) -> tuple[str, str, int | None]:
    """(verdict, reason, pr) for one commit that touches protected paths."""
    on_gh, why = oc.commit_on_github(repo, c["sha"])
    if on_gh is False:
        return NOT_REQUIRED, "made on this host (GitHub has never seen it)", None
    if on_gh is None:
        return UNDECIDED, f"GitHub could not be asked ({why})", None
    containing, why = oc.prs_containing(repo, c["sha"])
    if containing is None:
        return UNDECIDED, f"GitHub could not say which pull requests hold it ({why})", None
    if containing:
        return REQUIRED, f"GitHub places it in merged pull request #{containing[0]}", containing[0]
    for n in hints:
        who, msha, why = oc.pr_info(repo, n, cache)
        if who is None:
            return UNDECIDED, f"names PR #{n}, which GitHub could not confirm ({why})", n
        if not who:
            continue
        if msha == c["sha"]:
            return REQUIRED, f"merge commit of merged pull request #{n}", n
        shas, why = oc.pr_commit_shas(repo, n, cache)
        if shas is None:
            return UNDECIDED, f"PR #{n} membership could not be read ({why})", n
        if c["sha"] in shas:
            return REQUIRED, f"GitHub lists it in merged pull request #{n}", n
    return NOT_REQUIRED, "not part of any merged pull request", None


def scan(tag: str, since: str = "") -> dict:
    """The verdict for one tag. Never raises: an error is a "cannot decide" verdict."""
    out = {"tag": tag, "verdict": UNDECIDED, "since": since, "commit": "", "commits": [], "reason": ""}
    try:
        commit = tag_commit(tag)
        out["commit"] = commit
        since = since or previous_tag(commit)
        out["since"] = since
        if not oc._git("rev-parse", "--verify", "-q", f"{since}^{{commit}}", check=False).strip():
            raise oc.CheckError(f"{since} is not a commit here")
        if not oc.policy_path().is_file():
            out.update(verdict=NOT_REQUIRED,
                       reason=f"outside intake not configured (no {oc.policy_path().name})")
            return out
        commits = oc._read_commits([commit, f"^{since}"])
        touching = []
        for c in commits:
            base = f"{c['sha']}^1" if c["parents"] else ""
            if not base:
                prot = [{"path": "(root commit)", "reason": pp.CANNOT_CLASSIFY}]
            else:
                try:
                    paths, modes = pp.diff_paths(base, c["sha"], str(_root()))
                    prot = pp.assess(paths, modes)["protected"]
                except pp.DiffError as e:
                    prot = [{"path": "(unreadable diff)", "reason": f"{pp.CANNOT_CLASSIFY}: {e}"}]
            if prot:
                touching.append((c, prot))
        if not touching:
            out.update(verdict=NOT_REQUIRED,
                       reason=f"{len(commits)} commit(s) since {since}; none touches a protected path")
            return out
        repo = oc.github_repo()
        if not repo:
            raise oc.CheckError("no github.com remote to ask which commits came through a pull request")
        via = oc._via_merge(commits)
        cache: dict = {}
        with ThreadPoolExecutor(max_workers=8) as ex:
            verdicts = list(ex.map(
                lambda t: _judge(repo, t[0], oc._hints(t[0]) or ([via[t[0]["sha"]]] if t[0]["sha"] in via else []),
                                 cache), touching))
        for (c, prot), (v, why, pr) in zip(touching, verdicts):
            if v == NOT_REQUIRED:
                continue
            out["commits"].append({"sha": c["sha"], "short": c["sha"][:9], "subject": c["subject"],
                                   "verdict": v, "reason": why, "pr": pr,
                                   "protected": [p["path"] for p in prot][:20]})
        req = [x for x in out["commits"] if x["verdict"] == REQUIRED]
        und = [x for x in out["commits"] if x["verdict"] == UNDECIDED]
        if req:
            out.update(verdict=REQUIRED, reason=f"{len(req)} merged outside change(s) touch protected paths")
        elif und:
            out.update(verdict=UNDECIDED, reason=f"{len(und)} commit(s) touching protected paths could not be "
                                                 "checked against GitHub")
        else:
            out.update(verdict=NOT_REQUIRED, reason=f"{len(touching)} commit(s) touch protected paths; "
                                                    "none came through a merged pull request")
    except oc.CheckError as e:
        out.update(verdict=UNDECIDED, reason=str(e))
    return out


def passing_record(tag: str, commit: str) -> dict | None:
    """The newest ledger row for ``tag`` at ``commit``; returned only when its result is pass."""
    path = ledger_path()
    if not path.is_file():
        return None
    last = None
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("tag") == tag and row.get("commit") == commit:
            last = row
    return last if last and last.get("result") == "pass" and last.get("network") == "none" else None


def _log_bypass(tag: str, reason: str, verdict: str) -> None:
    log = _root() / ".context" / "working" / ".gate-bypass-log.yaml"
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    esc = reason.replace("'", "''").replace("\n", " ")
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as fh:
        fh.write(f"- timestamp: '{ts}'\n  gate: 'be-tag-throwaway-run'\n  tier: 2\n  tag: '{tag}'\n"
                 f"  verdict: '{verdict}'\n  flag: '--bypass'\n  caller: 'fw release be-announce'\n"
                 f"  rationale: '{esc}'\n")


def _cmd(args: str) -> str:
    return user_command(args, str(_root()))


def _hold_message(res: dict) -> str:
    tag = res["tag"]
    lines = []
    if res["verdict"] == REQUIRED:
        lines.append(f"HELD: do not ask field projects to test {tag} yet. It carries a merged outside "
                     f"change to protected files (since {res['since']}):")
    else:
        lines.append(f"HELD: cannot decide whether {tag} carries a merged outside change to protected "
                     f"files ({res['reason']}). The announcement is held until it can:")
    for x in res["commits"][:15]:
        pr = f" PR #{x['pr']}" if x["pr"] is not None else ""
        lines.append(f"  {x['short']}{pr} \"{x['subject'][:70]}\": {x['reason']}; "
                     f"protected: {', '.join(x['protected'][:4])}")
    lines += [
        "  Operator ruling 2026-12-05 (T-5577 decision 2): such a tag is first run once with no "
        "credentials; peers test after it passes.",
        f"  Next: {_cmd(f'release throwaway-run {tag}')}   (fresh container, --network none, records the result)",
        f"  Then: {_cmd(f'release be-announce {tag}')}",
    ]
    if res["verdict"] == UNDECIDED:
        lines.append("  Or make `gh auth status` pass so GitHub can be asked, and re-run be-announce.")
    lines.append(f"  Operator only: {_cmd(f'release be-announce {tag}')} --bypass --reason \"<why>\" "
                 "(logged Tier 2; refused to agents)")
    return "\n".join(lines)


def announce(tag: str, since: str = "", bypass: bool = False, reason: str = "",
             human: bool = False) -> tuple[int, str]:
    if bypass:
        if not reason.strip():
            return 3, "be-announce: --bypass needs --reason \"<why>\""
        if os.environ.get("CLAUDECODE") == "1" and not human:
            return 3, ("be-announce: --bypass is the operator's decision and is refused under agent "
                       "control. Run the throwaway run instead: " + _cmd(f"release throwaway-run {tag}"))
    try:
        commit = tag_commit(tag)
    except oc.CheckError as e:
        return 2, f"HELD: {e}"
    rec = passing_record(tag, commit)
    if rec:
        return 0, (f"Throwaway run passed for {tag} at {commit[:12]} ({rec.get('finished', '?')}, "
                   f"{rec.get('engine', '?')} {rec.get('image', '?')}); field projects may be asked to test.")
    res = scan(tag, since)
    if res["verdict"] == NOT_REQUIRED:
        return 0, f"No throwaway run needed for {tag}: {res['reason']}."
    if bypass:
        _log_bypass(tag, reason, res["verdict"])
        return 0, (f"BYPASS (operator, logged Tier 2): announcing {tag} without a throwaway run. "
                   f"Verdict was {res['verdict']}: {res['reason']}.")
    return (1 if res["verdict"] == REQUIRED else 2), _hold_message(res)


def record(tag: str, result: str, engine: str, image: str, tests: str, log: str, started: str) -> dict:
    if result not in ("pass", "fail"):
        raise oc.CheckError("--result must be pass or fail")
    commit = tag_commit(tag)
    row = {"tag": tag, "commit": commit, "result": result, "engine": engine, "image": image,
           "network": "none", "credentials": "none", "tests": tests, "log": log,
           "started": started,
           "finished": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "task": "T-5595", "does_not_prove": DOES_NOT_PROVE}
    path = ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, sort_keys=True) + "\n")
    return row


def _opt(argv: list[str], flag: str, default: str = "") -> str:
    if flag in argv:
        i = argv.index(flag)
        if i + 1 < len(argv):
            return argv[i + 1]
        raise SystemExit(f"{flag} needs a value")
    return default


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("scan", "announce", "record"):
        print((__doc__ or "").split("CLI:", 1)[-1].split("Bypass:", 1)[0].rstrip(), file=sys.stderr)
        return 3
    cmd, tag = argv[0], argv[1]
    try:
        if cmd == "scan":
            res = scan(tag, _opt(argv, "--since"))
            if "--json" in argv:
                print(json.dumps(res, indent=2))
            else:
                print(f"{tag}: {res['verdict']} — {res['reason']}")
                for x in res["commits"]:
                    print(f"  {x['verdict']} {x['short']} {x['subject'][:70]}: {x['reason']}")
            return {NOT_REQUIRED: 0, REQUIRED: 1}.get(res["verdict"], 2)
        if cmd == "announce":
            rc, msg = announce(tag, _opt(argv, "--since"), "--bypass" in argv, _opt(argv, "--reason"),
                               "--i-am-human" in argv)
            print(msg, file=sys.stdout if rc == 0 else sys.stderr)
            return rc
        row = record(tag, _opt(argv, "--result"), _opt(argv, "--engine"), _opt(argv, "--image"),
                     _opt(argv, "--tests"), _opt(argv, "--log"), _opt(argv, "--started"))
        print(f"recorded: {row['tag']} {row['commit'][:12]} {row['result']} -> {ledger_path()}")
        return 0 if row["result"] == "pass" else 1
    except oc.CheckError as e:
        print(f"be_tag_gate: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
