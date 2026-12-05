"""T-5570: every text colour on /approvals against every background it sits on,
in all six palettes, light and dark — one sweep instead of two elements per round.

T-2026's reviewer went amber/red four times on /approvals contrast (T-5525, T-5540,
T-5556, T-5568), each round naming the next two elements, because each fix added a
test for the elements named and nothing else. This test enumerates instead of
naming. It reads:

  * every rule with a ``color`` in approvals.html's <style> block (``:hover`` rules
    inherit the base rule's colour);
  * every inline ``style="..."`` in _approvals_content.html and _origin_badge.html,
    expanding each Jinja branch ({% if %}/{% elif %}/{% else %} and
    ``{{ 'a' if x else 'b' }}``) into its own declaration list — including branches
    *inside* a property value, which the T-5540 scanner split apart and so never saw
    (the stale-age label, ``color:{% if t.is_stale %}var(--wt-warn)...``);
  * Pico outline buttons with no inline colour, which draw their label in
    --pico-primary (the All filter button).

Colours resolve through the palette blocks in foundations.css, including the Pico
bridge (--pico-* -> --wt-*). A text with its own background is measured on that
background (a color-mix tint is composited over each page background); a text with
none is measured on every page background: --wt-bg, --wt-surface, the sunken
Human-AC panel, and every tinted container the templates declare. The threshold is
4.5:1, or 3:1 for large text (>= 18 px, or bold >= 14 px) — the failure message
names which applied.
"""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "_t5525_contrast", ROOT / "tests" / "unit" / "test_approvals_state_contrast.py")
assert _spec and _spec.loader
_base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_base)

contrast, mix, sunken = _base.contrast, _base.mix, _base.sunken
CSS, LIGHT, DARK = _base.CSS, _base.LIGHT, _base.DARK
MODES = {"light": LIGHT, "dark": DARK}
PALETTES = _base.PALETTES
AA, AA_LARGE = 4.5, 3.0
ROOT_PX = 16.0

TEMPLATES = ROOT / "web" / "templates"
APPROVALS = TEMPLATES / "approvals.html"
INLINE_SOURCES = [TEMPLATES / "_approvals_content.html", TEMPLATES / "_origin_badge.html"]

# ---- Pico bridge: --pico-X -> var(--wt-Y) -----------------------------------
_BRIDGE = dict(re.findall(r"(--pico-[a-z-]+):\s*var\((--wt-[a-z-]+)\);", CSS))
# Pico's outline-button and link colour (pico.min.css), before the bridge applies.
PICO_TEXT_DEFAULT = "var(--pico-primary)"


# ---- colour resolution -------------------------------------------------------
_HEX = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?$")
_VAR = re.compile(r"var\((--[a-z0-9-]+)(?:\s*,\s*(.+))?\)$")
_MIX = re.compile(r"color-mix\(in srgb,\s*(.+?)\s+(\d+(?:\.\d+)?)%,\s*(.+)\)$")


def _hex(v: str) -> str:
    return ("#" + "".join(c * 2 for c in v[1:])).lower() if len(v) == 4 else v.lower()


def resolve(value: str, pal: dict[str, str], over: str) -> str | None:
    """A CSS colour value as an opaque hex, composited over ``over``.
    None for values that are not a colour we can judge (inherit, currentColor)."""
    v = value.strip().rstrip(";").strip()
    if v.endswith("!important"):
        v = v[: -len("!important")].strip()
    if v in ("white",):
        return "#ffffff"
    if v in ("black",):
        return "#000000"
    if v in ("inherit", "currentColor", "currentcolor", "transparent", "none", ""):
        return None
    if _HEX.fullmatch(v):
        return _hex(v)
    m = _VAR.fullmatch(v)
    if m:
        name, fallback = m.group(1), m.group(2)
        if name in pal:
            return pal[name]
        if name in _BRIDGE and _BRIDGE[name] in pal:
            return pal[_BRIDGE[name]]
        if fallback:
            return resolve(fallback, pal, over)
        raise AssertionError(f"cannot resolve {v!r}")
    m = _MIX.fullmatch(v)
    if m:
        a, pct, b = m.group(1), float(m.group(2)), m.group(3).strip()
        fa = resolve(a, pal, over)
        fb = over if b == "transparent" else resolve(b, pal, over)
        assert fa and fb, f"cannot resolve {v!r}"
        return mix(fa, fb, pct)
    raise AssertionError(f"unsupported colour value {v!r}")


# ---- Jinja branch expansion --------------------------------------------------
_TAG = re.compile(r"\{%-?\s*(if|elif|else|endif)\b.*?-?%\}", re.DOTALL)
_TERNARY = re.compile(r"\{\{\s*'([^']*)'\s+if\s+.+?\s+else\s+'([^']*)'\s*\}\}", re.DOTALL)
_EXPR = re.compile(r"\{\{.*?\}\}|\{#.*?#\}", re.DOTALL)


def expand(s: str) -> list[str]:
    """Every rendering of ``s`` over its {% if %} branches and ternaries."""
    m = _TERNARY.search(s)
    if m:
        return [x for alt in (m.group(1), m.group(2))
                for x in expand(s[: m.start()] + alt + s[m.end():])]
    m = _TAG.search(s)
    if not m:
        return [_EXPR.sub("", s)]
    assert m.group(1) == "if", f"unbalanced Jinja tag in {s!r}"
    depth, branches, start, has_else = 0, [], m.end(), False
    for t in _TAG.finditer(s, m.end()):
        kind = t.group(1)
        if kind == "if":
            depth += 1
        elif kind == "endif" and depth:
            depth -= 1
        elif depth == 0:
            branches.append(s[start: t.start()])
            start = t.end()
            has_else = has_else or kind == "else"
            if kind == "endif":
                head, tail = s[: m.start()], s[t.end():]
                if not has_else:
                    branches.append("")
                return [x for b in branches for x in expand(head + b + tail)]
    raise AssertionError(f"no endif in {s!r}")


def declarations(style: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in style.split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out


def _px(size: str | None) -> float:
    if not size:
        return ROOT_PX * 0.875  # compact density body text
    m = re.fullmatch(r"([\d.]+)(rem|em|px)", size.strip())
    if not m:
        return ROOT_PX * 0.875
    n = float(m.group(1))
    return n if m.group(2) == "px" else n * ROOT_PX


def threshold(d: dict[str, str]) -> tuple[float, str]:
    px = _px(d.get("font-size"))
    w = d.get("font-weight", "400")
    bold = w in ("bold", "bolder") or (w.isdigit() and int(w) >= 700)
    if px >= 18 or (bold and px >= 14):
        return AA_LARGE, f"large text ({px:.1f}px{' bold' if bold else ''}) >= 3:1"
    return AA, f"{px:.1f}px{' bold' if bold else ''} text >= 4.5:1"


# ---- what the page draws -----------------------------------------------------
class Case:
    def __init__(self, where: str, d: dict[str, str]):
        self.where, self.d = where, d

    def __repr__(self) -> str:
        return self.where


_STYLE_ATTR = re.compile(r'style="(?P<s>[^"]*)"', re.DOTALL)
_TAG_OPEN = re.compile(r"<(?P<name>[a-zA-Z]+)\b(?P<attrs>[^<>]*?(?:\{[{%#].*?[}%#]\}[^<>]*?)*)>",
                       re.DOTALL)


def inline_cases(path: Path) -> list[Case]:
    text = path.read_text(encoding="utf-8")
    cases = []
    for tag in _TAG_OPEN.finditer(text):
        attrs = tag.group("attrs")
        sm = _STYLE_ATTR.search(attrs)
        cls = re.search(r'class="([^"]*)"', attrs)
        is_outline = bool(cls and re.search(r"\boutline\b", cls.group(1)))
        if not sm and not is_outline:
            continue
        line = text.count("\n", 0, tag.start()) + 1
        for i, variant in enumerate(expand(sm.group("s") if sm else "")):
            d = declarations(variant)
            if "color" not in d and is_outline:
                d["color"] = PICO_TEXT_DEFAULT
            if "color" in d:
                cases.append(Case(f"{path.name}:{line} <{tag.group('name')}> branch {i}", d))
    return cases


def _style_block() -> str:
    t = APPROVALS.read_text(encoding="utf-8")
    s = t.index("<style>")
    return re.sub(r"/\*.*?\*/", "", t[s: t.index("</style>", s)], flags=re.DOTALL)


def block_rules() -> list[tuple[str, dict[str, str]]]:
    return [(m.group(1).strip(), declarations(m.group(2)))
            for m in re.finditer(r"([^{}]+)\{([^}]*)\}", _style_block())]


def block_cases() -> list[Case]:
    rules = block_rules()
    by_sel = {sel: d for sel, d in rules}
    cases = []
    for sel, d in rules:
        d = dict(d)
        if ":hover" in sel and "color" not in d:
            base = by_sel.get(sel.replace(":hover", ""), {})
            if "color" in base:
                d["color"] = base["color"]
        if "color" in d:
            cases.append(Case(f"approvals.html <style> {sel}", d))
    return cases


def container_tints() -> list[str]:
    """Tinted container backgrounds that set no text colour of their own."""
    vals = [d["background"] for sel, d in block_rules()
            if ":hover" not in sel and "background" in d and "color" not in d
            and _faint(d["background"])]
    for path in INLINE_SOURCES:
        for sm in _STYLE_ATTR.finditer(path.read_text(encoding="utf-8")):
            for variant in expand(sm.group("s")):
                d = declarations(variant)
                bg = d.get("background", d.get("background-color", ""))
                if "color" not in d and _faint(bg):
                    vals.append(bg)
    return sorted(set(vals))


def _faint(bg: str) -> bool:
    """A container tint: a state colour at <= 10% over the page (badges are 13%,
    hover fills mix with black — neither is a background other text sits on)."""
    m = _MIX.fullmatch(bg.strip())
    return bool(m and m.group(3).strip() == "transparent" and float(m.group(2)) <= 10)


CASES = block_cases() + [c for p in INLINE_SOURCES for c in inline_cases(p)]
TINTS = container_tints()


def page_backgrounds(pal: dict[str, str]) -> dict[str, str]:
    out = {"--wt-bg": pal["--wt-bg"], "--wt-surface": pal["--wt-surface"],
           "sunken panel": sunken(pal)}
    for t in TINTS:
        out[t] = resolve(t, pal, pal["--wt-surface"])
    return out


def failures(palette: str, mode: str, cases: list[Case] = CASES) -> list[str]:
    pal = MODES[mode][palette]
    bad = []
    for c in cases:
        need, why = threshold(c.d)
        own_bg = c.d.get("background", c.d.get("background-color"))
        for page_name, page in page_backgrounds(pal).items():
            fg = resolve(c.d["color"], pal, page)
            if fg is None:
                break
            if own_bg:
                bg = resolve(own_bg, pal, page)
                if bg is None:
                    bg, bg_name = page, page_name
                else:
                    bg_name = own_bg if "color-mix" not in own_bg else f"{own_bg} over {page_name}"
            else:
                bg, bg_name = page, page_name
            r = contrast(fg, bg)
            if r < need:
                bad.append(f"{c.where}: {c.d['color']} {fg} on {bg_name} {bg} = {r:.2f}:1 "
                           f"(needs {why})")
                break
            if own_bg and "color-mix" not in own_bg and resolve(own_bg, pal, page):
                break  # opaque own background: page underneath is irrelevant
    return bad


# ---- the checks --------------------------------------------------------------
def test_sweep_sees_the_page():
    """Guard against a sweep that silently measures nothing."""
    wheres = " ".join(c.where for c in CASES)
    assert len(CASES) >= 120, f"only {len(CASES)} cases"
    for needle in ("<style> .badge-pending", "<style> .dec-nogo", "_origin_badge.html",
                   "<span> branch", "<button> branch", "<summary>"):
        assert needle in wheres, f"sweep misses {needle}"
    assert TINTS, "no tinted containers found"


def test_branch_inside_a_property_value_is_expanded():
    """The stale-age label shape that the T-5540 scanner could not see."""
    s = "font-size:0.65rem; color:{% if t.is_stale %}var(--wt-warn){% else %}var(--pico-muted-color){% endif %};"
    got = [declarations(x)["color"] for x in expand(s)]
    assert got == ["var(--wt-warn)", "var(--pico-muted-color)"]
    assert [declarations(x).get("color") for x in expand("{% if a %}color:red;{% endif %}")] == ["red", None]


def test_outline_button_without_colour_is_measured():
    """The All filter button: Pico draws its label in --pico-primary."""
    alls = [c for c in CASES if "<button>" in c.where and c.d["color"] == PICO_TEXT_DEFAULT]
    assert alls, "outline buttons without an inline colour are not measured"


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("palette", PALETTES)
def test_every_text_pair_clears_its_threshold(palette, mode):
    bad = failures(palette, mode)
    assert not bad, f"{palette}/{mode}: {len(bad)} failing pair(s):\n  " + "\n  ".join(bad)


def test_sweep_bites_on_the_reported_elements():
    """2026-12-05 report, pre-fix markup: the stale-age label in the fill token and
    the All button in the palette accent must both fail."""
    old = Case("old stale label", declarations("font-size:0.65rem; color:var(--wt-warn);"))
    assert failures("slate", "light", [old]), "stale label on --wt-warn not caught"
    pal = dict(LIGHT["bone"])
    pal["--wt-accent-text"] = pal["--wt-accent"]  # pre-fix: links/outline drew the raw accent
    assert contrast(pal["--wt-accent"], pal["--wt-surface"]) < AA
