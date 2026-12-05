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


def _dark_palettes(css: str, light: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
    """T-5556: each palette as the browser resolves it in dark mode.

    Start from the light block, apply the generic dark arm (resolving var() against
    the palette), then the palette's own dark block."""
    generic = dict(re.findall(r"(--wt-[a-z-]+):\s*([^;]+);", _dark_generic_body(css)))
    out: dict[str, dict[str, str]] = {}
    for name, toks in light.items():
        # T-5570: cascade first, resolve var() after — as the browser does. The
        # console dark block redefines --wt-accent, and the generic arm's
        # --wt-accent-text: var(--wt-accent) must pick up that value, not the light one.
        raw = dict(toks)
        raw.update({k: v.strip() for k, v in generic.items()})
        own = re.search(r'\[data-theme="dark"\]\[data-wt-palette="%s"\][^{]*\{(?P<b>[^}]*)\}' % name, css)
        if own:
            raw.update(re.findall(r"(--wt-[a-z-]+):\s*(#[0-9a-fA-F]{6})", own.group("b")))
        pal: dict[str, str] = {}
        for tok, val in raw.items():
            seen = set()
            while (ref := re.fullmatch(r"var\((--wt-[a-z-]+)\)", val)) and ref.group(1) not in seen:
                seen.add(ref.group(1))
                val = raw[ref.group(1)]
            pal[tok] = val
        out[name] = pal
    return out


CSS = re.sub(r"/\*.*?\*/", "", FOUNDATIONS.read_text(encoding="utf-8"), flags=re.DOTALL)
LIGHT = _light_palettes(CSS)
DARK = _dark_palettes(CSS, LIGHT)
MODES = {"light": LIGHT, "dark": DARK}
SOLID_TOKENS = ["--wt-success-solid", "--wt-danger-solid", "--wt-info-solid",
                "--wt-muted-solid", "--wt-on-solid"]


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


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("palette", PALETTES)
def test_approve_label_on_its_fill(palette, mode):
    pal = MODES[mode][palette]
    body = _rule(".btn-approve")
    r = contrast(_resolve(_prop(body, "color"), pal), _resolve(_prop(body, "background"), pal))
    assert r >= AA, f"{palette}/{mode}: Approve label = {r:.2f}:1"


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


# ---- T-5540: inline styles in _approvals_content.html -----------------------
# The rules above cover approvals.html's <style> block. The page body
# (_approvals_content.html) also colours buttons and badges inline, and the T-5525
# reviewer found white text on var(--wt-success)/var(--wt-danger) there. Each inline
# style attribute is split on its Jinja tags, so every {% if %} branch is measured
# on its own: a fragment with a background and a colour is text on a fill; a
# fragment with only a state colour is text on the surface.
CONTENT = ROOT / "web" / "templates" / "_approvals_content.html"
STATE_FAMILY = re.compile(r"--wt-((success|warn|danger|info|accent|muted)(-text|-solid)?|on-solid)$")
_STYLE_ATTR = re.compile(r'style="(?P<s>[^"]*)"', re.DOTALL)
_JINJA = re.compile(r"\{%.*?%\}|\{#.*?#\}", re.DOTALL)
_BG = re.compile(r"(?<![-\w])background(?:-color)?:\s*([^;]+?)\s*(?:;|$)")
_FG = re.compile(r"(?<![-\w])color:\s*([^;]+?)\s*(?:;|$)")
_HEX = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?$")


def _value(v: str, pal: dict[str, str]) -> str | None:
    """A state-family token or literal colour resolved for pal; None when out of scope."""
    v = v.strip()
    if v == "white":
        return "#ffffff"
    if _HEX.fullmatch(v):
        return "#" + "".join(c * 2 for c in v[1:]) if len(v) == 4 else v.lower()
    m = re.fullmatch(r"var\((--wt-[a-z-]+)\)", v)
    if m and STATE_FAMILY.search(m.group(1)):
        return pal[m.group(1)]
    return None


def _inline_pairs(text: str) -> list[tuple[int, str, str | None]]:
    """(line, fg, bg-or-None) for every fragment that sets a colour."""
    out = []
    for m in _STYLE_ATTR.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        for frag in _JINJA.split(m.group("s")):
            fg = _FG.findall(frag)
            if not fg:
                continue
            bg = _BG.findall(frag)
            out.append((line, fg[-1], bg[-1] if bg else None))
    return out


def inline_failures(text: str, palette: str, mode: str = "light") -> list[str]:
    """Light mode: every state colour, as text and as fill. Dark mode (T-5556):
    solid fills under a label only — text on the dark surface is out of scope here."""
    pal = MODES[mode][palette]
    bad = []
    for line, fg, bg in _inline_pairs(text):
        f = _value(fg, pal)
        if bg is None and mode == "dark":
            continue
        if bg is None:
            if f is None or not fg.startswith("var("):
                continue  # pico/neutral text, or a literal with no state fill
            b = pal["--wt-surface"]
        else:
            b = _value(bg, pal)
            if f is None or b is None:
                continue  # pico neutrals: not a state colour
        r = contrast(f, b)
        if r < AA:
            bad.append(f"line {line}: {fg} on {bg or 'surface'} = {r:.2f}:1 ({mode})")
    return bad


CONTENT_TEXT = CONTENT.read_text(encoding="utf-8")


def test_inline_scanner_sees_the_page():
    """Guard against a scanner that silently measures nothing."""
    pairs = _inline_pairs(CONTENT_TEXT)
    fills = [p for p in pairs if p[2] is not None and _value(p[2], LIGHT["slate"])]
    assert len(fills) >= 20, f"only {len(fills)} inline fill pairs found"


@pytest.mark.parametrize("palette", PALETTES)
def test_inline_state_colours_in_approvals_content(palette):
    bad = inline_failures(CONTENT_TEXT, palette)
    assert not bad, f"{palette}: " + "; ".join(bad)


def test_inline_scanner_bites_on_the_reported_buttons():
    """The T-5525 reviewer's lines, as they were: each must fail in console."""
    old = (
        '<button style="margin:0; background: var(--wt-success); color: white; padding: 0.2rem;">\n'
        '<button style="margin:0; background: var(--wt-danger); color: white;">\n'
        '<span style="{% if a %}background:var(--wt-success); color:#fff;{% else %}'
        'background:var(--wt-danger); color:#fff;{% endif %}">\n'
        '<button style="border-color:var(--wt-success); color:var(--wt-success);">\n'
    )
    bad = inline_failures(old, "console")
    assert len(bad) == 5, bad


# ---- T-5556: solid fills in dark mode ---------------------------------------
# The T-2026 reviewer (2026-12-04, red) found the solid pills (GO, R:PASS, NO-GO,
# NO-REC, ?) and the green submit buttons below 4.5:1 in dark mode: they filled with
# --wt-*-text, which the dark arm resets to the bright base colour, under white ink.
# Solid fills now have their own tokens that the dark arm leaves alone.
def test_all_palettes_define_solid_tokens():
    for p in PALETTES:
        missing = [t for t in SOLID_TOKENS if t not in LIGHT.get(p, {})]
        assert not missing, f"{p}: missing {missing}"


def test_dark_arm_does_not_reset_solid_tokens():
    body = _dark_generic_body(CSS)
    for t in SOLID_TOKENS:
        assert t not in body, f"dark arm resets {t}"


@pytest.mark.parametrize("palette", PALETTES)
@pytest.mark.parametrize("fill", ["--wt-success-solid", "--wt-danger-solid",
                                  "--wt-info-solid", "--wt-muted-solid"])
def test_solid_fill_under_its_ink_in_both_modes(palette, fill):
    for mode, pals in MODES.items():
        pal = pals[palette]
        r = contrast(pal["--wt-on-solid"], pal[fill])
        assert r >= AA, f"{palette}/{mode}: {fill} under --wt-on-solid = {r:.2f}:1"


@pytest.mark.parametrize("palette", PALETTES)
def test_inline_solid_fills_in_dark_mode(palette):
    bad = inline_failures(CONTENT_TEXT, palette, "dark")
    assert not bad, f"{palette}: " + "; ".join(bad)


def test_no_white_ink_on_text_tokens_or_muted():
    """A fill under white ink must be a *-solid token: *-text and --wt-muted turn
    bright in dark mode."""
    for line, fg, bg in _inline_pairs(CONTENT_TEXT):
        if bg and _value(fg, LIGHT["slate"]) == "#ffffff":
            assert not re.fullmatch(r"var\(--wt-[a-z]+(-text)?\)", bg.strip()), \
                f"line {line}: white ink on {bg}"
    assert "var(--wt-success-text)" not in _rule(".btn-approve")


def test_dark_check_bites_on_the_reported_pills():
    """The reviewer's dark-mode finding, recomputed on the pre-fix markup."""
    old = ('<span style="{% if a %}background:var(--wt-success-text); color:#fff;'
           '{% else %}background:var(--wt-danger-text); color:#fff;{% endif %}">\n'
           '<span style="background:var(--wt-info-text); color:#fff;">\n'
           '<span style="background:var(--wt-muted); color:#fff;">\n')
    assert len(inline_failures(old, "slate", "dark")) == 4


# ---- T-5568: Human-AC panel background and the NO-GO label in dark mode -----
# The T-2026 reviewer (2026-12-05, amber) found (1) the Human-AC panel painted with
# --pico-code-background-color, which no palette set, so it stayed Pico's #f3f5f7 /
# #1a1f28 in every palette; (2) the NO-GO label (.dec-nogo, --wt-danger-text) at
# 2.9-3.8:1 in the linen, stone, paper and bone dark arms (the generic dark arm
# resets it to the base --wt-danger fill colour).
_SUNKEN = re.compile(r"--wt-surface-sunken:\s*color-mix\(in srgb, var\(--wt-text\) (\d+)%, "
                     r"var\(--wt-surface\)\);")


def sunken(pal: dict[str, str], css: str = CSS) -> str:
    m = _SUNKEN.search(css)
    assert m, "--wt-surface-sunken is not defined in foundations.css"
    return mix(pal["--wt-text"], pal["--wt-surface"], float(m.group(1)))


def _human_ac_panel_background(text: str) -> str:
    m = re.search(r'<details class="human-ac-card"[^>]*?style="(?P<s>[^"]*)"', text, re.DOTALL)
    assert m, "human-ac-card panel not found"
    return _BG.findall(m.group("s"))[-1].strip()


def test_human_ac_panel_uses_a_palette_token():
    bg = _human_ac_panel_background(CONTENT_TEXT)
    assert bg == "var(--wt-surface-sunken)", f"Human-AC panel background is {bg}"


def test_pico_code_background_is_bridged_to_the_palette():
    """Every other var(--pico-code-background-color) use (.approval-command, <code>)
    follows the palette too."""
    assert re.search(r"--pico-code-background-color:\s*var\(--wt-surface-sunken\);", CSS)


PICO_CODE_BACKGROUND = {"light": "#f3f5f7", "dark": "#1a1f28"}


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_sunken_surface_follows_the_palette(mode):
    """The reported defect: one Pico colour in every palette. The panel now derives
    from each palette's surface and text, so the warm palettes get a warm panel."""
    values = {p: sunken(MODES[mode][p]) for p in PALETTES}
    assert len(set(values.values())) >= 3, f"{mode}: panel colours {values}"
    for p, v in values.items():
        assert v not in (MODES[mode][p]["--wt-surface"], PICO_CODE_BACKGROUND[mode]), \
            f"{p}/{mode}: panel {v} is the surface or Pico's fixed colour"


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("palette", PALETTES)
def test_nogo_label_on_surface_and_human_ac_panel(palette, mode):
    """The NO-GO label colour on the surface and on the Human-AC panel, both modes."""
    pal = MODES[mode][palette]
    assert _prop(_rule(".dec-nogo"), "color") == "var(--wt-danger-text)"
    for name, bg in (("surface", pal["--wt-surface"]), ("panel", sunken(pal))):
        r = contrast(pal["--wt-danger-text"], bg)
        assert r >= AA, f"{palette}/{mode}: --wt-danger-text on {name} = {r:.2f}:1"


def test_nogo_check_bites_on_the_reported_values():
    """Stone dark, pre-fix: --wt-danger-text fell back to #a44a2d on #1c1c16."""
    assert contrast("#a44a2d", "#1c1c16") < AA
    assert contrast("#a8442e", "#1c1810") < AA        # bone dark
