"""T-5525: /approvals state colours clear WCAG AA (4.5:1) as text, in every palette.

Origin: the reviewer panel on T-2025 AC#1 (2026-12-04, red) measured the PENDING badge
text at 1.6-2.5:1 on its tint in every palette, and in the console palette (light page)
the stat values at 1.45:1 (cyan) and 2.28:1 (green), the Approve label at 2.28:1 and
Reject at 2.61:1. The state tokens (--wt-warn/success/danger/info) were chosen as fill
colours and were also used as text.

This test reads the real rules in web/templates/approvals.html, resolves the colour each
one uses from the light palette blocks in web/static/css/foundations.css, rebuilds the
background it sits on (surface, plus the colour-mix tints the rules declare), and
requires >= 4.5:1. It reads the rules rather than assuming them, so it fails on the
pre-fix stylesheet (where the badge text was var(--wt-warn)).
"""
from __future__ import annotations

import colorsys
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FOUNDATIONS = ROOT / "web" / "static" / "css" / "foundations.css"
TEMPLATE = ROOT / "web" / "templates" / "approvals.html"
AA = 4.5
PALETTES = ["slate", "linen", "stone", "paper", "bone", "console"]
STATE_TEXT_TOKENS = ["--wt-success-text", "--wt-warn-text", "--wt-danger-text",
                     "--wt-info-text", "--wt-accent-text"]


# ---- WCAG contrast ----------------------------------------------------------
def _rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _lum(h: str) -> float:
    def lin(channel: int) -> float:
        c = channel / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = _rgb(h)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mix(fg: str, bg: str, pct: float) -> str:
    """color-mix(in srgb, fg pct%, transparent) composited over bg."""
    p = pct / 100
    return "#" + "".join(f"{round(f * p + b * (1 - p)):02x}" for f, b in zip(_rgb(fg), _rgb(bg)))


# ---- foundations.css: light palette tokens ----------------------------------
def _light_palettes(css: str) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for m in re.finditer(r"(?P<sel>[^{}]*)\{(?P<body>[^}]*)\}", css):
        sel = m.group("sel")
        if "dark" in sel:
            continue
        for name in re.findall(r'\[data-wt-palette="([a-z]+)"\]', sel):
            toks = dict(re.findall(r"(--wt-[a-z-]+):\s*(#[0-9a-fA-F]{6})", m.group("body")))
            out.setdefault(name, {}).update(toks)
    return out


def _dark_generic_body(css: str) -> str:
    m = re.search(r'\[data-theme="dark"\],\s*\[data-wt-mode="dark"\]\s*\{(?P<b>[^}]*)\}', css)
    assert m, "generic dark arm not found in foundations.css"
    return m.group("b")


CSS = re.sub(r"/\*.*?\*/", "", FOUNDATIONS.read_text(encoding="utf-8"), flags=re.DOTALL)
LIGHT = _light_palettes(CSS)


# ---- approvals.html: what each rule actually uses ---------------------------
def _style() -> str:
    t = TEMPLATE.read_text(encoding="utf-8")
    s = t.index("<style>")
    return t[s:t.index("</style>", s)]


STYLE = _style()


def _rule(selector: str) -> str:
    m = re.search(re.escape(selector) + r"\s*\{(?P<b>[^}]*)\}", STYLE)
    assert m, f"rule {selector} not found in approvals.html"
    return m.group("b")


def _prop(body: str, prop: str) -> str:
    m = re.search(rf"(?:^|[;\s]){prop}:\s*([^;]+);", body)
    assert m, f"property {prop} not in rule: {body!r}"
    return m.group(1).strip()


def _resolve(value: str, pal: dict[str, str]) -> str:
    if value in ("white", "#fff", "#ffffff"):
        return "#ffffff"
    m = re.fullmatch(r"var\((--wt-[a-z-]+)\)", value)
    assert m, f"unsupported colour value {value!r}"
    assert m.group(1) in pal, f"token {m.group(1)} has no light value"
    return pal[m.group(1)]


def _tint(value: str, pal: dict[str, str], over: str) -> str:
    m = re.fullmatch(r"color-mix\(in srgb, var\((--wt-[a-z-]+)\) (\d+)%, transparent\)", value)
    assert m, f"unsupported tint {value!r}"
    return mix(pal[m.group(1)], over, float(m.group(2)))


# ---- the checks -------------------------------------------------------------
def test_all_palettes_define_text_tokens():
    for p in PALETTES:
        missing = [t for t in STATE_TEXT_TOKENS if t not in LIGHT.get(p, {})]
        assert not missing, f"{p}: missing {missing}"


def test_dark_mode_keeps_the_base_state_colours_for_text():
    """Dark pages are unchanged: each *-text token falls back to its base token."""
    body = _dark_generic_body(CSS)
    for t in STATE_TEXT_TOKENS:
        base = t[: -len("-text")]
        assert re.search(rf"{t}:\s*var\({base}\)", body), f"dark arm does not reset {t}"


@pytest.mark.parametrize("palette", PALETTES)
def test_pending_badge_text_on_its_tint(palette):
    pal = LIGHT[palette]
    card = _tint(_prop(_rule(".approval-card.pending"), "background"), pal, pal["--wt-surface"])
    badge = _rule(".badge-pending")
    bg = _tint(_prop(badge, "background"), pal, card)
    fg = _resolve(_prop(badge, "color"), pal)
    r = contrast(fg, bg)
    assert r >= AA, f"{palette}: PENDING {fg} on {bg} = {r:.2f}:1"


@pytest.mark.parametrize("palette", PALETTES)
def test_approve_label_on_its_fill(palette):
    pal = LIGHT[palette]
    body = _rule(".btn-approve")
    r = contrast(_resolve(_prop(body, "color"), pal), _resolve(_prop(body, "background"), pal))
    assert r >= AA, f"{palette}: Approve label = {r:.2f}:1"


@pytest.mark.parametrize("palette", PALETTES)
def test_reject_text_on_surface(palette):
    pal = LIGHT[palette]
    r = contrast(_resolve(_prop(_rule(".btn-reject"), "color"), pal), pal["--wt-surface"])
    assert r >= AA, f"{palette}: Reject text = {r:.2f}:1"


@pytest.mark.parametrize("palette", PALETTES)
@pytest.mark.parametrize("stat", ["tier0-active", "go-active", "ac-active", "decisions-active"])
def test_stat_values_on_surface(palette, stat):
    pal = LIGHT[palette]
    fg = _resolve(_prop(_rule(f".approval-stat.{stat} .stat-value"), "color"), pal)
    r = contrast(fg, pal["--wt-surface"])
    assert r >= AA, f"{palette}: {stat} stat {fg} = {r:.2f}:1"


@pytest.mark.parametrize("palette", PALETTES)
@pytest.mark.parametrize("badge", [".badge-approved", ".badge-rejected", ".badge-review",
                                   ".badge-rubber-stamp", ".badge-startedwork",
                                   ".badge-workcompleted"])
def test_other_state_badges_on_their_tint(palette, badge):
    pal = LIGHT[palette]
    body = _rule(badge)
    bg = _tint(_prop(body, "background"), pal, pal["--wt-surface"])
    fg = _resolve(_prop(body, "color"), pal)
    r = contrast(fg, bg)
    assert r >= AA, f"{palette}: {badge} {fg} on {bg} = {r:.2f}:1"


@pytest.mark.parametrize("palette", PALETTES)
def test_approve_and_reject_stay_different_hues(palette):
    pal = LIGHT[palette]

    def hue(h: str) -> float:
        return colorsys.rgb_to_hls(*(c / 255 for c in _rgb(h)))[0] * 360

    a = hue(_resolve(_prop(_rule(".btn-approve"), "background"), pal))
    j = hue(_resolve(_prop(_rule(".btn-reject"), "color"), pal))
    d = min(abs(a - j), 360 - abs(a - j))
    assert d >= 60, f"{palette}: approve/reject hues only {d:.0f} degrees apart"


def test_the_check_bites_on_the_reported_values():
    """The panel's measurements, recomputed: the old colours must fail."""
    assert contrast("#ffffff", "#22c55e") < AA       # console Approve label
    assert contrast("#67e8f9", "#ffffff") < AA       # console cyan stat
    assert contrast("#f87171", "#ffffff") < AA       # console Reject
    assert contrast("#f59e0b", mix("#f59e0b", mix("#f59e0b", "#ffffff", 3), 13)) < AA  # slate PENDING
