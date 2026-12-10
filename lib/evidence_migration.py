"""Migrate existing review evidence into the store, and follow the mapping (T-5664, T-5657 option B).

The images committed under `.context/reviews/` before the store existed are re-encoded losslessly
into it (`lib/evidence_store.put`, deduped by content), and their old paths are removed from the
tree. Git history is not rewritten: the old blobs stay reachable.

Every verdict row binds its evidence path to the sha256 of the file it cited, so a removed file
would make the row refuse. The mapping keeps those rows verifiable:

    .context/reviews/evidence/migration-map.jsonl     APPEND-ONLY, one row per migrated path:
    {"old_path", "old_sha256", "old_blob" (git blob id), "size", "width", "height",
     "store": [sha256 of each store blob, row-major segments], "pixels_identical": true,
     "task": "T-5664", "ts"}

Readers (`lib/verdict_ledger.py`, `lib/vote_checker.py`) follow it only for a path that is GONE
from the working tree, and only when every store blob it names exists and hashes to its name:

    mapped(root, rel)        -> row | None
    hash_path(root, rel)     -> the evidence hash verdict_ledger records for `rel` (file or
                                directory), following the mapping for migrated files
    exists(root, rel)        -> on disk, or mapped
    read_bytes(root, row)    -> the original bytes (the recorded git blob, checked against
                                old_sha256), else PNG bytes of the same pixels from the store

The migration itself (`python3 lib/evidence_migration.py migrate [--dry-run]`) refuses to remove
anything unless every image was stored and its decoded store pixels equal the original's; it
refuses a working tree whose evidence differs from HEAD.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import io
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

MAP_REL = ".context/reviews/evidence/migration-map.jsonl"
REVIEWS = ".context/reviews/"
STORE_REL = ".context/reviews/evidence/blobs"
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
TASK = "T-5664"
#: per-image results a --stage directory keeps, so the encode is done once and resumable.
STAGE_RESULTS = "results.jsonl"

_MAP_CACHE: dict = {}
_BLOB_OK: dict = {}


def clear_cache() -> None:
    _MAP_CACHE.clear()
    _BLOB_OK.clear()


# --- the mapping ----------------------------------------------------------------------------

def load_map(root) -> dict[str, dict]:
    """{old_path: row}. A path mapped twice keeps its first row (append-only: never replaced)."""
    p = Path(root) / MAP_REL
    try:
        st = p.stat()
    except OSError:
        return {}
    key = (str(p), st.st_mtime_ns, st.st_size)
    if key in _MAP_CACHE:
        return _MAP_CACHE[key]
    out: dict[str, dict] = {}
    for line in p.read_text().splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and isinstance(row.get("old_path"), str):
            out.setdefault(row["old_path"], row)
    _MAP_CACHE.clear()
    _MAP_CACHE[key] = out
    return out


def _blob_ok(root, sha: str) -> bool:
    path = Path(root) / STORE_REL / f"{sha}.webp"
    try:
        st = path.stat()
    except OSError:
        return False
    k = (str(path), st.st_mtime_ns, st.st_size)
    if k not in _BLOB_OK:
        _BLOB_OK[k] = hashlib.sha256(path.read_bytes()).hexdigest() == sha
    return _BLOB_OK[k]


def _norm(rel) -> str:
    return os.path.normpath(str(rel)).replace("\\", "/")


def mapped(root, rel) -> dict | None:
    """The mapping row for `rel` when the file is gone from the tree and every store blob it
    names is present and hashes to its name; else None."""
    rel = _norm(rel)
    if (Path(root) / rel).exists():
        return None
    row = load_map(root).get(rel)
    if not row or not row.get("pixels_identical"):
        return None
    store = row.get("store") or []
    if not store or not all(isinstance(s, str) and _blob_ok(root, s) for s in store):
        return None
    return row


def _mapped_under(root, rel_dir: str) -> dict[str, dict]:
    """{sub path: row} for every resolving mapped file under directory `rel_dir` that is gone
    from the tree. Git keeps no empty directory, so a cited directory whose files all migrated
    is absent in a fresh clone; it is still known through these rows."""
    rel_dir = _norm(rel_dir).rstrip("/")
    out: dict[str, dict] = {}
    for old in load_map(root):
        if old.startswith(rel_dir + "/") and (row := mapped(root, old)):
            out[old[len(rel_dir) + 1:]] = row
    return out


def exists(root, rel) -> bool:
    """On disk, a mapped file, or a directory gone from the tree that held mapped files."""
    if (Path(root) / rel).exists() or mapped(root, rel) is not None:
        return True
    rows = load_map(root)
    if not rows:
        return False
    return bool(_mapped_under(root, rel))


def hash_path(root, rel) -> str:
    """verdict_ledger's evidence hash: sha256 of a file, or of a directory's sorted
    (relative path, content sha256) listing — with migrated files taking their recorded hash."""
    root = Path(root)
    target = (root / rel).resolve()
    if not target.exists() and (row := mapped(root, rel)):
        return str(row["old_sha256"])
    h = hashlib.sha256()
    try:
        rel_dir = _norm(target.relative_to(root.resolve()))
    except ValueError:
        rel_dir = None
    gone = {} if (target.exists() or rel_dir is None) else _mapped_under(root, rel_dir)
    if target.is_dir() or gone:
        files: dict[str, bytes] = {}
        if target.is_dir():
            for f in target.rglob("*"):
                if f.is_file() and ".git" not in f.parts:
                    files[str(f.relative_to(target))] = hashlib.sha256(f.read_bytes()).digest()
        if rel_dir is not None:
            for sub, row in (gone or _mapped_under(root, rel_dir)).items():
                if sub not in files:
                    files[sub] = bytes.fromhex(row["old_sha256"])
        for name in sorted(files, key=lambda n: Path(n).parts):   # as sorted(Path, ...) orders
            h.update(name.encode() + b"\0")
            h.update(files[name])
        return h.hexdigest()
    if target.is_file():
        h.update(target.read_bytes())
        return h.hexdigest()
    row = mapped(root, rel)
    return str(row["old_sha256"]) if row else ""


def _store_png(root, row) -> bytes | None:
    from PIL import Image
    from lib import evidence_store as es
    w, h = int(row["width"]), int(row["height"])
    canvas = None
    tiles = [(x, y) for y in range(0, h, es.MAX_SIDE) for x in range(0, w, es.MAX_SIDE)]
    if len(tiles) != len(row["store"]):
        return None
    for (x, y), sha in zip(tiles, row["store"]):
        im = Image.open(Path(root) / STORE_REL / f"{sha}.webp")
        im.load()
        if canvas is None:
            canvas = Image.new(im.mode if im.mode in ("RGB", "RGBA") else "RGBA", (w, h))
        if im.mode != canvas.mode:
            canvas = canvas.convert("RGBA")
            im = im.convert("RGBA")
        canvas.paste(im, (x, y))
    buf = io.BytesIO()
    assert canvas is not None
    canvas.save(buf, format="PNG")
    return buf.getvalue()


def read_bytes(root, row) -> bytes | None:
    """The original bytes of a migrated file (its git blob, checked against old_sha256), else a
    PNG with the same pixels assembled from the store."""
    blob = str(row.get("old_blob") or "")
    if blob:
        r = subprocess.run(["git", "-C", str(root), "cat-file", "blob", blob], capture_output=True)
        if r.returncode == 0 and hashlib.sha256(r.stdout).hexdigest() == row.get("old_sha256"):
            return r.stdout
    try:
        return _store_png(root, row)
    except Exception:  # noqa: BLE001 - unreadable store: nothing to give
        return None


# --- the migration --------------------------------------------------------------------------

def _git(root, *args, input=None) -> bytes:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                          input=input).stdout


def _candidates(root) -> list[tuple[str, str, int]]:
    """[(path, blob oid, size)] of tracked images under .context/reviews/ outside the store."""
    raw = _git(root, "ls-tree", "-r", "-l", "-z", "HEAD", "--", REVIEWS)
    out = []
    for rec in raw.split(b"\0"):
        if not rec:
            continue
        meta, path = rec.split(b"\t", 1)
        _mode, typ, oid, size = meta.split()
        p = path.decode()
        if typ == b"blob" and p.lower().endswith(IMAGE_EXTS) and not p.startswith(STORE_REL + "/"):
            out.append((p, oid.decode(), int(size)))
    return out


def _rgba(data: bytes) -> tuple:
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    im.load()
    return im.size, im.convert("RGBA").tobytes()


def _copy_staged(stage_root, store_root, shas) -> bool:
    """Copy staged store blobs into `store_root`; False unless each exists and hashes to its name."""
    for sha in shas:
        src = Path(stage_root) / STORE_REL / f"{sha}.webp"
        try:
            data = src.read_bytes()
        except OSError:
            return False
        if hashlib.sha256(data).hexdigest() != sha:
            return False
        dst = Path(store_root) / STORE_REL / f"{sha}.webp"
        if dst.resolve() == src.resolve():
            continue
        if dst.is_file() and hashlib.sha256(dst.read_bytes()).hexdigest() == sha:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(dst.name + f".tmp{os.getpid()}-{os.urandom(4).hex()}")
        tmp.write_bytes(data)
        os.replace(tmp, dst)
    return True


def _store_one(args) -> dict:
    """Worker: store one image (by bytes) into `store_root`, and verify that the decoded store
    pixels equal the original's. With a staged result (`cached`, from an earlier --stage run) whose
    blobs are present in `stage_root` and hash to their names, the blobs are copied instead of
    encoded again; the pixel check is always made afresh.
    Returns {'store', 'width', 'height', 'ok', 'error', 'bytes'}."""
    data, store_root, stage_root, cached = args
    from lib import evidence_store as es
    try:
        size, px = _rgba(data)
        row = None
        if cached and cached.get("ok") and stage_root and cached.get("store") and \
                [cached.get("width"), cached.get("height")] == list(size) and \
                _copy_staged(stage_root, store_root, cached["store"]):
            row = {"store": list(cached["store"]), "width": size[0], "height": size[1]}
        if row is None:
            blobs = es.put(data, root=store_root)
            row = {"store": [b.sha256 for b in blobs], "width": size[0], "height": size[1]}
        back = _store_png(store_root, row)
        if back is None or _rgba(back) != (size, px):
            return {**row, "ok": False, "error": "decoded store pixels differ from the original"}
        n = sum((Path(store_root) / STORE_REL / f"{s}.webp").stat().st_size for s in row["store"])
        return {**row, "ok": True, "error": "", "bytes": n}
    except Exception as e:  # noqa: BLE001 - reported per file, stops the migration
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}


def _load_stage(stage) -> dict[str, dict]:
    """{git blob oid: result} from a stage's results.jsonl (last row per oid wins)."""
    out: dict[str, dict] = {}
    if not stage:
        return out
    try:
        lines = (Path(stage) / STAGE_RESULTS).read_text().splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and isinstance(r.get("oid"), str):
            out[r["oid"]] = r
    return out


def _read_blobs(root, oids: list[str]) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    proc = subprocess.Popen(["git", "-C", str(root), "cat-file", "--batch"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    assert proc.stdin and proc.stdout
    for oid in oids:
        proc.stdin.write(oid.encode() + b"\n")
        proc.stdin.flush()
        head = proc.stdout.readline().split()
        if len(head) < 3:
            continue
        out[oid] = proc.stdout.read(int(head[2]))
        proc.stdout.read(1)
    proc.stdin.close()
    proc.wait()
    return out


def migrate(root, dry_run: bool = False, jobs: int | None = None, out=sys.stdout,
            stage=None) -> int:
    """Migrate (or, with dry_run, measure). `stage`: a directory outside the repo that keeps the
    encoded blobs and per-image results; a dry run fills it (resumably), a real run reuses it."""
    import tempfile
    root = Path(root).resolve()
    done = load_map(root)
    cands = [c for c in _candidates(root) if c[0] not in done]
    # A working tree that differs from HEAD for these paths is refused: we migrate what is committed.
    dirty = _git(root, "diff", "--name-only", "HEAD", "--", REVIEWS).decode().split("\n")
    dirty_imgs = sorted(set(dirty) & {c[0] for c in cands})
    if dirty_imgs:
        print(f"REFUSED: {len(dirty_imgs)} evidence image(s) differ from HEAD in the working tree "
              f"(commit or restore them first): {', '.join(dirty_imgs[:5])}", file=out)
        return 2
    by_oid: dict[str, list[str]] = {}
    for p, oid, _size in cands:
        by_oid.setdefault(oid, []).append(p)
    before = sum(s for _p, _o, s in cands)
    print(f"files: {len(cands)}", file=out)
    print(f"unique images: {len(by_oid)} (byte-identical copies: {len(cands) - len(by_oid)})",
          file=out)
    print(f"bytes before: {before} ({before / 1048576:.1f} MB)", file=out)
    if not cands:
        print("bytes after: 0 (0.0 MB)\nnothing to migrate", file=out)
        return 0
    oids = list(by_oid)
    if stage:
        stage = Path(stage).resolve()
        if stage == root or root in stage.parents:
            print("REFUSED: --stage must be outside the repository", file=out)
            return 2
        stage.mkdir(parents=True, exist_ok=True)
    cache = _load_stage(stage)
    with tempfile.TemporaryDirectory(prefix="fw-evmig-") as tmp:
        store_root = (stage or Path(tmp)) if dry_run else root
        results: dict[str, dict] = {}
        with ProcessPoolExecutor(max_workers=jobs or max(1, (os.cpu_count() or 2) - 2)) as ex:
            for i in range(0, len(oids), 50):
                chunk = oids[i:i + 50]
                data = _read_blobs(root, chunk)
                missing = [o for o in chunk if o not in data]
                if missing:
                    print(f"REFUSED: git blob(s) unreadable: {missing[:3]}", file=out)
                    return 2
                for oid, res in zip(chunk, ex.map(_store_one, [
                        (data[o], str(store_root), str(stage) if stage else None, cache.get(o))
                        for o in chunk])):
                    res["old_sha256"] = hashlib.sha256(data[oid]).hexdigest()
                    results[oid] = res
                    if stage and dry_run:
                        with open(stage / STAGE_RESULTS, "a") as fh:
                            fh.write(json.dumps({"oid": oid, **res}, sort_keys=True) + "\n")
                print(f"progress: {min(i + 50, len(oids))}/{len(oids)}", file=sys.stderr,
                      flush=True)
        bad = [(by_oid[o][0], r["error"]) for o, r in results.items() if not r.get("ok")]
        stored = {}
        for r in results.values():
            for s in r.get("store") or []:
                stored[s] = None
        after = sum((Path(store_root) / STORE_REL / f"{s}.webp").stat().st_size
                    for s in stored if (Path(store_root) / STORE_REL / f"{s}.webp").is_file())
        print(f"store blobs: {len(stored)}", file=out)
        print(f"bytes after: {after} ({after / 1048576:.1f} MB)", file=out)
        if bad:
            for p, why in bad[:20]:
                print(f"FAIL {p}: {why}", file=out)
            print(f"REFUSED: {len(bad)} image(s) could not be stored losslessly; nothing removed",
                  file=out)
            return 1
        if dry_run:
            print("dry run: nothing written", file=out)
            return 0
    ts = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for p, oid, size in cands:
        r = results[oid]
        rows.append({"old_path": p, "old_sha256": r["old_sha256"], "old_blob": oid, "size": size,
                     "width": r["width"], "height": r["height"], "store": r["store"],
                     "pixels_identical": True, "task": TASK, "ts": ts})
    mp = root / MAP_REL
    mp.parent.mkdir(parents=True, exist_ok=True)
    with open(mp, "a") as fh:                             # append-only
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    clear_cache()
    paths = [row["old_path"] for row in rows]
    for i in range(0, len(paths), 500):
        _git(root, "rm", "-q", "--cached", "--", *paths[i:i + 500])
    for p in paths:
        try:
            (root / p).unlink()
        except FileNotFoundError:
            pass
    clear_cache()
    unresolved = [p for p in paths if mapped(root, p) is None]
    if unresolved:
        print(f"FAIL {len(unresolved)} removed path(s) do not resolve through the mapping: "
              f"{unresolved[:5]}", file=out)
        return 1
    for p in paths:                                       # drop emptied directories
        d = (root / p).parent
        while d != root and d.is_dir() and not any(d.iterdir()):
            d.rmdir()
            d = d.parent
    print(f"migrated {len(paths)} file(s); mapping appended to {MAP_REL}", file=out)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("migrate")
    m.add_argument("--root", default=None)
    m.add_argument("--dry-run", action="store_true")
    m.add_argument("--jobs", type=int, default=None)
    m.add_argument("--stage", default=None,
                   help="directory outside the repo keeping encoded blobs + results: a dry run "
                        "fills it (resumable), a real run copies from it and re-verifies")
    a = ap.parse_args(argv)
    root = Path(a.root or os.environ.get("PROJECT_ROOT") or os.getcwd())
    return migrate(root, dry_run=a.dry_run, jobs=a.jobs, stage=a.stage)


if __name__ == "__main__":
    sys.exit(main())
