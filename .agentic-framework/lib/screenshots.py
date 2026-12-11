#!/usr/bin/env python3
"""Screenshot storage for projects that take their own captures (T-5726, slice 3 of T-5723).

One setting decides how a new screenshot is stored, one helper saves and finds them, one
command compacts an existing archive, one command checks whether a lossy format keeps the
text readable. Background and measurements: docs/reports/T-5723-screenshot-storage.md.

Settings (fw config set KEY VALUE; env FW_KEY > .framework.yaml > default):

    SCREENSHOT_FORMAT   webp-lossless (default) | webp | jpeg | png
    SCREENSHOT_QUALITY  1-100, default 95; used only by the lossy formats webp and jpeg

webp-lossless keeps every pixel (UI captures measured 2.9x smaller than PNG). The lossy
formats are for photographic or game frames; run `fw screenshots check-quality` on a sample
before choosing one (q90 lost OCR digits on a game font in T-5723, q97 matched).

Library, from Python in a project (framework repo: lib/; consumer: .agentic-framework/lib/):

    import sys; sys.path.insert(0, ".agentic-framework/lib")
    import screenshots
    path = screenshots.save(png_bytes_or_PIL_image, "shots", "level-3-boss")
    path = screenshots.save(img, "shots", "frame-0007", purpose="pixel-diff")   # stays PNG
    path = screenshots.find("shots", "level-3-boss")    # .webp/.png/.jpg/.jpeg, or None

`save` writes `<dir>/<stem><ext>` atomically and returns the path. A lossless save is decoded
and compared pixel for pixel before it is kept. An image taller or wider than WebP's 16,383 px
is saved as PNG with a warning, never cut. `purpose` picks a per-purpose format from
PURPOSE_FORMATS (pixel-diff and diff -> png) before the setting applies; `fmt=` overrides both.

Commands (fw screenshots ...):

    compact <dir> [--apply] [--json]
        PNG -> SCREENSHOT_FORMAT. Dry-run unless --apply. Each output is decoded and checked
        (pixels equal for webp-lossless, dimensions equal for lossy) before the original is
        deleted. Refuses any path under .context/reviews/ and any file a review ledger cites
        (lib/evidence_sweep.py's citation reader, plus a literal path match on every ledger
        line). A file whose encoding is not smaller is left as it is.
    check-quality <dir> --format jpeg|webp [--quality N] [--sample K] [--json]
        OCRs a sample as stored and as re-encoded, and reports per-file text mismatches.
        Exit 0 all match, 1 a mismatch, 3 NOT CHECKED (no OCR tool, or no text found).

Recorded review evidence is never re-encoded: .context/reviews/ has its own store
(lib/evidence_store.py, already lossless WebP).
"""

from __future__ import annotations

import argparse
import difflib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path
from typing import Union

from PIL import Image

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import evidence_store  # noqa: E402  (the one lossless WebP encoder)

FORMAT_KEY = "SCREENSHOT_FORMAT"
QUALITY_KEY = "SCREENSHOT_QUALITY"
DEFAULT_FORMAT = "webp-lossless"
DEFAULT_QUALITY = 95
#: format -> file extension it is written with
FORMATS = {"webp-lossless": ".webp", "webp": ".webp", "jpeg": ".jpg", "png": ".png"}
LOSSY = frozenset({"webp", "jpeg"})
#: extensions find() resolves, in order after the configured one
FIND_EXTS = (".webp", ".png", ".jpg", ".jpeg")
#: per-purpose format, ahead of the setting (pixel diffs want exact PNG bytes)
PURPOSE_FORMATS = {"pixel-diff": "png", "diff": "png"}
MAX_WEBP_SIDE = evidence_store.MAX_SIDE
REVIEWS_REL = ".context/reviews"
_STEM_RE = re.compile(r"^[^/\\\x00]+$")

Source = Union[bytes, bytearray, Image.Image]


# --- settings -------------------------------------------------------------------------------

def _root(root=None) -> Path:
    return Path(root or os.environ.get("PROJECT_ROOT") or os.getcwd())


def _setting(key: str, root=None) -> str:
    raw = os.environ.get(f"FW_{key}") or ""
    if raw:
        return raw.strip()
    try:
        import yaml
        data = yaml.safe_load((_root(root) / ".framework.yaml").read_text()) or {}
        for scope in (data, data.get("config") or {}):
            if isinstance(scope, dict) and scope.get(key) not in (None, ""):
                return str(scope[key]).strip()
    except Exception:  # noqa: BLE001 - no or unreadable config: the default
        pass
    return ""


def check_format(fmt: str) -> str:
    f = (fmt or "").strip().lower()
    if f not in FORMATS:
        raise ValueError(f"screenshot format {fmt!r} is not one of {', '.join(FORMATS)}")
    return f


def check_quality(q) -> int:
    try:
        n = int(str(q).strip())
    except ValueError:
        raise ValueError(f"screenshot quality {q!r} must be an integer 1-100") from None
    if not 1 <= n <= 100:
        raise ValueError(f"screenshot quality {q!r} must be an integer 1-100")
    return n


def configured_format(purpose: str | None = None, root=None) -> str:
    if purpose and purpose in PURPOSE_FORMATS:
        return PURPOSE_FORMATS[purpose]
    return check_format(_setting(FORMAT_KEY, root) or DEFAULT_FORMAT)


def configured_quality(root=None) -> int:
    return check_quality(_setting(QUALITY_KEY, root) or DEFAULT_QUALITY)


# --- encode / decode ------------------------------------------------------------------------

def _open(src: Source) -> Image.Image:
    if isinstance(src, Image.Image):
        im = src
    else:
        im = Image.open(io.BytesIO(bytes(src)))
    im.load()
    return im


def _flat_rgb(im: Image.Image) -> Image.Image:
    """RGB for JPEG: transparency composited onto white."""
    rgba = im.convert("RGBA")
    if rgba.getchannel("A").getextrema() == (255, 255):
        return rgba.convert("RGB")
    bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    return Image.alpha_composite(bg, rgba).convert("RGB")


def encode(im: Image.Image, fmt: str, quality: int = DEFAULT_QUALITY) -> bytes:
    """Bytes of `im` in `fmt`. webp-lossless is lib/evidence_store.encode (lossless, exact,
    no metadata). Raises ValueError for a WebP side above 16,383 px."""
    fmt = check_format(fmt)
    if fmt in ("webp-lossless", "webp") and max(im.size) > MAX_WEBP_SIDE:
        raise ValueError(f"{im.size} exceeds WebP's {MAX_WEBP_SIDE} px per side")
    if fmt == "webp-lossless":
        if im.mode not in evidence_store._LOSSLESS_MODES:
            raise ValueError(f"mode {im.mode} cannot be stored losslessly as WebP")
        return evidence_store.encode(im)
    buf = io.BytesIO()
    if fmt == "png":
        im.save(buf, format="PNG", optimize=True)
    elif fmt == "jpeg":
        _flat_rgb(im).save(buf, format="JPEG", quality=check_quality(quality), optimize=True)
    else:  # lossy webp
        im.convert("RGBA" if "A" in im.getbands() else "RGB").save(
            buf, format="WEBP", quality=check_quality(quality), method=6)
    return buf.getvalue()


def same_pixels(a: Image.Image, b: Image.Image) -> bool:
    return evidence_store._rgba(a) == evidence_store._rgba(b)


def verify(original: Image.Image, data: bytes, fmt: str) -> str:
    """'' when `data` decodes and holds `original` (pixels for lossless, size for lossy),
    else the reason it does not."""
    try:
        out = Image.open(io.BytesIO(data))
        out.load()
    except Exception as e:  # noqa: BLE001
        return f"output does not decode: {e}"
    if out.size != original.size:
        return f"size {out.size} != {original.size}"
    if fmt not in LOSSY and not same_pixels(original, out):
        return "pixels differ after a lossless encode"
    return ""


def _write_atomic(path: Path, data: bytes) -> None:
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# --- library API ----------------------------------------------------------------------------

def save(image_or_png_bytes: Source, dir, stem: str, purpose: str | None = None, *,
         fmt: str | None = None, quality: int | None = None, root=None) -> Path:
    """Store a screenshot as `<dir>/<stem><ext>` in the configured format; return its path."""
    if not stem or not _STEM_RE.match(stem) or stem in (".", ".."):
        raise ValueError(f"stem {stem!r} must be a plain file name without a directory")
    im = _open(image_or_png_bytes)
    f = check_format(fmt) if fmt else configured_format(purpose, root)
    q = check_quality(quality) if quality is not None else configured_quality(root)
    if f in ("webp-lossless", "webp") and max(im.size) > MAX_WEBP_SIDE:
        warnings.warn(f"screenshots.save: {stem} is {im.size[0]}x{im.size[1]}, above WebP's "
                      f"{MAX_WEBP_SIDE} px per side; saved as PNG, not cut", stacklevel=2)
        f = "png"
    if f == "webp-lossless" and im.mode not in evidence_store._LOSSLESS_MODES:
        warnings.warn(f"screenshots.save: {stem} mode {im.mode} has no lossless WebP form; "
                      "saved as PNG", stacklevel=2)
        f = "png"
    data = encode(im, f, q)
    if f != "png":
        why = verify(im, data, f)
        if why:
            raise ValueError(f"screenshots.save: {stem}: {why}")
    d = Path(dir)
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{stem}{FORMATS[f]}"
    _write_atomic(path, data)
    return path


def find(dir, stem: str, root=None) -> Path | None:
    """The stored screenshot `<dir>/<stem>.*` (.webp, .png, .jpg, .jpeg), configured
    extension first; None when there is none."""
    d = Path(dir)
    try:
        first = FORMATS[configured_format(root=root)]
    except ValueError:
        first = ".webp"
    for ext in (first,) + tuple(e for e in FIND_EXTS if e != first):
        for cand in (d / f"{stem}{ext}", d / f"{stem}{ext.upper()}"):
            if cand.is_file():
                return cand
    return None


# --- compact --------------------------------------------------------------------------------

def _rel(p: Path, root: Path) -> str | None:
    try:
        return os.path.normpath(os.path.relpath(p.resolve(), root.resolve())).replace("\\", "/")
    except ValueError:
        return None


def _under(rel: str | None, prefix: str) -> bool:
    return rel is not None and not rel.startswith("..") and (rel == prefix or rel.startswith(prefix + "/"))


def _ledger_lines(root: Path) -> list[str]:
    base = root / REVIEWS_REL
    lines: list[str] = []
    for f in sorted(base.rglob("*.jsonl")) if base.is_dir() else []:
        try:
            lines.extend(f.read_text(encoding="utf-8", errors="replace").splitlines())
        except OSError:
            continue
    return lines


class _Citations:
    """lib/evidence_sweep.py's citation reader (the visual/judge-evidence scopes), plus a
    literal match of the path, or a directory above it, on any ledger line. Errs toward
    keeping: a false 'cited' keeps a file, a false 'uncited' could break a ledger row."""

    def __init__(self, root: Path) -> None:
        import evidence_sweep
        self._sweep = evidence_sweep
        self.refs = evidence_sweep.scan_refs(root)
        self.text = "\n".join(_ledger_lines(root))

    def why(self, rel: str | None) -> str:
        if rel is None or rel.startswith(".."):
            return ""
        r = self._sweep.cited(rel, self.refs)
        if r:
            return r
        p = rel
        while p and p not in (".", ".context"):
            # the path itself, not a longer path that starts with it (a file inside a
            # directory does not cite the directory)
            if re.search(r"(?<![\w.\-])" + re.escape(p) + r"/?(?![\w.\-]|/[^\s\"'])", self.text):
                return "path cited" if p == rel else f"directory {p} cited"
            p = os.path.dirname(p)
        return ""


def compact(dir, *, apply: bool = False, root=None, fmt: str | None = None,
            quality: int | None = None) -> dict:
    root_p = _root(root)
    d = Path(dir)
    f = check_format(fmt) if fmt else configured_format(root=root_p)
    q = check_quality(quality) if quality is not None else configured_quality(root_p)
    rep = {"format": f, "quality": q if f in LOSSY else None, "apply": apply, "dir": str(d),
           "converted": 0, "refused_reviews": 0, "refused_cited": 0, "skipped": 0,
           "failed": 0, "bytes_before": 0, "bytes_after": 0, "files": []}

    def note(path, action, why="", before=0, after=0):
        rep["files"].append({"path": str(path), "action": action, "reason": why,
                             "bytes_before": before, "bytes_after": after})

    if _under(_rel(d, root_p), REVIEWS_REL):
        raise ValueError(f"refused: {d} is under {REVIEWS_REL}/ (review evidence is never "
                         "re-encoded)")
    if not d.is_dir():
        raise ValueError(f"not a directory: {d}")
    if f == "png":
        rep["note"] = "SCREENSHOT_FORMAT is png: nothing to convert"
        return rep
    cites = _Citations(root_p)
    ext = FORMATS[f]
    pngs = sorted(p for p in d.rglob("*") if p.suffix.lower() == ".png")
    for p in pngs:
        if p.is_symlink() or not p.is_file():
            rep["skipped"] += 1
            note(p, "skipped", "symlink or not a regular file")
            continue
        rel = _rel(p, root_p)
        if _under(rel, REVIEWS_REL):
            rep["refused_reviews"] += 1
            note(p, "refused", f"under {REVIEWS_REL}/")
            continue
        why = cites.why(rel)
        if why:
            rep["refused_cited"] += 1
            note(p, "refused", f"cited by a review ledger ({why})")
            continue
        size = p.stat().st_size
        target = p.with_suffix(ext)
        if target.exists():
            rep["skipped"] += 1
            note(p, "skipped", f"{target.name} already exists", size)
            continue
        try:
            im = _open(p.read_bytes())
            data = encode(im, f, q)
        except Exception as e:  # noqa: BLE001
            rep["failed"] += 1
            note(p, "failed", f"cannot encode: {e}", size)
            continue
        bad = verify(im, data, f)
        if bad:
            rep["failed"] += 1
            note(p, "failed", bad, size)
            continue
        if len(data) >= size:
            rep["skipped"] += 1
            note(p, "skipped", "encoding is not smaller", size, len(data))
            continue
        if apply:
            _write_atomic(target, data)
            bad = verify(im, target.read_bytes(), f)   # what is on disk, not what was meant
            if bad:
                target.unlink(missing_ok=True)
                rep["failed"] += 1
                note(p, "failed", f"written file: {bad}", size)
                continue
            p.unlink()
        rep["converted"] += 1
        rep["bytes_before"] += size
        rep["bytes_after"] += len(data)
        note(p, "converted" if apply else "would convert", "", size, len(data))
    rep["bytes_saved"] = rep["bytes_before"] - rep["bytes_after"]
    return rep


# --- quality check --------------------------------------------------------------------------

def ocr_tool() -> str | None:
    return shutil.which("tesseract")


def _ocr(tool: str, im: Image.Image, tmp: Path, name: str) -> str:
    src = tmp / f"{name}.png"
    _flat_rgb(im).save(src, format="PNG")
    r = subprocess.run([tool, str(src), "stdout"], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"{tool} exit {r.returncode}: {r.stderr.strip()[:200]}")
    return " ".join(r.stdout.split())


def _sample(files: list[Path], k: int) -> list[Path]:
    if k <= 0 or len(files) <= k:
        return files
    step = len(files) / k
    return [files[int(i * step)] for i in range(k)]


def check_quality_dir(dir, fmt: str, quality: int, sample: int = 10) -> tuple[int, dict]:
    """(exit code, report). 3 = NOT CHECKED, 1 = a mismatch, 0 = every sampled text matches."""
    f = check_format(fmt)
    rep = {"format": f, "quality": quality, "dir": str(dir), "files": [], "checked": 0,
           "mismatched": 0, "no_text": 0}
    tool = ocr_tool()
    if not tool:
        rep["not_checked"] = "no OCR tool on PATH (tesseract); readability was not checked"
        return 3, rep
    files = sorted(p for p in Path(dir).rglob("*")
                   if p.is_file() and p.suffix.lower() in FIND_EXTS)
    if not files:
        rep["not_checked"] = f"no images in {dir}"
        return 3, rep
    with tempfile.TemporaryDirectory(prefix="fw-shot-ocr-") as t:
        tmp = Path(t)
        for i, p in enumerate(_sample(files, sample)):
            try:
                im = _open(p.read_bytes())
                enc = Image.open(io.BytesIO(encode(im, f, quality)))
                enc.load()
                a = _ocr(tool, im, tmp, f"a{i}")
                b = _ocr(tool, enc, tmp, f"b{i}")
            except Exception as e:  # noqa: BLE001
                rep["files"].append({"path": str(p), "result": "error", "detail": str(e)})
                rep["mismatched"] += 1
                continue
            if not a:
                rep["no_text"] += 1
                rep["files"].append({"path": str(p), "result": "no text in original"})
                continue
            rep["checked"] += 1
            if a == b:
                rep["files"].append({"path": str(p), "result": "match"})
            else:
                rep["mismatched"] += 1
                diff = [w for w in difflib.ndiff(a.split(), b.split()) if w[:1] in "-+"]
                rep["files"].append({"path": str(p), "result": "mismatch",
                                     "detail": " ".join(diff)[:400]})
    if rep["checked"] == 0 and rep["mismatched"] == 0:
        rep["not_checked"] = "OCR found no text in any sampled original"
        return 3, rep
    return (1 if rep["mismatched"] else 0), rep


# --- CLI ------------------------------------------------------------------------------------

def _mb(n: int) -> str:
    return f"{n / 1_048_576:.2f} MB"


def _cmd_compact(a) -> int:
    try:
        rep = compact(a.dir, apply=a.apply)
    except ValueError as e:
        print(f"fw screenshots compact: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(rep, indent=2))
        return 1 if rep["failed"] else 0
    for fl in rep["files"]:
        if a.verbose or fl["action"] not in ("would convert", "converted"):
            print(f"  {fl['action']:<13} {fl['path']}" + (f"  ({fl['reason']})" if fl["reason"] else ""))
    if rep.get("note"):
        print(rep["note"])
    verb = "converted" if a.apply else "would convert"
    fmt = rep["format"] + (f" q{rep['quality']}" if rep["quality"] else "")
    print(f"{verb}: {rep['converted']} PNG -> {fmt}; refused: {rep['refused_reviews']} under "
          f"{REVIEWS_REL}/, {rep['refused_cited']} cited; skipped: {rep['skipped']}; "
          f"failed: {rep['failed']}")
    print(f"bytes: {_mb(rep['bytes_before'])} -> {_mb(rep['bytes_after'])}, "
          f"saved {_mb(rep.get('bytes_saved', 0))}")
    if not a.apply and rep["converted"]:
        print("dry run: nothing written or deleted; add --apply to convert")
    return 1 if rep["failed"] else 0


def _cmd_quality(a) -> int:
    try:
        fmt = check_format(a.format)
        q = check_quality(a.quality) if a.quality is not None else configured_quality()
    except ValueError as e:
        print(f"fw screenshots check-quality: {e}", file=sys.stderr)
        return 2
    code, rep = check_quality_dir(a.dir, fmt, q, a.sample)
    if a.json:
        print(json.dumps(rep, indent=2))
        return code
    if code == 3:
        print(f"NOT CHECKED: {rep['not_checked']}")
        return 3
    for fl in rep["files"]:
        print(f"  {fl['result']:<20} {fl['path']}" + (f"\n      {fl['detail']}" if fl.get("detail") else ""))
    print(f"{fmt} q{q}: {rep['checked']} checked, {rep['mismatched']} mismatched, "
          f"{rep['no_text']} without text")
    return code


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="fw screenshots", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    c = sub.add_parser("compact", help="convert PNGs to SCREENSHOT_FORMAT (dry-run unless --apply)")
    c.add_argument("dir")
    c.add_argument("--apply", action="store_true")
    c.add_argument("--json", action="store_true")
    c.add_argument("--verbose", "-v", action="store_true", help="list every converted file")
    q = sub.add_parser("check-quality", help="OCR original vs encoded on a sample")
    q.add_argument("dir")
    q.add_argument("--format", required=True, help="jpeg | webp | webp-lossless | png")
    q.add_argument("--quality", type=int, default=None, help="default SCREENSHOT_QUALITY")
    q.add_argument("--sample", type=int, default=10, help="files to check (default 10)")
    q.add_argument("--json", action="store_true")
    sub.add_parser("help", help="this text")
    a = ap.parse_args(argv)
    if a.cmd == "compact":
        return _cmd_compact(a)
    if a.cmd == "check-quality":
        return _cmd_quality(a)
    ap.print_help()
    return 0 if a.cmd == "help" else 2


if __name__ == "__main__":
    sys.exit(main())
