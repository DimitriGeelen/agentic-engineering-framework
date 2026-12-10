"""Copy the evidence a review brief cites into a harness seat's export (T-4933).

A harness reviewer (codex, opencode, antigravity) runs inside `$WDIR/tree`, an exact export (T-5585,
lib/review_export.py) of the reviewed revision that excludes `.context/` (T-3582). The brief names its
screenshots by `.context/...` paths, so inside the export they did not exist, and opencode
refuses reads outside its working directory: every render judge ended with no verdict.

This copies exactly the files the brief cites, from the two evidence areas only, to the
same relative path inside the export. run.sh runs it after the export and BEFORE the
export is fingerprinted, so the unchanged-export check (T-3986) still covers them.

    python3 lib/review_seat_evidence.py <brief.md> <project_dir> <tree> [--manifest <file>]
    python3 lib/review_seat_evidence.py --codex-args <manifest>

T-5309: codex never chose to open the screenshots in judge runs (T-5289), so the runtime
attaches them at launch instead (`codex exec -i <file>`). `--manifest` writes the copied
images (path inside the export, sha256) and which of them are attached — at most
MAX_ATTACHED, in brief order; the rest are listed as not attached. `--codex-args` prints the
`-i <file>` argv for the attached ones, NUL-separated, for run.sh to read with mapfile.
The checker (lib/vote_checker.py) counts an image matched by content hash in this manifest
as viewed: an attached image is in the seat's initial prompt by construction.

T-5640 (832 T-1565): an image cited ANYWHERE in the reviewed tree is attached too, not only the
two areas — codex voted green four rounds on screenshots cited under docs/reports/ it never saw.
Such an image is attached from the export itself (the reviewed bytes, never overwritten from the
working tree) when it is a regular file inside the export (no symlink out), an image type, and no
larger than the commit limit (lib/large_file_limit.py). `unreceived()` names every cited image a
seat will not receive, for `fw reviewer judge --dry-run` to WARN about.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

try:
    from lib import large_file_limit
except ImportError:  # run as a script: lib/ is on sys.path
    import large_file_limit  # type: ignore[no-redef]

#: The evidence areas `fw reviewer judge` cites; nothing else under `.context/` is copied.
#: T-5662: the evidence store (lib/evidence_store.py STORE_REL), where new captures live.
STORE_AREA = ".context/reviews/evidence/blobs/"
AREAS = (".context/working/judge-evidence/", ".context/visual/", STORE_AREA)
_BLOB_RE = re.compile(r"^" + re.escape(STORE_AREA) + r"([0-9a-f]{64})\.webp$")
#: Written by the dispatcher in the dispatch dir, beside brief.md.
KIND_FILE = "worker_kind.txt"
_CITED_RE = re.compile(r"`(\.context/[^`\s]+)`")
#: Images codex accepts on `-i` (its image loader decodes these).
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp")
#: At most this many images are attached (argv and the model's context are both finite).
MAX_ATTACHED = 20
MANIFEST_NAME = "attached-images.json"
#: T-5640: an image path cited anywhere — in backticks, a markdown link target, or bare. An `http:`
#: URL is not a path (`:` and `/` cannot precede a match).
_IMAGE_RE = re.compile(r"(?<![\w/.:~-])((?:/|\.{1,2}/)?[\w.-]+(?:/[\w.-]+)*\.(?:png|jpe?g|gif|webp))\b",
                       re.IGNORECASE)


def cited(brief: str) -> list[str]:
    out: list[str] = []
    for rel in _CITED_RE.findall(brief):
        if rel.startswith(AREAS) and ".." not in Path(rel).parts and rel not in out:
            out.append(rel)
    return out


def cited_images(brief: str) -> list[str]:
    """T-5640: every image path the brief cites, in order, outside the evidence areas (those are
    `cited()`'s). Returned as written: the caller decides whether it lies inside the project."""
    out: list[str] = []
    for rel in _IMAGE_RE.findall(brief):
        if not rel.startswith(AREAS) and rel not in out:
            out.append(rel)
    return out


def _inside(rel: str, base: Path) -> Path | None:
    """`base/rel` resolved, when `rel` is relative, has no `..` and resolves (symlinks followed)
    to a regular file inside `base`; else None."""
    if Path(rel).is_absolute() or ".." in Path(rel).parts:
        return None
    try:
        real = (base / rel).resolve(strict=True)
    except OSError:
        return None
    if not real.is_file() or not real.is_relative_to(base.resolve()):
        return None
    return real


def _over_size(f: Path) -> bool:
    try:
        return f.stat().st_size > large_file_limit.block_bytes()
    except OSError:
        return True


def _seat_blob(rel: str, project: Path, tree: Path, seat_kind: str) -> str | None:
    """T-5662: a cited store blob goes into the export through evidence_store.get_for_seat: the
    WebP itself (checked against its name) for a seat kind that reads WebP, else a PNG with the
    same pixels at `<STORE_AREA><sha>.png`. Returns the relative path written, or None."""
    m = _BLOB_RE.match(rel)
    if not m:
        return None
    try:
        from lib import evidence_store
    except ImportError:  # run as a script: lib/ is on sys.path
        import evidence_store  # type: ignore[no-redef]
    try:
        got = evidence_store.get_for_seat(m.group(1), seat_kind, root=project,
                                          out_dir=tree / STORE_AREA)
    except (OSError, ValueError):
        return None
    dst_rel = STORE_AREA + got.name
    dst = tree / dst_rel
    if got.resolve() != dst.resolve():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(got, dst)
    os.chmod(dst, 0o644)
    return dst_rel


def copy_cited(brief: str, project: Path, tree: Path, seat_kind: str = "") -> list[str]:
    """Copy each cited evidence file; returns the relative paths copied, followed (T-5640) by
    the cited images already in the export that a seat can be given.

    T-5662: a cited store blob is given to the seat through evidence_store.get_for_seat
    (`seat_kind`, from the dispatch dir's worker_kind.txt): WebP, or PNG for a kind not shown to
    read WebP.

    A path that is not a regular file, or that resolves outside its evidence area
    (a symlink out), is skipped. An image outside the areas is taken from the export only, and
    skipped when it is missing there, escapes it, or is over the commit limit."""
    project = project.resolve()
    copied = []
    for rel in cited(brief):
        if rel.startswith(STORE_AREA):
            got = _seat_blob(rel, project, tree, seat_kind)
            if got:
                copied.append(got)
            continue
        src = project / rel
        area = next(a for a in AREAS if rel.startswith(a))
        try:
            real = src.resolve(strict=True)
        except OSError:
            continue
        if not real.is_file() or not str(real).startswith(str(project / area)):
            continue
        dst = tree / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(real, dst)
        os.chmod(dst, 0o644)
        copied.append(rel)
    for rel in cited_images(brief):
        real = _inside(rel, tree)
        if real is not None and not _over_size(real):
            copied.append(rel)
    return copied


def unreceived(brief: str, project: Path) -> list[tuple[str, str]]:
    """T-5640: each cited image a seat will not receive, with why — for `judge --dry-run`.
    Checked against the project working tree (the export does not exist before a dispatch), so a
    file present here but not committed at the reviewed revision is not caught."""
    project = project.resolve()
    out: list[tuple[str, str]] = []
    n_ok = 0
    for rel in [r for r in cited(brief) if r.lower().endswith(IMAGE_EXTS)] + cited_images(brief):
        p = Path(rel)
        if p.is_absolute() or ".." in p.parts:
            out.append((rel, "outside the project"))
            continue
        if rel.startswith(".context/") and not rel.startswith(AREAS):
            out.append((rel, "under .context/ outside the evidence areas: not in the export"))
            continue
        area = next((a for a in AREAS if rel.startswith(a)), "")
        real = _inside(rel, project)
        if not (project / rel).exists():
            out.append((rel, "missing in the project"))
        elif real is None or not real.is_relative_to(project / area):
            out.append((rel, "not a regular file inside the project (symlink out?)"))
        elif _over_size(project / rel):
            out.append((rel, f"over the size cap of {large_file_limit.human(large_file_limit.block_bytes())}"))
        elif n_ok >= MAX_ATTACHED or "," in rel:
            out.append((rel, "comma in path" if "," in rel else f"over the attach cap of {MAX_ATTACHED}"))
        else:
            n_ok += 1
    return out


def image_manifest(copied: list[str], tree: Path, cap: int = MAX_ATTACHED) -> dict:
    """The images among `copied` (relative paths inside `tree`), each with its sha256; the
    first `cap` are attached, the rest are named as not attached. A path holding a comma is
    never attached: codex splits `-i` values on commas."""
    attached, not_attached = [], []
    for rel in copied:
        if not rel.lower().endswith(IMAGE_EXTS):
            continue
        f = tree / rel
        try:
            sha = hashlib.sha256(f.read_bytes()).hexdigest()
        except OSError:
            continue
        ent = {"path": rel, "file": str(f), "sha256": sha}
        if len(attached) < cap and "," not in str(f):
            attached.append(ent)
        else:
            not_attached.append({**ent, "why": "comma in path" if "," in str(f)
                                 else f"over the cap of {cap}"})
    return {"schema": 1, "task": "T-5309", "how": "codex exec -i", "cap": cap,
            "attached": attached, "not_attached": not_attached}


def write_manifest(path: Path, manifest: dict) -> None:
    tmp = f"{path}.tmp.{os.getpid()}-{os.urandom(4).hex()}"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1)
        fh.write("\n")
    os.replace(tmp, path)


def codex_image_argv(manifest: dict) -> list[str]:
    """`-i <file>` for every attached image, in manifest order."""
    out: list[str] = []
    for ent in manifest.get("attached") or []:
        f = str(ent.get("file") or "")
        if f:
            out += ["-i", f]
    return out


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "--codex-args":
        try:
            manifest = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return 0                       # no manifest: nothing attached
        sys.stdout.write("".join(a + "\0" for a in codex_image_argv(manifest)))
        return 0
    manifest_out = None
    if len(argv) == 5 and argv[3] == "--manifest":
        manifest_out = Path(argv[4])
        argv = argv[:3]
    if len(argv) != 3:
        print("usage: review_seat_evidence.py <brief.md> <project_dir> <tree> [--manifest <file>]",
              file=sys.stderr)
        return 2
    brief, project, tree = Path(argv[0]), Path(argv[1]), Path(argv[2])
    kind_file = brief.parent / KIND_FILE
    kind = kind_file.read_text(errors="replace").strip() if kind_file.is_file() else ""
    copied = copy_cited(brief.read_text(errors="replace"), project, tree, seat_kind=kind)
    print(f"review-seat-evidence: copied {len(copied)} cited file(s) into the export")
    if manifest_out is not None:
        m = image_manifest(copied, tree)
        write_manifest(manifest_out, m)
        print(f"review-seat-evidence: {len(m['attached'])} image(s) to attach, "
              f"{len(m['not_attached'])} not attached (T-5309)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
