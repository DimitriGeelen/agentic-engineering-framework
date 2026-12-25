#!/usr/bin/env python3
"""Outside-commit alarm (T-5049, requirement R-58).

Every commit on the development branch after a recorded baseline whose author is not an
internal identity (policy/internal-identities.yaml) is an OUTSIDE commit. It is accepted only
when it arrived through a GitHub pull request that the operator merged:

  - GitHub places it in a pull request (its commit-to-PR association, the PR's merge commit,
    or the PR's commit list), and that PR's merged_by.login is the operator's login.
    A "(#N)" subject or a "Merge pull request #N" title is only a HINT of which PR to ask
    about; on its own it proves nothing (T-5580).

  outside_commits.py audit [--json] [--branch bleeding-edge] [--push-range "A..B C..D"]

With a push range (the flag, or FW_PUSH_RANGE exported by the pre-push hook) the commits the
push sends are ALSO judged, by provenance and never by author e-mail (check_pushed, T-5580),
and every "could not verify" becomes a FAIL: a push the check cannot decide is refused.

Exit: 0 clean, 1 only WARN (could not verify — never counted as OK; plain audit only), 2 any
FAIL, 3 the check could not run (git error, bad policy, bad range). No policy file = not
configured, exit 0.

Env: FW_INTERNAL_IDENTITIES (policy path), FW_GH_BIN (gh binary, tests stub it),
FW_AEF_ALLOWED_SIGNERS (default policy/aef-allowed-signers; absent = no signature path),
FW_PUSH_RANGE (set by the pre-push hook),
FW_GITHUB_REPO (owner/repo; default parsed from the github.com remote), PROJECT_ROOT.
Stdlib only; gh is called only for outside commits (branch) and for pushed commits (push range).
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
import time
import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import commit_records  # noqa: E402

PROJECT = Path(os.environ.get("PROJECT_ROOT") or Path.cwd())
# T-5803: a PR reference anywhere in the subject ("T-5301 (#68): …" as well as a
# squash title's trailing "(#68)"). Only a hint: GitHub must still bind the commit.
_SQUASH = re.compile(r"\(#(\d+)\)")
_MERGE_PR = re.compile(r"^Merge pull request #(\d+)\b")


class CheckError(Exception):
    pass


def _text(raw: bytes) -> str:
    """git's output as text, nothing lost: a byte that is not UTF-8 becomes a surrogate, which turns
    back into that byte when the text is given to git again (T-5892)."""
    return raw.decode("utf-8", "surrogateescape")


def _git(*args: str, check: bool = True) -> str:
    try:
        p = subprocess.run(["git", "-C", str(PROJECT), *args], capture_output=True, timeout=60,
                           env=commit_records.env())
    except (OSError, subprocess.SubprocessError) as e:
        raise CheckError(f"git {' '.join(args[:2])} could not run: {e}")
    if check and p.returncode != 0:
        raise CheckError(f"git {' '.join(args[:3])} failed: "
                         f"{p.stderr.decode('utf-8', 'replace').strip()[:200]}")
    return _text(p.stdout) if p.returncode == 0 else ""


def policy_path() -> Path:
    env = os.environ.get("FW_INTERNAL_IDENTITIES")
    return Path(env) if env else PROJECT / "policy" / "internal-identities.yaml"


def load_policy(path: Path) -> dict:
    """Minimal parser for the flat policy shape: `key: value` scalars and `key:` + `- item` lists."""
    out: dict = {"internal_authors": []}
    key = None
    for raw in path.read_text().splitlines():
        line = raw.split(" #", 1)[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not line.strip():
            continue
        m = re.match(r"^([a-z_]+):\s*(.*)$", line)
        if m:
            key, val = m.group(1), m.group(2).strip().strip('"\'')
            if val:
                out[key] = val
                key = None
            else:
                out.setdefault(key, [])
            continue
        m = re.match(r"^\s+-\s+(.*)$", line)
        if m and key and isinstance(out.get(key), list):
            out[key].append(m.group(1).strip().strip('"\''))
            continue
        raise CheckError(f"{path}: cannot parse line: {raw!r}")
    for req in ("baseline_commit", "operator_github_login"):
        if not out.get(req):
            raise CheckError(f"{path}: missing {req}")
    return out


def is_internal(email: str, globs: list[str]) -> bool:
    e = email.lower()
    return any(fnmatch.fnmatchcase(e, g.lower()) for g in globs)


def github_repo() -> str:
    if os.environ.get("FW_GITHUB_REPO"):
        return os.environ["FW_GITHUB_REPO"]
    for line in _git("remote", "-v", check=False).splitlines():
        m = re.search(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?\s", line + " ")
        if m:
            return f"{m.group(1)}/{m.group(2)}"
    return ""


def _gh(args: list[str]) -> tuple[int | None, str, str]:
    """(rc, stdout, stderr) of one gh call; rc None when gh could not be started."""
    gh = os.environ.get("FW_GH_BIN", "gh")
    # T-5803: one retry after a short pause. Under host load or a transient GitHub
    # error a single failed call decided the verdict, and pushes were refused on it.
    pause = float(os.environ.get("FW_GH_RETRY_PAUSE", "3"))
    result: tuple[int | None, str, str] = (None, "", "gh not run")
    for attempt in (1, 2):
        try:
            p = subprocess.run([gh, *args], capture_output=True, text=True, timeout=30)
            result = (p.returncode, p.stdout, p.stderr)
        except (OSError, subprocess.SubprocessError) as e:
            result = (None, "", f"gh unavailable: {e}")
        if result[0] == 0 or attempt == 2:
            break
        time.sleep(pause)
    return result


def pr_info(repo: str, n: int, cache: dict) -> tuple[str | None, str, str]:
    """(merged_by login, merge_commit_sha, "") from GitHub; login "" = not merged.
    (None, "", reason) when unverified. T-5580: the merge sha is what binds a squash or
    merge commit to the PR; a subject that merely names the PR proves nothing."""
    if ("info", n) in cache:
        return cache[("info", n)]
    if not repo:
        res: tuple = (None, "", "no github.com remote to ask")
    else:
        rc, out, err = _gh(["api", f"repos/{repo}/pulls/{n}", "--jq",
                            '[(.merged_by.login // ""), (.merge_commit_sha // "")] | join(" ")'])
        if rc == 0:
            parts = out.split()
            login = parts[0] if parts else ""
            res = ("" if login in ("null", "") else login, parts[1] if len(parts) > 1 else "", "")
        else:
            res = (None, "", f"gh api failed: {(err or out).strip()[:120]}" if rc is not None else err)
    cache[("info", n)] = res
    return res


def pr_merged_by(repo: str, n: int, cache: dict) -> tuple[str | None, str]:
    """(login, "") when gh answered (login may be "" = not merged), (None, reason) when unverified."""
    who, _sha, why = pr_info(repo, n, cache)
    return who, why


def pr_commit_shas(repo: str, n: int, cache: dict) -> tuple[set | None, str]:
    """T-5580: the commits GitHub lists in PR n (its head commits), or (None, reason)."""
    if ("commits", n) in cache:
        return cache[("commits", n)]
    if not repo:
        res: tuple = (None, "no github.com remote to ask")
    else:
        rc, out, err = _gh(["api", "--paginate", f"repos/{repo}/pulls/{n}/commits", "--jq", ".[].sha"])
        if rc == 0:
            shas = set(out.split())
            res = (shas, "") if all(re.fullmatch(r"[0-9a-f]{40,64}", x) for x in shas) else \
                (None, f"unexpected gh answer: {out.strip()[:80]}")
        else:
            res = (None, f"gh api failed: {(err or out).strip()[:120]}" if rc is not None else err)
    cache[("commits", n)] = res
    return res


def prs_containing(repo: str, sha: str) -> tuple[list[int] | None, str]:
    """T-5155: (merged PR numbers that contain ``sha``, "") from GitHub, or (None, reason).
    Used only when no commit subject names a PR: a merge titled anything but
    "Merge pull request #N" otherwise left a properly merged PR's commit unattributed."""
    if not repo:
        return None, "no github.com remote to ask"
    rc, out, err = _gh(["api", f"repos/{repo}/commits/{sha}/pulls", "--jq",
                        '[.[] | select(.merged_at != null) | .number] | map(tostring) | join(" ")'])
    if rc is None:
        return None, err
    if rc != 0:
        return None, f"gh api failed: {(err or out).strip()[:120]}"
    try:
        return [int(x) for x in out.split()], ""
    except ValueError:
        return None, f"unexpected gh answer: {out.strip()[:80]}"


def commit_on_github(repo: str, sha: str) -> tuple[bool | None, str]:
    """T-5580: does GitHub hold this commit object at all (any branch or PR ref)?
    True / False ("No commit found", HTTP 422) / None (could not be decided)."""
    if not repo:
        return None, "no github.com remote to ask"
    rc, out, err = _gh(["api", f"repos/{repo}/commits/{sha}", "--jq", ".sha"])
    if rc is None:
        return None, err
    if rc == 0:
        return (True, "") if out.strip() == sha else (None, f"unexpected gh answer: {out.strip()[:80]}")
    text = (err or out)
    if "HTTP 422" in text or "No commit found" in text:
        return False, ""
    return None, f"gh api failed: {text.strip()[:120]}"


def approved_mergers(pol: dict) -> set[str]:
    """T-5821: logins whose PR merges accept an outside commit. The operator always; plus
    the policy's `approved_mergers` list when present (operator ruling D-1249, 2026-12-22:
    MikeEchoVoid is a maintainer). An absent list means the operator alone, as before."""
    names = {pol["operator_github_login"]}
    extra = pol.get("approved_mergers")
    if isinstance(extra, list):
        names |= {str(n).strip() for n in extra if str(n).strip()}
    return names


def verify_operator_pr(repo: str, sha: str, hints: list[int], login, cache: dict) -> dict:
    """T-5580: is ``sha`` part of a PR the operator merged, AS GITHUB RECORDS IT?

    Candidate PR numbers come from the subject / merge title (hints only) and from GitHub's
    own commit-to-PR association. A candidate counts only when GitHub says the operator merged
    it AND GitHub binds this commit to it (associated PR, the PR's merge commit, or one of the
    PR's commits). Returns {"status": ok|fail|unverified|none, "pr": N|None, "reason": str}."""
    key = ("contains", sha)
    if key not in cache:
        cache[key] = prs_containing(repo, sha)
    containing, why_c = cache[key]
    cands = list(dict.fromkeys(list(containing or []) + list(hints)))
    if not cands:
        if containing is None:
            return {"status": "unverified", "pr": None, "reason": f"GitHub could not be asked: {why_c}"}
        return {"status": "none", "pr": None, "reason": "not part of any merged PR"}
    unverified = None
    failed = None
    for n in cands:
        who, msha, why = pr_info(repo, n, cache)
        if who is None:
            unverified = unverified or (n, f"PR #{n} unverified ({why})")
            continue
        if not who:
            failed = failed or (n, f"PR #{n} is not recorded as merged")
            continue
        logins = {login} if isinstance(login, str) else set(login)
        if who not in logins:
            failed = failed or (n, f"PR #{n} merged by {who}, not an approved merger "
                                   f"({', '.join(sorted(logins))})")
            continue
        if (containing and n in containing) or msha == sha:
            return {"status": "ok", "pr": n, "reason": ""}
        shas, why = pr_commit_shas(repo, n, cache)
        if shas is None:
            unverified = unverified or (n, f"PR #{n} membership unverified ({why})")
            continue
        if sha in shas:
            return {"status": "ok", "pr": n, "reason": ""}
        failed = failed or (n, f"names PR #{n}, but GitHub does not place this commit in PR #{n}")
    if unverified:
        return {"status": "unverified", "pr": unverified[0], "reason": unverified[1]}
    if failed is None:  # unreachable: every candidate either returns or records a reason
        return {"status": "unverified", "pr": None, "reason": "no verdict reached"}
    return {"status": "fail", "pr": failed[0], "reason": failed[1]}


def _hints(c: dict) -> list[int]:
    """PR numbers the subject names, as candidates only (GitHub must bind the commit).

    T-5803: every "(#N)" in the subject, the trailing one first (GitHub's squash title
    appends the PR number at the end: "T-0004 (#3): fix thing (#7)" is PR #7), then the
    others in order ("T-5301 (#68): ..." names #68 mid-subject). A merge title counts too."""
    subj = c["subject"]
    if len(c["parents"]) >= 2:
        m = _MERGE_PR.match(subj)
        if m:
            return [int(m.group(1))]
    nums = [int(n) for n in _SQUASH.findall(subj)]
    trailing = re.search(r"\(#(\d+)\)\s*$", subj)
    if trailing:
        nums.insert(0, int(trailing.group(1)))
    return list(dict.fromkeys(nums))


def _read_commits(rev_args: list[str]) -> list[dict]:
    """Raises CheckError when git cannot answer, a record cannot be read or the repository does not
    hold its whole history (T-5892)."""
    try:
        commit_records.require_complete_history(PROJECT)
        rows = commit_records.ids_with_parents(PROJECT, *rev_args)
        recs = commit_records.read(PROJECT, [sha for sha, _ in rows])
    except (OSError, subprocess.SubprocessError) as e:
        raise CheckError(f"commit history could not be read: {e}")
    return [{"sha": sha, "parents": parents, "email": c.author_email, "name": c.author, "subject": c.subject}
            for (sha, parents), c in zip(rows, recs)]


def _via_merge(commits: list[dict]) -> dict[str, int]:
    """PR-number hints through "Merge pull request #N" merges (second-parent side only)."""
    via: dict[str, int] = {}
    for c in commits:
        m = _MERGE_PR.match(c["subject"])
        if m and len(c["parents"]) >= 2:
            for s in _git("rev-list", f"{c['parents'][0]}..{c['parents'][1]}").split():
                via.setdefault(s, int(m.group(1)))
    return via


def check(branch: str = "bleeding-edge") -> dict:
    """The full verdict. Raises CheckError when the check cannot run."""
    pol_path = policy_path()
    if not pol_path.is_file():
        return {"result": "not-configured", "summary": f"not configured (no {pol_path.name})", "alarms": []}
    pol = load_policy(pol_path)
    if not _git("rev-parse", "--verify", "-q", f"refs/heads/{branch}", check=False).strip():
        return {"result": "no-branch", "summary": f"branch {branch} not present", "alarms": []}
    base = pol["baseline_commit"]
    if not _git("rev-parse", "--verify", "-q", f"{base}^{{commit}}", check=False).strip():
        raise CheckError(f"baseline_commit {base} is not a commit in this repository")
    commits = _read_commits([f"{base}..refs/heads/{branch}"])
    globs = pol["internal_authors"]
    outside = [c for c in commits if not is_internal(c["email"], globs)]
    if not outside:
        return {"result": "ok", "alarms": [],
                "summary": f"no outside commits since baseline {base[:9]} ({len(commits)} commit(s) checked)"}

    via_merge = _via_merge(commits)
    repo, cache, alarms = github_repo(), {}, []
    login = approved_mergers(pol)  # T-5821: the operator plus any listed maintainer
    for c in outside:
        # T-5803: the merge that brought the commit in is stronger evidence than a PR
        # number its own subject mentions, so it is tried first; both stay candidates.
        hints = list(dict.fromkeys(([via_merge[c["sha"]]] if c["sha"] in via_merge else [])
                                   + _hints(c)))
        a = {"sha": c["sha"], "short": c["sha"][:9], "author": f"{c['name']} <{c['email']}>",
             "subject": c["subject"], "pr": hints[0] if hints else None}
        v = verify_operator_pr(repo, c["sha"], hints, login, cache)
        if v["status"] == "ok":
            continue
        a["pr"] = v["pr"] if v["pr"] is not None else a["pr"]
        if v["status"] == "none":
            a.update(level="FAIL", reason="pushed directly, not through a PR")
        elif v["status"] == "unverified" and not hints and v["pr"] is None:
            # T-5155: nothing names a PR and GitHub could not be asked: still FAIL.
            # T-5803: but say what is known. The check did not establish a direct
            # push; it could not confirm a PR. Retrying is the first remedy.
            a.update(level="FAIL", reason=("could not confirm it came through a PR: the subject names "
                                           f"none and GitHub did not answer ({v['reason']}); "
                                           "retry the push, and if it persists inspect the commit"))
        elif v["status"] == "unverified":
            a.update(level="WARN", reason=v["reason"])
        else:
            a.update(level="FAIL", reason=v["reason"])
        alarms.append(a)
    nf = sum(1 for a in alarms if a["level"] == "FAIL")
    nw = len(alarms) - nf
    result = "fail" if nf else ("warn" if nw else "ok")
    summary = (f"{len(outside)} outside commit(s) since baseline {base[:9]}: "
               f"{nf} FAIL, {nw} unverified, {len(outside) - len(alarms)} operator-merged")
    return {"result": result, "alarms": alarms, "summary": summary}


# ── T-5580: the commits a push actually sends, judged by provenance ──────────────────────
# The pre-push hook exports FW_PUSH_RANGE ("A..B C..D", one per pushed branch). Each commit
# in it that is not already on a trusted remote-tracking branch (or, T-5606, reachable from a
# tag a trusted remote holds at the same commit as here) is judged WITHOUT its author
# e-mail or subject text:
#   - signed with a key in the committed AEF allowed-signers file      -> accepted
#   - GitHub has never seen the commit object (made on this host)      -> accepted
#   - GitHub holds it, and places it in a PR the operator merged       -> accepted
#   - GitHub holds it otherwise (PR content, another branch)           -> FAIL
#   - GitHub cannot be asked / answers unexpectedly                    -> FAIL (fail closed)
# Residual (needs SI-6 signing, operator decision OD-1): content re-created as a NEW commit
# (cherry-pick, re-typed patch) is a commit GitHub has never seen.

_PR_MIRROR = re.compile(r"(^|/)(pr|pull|pulls|pull-requests|merge-requests|mr)([/-]|$)", re.I)


def aef_signers_path() -> Path:
    env = os.environ.get("FW_AEF_ALLOWED_SIGNERS")
    return Path(env) if env else PROJECT / "policy" / "aef-allowed-signers"


def aef_signed(sha: str) -> bool:
    """SSH signature by a key in the committed allowed-signers file. GPG signatures are not
    accepted: they verify against whatever keyring the host has, not a committed list."""
    path = aef_signers_path()
    if not path.is_file():
        return False
    raw = _git("cat-file", "commit", sha, check=False)
    if "\ngpgsig -----BEGIN SSH SIGNATURE-----" not in raw.split("\n\n", 1)[0]:
        return False
    try:
        p = subprocess.run(["git", "-C", str(PROJECT), "-c", f"gpg.ssh.allowedSignersFile={path}",
                            "verify-commit", sha], capture_output=True, timeout=30, env=commit_records.env())
    except (OSError, subprocess.SubprocessError):
        return False
    return p.returncode == 0


def trusted_remotes(repo: str) -> list[str]:
    """Remotes whose content is published by us: the project's own GitHub repo, or a remote not
    on github.com at all. A fork's remote is not trusted."""
    out = []
    for r in _git("remote", check=False).split():
        url = _git("remote", "get-url", r, check=False).strip()
        m = re.search(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", url)
        if m and f"{m.group(1)}/{m.group(2)}".lower() != repo.lower():
            continue
        out.append(r)
    return out


def trusted_remote_refs(repo: str) -> list[str]:
    """Remote-tracking branches whose commits are already published by us (trusted_remotes).
    Any ref named like a pull-request mirror is not trusted."""
    refs = []
    for r in trusted_remotes(repo):
        for ref in _git("for-each-ref", "--format=%(refname)", f"refs/remotes/{r}/", check=False).split():
            name = ref[len(f"refs/remotes/{r}/"):]
            if name == "HEAD" or _PR_MIRROR.search(name):
                continue
            refs.append(ref)
    return refs


def _remote_tag_commits(remote: str) -> dict[str, str] | None:
    """tag name -> commit the tag names on ``remote`` (peeled ^{} value for annotated tags),
    or None when the remote cannot be read."""
    try:
        p = subprocess.run(["git", "-C", str(PROJECT), "ls-remote", "--tags", remote],
                           capture_output=True, timeout=30,
                           env={**commit_records.env(), "GIT_TERMINAL_PROMPT": "0"})
    except (OSError, subprocess.SubprocessError):
        return None
    if p.returncode != 0:
        return None
    plain: dict[str, str] = {}
    peeled: dict[str, str] = {}
    for line in _text(p.stdout).splitlines():
        parts = line.split("\t")
        if len(parts) != 2 or not parts[1].startswith("refs/tags/"):
            continue
        sha, name = parts[0], parts[1][len("refs/tags/"):]
        if name.endswith("^{}"):
            peeled[name[:-3]] = sha
        else:
            plain[name] = sha
    return {n: peeled.get(n, sha) for n, sha in plain.items()}


def trusted_tag_commits(repo: str) -> tuple[set[str], list[str]]:
    """T-5606: commits named by a tag that exists on a trusted remote AND locally, at the same
    commit. Only someone with write access creates a tag on our own remote, the same trust as
    a remote branch. A remote whose tags cannot be read contributes nothing (fail closed:
    today's verdict). Returns (commits, names of unreadable remotes)."""
    local: dict[str, str] = {}
    fmt = "%(refname:strip=2)%09%(objecttype)%09%(objectname)%09%(*objecttype)%09%(*objectname)"
    for line in _git("for-each-ref", f"--format={fmt}", "refs/tags/", check=False).splitlines():
        parts = line.split("\t")
        if len(parts) != 5:
            continue
        name, t, sha, pt, psha = parts
        if t == "commit":
            local[name] = sha
        elif t == "tag" and pt == "commit":
            local[name] = psha
    commits: set[str] = set()
    unreadable: list[str] = []
    if not local:
        return commits, unreadable
    for r in trusted_remotes(repo):
        remote = _remote_tag_commits(r)
        if remote is None:
            unreadable.append(r)
            continue
        for name, sha in remote.items():
            if _PR_MIRROR.search(name):
                continue
            if local.get(name) == sha:
                commits.add(sha)
    return commits, unreadable


def pushed_commits(push_range: str, repo: str, notes: list | None = None) -> list[dict]:
    """Commits in each A..B of the push range, minus those on trusted remote branches and
    (T-5606) those reachable from a tag a trusted remote holds at the same commit as here.
    Raises CheckError on a malformed range (fail closed: the push is refused)."""
    ranges = []
    for rng in push_range.split():
        parts = rng.split("..")
        if len(parts) != 2 or not all(parts):
            raise CheckError(f"push range {rng!r} is not A..B")
        for end in parts:
            if not _git("rev-parse", "--verify", "-q", f"{end}^{{commit}}", check=False).strip():
                raise CheckError(f"push range {rng!r}: {end} is not a commit here")
        ranges.append(parts)

    def collect(exclude: list[str]) -> list[dict]:
        seen: dict[str, dict] = {}
        for a, b in ranges:
            for c in _read_commits([b, f"^{a}", *exclude]):
                seen.setdefault(c["sha"], c)
        return list(seen.values())

    exclude = [f"^{r}" for r in trusted_remote_refs(repo)]
    commits = collect(exclude)
    if not commits:
        return commits
    tagged, unreadable = trusted_tag_commits(repo)
    if notes is not None and unreadable:
        notes.append(f"tags not trusted from {', '.join(unreadable)} (could not be read)")
    if not tagged:
        return commits
    return collect(exclude + [f"^{c}" for c in sorted(tagged)])


def check_pushed(push_range: str) -> dict:
    """T-5580 verdict over the commits being pushed. Every alarm is FAIL. Raises CheckError."""
    pol_path = policy_path()
    if not pol_path.is_file():
        return {"result": "not-configured", "summary": f"not configured (no {pol_path.name})", "alarms": []}
    pol = load_policy(pol_path)
    repo, login = github_repo(), approved_mergers(pol)  # T-5821
    notes: list[str] = []
    commits = pushed_commits(push_range, repo, notes)
    note = f" ({'; '.join(notes)})" if notes else ""
    if not commits:
        return {"result": "ok", "alarms": [], "summary": f"pushed: no commit new to the remote{note}"}
    from concurrent.futures import ThreadPoolExecutor
    signed = {c["sha"] for c in commits if aef_signed(c["sha"])}
    rest = [c for c in commits if c["sha"] not in signed]
    with ThreadPoolExecutor(max_workers=8) as ex:
        known = dict(zip([c["sha"] for c in rest], ex.map(lambda c: commit_on_github(repo, c["sha"]), rest)))
    via_merge = _via_merge(commits)
    cache, alarms, local = {}, [], 0
    for c in rest:
        on_gh, why = known[c["sha"]]
        a = {"sha": c["sha"], "short": c["sha"][:9], "author": f"{c['name']} <{c['email']}>",
             "subject": c["subject"], "pr": None, "level": "FAIL"}
        if on_gh is False:
            local += 1
            continue
        if on_gh is None:
            a["reason"] = (f"pushed commit unverifiable, GitHub could not be asked ({why}); "
                           f"make `gh auth status` pass, then push again")
            alarms.append(a)
            continue
        # T-5803: the merge that brought the commit in is stronger evidence than a PR
        # number its own subject mentions, so it is tried first; both stay candidates.
        hints = list(dict.fromkeys(([via_merge[c["sha"]]] if c["sha"] in via_merge else [])
                                   + _hints(c)))
        v = verify_operator_pr(repo, c["sha"], hints, login, cache)
        if v["status"] == "ok":
            continue
        a["pr"] = v["pr"]
        if v["status"] == "unverified":
            a["reason"] = f"pushed commit unverifiable: {v['reason']}; make `gh auth status` pass, then push again"
        else:
            a["reason"] = (f"pushed commit is already on GitHub but not in a PR the operator merged "
                           f"({v['reason']}); if it is your own published branch, `git fetch` so the "
                           f"remote-tracking ref is current and push again")
        alarms.append(a)
    summary = (f"pushed: {len(commits)} new commit(s) judged: {len(alarms)} FAIL, "
               f"{len(signed)} AEF-signed, {local} made here, "
               f"{len(rest) - local - len(alarms)} in an operator-merged PR{note}")
    return {"result": "fail" if alarms else "ok", "alarms": alarms, "summary": summary}


def open_alarms(branch: str = "bleeding-edge") -> list[dict]:
    """FAIL alarms only, for `fw operator pending`. Never raises."""
    try:
        return [a for a in check(branch)["alarms"] if a["level"] == "FAIL"]
    except Exception:
        return []


def main(argv: list[str]) -> int:
    if not argv or argv[0] != "audit":
        print("usage: outside_commits.py audit [--json] [--branch NAME] [--push-range 'A..B ...']",
              file=sys.stderr)
        return 3
    opts = {"--branch": "bleeding-edge", "--push-range": os.environ.get("FW_PUSH_RANGE", "")}
    for flag in opts:
        if flag in argv:
            i = argv.index(flag)
            if i + 1 >= len(argv):
                print(f"{flag} needs a value", file=sys.stderr)
                return 3
            opts[flag] = argv[i + 1]
    branch, push_range = opts["--branch"], opts["--push-range"].strip()
    try:
        data = check(branch)
        if push_range:
            pushed = check_pushed(push_range)
            # T-5580: at pre-push an unverified alarm blocks — it is never a WARN.
            for a in data["alarms"]:
                if a["level"] == "WARN":
                    a.update(level="FAIL", reason=a["reason"] + " (blocks the push: unverifiable)")
            alarms = data["alarms"] + pushed["alarms"]
            data = {"result": "fail" if alarms else data["result"], "alarms": alarms,
                    "summary": f"{data['summary']}; {pushed['summary']}"}
    except CheckError as e:
        if "--json" in argv:
            print(json.dumps({"result": "error", "error": str(e)}))
        else:
            print(f"ERROR outside-commit check could not run: {e}")
        return 3
    if "--json" in argv:
        print(json.dumps(data, indent=2))
    else:
        for a in data["alarms"]:
            pr = f" PR #{a['pr']}" if a["pr"] is not None else ""
            print(f"{a['level']} outside commit {a['short']} by {a['author']} \"{a['subject']}\"{pr}: {a['reason']}")
        print(f"Outside commits: {data['summary']}")
    return {"fail": 2, "warn": 1}.get(data["result"], 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
