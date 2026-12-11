#!/usr/bin/env python3
"""fw ux shots — capture every named state at every configured width (T-4212).

T-4202 GO convention: a render-surface change is screenshotted at >=3 widths
per touched state, into `.context/visual/<task>/<state>@<width>.png`. The
checklist in `## Visual Verification` then reads each shot control by control.

Why a separate verb and not a flag on `ux-review`: ux-review is a palette and
theme engine (picker pages, guide coherence, report/gallery writers under
web/static). This verb only answers "what did every width look like", and
its planning half is pure so it is tested without a browser.

Usage:
    fw ux shots T-XXX toolbar=http://127.0.0.1:3000/tasks/T-1 [more state=URL ...]
    fw ux shots T-XXX file:///abs/page.html            (state name from the file stem)
    fw ux shots T-XXX checked=@steps.yaml              (an interaction state, T-4391)

A steps file is a YAML list of single-op steps, executed here in order, nothing else:
    - goto: http://127.0.0.1:3000/map       # http, https or file; the list starts with one
    - click: "#check"
    - fill: {selector: "#q", text: "hello"}
    - press: Enter
    - hover: ".row"
    - wait-for: "#result"                   # a selector, or {text: "Done"}
      timeout: 5000                         # optional on any step, milliseconds
    - crop: {from: "#section-a", to: "#section-b"}   # optional, last step only (T-4958)
A crop limits the shot to one band of the page, at full page width: from the top of `from`
to the top of `to`, or `crop: "#el"` for that element's own top-to-bottom. It is for pages
too tall to read whole (a 46,000 px /approvals); every other shot stays full-page.
No other op and no other key is accepted, so a steps file can never carry code. Every
capture writes `.context/visual/<task>/<state>.capture.json` beside its PNGs: the source,
the steps file's sha256 and each shot's sha256, so a reviewer sees what produced each image.
T-5662: each shot is also put into the evidence store (lib/evidence_store.py, lossless WebP,
content-addressed; a tall page as viewport-height segments), and the manifest names its store
entry. Reviews cite the store blobs; the PNG stays as the local, git-ignored working copy.
T-5725: no full-page image is ever written. Each width is shot as viewport-height bands (one
clip per band) straight into the store; full page height only at UX_SHOT_FULL_WIDTH (default
1440), the top UX_SHOT_BAND_SEGMENTS bands (default 2) at the other widths, and a crop step's
band at every width. The PNG at the convention path is the first band only. A shot cut short is
named in the output and in the manifest (`cut_short`: state, width, captured vs total px).

Exit codes: 0 all shots written; 2 usage/config error; 3 NOT CHECKED
(Playwright or its browser unavailable — nothing was captured, nothing passed).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_WIDTHS = (1024, 1440, 1920)
MIN_WIDTHS = 3
MIN_WIDTH_PX = 320
MAX_WIDTH_PX = 7680
VIEWPORT_HEIGHT = 1000
STORE_NOTE = ".context/reviews/evidence/blobs/"   # lib/evidence_store.STORE_REL
#: T-5725: the one width captured at full page height (registry UX_SHOT_FULL_WIDTH) and the
#: number of viewport-height bands captured at every other width (UX_SHOT_BAND_SEGMENTS).
DEFAULT_FULL_WIDTH = 1440
DEFAULT_BAND_SEGMENTS = 2
MAX_BAND_SEGMENTS = 20

STEP_OPS = ("goto", "click", "fill", "press", "hover", "wait-for", "crop")
DEFAULT_STEP_TIMEOUT_MS = 10000
MAX_STEP_TIMEOUT_MS = 120000
MAX_STEPS = 100

TASK_RE = re.compile(r"^T-\d+$")
STATE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")

EXIT_OK = 0
EXIT_OVERSIZED = 1   # T-5173: a shot is over the commit limit; it would strand a review verdict
EXIT_USAGE = 2
EXIT_NOT_CHECKED = 3

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lib import large_file_limit  # noqa: E402


def size_report(paths) -> tuple[list[str], list[str]]:
    """T-5173: (errors, warnings) for shots over the commit limit / over half of it."""
    limit = large_file_limit.block_bytes()
    errors, warnings_ = [], []
    for p in paths:
        try:
            size = Path(p).stat().st_size
        except OSError:
            continue
        if size > limit:
            errors.append(
                f"{p} is {large_file_limit.human(size)}, over the {large_file_limit.human(limit)} "
                "commit limit (FW_LARGE_FILE_BLOCK_BYTES): a review citing it cannot commit its "
                "verdict. Shoot only the part that matters with a steps file ending in a crop step, "
                "e.g. `- crop: \"#section\"` (see `fw ux shots --help`, T-4958).")
        elif size > limit // 2:
            warnings_.append(
                f"{p} is {large_file_limit.human(size)}, more than half the "
                f"{large_file_limit.human(limit)} commit limit; consider a crop step.")
    return errors, warnings_


def segment_report(stored: dict) -> list[str]:
    """T-5686: warnings for a state stored as more evidence segments than one review seat is given
    (review_seat_evidence.MAX_ATTACHED): at one width, and over all its widths. `fw reviewer judge`
    refuses such a checklist, since the ledger needs every shot cited and a seat cannot see them."""
    from lib import review_seat_evidence
    cap = review_seat_evidence.MAX_ATTACHED
    out, totals = [], {}
    for (state, width), e in sorted(stored.items()):
        n = len(e.get("segments") or []) or 1
        totals[state] = totals.get(state, 0) + n
        if n > cap:
            out.append(f"{state}@{width} is stored as {n} segments, more than the {cap} images a review "
                       "seat is given: `fw reviewer judge` will refuse it. Shoot only the part that "
                       "matters with a steps file ending in a crop step (T-4958).")
    for state, n in totals.items():
        if n > cap:
            out.append(f"state '{state}' is {n} segments in total over its widths, more than the {cap} "
                       "images a review seat is given; consider a crop step (T-4958).")
    return out


class PlanError(ValueError):
    """Bad widths, task id, state name or URL. Message is shown to the operator."""


class NotChecked(RuntimeError):
    """Capture could not run here. The shot is NOT CHECKED, not passed."""


@dataclass(frozen=True)
class Shot:
    state: str
    url: str
    width: int
    path: Path
    steps: tuple | None = None       # T-4391: validated steps for an interaction state
    steps_file: str = ""
    steps_sha256: str = ""
    band_limit: int | None = None    # T-5725: bands to capture at this width; None = full height


def parse_widths(raw: str | None) -> list[int]:
    """Parse a comma-separated width list. Empty/None falls back to the default.

    Validation: integers only, each within [MIN_WIDTH_PX, MAX_WIDTH_PX], no
    duplicates, and at least MIN_WIDTHS entries (T-4202: >=3 widths per state).
    """
    if raw is None or not str(raw).strip():
        return list(DEFAULT_WIDTHS)
    parts = [p.strip() for p in str(raw).split(",")]
    widths: list[int] = []
    for p in parts:
        if not p.isdigit():
            raise PlanError(f"UX_SHOT_WIDTHS entry {p!r} is not an integer width (value: {raw!r})")
        w = int(p)
        if not MIN_WIDTH_PX <= w <= MAX_WIDTH_PX:
            raise PlanError(f"UX_SHOT_WIDTHS entry {w} outside {MIN_WIDTH_PX}..{MAX_WIDTH_PX}")
        if w in widths:
            raise PlanError(f"UX_SHOT_WIDTHS repeats width {w} (value: {raw!r})")
        widths.append(w)
    if len(widths) < MIN_WIDTHS:
        raise PlanError(
            f"UX_SHOT_WIDTHS has {len(widths)} width(s); T-4202 requires at least {MIN_WIDTHS} "
            f"(value: {raw!r}, default {','.join(map(str, DEFAULT_WIDTHS))})"
        )
    return widths


def parse_full_width(raw: str | None) -> int:
    """T-5725: UX_SHOT_FULL_WIDTH, the width captured at full page height. Empty -> 1440."""
    if raw is None or not str(raw).strip():
        return DEFAULT_FULL_WIDTH
    v = str(raw).strip()
    if not v.isdigit() or not MIN_WIDTH_PX <= int(v) <= MAX_WIDTH_PX:
        raise PlanError(f"UX_SHOT_FULL_WIDTH {raw!r} must be an integer width {MIN_WIDTH_PX}..{MAX_WIDTH_PX}")
    return int(v)


def parse_band_segments(raw: str | None) -> int:
    """T-5725: UX_SHOT_BAND_SEGMENTS, the viewport-height bands captured at every width but the
    full-height one. Empty -> 2."""
    if raw is None or not str(raw).strip():
        return DEFAULT_BAND_SEGMENTS
    v = str(raw).strip()
    if not v.isdigit() or not 1 <= int(v) <= MAX_BAND_SEGMENTS:
        raise PlanError(f"UX_SHOT_BAND_SEGMENTS {raw!r} must be an integer 1..{MAX_BAND_SEGMENTS}")
    return int(v)


def full_height_width(widths: list[int], full: int) -> int:
    """The one width shot at full page height: `full` when it is in `widths`, else the nearest
    width in the list (the wider one on a tie), so every capture has exactly one full-height pass."""
    if full in widths:
        return full
    return min(widths, key=lambda w: (abs(w - full), -w))


def bands(total_px: int, band_px: int, top: int = 0, limit: int | None = None) -> list[tuple[int, int]]:
    """T-5725: viewport-height bands (top inclusive, bottom exclusive) covering rows top..total_px,
    at most `limit` of them (None: all). The last band may be shorter."""
    out = []
    y = top
    while y < total_px and (limit is None or len(out) < limit):
        out.append((y, min(y + band_px, total_px)))
        y += band_px
    return out


def validate_task(task: str) -> str:
    if not TASK_RE.match(task or ""):
        raise PlanError(f"task id {task!r} must look like T-NNNN")
    return task


def validate_state(state: str) -> str:
    if not STATE_RE.match(state or ""):
        raise PlanError(
            f"state name {state!r} must be lowercase letters, digits, '-' or '_' "
            "(it becomes the file name)"
        )
    return state


def shot_path(root: Path, task: str, state: str, width: int) -> Path:
    """Convention path: <root>/.context/visual/<task>/<state>@<width>.png"""
    return Path(root) / ".context" / "visual" / validate_task(task) / f"{validate_state(state)}@{width}.png"


def _check_url(url: str) -> str:
    if urlparse(url).scheme not in ("http", "https", "file"):
        raise PlanError(f"URL {url!r} must be http, https or file")
    return url


def _text(op: str, i: int, v) -> str:
    if not isinstance(v, str) or not v.strip():
        raise PlanError(f"step {i} ({op}) needs a non-empty string, got {v!r}")
    return v


def _step(i: int, raw) -> dict:
    """One validated step: {'op', <args>, 'timeout'}. Anything outside STEP_OPS is refused."""
    if not isinstance(raw, dict):
        raise PlanError(f"step {i} must be a mapping like `- click: \"#id\"`, got {raw!r}")
    ops = [k for k in raw if k in STEP_OPS]
    unknown = [k for k in raw if k not in STEP_OPS and k != "timeout"]
    if unknown and not ops:
        raise PlanError(f"step {i}: {unknown[0]!r} is not an allowed step ({', '.join(STEP_OPS)})")
    if unknown:
        raise PlanError(f"step {i}: unknown key {unknown[0]!r} (only the op and `timeout`)")
    if len(ops) != 1:
        raise PlanError(f"step {i} must name exactly one op, got {ops or 'none'}")
    op, v = ops[0], raw[ops[0]]
    st: dict = {"op": op}
    if op == "goto":
        st["url"] = _check_url(_text(op, i, v))
    elif op in ("click", "hover"):
        st["selector"] = _text(op, i, v)
    elif op == "press":
        st["key"] = _text(op, i, v)
    elif op == "fill":
        if not isinstance(v, dict) or set(v) != {"selector", "text"} or not isinstance(v["text"], str):
            raise PlanError(f"step {i} (fill) needs {{selector: ..., text: ...}}, got {v!r}")
        st["selector"], st["text"] = _text(op, i, v["selector"]), v["text"]
    elif op == "crop":
        if isinstance(v, dict):
            if set(v) not in ({"from"}, {"from", "to"}):
                raise PlanError(f"step {i} (crop) takes a selector or {{from: ..., to: ...}}, got {v!r}")
            st["from"] = _text(op, i, v["from"])
            if "to" in v:
                st["to"] = _text(op, i, v["to"])
        else:
            st["from"] = _text(op, i, v)
    else:  # wait-for: a selector, or {selector: ...} / {text: ...}
        if isinstance(v, dict):
            if len(v) != 1 or next(iter(v)) not in ("selector", "text"):
                raise PlanError(f"step {i} (wait-for) takes a selector or exactly one of "
                                f"{{selector: ...}} / {{text: ...}}, got {v!r}")
            k = next(iter(v))
            st[k] = _text(op, i, v[k])
        else:
            st["selector"] = _text(op, i, v)
    if "timeout" in raw:
        t = raw["timeout"]
        if isinstance(t, bool) or not isinstance(t, int) or not 0 < t <= MAX_STEP_TIMEOUT_MS:
            raise PlanError(f"step {i} timeout {t!r} must be an integer 1..{MAX_STEP_TIMEOUT_MS} ms")
        st["timeout"] = t
    return st


def load_steps(path: Path) -> list[dict]:
    """Parse and validate a steps file (YAML or JSON). A bad file is a PlanError, never run."""
    try:
        import yaml
        doc = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise PlanError(f"steps file {str(path)!r} cannot be read ({exc.strerror or exc})") from exc
    except Exception as exc:  # noqa: BLE001 - yaml.YAMLError and friends
        raise PlanError(f"steps file {str(path)!r} is not valid YAML ({exc})") from exc
    if not isinstance(doc, list):
        raise PlanError(f"steps file {str(path)!r} must be a list of steps")
    if not doc:
        raise PlanError(f"steps file {str(path)!r} has no steps")
    if len(doc) > MAX_STEPS:
        raise PlanError(f"steps file {str(path)!r} has {len(doc)} steps (max {MAX_STEPS})")
    steps = [_step(i, raw) for i, raw in enumerate(doc, 1)]
    if steps[0]["op"] != "goto":
        raise PlanError(f"steps file {str(path)!r} must start with goto (the page the state is on)")
    crops = [i for i, st in enumerate(steps, 1) if st["op"] == "crop"]
    if crops and crops != [len(steps)]:
        raise PlanError(f"steps file {str(path)!r}: crop must be the last step, and only one")
    return steps


def parse_target(arg: str) -> tuple[str, str]:
    """`state=URL`, `state=@steps.yaml`, or a bare URL / `@steps.yaml` (state from the stem)."""
    # `state=` only when the text before the first '=' is not part of a URL scheme/host.
    if "=" in arg and "://" not in arg.split("=", 1)[0] and not arg.startswith("@"):
        state, url = arg.split("=", 1)
    else:
        url = arg
        state = Path(url[1:]).stem if url.startswith("@") else _state_from_url(url)
    if not url.startswith("@"):
        _check_url(url)
    return validate_state(state), url


def _state_from_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme == "file":
        stem = Path(parsed.path).stem
    else:
        stem = (parsed.path.rstrip("/").split("/")[-1] or parsed.hostname or "page")
    slug = re.sub(r"[^a-z0-9_-]+", "-", stem.lower()).strip("-_")
    return slug or "page"


def plan(targets: list[str], widths: list[int], root: Path, task: str,
         full_width: int = DEFAULT_FULL_WIDTH, band_segments: int = DEFAULT_BAND_SEGMENTS) -> list[Shot]:
    """Every (state, width) pair gets exactly one planned shot, in target order. T-5725: one width
    (full_height_width) is shot at full page height; the others at most `band_segments` bands."""
    validate_task(task)
    full = full_height_width(widths, full_width)
    if not targets:
        raise PlanError("no targets: give at least one state=URL or URL")
    shots: list[Shot] = []
    seen: set[str] = set()
    for t in targets:
        state, url = parse_target(t)
        if state in seen:
            raise PlanError(f"state {state!r} given twice; state names must be unique per task")
        seen.add(state)
        steps, steps_file, digest = None, "", ""
        if url.startswith("@"):
            f = Path(url[1:])
            steps = tuple(load_steps(f))
            digest = hashlib.sha256(f.read_bytes()).hexdigest()
            steps_file, url = _rel(f, root), steps[0]["url"]
        for w in widths:
            shots.append(Shot(state, url, w, shot_path(root, task, state, w), steps, steps_file, digest,
                              None if w == full else band_segments))
    return shots


def _rel(path: Path, root: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(Path(root).resolve()))
    except ValueError:
        return str(Path(path).resolve())


def manifest_path(root: Path, task: str, state: str) -> Path:
    """Per-state capture record beside the PNGs: <root>/.context/visual/<task>/<state>.capture.json"""
    return Path(root) / ".context" / "visual" / validate_task(task) / f"{validate_state(state)}.capture.json"


def store_shots(shots: list[Shot], root: Path, captured: dict | None = None) -> dict:
    """T-5662: the evidence-store entry of each shot. Returns {(state, width): {sha256, path,
    segments, ...}}: sha256/path name the first segment, `segments` every one with its page rows.
    T-5725: a shot `capture` already put into the store as bands (`captured`) is taken as is, with
    its page height and what was captured. Anything else (a shot made by another tool) is the
    PNG at the convention path, put in the store as before (lib/evidence_store.put_page)."""
    from lib import evidence_store
    out = {}
    for s in shots:
        got = (captured or {}).get((s.state, s.width))
        if got and got.get("segments"):
            out[(s.state, s.width)] = {"sha256": got["segments"][0]["sha256"],
                                       "path": got["segments"][0]["path"], **got}
            continue
        try:
            segs = evidence_store.put_page(s.path, root, segment_px=VIEWPORT_HEIGHT)
        except (OSError, ValueError) as exc:   # PIL's UnidentifiedImageError is an OSError
            # The store refuses what it cannot hold losslessly; the shot stays the PNG, as before.
            print(f"fw ux shots: WARNING — {s.path} not put in the evidence store: {exc}",
                  file=sys.stderr)
            continue
        recs = evidence_store.segment_records(segs, root)
        out[(s.state, s.width)] = {"sha256": recs[0]["sha256"], "path": recs[0]["path"],
                                   "segments": recs}
    return out


def cut_short(stored: dict) -> list[dict]:
    """T-5725: every shot whose capture stops above the bottom of the page:
    [{state, width, captured_px, total_px}]. A crop step's band is what was asked for, so it is
    never cut short. Never silent: main prints these and the manifest keeps them."""
    out = []
    for (state, width), e in sorted(stored.items()):
        total, got = e.get("page_height"), e.get("captured") or {}
        if e.get("mode") == "crop" or not isinstance(total, int) or not isinstance(got.get("bottom"), int):
            continue
        if got["bottom"] < total:
            out.append({"state": state, "width": width,
                        "captured_px": got["bottom"] - int(got.get("top") or 0), "total_px": total})
    return out


def stored_shot(root: Path, task: str, state: str, width: int) -> dict | None:
    """T-5662: the store entry `fw ux shots` recorded for (state, width) in the state's capture
    manifest ({sha256, path, segments}), when its first blob is in the store; else None (a shot
    captured before T-5662, or none)."""
    m = manifest_path(root, task, state)
    try:
        rec = json.loads(m.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    for x in rec.get("shots") or []:
        st = x.get("store") if isinstance(x, dict) else None
        if isinstance(st, dict) and int(x.get("width") or 0) == int(width) and st.get("path") \
                and (Path(root) / str(st["path"])).is_file():
            return {"sha256": str(st.get("sha256") or ""), "path": str(st["path"]),
                    "segments": list(st.get("segments") or [])}
    return None


def write_manifests(shots: list[Shot], root: Path, task: str, stored: dict | None = None) -> list[Path]:
    """One manifest per state: what produced its images (URL or hashed steps) and each shot's hash.
    T-5662: with `stored` (store_shots), each shot also names its store entry under `store`."""
    by_state: dict[str, list[Shot]] = {}
    for s in shots:
        by_state.setdefault(s.state, []).append(s)
    out = []
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for state, group in by_state.items():
        first = group[0]
        rec = {"task": task, "state": state, "source": "steps" if first.steps else "url",
               "url": first.url, "widths": [s.width for s in group],
               "shots": [{"width": s.width, "path": _rel(s.path, root),
                          "sha256": hashlib.sha256(s.path.read_bytes()).hexdigest(),
                          **({"store": stored[(s.state, s.width)]}
                             if stored and (s.state, s.width) in stored else {})} for s in group],
               "ts": ts}
        full = [s.width for s in group if s.band_limit is None]
        if full:
            rec["full_height_width"] = full[0]
        short = [c for c in cut_short(stored or {}) if c["state"] == state]
        if short:
            rec["cut_short"] = short
        if first.steps:
            rec.update(steps_file=first.steps_file, steps_sha256=first.steps_sha256,
                       steps=list(first.steps))
        m = manifest_path(root, task, state)
        m.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        out.append(m)
    return out


def _require_playwright():
    try:
        from playwright.sync_api import sync_playwright  # noqa: F401
    except ImportError as exc:
        raise NotChecked(
            "Playwright is not installed in this interpreter "
            f"({exc}). Install it (pip install playwright && playwright install chromium) "
            "or capture on a host that has it."
        ) from exc
    return sync_playwright


def crop_clip(i: int, top: float, bottom: float, page_width: float) -> dict:
    """The screenshot clip for a crop step: full page width, rows top..bottom (document px)."""
    if not bottom > top:
        raise NotChecked(f"step {i} (crop) selects an empty band (top {top:.0f}px, end {bottom:.0f}px)")
    return {"x": 0, "y": top, "width": page_width, "height": bottom - top}


def _doc_box(page, selector: str, t: int) -> dict:
    """An element's box in document coordinates (bounding_box is viewport-relative)."""
    loc = page.locator(selector).first
    loc.wait_for(state="attached", timeout=t)
    box = loc.bounding_box(timeout=t)
    if box is None:
        raise RuntimeError(f"{selector!r} has no layout box (hidden?)")
    sx, sy = page.evaluate("() => [window.scrollX, window.scrollY]")
    return {"top": box["y"] + sy, "bottom": box["y"] + sy + box["height"]}


def resolve_crop(page, steps) -> dict | None:
    """The clip for a trailing crop step, or None for a full-page shot."""
    if not steps or steps[-1]["op"] != "crop":
        return None
    i, st = len(steps), steps[-1]
    t = st.get("timeout", DEFAULT_STEP_TIMEOUT_MS)
    try:
        a = _doc_box(page, st["from"], t)
        bottom = _doc_box(page, st["to"], t)["top"] if "to" in st else a["bottom"]
        width = page.evaluate("() => document.documentElement.scrollWidth")
    except Exception as exc:  # noqa: BLE001 - missing element, timeout
        raise NotChecked(f"step {i} (crop {st['from']!r}) failed: {str(exc).splitlines()[0][:200]}") from exc
    return crop_clip(i, a["top"], bottom, width)


def frame_band(page, shot: Shot, clip: dict) -> dict:
    """Fit the viewport to the band and scroll to it; return the clip in viewport px.

    A full_page screenshot renders the whole document even when clipped, and on a
    46,000 px page that runs past Playwright's 30 s screenshot timeout. The height
    change can reflow the page, so the band is measured again after it.
    """
    page.set_viewport_size({"width": shot.width, "height": max(1, math.ceil(clip["height"]))})
    clip = resolve_crop(page, shot.steps)
    page.evaluate("y => window.scrollTo(0, y)", clip["y"])
    sy = page.evaluate("() => window.scrollY")
    return {**clip, "y": clip["y"] - sy}


def run_steps(page, steps) -> None:
    """Drive `page` through validated steps. A failing step is NotChecked, naming the step."""
    for i, st in enumerate(steps, 1):
        op, t = st["op"], st.get("timeout", DEFAULT_STEP_TIMEOUT_MS)
        if op == "crop":
            continue                 # applied at capture time, by resolve_crop
        arg = st.get("url") or st.get("selector") or st.get("key") or st.get("text")
        try:
            if op == "goto":
                page.goto(st["url"], wait_until="load", timeout=t)
            elif op == "click":
                page.click(st["selector"], timeout=t)
            elif op == "fill":
                page.fill(st["selector"], st["text"], timeout=t)
            elif op == "press":
                page.keyboard.press(st["key"])
            elif op == "hover":
                page.hover(st["selector"], timeout=t)
            elif "text" in st:
                page.get_by_text(st["text"]).first.wait_for(state="visible", timeout=t)
            else:
                page.wait_for_selector(st["selector"], state="visible", timeout=t)
        except Exception as exc:  # noqa: BLE001 - timeout, missing element, navigation error
            raise NotChecked(f"step {i} ({op} {arg!r}) failed: {str(exc).splitlines()[0][:200]}") from exc


def page_size(page) -> tuple[int, int]:
    """(width, height) of the whole document in CSS px, as a full-page screenshot would cover."""
    w, h = page.evaluate("() => [Math.max(document.documentElement.scrollWidth, document.body ? "
                         "document.body.scrollWidth : 0), Math.max(document.documentElement.scrollHeight, "
                         "document.body ? document.body.scrollHeight : 0)]")
    return max(1, int(w)), max(1, int(h))


def shoot_bands(page, shot: Shot) -> tuple[list[tuple[int, int, bytes]], dict]:
    """T-5725: the shot as viewport-height bands, never one full-page image.
    Returns ([(top, bottom, png bytes)], info): rows are document px, bottom exclusive; info holds
    `mode` (full | top | crop), `page_height` and the `captured` row range."""
    clip = resolve_crop(page, shot.steps)
    if clip:
        # A crop applies at every width and is captured whole, in bands, as framed today.
        top = int(math.floor(clip["y"]))
        vp = frame_band(page, shot, clip)
        height = max(1, int(math.ceil(vp["height"])))
        out = []
        for t, b in bands(height, VIEWPORT_HEIGHT):
            png = page.screenshot(clip={"x": vp["x"], "y": vp["y"] + t, "width": vp["width"],
                                        "height": b - t})
            out.append((top + t, top + b, png))
        _w, page_h = page_size(page)
        return out, {"mode": "crop", "page_height": page_h,
                     "captured": {"top": top, "bottom": top + height}}
    width, height = page_size(page)
    rows = bands(height, VIEWPORT_HEIGHT, limit=shot.band_limit)
    # Scroll to each band and clip it out of the viewport. Not full_page=True with a clip: that
    # re-lays-out the whole document per band, and on the 63,000 px /approvals each band ran past
    # Playwright's 30 s screenshot timeout (measured 2026-12-11). Fixed and sticky elements show
    # in every band they cover, as they do for a reader scrolling the page.
    out = []
    for t, b in rows:
        page.evaluate("y => window.scrollTo(0, y)", t)
        sy = int(page.evaluate("() => window.scrollY"))
        out.append((t, b, page.screenshot(clip={"x": 0, "y": t - sy, "width": shot.width,
                                                "height": b - t})))
    info = {"mode": "full" if shot.band_limit is None else "top", "page_height": height,
            "captured": {"top": 0, "bottom": rows[-1][1] if rows else 0}}
    if width > shot.width:
        info["overflow_x_px"] = width - shot.width   # reported, never captured silently away
    return out, info


def capture(shots: list[Shot], root: Path | None = None, captured: dict | None = None) -> list[Path]:
    """Screenshot each planned shot with a fresh viewport per width. Returns written paths.

    T-5725: each width is shot as viewport-height bands put straight into the evidence store;
    no full-page image is written anywhere. The convention path gets the first band (the local
    working copy `visual_checklist` and older readers look for). `captured`, when given, is
    filled with {(state, width): {segments, mode, page_height, captured}} for store_shots."""
    from lib import evidence_store
    sync_playwright = _require_playwright()
    root = Path(root) if root is not None else Path(os.environ.get("PROJECT_ROOT") or os.getcwd())
    written: list[Path] = []
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception as exc:  # missing browser binary, sandbox refusal, ...
            raise NotChecked(f"Chromium could not launch ({exc}). Run `playwright install chromium`.") from exc
        try:
            for shot in shots:
                ctx = browser.new_context(viewport={"width": shot.width, "height": VIEWPORT_HEIGHT})
                try:
                    page = ctx.new_page()
                    if shot.steps:
                        run_steps(page, shot.steps)
                    else:
                        page.goto(shot.url, wait_until="load")
                    shot.path.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        pieces, info = shoot_bands(page, shot)
                    except NotChecked:
                        raise
                    except Exception as exc:  # noqa: BLE001 - screenshot timeout, page crash
                        raise NotChecked(f"{shot.state}@{shot.width}: a band could not be shot "
                                         f"({str(exc).splitlines()[0][:200]})") from exc
                    if not pieces:
                        raise NotChecked(f"{shot.state}@{shot.width}: the page has no rows to capture")
                    segs = []
                    for top, bottom, png in pieces:
                        try:
                            blob = evidence_store.put(png, root)[0]
                        except (OSError, ValueError) as exc:
                            raise NotChecked(f"{shot.state}@{shot.width}: band {top}-{bottom} could not "
                                             f"be put in the evidence store ({exc})") from exc
                        segs.append({"sha256": blob.sha256, "path": evidence_store.rel(blob.path, root),
                                     "top": top, "bottom": bottom})
                    shot.path.write_bytes(pieces[0][2])
                    written.append(shot.path)
                    if captured is not None:
                        captured[(shot.state, shot.width)] = {"segments": segs, **info}
                finally:
                    ctx.close()
        except NotChecked:
            for f in written:          # a state that failed part-way leaves none of this run's shots
                f.unlink(missing_ok=True)
            raise
        finally:
            browser.close()
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="fw ux shots",
        description="Screenshot each state at every configured width into .context/visual/<task>/ (T-4212)",
    )
    ap.add_argument("task", help="task id, e.g. T-4212 (names the .context/visual/<task>/ folder)")
    ap.add_argument("targets", nargs="+",
                    help="state=URL, state=@steps.yaml, URL or @steps.yaml (state from file stem / last path segment)")
    ap.add_argument("--widths", default=os.environ.get("FW_UX_SHOT_WIDTHS"),
                    help="comma-separated widths; default UX_SHOT_WIDTHS config, else 1024,1440,1920")
    ap.add_argument("--root", default=os.environ.get("PROJECT_ROOT") or os.getcwd(),
                    help="project root that receives .context/visual/ (default PROJECT_ROOT)")
    ap.add_argument("--full-width", default=os.environ.get("FW_UX_SHOT_FULL_WIDTH"),
                    help="the one width shot at full page height; default UX_SHOT_FULL_WIDTH config, "
                         "else 1440 (the nearest configured width when it is not in the list)")
    ap.add_argument("--band-segments", default=os.environ.get("FW_UX_SHOT_BAND_SEGMENTS"),
                    help="viewport-height bands shot at every other width; default "
                         "UX_SHOT_BAND_SEGMENTS config, else 2")
    ap.add_argument("--plan-only", action="store_true",
                    help="print the planned paths and exit without launching a browser")
    args = ap.parse_args(argv)

    try:
        widths = parse_widths(args.widths)
        full = full_height_width(widths, parse_full_width(args.full_width))
        band_n = parse_band_segments(args.band_segments)
        shots = plan(args.targets, widths, Path(args.root), args.task, full, band_n)
    except PlanError as exc:
        print(f"fw ux shots: {exc}", file=sys.stderr)
        return EXIT_USAGE

    if args.plan_only:
        for s in shots:
            print(s.path)
        return EXIT_OK

    try:
        captured: dict = {}
        written = capture(shots, Path(args.root), captured)
        stored = store_shots(shots, Path(args.root), captured)
        write_manifests(shots, Path(args.root), args.task, stored)
    except NotChecked as exc:
        print(f"fw ux shots: NOT CHECKED — {exc}", file=sys.stderr)
        print("fw ux shots: no screenshot was written; a reviewer must not read this as a pass.", file=sys.stderr)
        return EXIT_NOT_CHECKED

    for path in written:
        print(path)
    blobs = [Path(args.root) / seg["path"] for e in stored.values() for seg in e["segments"]]
    blobs += [s.path for s in shots if (s.state, s.width) not in stored]   # not stored: the PNG
    print(f"fw ux shots: {len(written)} shot(s) — {len(args.targets)} state(s) x {len(widths)} width(s)")
    print(f"fw ux shots: stored as {len(blobs)} evidence blob(s) in {STORE_NOTE} (T-5662); "
          f"cite those, each named in .context/visual/{args.task}/<state>.capture.json")
    for (state, width), e in sorted(stored.items()):
        if e.get("overflow_x_px"):
            print(f"fw ux shots: OVERFLOW — {state}@{width}: the page is {e['overflow_x_px']:,} px wider "
                  f"than the {width}px viewport; the bands show the viewport width only. Recorded as "
                  f"`overflow_x_px` in .context/visual/{args.task}/{state}.capture.json")
    for c in cut_short(stored):
        print(f"fw ux shots: CUT SHORT — {c['state']}@{c['width']}: captured the top "
              f"{c['captured_px']:,} of {c['total_px']:,} px (full height is shot at {full}px only; "
              f"UX_SHOT_BAND_SEGMENTS sets the bands at other widths, a crop step picks a band). "
              f"Recorded as `cut_short` in .context/visual/{args.task}/{c['state']}.capture.json")
    errors, warnings_ = size_report(blobs)
    warnings_ += segment_report(stored)
    for w in warnings_:
        print(f"fw ux shots: WARNING — {w}", file=sys.stderr)
    for e in errors:
        print(f"fw ux shots: ERROR — {e}", file=sys.stderr)
    return EXIT_OVERSIZED if errors else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
