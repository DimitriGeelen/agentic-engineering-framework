"""Review evidence gate (T-5663, T-5657 slice 3): keep `.context/reviews/` small by structure.

One decision, `refusal(path, data, new_path, cap_bytes)`, for a file under `.context/reviews/`:
- an image (by extension or by magic bytes) is refused unless it is a store blob:
  `.context/reviews/evidence/blobs/<sha256>.webp` whose name is the sha256 of its bytes
  (lib/evidence_store.py writes exactly that);
- a file at a NEW path larger than the per-file cap is refused (EVIDENCE_FILE_CAP_MB, default 8).
  Ledgers that already exist grow by appending and are not new paths.

Grandfathering is by commit ancestry, not by date: the gate's baseline commit is recorded in
`.context/reviews/evidence/gate-baseline`; a path whose blob is identical in that commit's tree
is never refused. The baseline must be an ancestor of HEAD, or the audit cannot decide (FAIL).

    evidence_gate.py scan-staged [--root R]   pre-commit: added/changed staged paths. 0 ok, 1 refused
    evidence_gate.py audit [--root R]          tree at HEAD + weekly volume.
                                               0 ok, 1 warn, 2 fail (refused or undecidable)
    evidence_gate.py arm [--root R]            record HEAD as the baseline (once; refuses to move it)

Weekly volume: bytes added under `.context/reviews/evidence/` per ISO week of the commit date
(last WEEKS weeks), and the part added by commits after the baseline. A week whose post-baseline
volume is above EVIDENCE_WEEKLY_BUDGET_MB (default 100) is a WARN. Deletions (T-5664's migration)
do not count against a week; additions do.

Scope: the gate reads git (index, HEAD, history); like every client-side hook,
`git commit --no-verify` skips the pre-commit leg, and the audit leg then FAILs the tree.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REVIEWS = ".context/reviews/"
EVIDENCE = ".context/reviews/evidence/"
STORE = ".context/reviews/evidence/blobs/"
BASELINE_REL = ".context/reviews/evidence/gate-baseline"
CACHE_REL = ".context/working/evidence-gate-cache.json"

CAP_KEY, CAP_DEFAULT = "EVIDENCE_FILE_CAP_MB", 8.0
BUDGET_KEY, BUDGET_DEFAULT = "EVIDENCE_WEEKLY_BUDGET_MB", 100.0
WEEKS = 8
#: findings printed in full by `audit`; the rest are counted.
SHOW = 50
MB = 1024 * 1024

_STORE_RE = re.compile(r"\.context/reviews/evidence/blobs/([0-9a-f]{64})\.webp")
_IMAGE_EXT = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff",
                        ".avif", ".heic", ".heif", ".ico", ".jxl", ".svg"})


def _is_image_bytes(head: bytes) -> bool:
    return (head.startswith(b"\x89PNG\r\n\x1a\n") or head.startswith(b"\xff\xd8\xff")
            or head[:6] in (b"GIF87a", b"GIF89a")
            or (head[:4] == b"RIFF" and head[8:12] == b"WEBP")
            or head.startswith(b"BM") and len(head) > 14 and head[6:10] == b"\0\0\0\0"
            or head[:4] in (b"II*\x00", b"MM\x00*")
            or head[4:12] in (b"ftypavif", b"ftypheic", b"ftypheix", b"ftypmif1")
            or head.startswith(b"\xff\x0a") or head.startswith(b"\x00\x00\x00\x0cJXL "))


def is_image(path: str, head: bytes) -> bool:
    return Path(path).suffix.lower() in _IMAGE_EXT or _is_image_bytes(head[:32])


def refusal(path: str, data: bytes, *, new_path: bool, cap_bytes: int,
            sha256: str | None = None) -> str | None:
    """Why `path` (repo-relative) with bytes `data` may not be committed, or None.
    `sha256` may be passed when already known (cache)."""
    if not path.startswith(REVIEWS):
        return None
    if new_path and len(data) > cap_bytes:
        return (f"{len(data) / MB:.2f} MB is above the per-file cap of {cap_bytes / MB:.2f} MB "
                f"({CAP_KEY})")
    if not is_image(path, data):
        return None
    m = _STORE_RE.fullmatch(path)
    if not m:
        return ("image outside the store format: evidence images go through lib/evidence_store.py "
                "(.context/reviews/evidence/blobs/<sha256>.webp)")
    if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return "store path holds a file that is not WebP"
    actual = sha256 or hashlib.sha256(data).hexdigest()
    if actual != m.group(1):
        return f"store blob name is not the sha256 of its bytes (sha256 is {actual})"
    return None


# --- configuration ------------------------------------------------------------------------

def _config(root: Path, key: str, default: float) -> float:
    raw = os.environ.get(f"FW_{key}") or ""
    if not raw:
        try:
            import yaml
            data = yaml.safe_load((root / ".framework.yaml").read_text()) or {}
            for scope in (data, data.get("config") or {}):
                if isinstance(scope, dict) and scope.get(key) not in (None, ""):
                    raw = str(scope[key])
                    break
        except Exception:  # noqa: BLE001 - no or unreadable config: the default
            raw = ""
    try:
        v = float(str(raw).strip())
    except ValueError:
        return default
    return v if v > 0 and v == v and v != float("inf") else default


def cap_bytes(root: Path) -> int:
    return int(_config(root, CAP_KEY, CAP_DEFAULT) * MB)


def budget_bytes(root: Path) -> int:
    return int(_config(root, BUDGET_KEY, BUDGET_DEFAULT) * MB)


# --- git ----------------------------------------------------------------------------------

def _git(root: Path, *args: str, input: bytes | None = None) -> bytes:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                          input=input).stdout


def _cat_batch(root: Path, oids: list[str]) -> dict[str, bytes]:
    """Contents of blobs `oids` via one `git cat-file --batch`."""
    out: dict[str, bytes] = {}
    if not oids:
        return out
    proc = subprocess.Popen(["git", "-C", str(root), "cat-file", "--batch"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    assert proc.stdin and proc.stdout
    for oid in oids:
        proc.stdin.write(oid.encode() + b"\n")
        proc.stdin.flush()
        header = proc.stdout.readline().split()
        if len(header) < 3:
            continue
        size = int(header[2])
        out[oid] = proc.stdout.read(size)
        proc.stdout.read(1)
    proc.stdin.close()
    proc.wait()
    return out


def _tree(root: Path, rev: str) -> dict[str, tuple[str, int]]:
    """{path: (blob oid, size)} under .context/reviews at `rev`."""
    raw = _git(root, "ls-tree", "-r", "-l", "-z", rev, "--", REVIEWS)
    out = {}
    for rec in raw.split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        mode, typ, oid, size = meta.split()
        if typ == b"blob":
            out[path.decode()] = (oid.decode(), int(size) if size != b"-" else 0)
    return out


def baseline(root: Path) -> str | None:
    p = root / BASELINE_REL
    if not p.is_file():
        return None
    for line in p.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    return None


def _is_ancestor(root: Path, a: str, b: str = "HEAD") -> bool:
    return subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", a, b],
                          capture_output=True).returncode == 0


# --- sha256 cache (git blob oid -> sha256 of the bytes; both are content hashes) ------------

def _load_cache(root: Path) -> dict:
    try:
        d = json.loads((root / CACHE_REL).read_text())
        return d if isinstance(d, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _save_cache(root: Path, cache: dict) -> None:
    try:
        p = root / CACHE_REL
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(p.name + f".tmp.{os.getpid()}-{os.urandom(4).hex()}")
        tmp.write_text(json.dumps(cache, sort_keys=True))
        os.replace(tmp, p)
    except OSError:
        pass


# --- modes --------------------------------------------------------------------------------

def scan_staged(root: Path) -> list[str]:
    """Findings ('<path>: <why>') for added/changed staged paths under .context/reviews."""
    raw = _git(root, "diff", "--cached", "--name-status", "-z", "--no-renames",
               "--diff-filter=AM", "--", REVIEWS)
    parts = [p.decode() for p in raw.split(b"\0") if p]
    entries = list(zip(parts[0::2], parts[1::2]))
    if not entries:
        return []
    cap = cap_bytes(root)
    findings = []
    for status, path in entries:
        oid = _git(root, "rev-parse", f":{path}").decode().strip()
        data = _cat_batch(root, [oid]).get(oid, b"")
        why = refusal(path, data, new_path=(status == "A"), cap_bytes=cap)
        if why:
            findings.append(f"{path}: {why}")
    return findings


def scan_tree(root: Path, base: str | None) -> list[str]:
    head = _tree(root, "HEAD")
    old = _tree(root, base) if base else {}
    cap = cap_bytes(root)
    cache = _load_cache(root)
    todo = []
    for path, (oid, size) in head.items():
        if old.get(path, (None,))[0] == oid:
            continue                                    # grandfathered: same blob in baseline
        new_path = path not in old
        if new_path and size > cap:
            todo.append((path, oid, size, new_path))
            continue
        if Path(path).suffix.lower() in (".jsonl", ".md", ".yaml", ".yml", ".json") \
                and not new_path:
            continue                                    # appended ledger/notes: no image rule hit
        todo.append((path, oid, size, new_path))
    findings = []
    need = [oid for path, oid, size, new in todo
            if not (new and size > cap) and oid not in cache.get("ok", {})]
    blobs = {}
    for i in range(0, len(need), 500):
        blobs.update(_cat_batch(root, need[i:i + 500]))
    ok = cache.setdefault("ok", {})
    for path, oid, size, new_path in todo:
        if new_path and size > cap:
            findings.append(f"{path}: {size / MB:.2f} MB is above the per-file cap of "
                            f"{cap / MB:.2f} MB ({CAP_KEY})")
            continue
        if ok.get(oid) == path:
            continue
        data = blobs.get(oid)
        if data is None:
            findings.append(f"{path}: blob {oid} could not be read")
            continue
        why = refusal(path, data, new_path=new_path, cap_bytes=cap)
        if why:
            findings.append(f"{path}: {why}")
        else:
            ok[oid] = path
    _save_cache(root, cache)
    return findings


def _iso_week(ts: str) -> str:
    d = _dt.datetime.fromisoformat(ts)
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def weekly(root: Path, base: str | None = None, weeks: int = WEEKS) -> dict[str, tuple[int, int]]:
    """{iso week: (bytes added under evidence/, of which by commits after the baseline)}."""
    since = (_dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(weeks=weeks + 1)).isoformat()
    raw = _git(root, "log", "HEAD", f"--since={since}", "--diff-filter=A", "--no-renames",
               "--raw", "--no-abbrev", "-z", "--format=%x01%H %cI", "--", EVIDENCE).decode()
    post: set[str] = set()
    if base:
        post = set(_git(root, "rev-list", f"{base}..HEAD").decode().split())
    adds: list[tuple[str, str, str]] = []           # (week, commit, oid)
    seen = set()
    for chunk in raw.split("\x01"):
        if not chunk.strip():
            continue
        head, _, rest = chunk.partition("\n")
        commit, _, ts = head.strip().partition(" ")
        week = _iso_week(ts.strip())
        for field in rest.split("\0"):
            field = field.strip()
            if field.startswith(":"):
                bits = field.split()
                if len(bits) >= 4 and (commit, bits[3]) not in seen:
                    seen.add((commit, bits[3]))
                    adds.append((week, commit, bits[3]))
    sizes: dict[str, int] = {}
    oids = sorted({oid for _, _, oid in adds})
    if oids:
        out = _git(root, "cat-file", "--batch-check", input="\n".join(oids).encode() + b"\n")
        for line in out.decode().splitlines():
            bits = line.split()
            if len(bits) == 3 and bits[1] == "blob":
                sizes[bits[0]] = int(bits[2])
    res: dict[str, list[int]] = {}
    for week, commit, oid in adds:
        row = res.setdefault(week, [0, 0])
        n = sizes.get(oid, 0)
        row[0] += n
        if commit in post:
            row[1] += n
    return {k: (v[0], v[1]) for k, v in sorted(res.items())}


def audit(root: Path) -> int:
    rc = 0
    lines = []
    base = baseline(root)
    if base and not _is_ancestor(root, base):
        print(f"FAIL baseline {base} ({BASELINE_REL}) is not an ancestor of HEAD — cannot decide "
              "which files are grandfathered")
        print("Review evidence: gate baseline is not an ancestor of HEAD — UNVERIFIED")
        return 2
    try:
        findings = scan_tree(root, base)
    except subprocess.CalledProcessError as e:
        print(f"FAIL git failed: {e}")
        print("Review evidence: check could not run")
        return 2
    level = "FAIL" if base else "WARN"
    for f in findings[:SHOW]:
        lines.append(f"{level} {f}")
    if len(findings) > SHOW:
        lines.append(f"{level} ... and {len(findings) - SHOW} more")
    if findings:
        rc = 2 if base else 1
    if not base:
        lines.append(f"WARN no gate baseline recorded ({BASELINE_REL}): nothing is grandfathered "
                     "and findings are advisory. Record it: python3 lib/evidence_gate.py arm")
        rc = max(rc, 1)
    budget = budget_bytes(root)
    over = []
    for week, (total, post) in weekly(root, base).items():
        lines.append(f"WEEK {week} {total / MB:.1f} MB added (after baseline: {post / MB:.1f} MB)")
        if base and post > budget:
            over.append(week)
            lines.append(f"WARN {week}: {post / MB:.1f} MB of review evidence added, above the "
                         f"weekly budget of {budget / MB:.1f} MB ({BUDGET_KEY})")
    if over:
        rc = max(rc, 1)
    for line in lines:
        print(line)
    n_fail = sum(1 for ln in lines if ln.startswith("FAIL"))
    if rc == 0:
        print("Review evidence: new files in store format and under the cap; weekly volume within "
              "budget")
    elif rc == 2:
        print(f"Review evidence: {n_fail} file(s) under .context/reviews/ refused")
    else:
        print("Review evidence: " + ("no gate baseline recorded" if not base else
                                     f"weekly budget exceeded in {', '.join(over)}"))
    return rc


def arm(root: Path) -> int:
    if baseline(root):
        print(f"evidence_gate: a baseline is already recorded in {BASELINE_REL}; moving it would "
              "grandfather files committed since. Refused.", file=sys.stderr)
        return 1
    head = _git(root, "rev-parse", "HEAD").decode().strip()
    p = root / BASELINE_REL
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# T-5663: review evidence gate baseline. Files whose blob is identical in this\n"
                 "# commit's tree are grandfathered. Append-only in spirit: never move it.\n"
                 f"{head}\n")
    print(f"evidence_gate: baseline {head} written to {BASELINE_REL} (commit it)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("mode", choices=["scan-staged", "audit", "arm"])
    ap.add_argument("--root", default=None)
    a = ap.parse_args(argv)
    root = Path(a.root or os.environ.get("PROJECT_ROOT") or os.getcwd()).resolve()
    if a.mode == "arm":
        return arm(root)
    if a.mode == "audit":
        return audit(root)
    findings = scan_staged(root)
    for f in findings:
        print(f)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
